import pytest

from prosim.config.schema import ProsimConfig, WorkforceConfig, WorkforceCostsConfig
from prosim.engine.workforce import OperatorManager, StaffingResult
from prosim.models.machines import MachineFloor
from prosim.models.operators import (
    MAX_TRAINING_LEVEL,
    Department,
    Operator,
    Workforce,
)

PAYROLL = list(range(1, 10))


def plan(
    workers: list[int], off: tuple[int, ...] = (), training: tuple[int, ...] = ()
) -> MachineFloor:
    floor = MachineFloor.create_default()
    for machine_id, worker in enumerate(workers, start=1):
        machine = floor.machines[machine_id].assign(
            operator_id=worker,
            part_type="Y'" if machine_id <= 4 else "Y",
            scheduled_hours=0.0 if machine_id in off else 40.0,
            send_for_training=worker in training,
        )
        floor = floor.update_machine(machine)
    return floor


def staff(
    floor: MachineFloor, workforce: Workforce | None = None
) -> tuple[Workforce, MachineFloor, StaffingResult]:
    return OperatorManager().staff_machines(
        workforce or Workforce.create_initial(), floor
    )


def weekly_costs(staffing: StaffingResult):
    return OperatorManager().calculate_weekly_costs(staffing)


class TestPace:
    def test_pace_is_the_matrix_value_times_proficiency(self):
        expert = Operator(
            operator_id=3, quality_tier=9, training_level=8, proficiency=1.122
        )
        workforce = Workforce.create_initial().with_operator(expert)

        _, _, staffing = staff(plan(PAYROLL), workforce)

        assert staffing.paces[3] == pytest.approx(1.18 * 1.122)

    def test_everyone_scheduled_has_a_pace(self):
        _, _, staffing = staff(plan(PAYROLL))

        assert sorted(staffing.paces) == PAYROLL
        assert staffing.left_off == []


class TestTraining:
    def test_a_trainee_works_at_this_weeks_pace_and_moves_up_for_the_next(self):
        before = Workforce.create_initial()
        after, floor, staffing = staff(plan(PAYROLL, training=(1,)))

        assert staffing.trained == [1]
        assert staffing.paces[1] == before.operators[1].efficiency
        assert floor.machines[1].assignment.scheduled_hours == 40.0
        level_before = before.operators[1].training_level
        assert after.operators[1].training_level == level_before + 1
        assert after.operators[2].training_level == before.operators[2].training_level

    def test_training_at_the_top_level_is_still_charged(self):
        top = Operator(operator_id=1, training_level=MAX_TRAINING_LEVEL)
        workforce = Workforce.create_initial().with_operator(top)

        after, _, staffing = staff(plan(PAYROLL, training=(1,)), workforce)

        assert after.operators[1].training_level == MAX_TRAINING_LEVEL
        assert weekly_costs(staffing).training_cost == 200.0

    def test_a_worker_whose_machine_is_off_is_not_trained(self):
        _, _, staffing = staff(plan(PAYROLL, off=(1,), training=(1,)))

        assert staffing.trained == []
        assert weekly_costs(staffing).training_cost == 0.0


class TestHiring:
    @pytest.mark.parametrize("number", [10, 26, 28])
    def test_a_new_number_joins_and_works_the_same_week(self, number):
        workforce, floor, staffing = staff(plan([number, *PAYROLL[1:]]))

        assert staffing.hired == [number]
        assert number in workforce.operators
        assert number in staffing.paces
        assert floor.machines[1].assignment.operator_id == number

    def test_someone_on_the_payroll_is_not_hired_again(self):
        plan_with_26 = plan([26, *PAYROLL[1:]])
        workforce, _, _ = staff(plan_with_26)
        _, _, staffing = staff(plan_with_26, workforce)

        assert staffing.hired == []

    def test_a_new_number_on_a_machine_that_is_off_is_not_hired(self):
        workforce, _, staffing = staff(plan([26, *PAYROLL[1:]], off=(1,)))

        assert staffing.hired == []
        assert 26 not in workforce.operators


