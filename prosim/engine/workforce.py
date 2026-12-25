from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.models.machines import MachineFloor
from prosim.models.operators import Operator, Workforce


@dataclass
class StaffingResult:
    paces: dict[int, float]
    hired: list[int]
    trained: list[int]
    left_off: list[int]
    let_go: list[int]


@dataclass
class WorkforceCostResult:
    training_cost: float
    hiring_cost: float
    layoff_cost: float
    termination_cost: float
    total_cost: float
    operators_hired: int
    operators_terminated: int
    operators_trained: int
    operators_laid_off: int


def real_pace(worker: Operator) -> float:
    return worker.efficiency


class OperatorManager:
    def __init__(
        self,
        config: ProsimConfig | None = None,
        pace_of: Callable[[Operator], float] = real_pace,
    ):
        self.config = config or get_default_config()
        self.pace_of = pace_of

    def staff_machines(
        self, workforce: Workforce, machine_floor: MachineFloor
    ) -> tuple[Workforce, MachineFloor, StaffingResult]:
        machine_floor = _empty_machines_without_a_worker(workforce, machine_floor)
        staffing = StaffingResult(
            paces={}, hired=[], trained=[], left_off=[], let_go=[]
        )

        for machine in machine_floor.assigned_machines:
            assignment = machine.assignment
            if assignment is None or assignment.operator_id is None:
                continue
            number = assignment.operator_id
            if number not in workforce.operators:
                workforce = workforce.hire_operator(number)
                staffing.hired.append(number)
            worker = workforce.operators[number].schedule(machine.department)
            staffing.paces[number] = self.pace_of(worker)
            if assignment.send_for_training:
                worker = worker.train()
                staffing.trained.append(number)
            workforce = workforce.with_operator(worker)

        for number, worker in workforce.operators.items():
            if number in staffing.paces:
                continue
            worker = worker.unschedule()
            weeks_off = worker.consecutive_weeks_unscheduled
            if weeks_off >= self.config.workforce.weeks_off_before_leaving:
                workforce = workforce.terminate_operator(number)
                staffing.let_go.append(number)
            else:
                workforce = workforce.with_operator(worker)
                staffing.left_off.append(number)

        return workforce, machine_floor, staffing

    def calculate_weekly_costs(self, staffing: StaffingResult) -> WorkforceCostResult:
        prices = self.config.workforce.costs
        training_cost = len(staffing.trained) * prices.training_cost_per_worker
        hiring_cost = len(staffing.hired) * prices.hiring_cost
        layoff_cost = len(staffing.left_off) * prices.layoff_cost_per_week
        termination_cost = len(staffing.let_go) * prices.termination_cost
        return WorkforceCostResult(
            training_cost=training_cost,
            hiring_cost=hiring_cost,
            layoff_cost=layoff_cost,
            termination_cost=termination_cost,
            total_cost=training_cost + hiring_cost + layoff_cost + termination_cost,
            operators_hired=len(staffing.hired),
            operators_terminated=len(staffing.let_go),
            operators_trained=len(staffing.trained),
            operators_laid_off=len(staffing.left_off),
        )


def _empty_machines_without_a_worker(
    workforce: Workforce, machine_floor: MachineFloor
) -> MachineFloor:
    machines_per_worker = Counter(
        machine.assignment.operator_id
        for machine in machine_floor.assigned_machines
        if machine.assignment
    )
    for machine in machine_floor.machines.values():
        if machine.assignment is None:
            continue
        number = machine.assignment.operator_id
        has_a_worker = (
            machine.is_assigned
            and number is not None
            and machines_per_worker[number] == 1
            and workforce.will_show_up(number)
        )
        if not has_a_worker:
            machine_floor = machine_floor.update_machine(machine.leave_empty())
    return machine_floor