class TestNoShows:
    @pytest.mark.parametrize("number", [0, 29, 82])
    def test_a_number_that_does_not_exist_leaves_the_machine_empty(self, number):
        workforce, floor, staffing = staff(plan([number, *PAYROLL[1:]]))

        assignment = floor.machines[1].assignment
        assert assignment.operator_id is None
        assert assignment.scheduled_hours == 0.0
        assert assignment.part_type == "Y'"
        assert staffing.hired == []
        assert staffing.left_off == [1]
        assert number not in workforce.operators

    @pytest.mark.parametrize("number", [1, 26])
    def test_a_number_on_two_machines_leaves_both_empty(self, number):
        workforce, floor, staffing = staff(
            plan([number, number, *PAYROLL[2:]], training=(number,))
        )

        assert floor.machines[1].assignment.operator_id is None
        assert floor.machines[2].assignment.operator_id is None
        assert staffing.left_off == [1, 2]
        assert staffing.hired == []
        assert staffing.trained == []
        assert 26 not in workforce.operators

    def test_a_second_machine_that_is_off_does_not_count(self):
        _, floor, staffing = staff(plan([1, 1, *PAYROLL[2:]], off=(2,)))

        assert floor.machines[1].assignment.operator_id == 1
        assert staffing.left_off == [2]

    @pytest.mark.parametrize("number", [1, 26])
    def test_someone_let_go_never_comes_back(self, number):
        payroll = Workforce.create_initial().hire_operator(26)
        workforce, floor, staffing = staff(
            plan([number, *PAYROLL[1:]]), payroll.terminate_operator(number)
        )

        assert floor.machines[1].assignment.operator_id is None
        assert staffing.hired == []
        assert number not in workforce.operators


class TestLeftOff:
    def test_a_machine_that_is_off_leaves_its_worker_off(self):
        workforce, floor, staffing = staff(plan(PAYROLL, off=(5,)))

        assert floor.machines[5].assignment.operator_id is None
        assert staffing.left_off == [5]
        assert workforce.operators[5].consecutive_weeks_unscheduled == 1
        assert workforce.operators[5].department == Department.UNASSIGNED

    def test_a_week_of_work_starts_the_count_again(self):
        without_9 = plan(PAYROLL, off=(9,))
        workforce, _, _ = staff(without_9)
        workforce, _, _ = staff(plan(PAYROLL), workforce)
        workforce, _, staffing = staff(without_9, workforce)

        assert staffing.left_off == [9]
        assert staffing.let_go == []

    def test_two_weeks_in_a_row_and_they_leave(self):
        without_9 = plan(PAYROLL, off=(9,))
        workforce, _, first = staff(without_9)
        workforce, _, second = staff(without_9, workforce)

        assert weekly_costs(first).total_cost == 200.0
        assert second.let_go == [9]
        assert second.left_off == []
        assert weekly_costs(second).layoff_cost == 0.0
        assert weekly_costs(second).termination_cost == 400.0
        assert 9 not in workforce.operators
        assert workforce.let_go == [9]

    def test_workers_know_their_department(self):
        workforce, _, _ = staff(plan(PAYROLL))

        assert workforce.operators[4].department == Department.PARTS
        assert workforce.operators[5].department == Department.ASSEMBLY


def test_costs_follow_the_price_list():
    config = ProsimConfig(
        workforce=WorkforceConfig(
            costs=WorkforceCostsConfig(
                hiring_cost=1000.0,
                training_cost_per_worker=100.0,
                layoff_cost_per_week=10.0,
                termination_cost=1.0,
            )
        )
    )
    staffing = StaffingResult(
        paces={}, hired=[10], trained=[1, 2], left_off=[3, 4, 5], let_go=[6, 7, 8, 9]
    )

    costs = OperatorManager(config).calculate_weekly_costs(staffing)

    assert costs.hiring_cost == 1000.0
    assert costs.training_cost == 200.0
    assert costs.layoff_cost == 30.0
    assert costs.termination_cost == 4.0
    assert costs.total_cost == 1234.0
    assert (costs.operators_hired, costs.operators_trained) == (1, 2)
    assert (costs.operators_laid_off, costs.operators_terminated) == (3, 4)
