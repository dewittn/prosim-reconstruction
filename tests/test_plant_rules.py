from pathlib import Path

import pytest

from prosim.config.defaults import LEAD_TIMES, WORKERS, get_operator_efficiency
from prosim.config.schema import (
    EquipmentConfig,
    LogisticsConfig,
    MachineRepairConfig,
    ProsimConfig,
    WorkforceConfig,
    get_default_config,
)
from prosim.engine.inventory import InventoryManager
from prosim.engine.production import (
    MaterialsOnHand,
    ProductionEngine,
    ProductionInput,
)
from prosim.engine.simulation import Simulation, SimulationWeekResult
from prosim.engine.validation import validate_decisions
from prosim.io.rept_parser import parse_rept
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.inventory import (
    AllPartsInventory,
    Inventory,
    PartsInventory,
    RawMaterialsInventory,
)
from prosim.models.machines import MachineFloor
from prosim.models.report import MachineProduction

ARCHIVE_DATA = Path(__file__).parent.parent / "archive" / "data"

X, Y, Z = 1, 2, 3
PAYROLL = list(range(1, 10))
ALL_X = [X] * 9
FORTY_HOURS = [40.0] * 9

LAST_PART_TYPES = ["X'", "Y'", "Z'", "X'", "Z", "Y", "X", "Z", "Z"]
WEEK_1_WORKED = [
    (1, "X'", 37.0, 1556, 278),
    (2, "Y'", 33.3, 998, 178),
    (3, "Z'", 37.0, 1535, 274),
    (4, "X'", 37.0, 1263, 225),
    (5, "Z", 40.0, 442, 79),
    (6, "Y", 40.0, 927, 165),
    (7, "X", 40.0, 1407, 251),
    (8, "Z", 40.0, 412, 73),
    (9, "Z", 36.0, 394, 70),
]
WORKER_TABLE = [
    (1, 6, 2, 0.972),
    (2, 5, 1, 1.070),
    (3, 9, 5, 1.111),
    (4, 5, 1, 1.016),
    (5, 5, 1, 0.987),
    (6, 9, 5, 0.827),
    (7, 9, 5, 0.942),
    (8, 2, 1, 0.947),
    (9, 2, 1, 1.007),
    (10, 3, 2, 1.000),
    (11, 8, 0, 1.000),
    (12, 4, 2, 0.800),
    (13, 3, 0, 1.186),
    (14, 0, 2, 0.900),
    (15, 2, 4, 0.800),
    (16, 3, 1, 1.050),
    (17, 7, 1, 0.900),
    (18, 1, 1, 1.073),
    (19, 2, 2, 1.050),
    (20, 4, 2, 1.000),
    (21, 3, 1, 1.000),
    (22, 2, 1, 1.050),
    (23, 5, 1, 0.900),
    (24, 1, 1, 1.000),
    (25, 0, 5, 0.800),
    (26, 3, 1, 1.128),
    (27, 5, 2, 1.000),
    (28, 3, 3, 0.900),
]
HIRED_IN_2004 = [(13, 0.249), (18, 0.676), (26, 0.722)]
RATES = {"X'": 60, "Y'": 50, "Z'": 40, "X": 40, "Y": 30, "Z": 20}


def breakdown_odds(odds: float) -> ProsimConfig:
    repair = MachineRepairConfig(probability_per_machine_per_week=odds)
    return ProsimConfig(equipment=EquipmentConfig(repair=repair))


def stock(raw_materials: float, x: float, y: float, z: float) -> Inventory:
    return Inventory(
        raw_materials=RawMaterialsInventory(beginning=raw_materials),
        parts=AllPartsInventory(
            x_prime=PartsInventory(part_type="X'", beginning=x),
            y_prime=PartsInventory(part_type="Y'", beginning=y),
            z_prime=PartsInventory(part_type="Z'", beginning=z),
        ),
    )


PLENTY = stock(1e6, 1e6, 1e6, 1e6)


def plant(inventory: Inventory = PLENTY, last_part: str | None = None) -> Company:
    company = Company(company_id=1)
    floor = company.machines
    for machine in floor.machines.values():
        last = f"{last_part}'" if last_part and machine.is_parts_machine else last_part
        floor = floor.update_machine(
            machine.model_copy(update={"last_part_type": last})
        )
    return company.model_copy(update={"inventory": inventory, "machines": floor})


def plan(
    workers: list[int] = PAYROLL,
    parts: list[int] = ALL_X,
    hours: list[float] = FORTY_HOURS,
    training: tuple[int, ...] = (),
    **orders,
) -> Decisions:
    return Decisions(
        week=1,
        company_id=1,
        quality_budget=750.0,
        maintenance_budget=500.0,
        machine_decisions=[
            MachineDecision(
                operator_id=worker,
                part_type=part,
                scheduled_hours=scheduled,
                send_for_training=worker in training,
            )
            for worker, part, scheduled in zip(workers, parts, hours, strict=True)
        ],
        **orders,
    )


def play(
    company: Company, decisions: Decisions, odds: float = 0.0
) -> SimulationWeekResult:
    return Simulation(breakdown_odds(odds), random_seed=1).process_week(
        company, decisions
    )


def machines_in(result: SimulationWeekResult) -> list[MachineProduction]:
    production = result.weekly_report.production
    return production.parts_department + production.assembly_department


class TestPartsInEachProduct:
    def test_a_mix_of_100_each(self):
        used = InventoryManager().calculate_parts_consumption(
            {"X": 100.0, "Y": 100.0, "Z": 100.0}
        )

        assert used == {"X'": 300.0, "Y'": 200.0, "Z'": 100.0}


class TestTraining:
    def test_a_trainee_produces_and_costs_200(self):
        trained = play(plant(), plan(training=(1,)))
        untrained = play(plant(), plan())

        assert machines_in(trained)[0].scheduled_hours == 40.0
        assert machines_in(trained)[0].production > 0
        assert machines_in(trained)[0] == machines_in(untrained)[0]
        assert trained.weekly_report.weekly_costs.overhead.training_cost == 200.0

    def test_the_next_week_is_faster(self):
        first = play(plant(), plan(training=(1,)))
        second = play(first.updated_company, plan().model_copy(update={"week": 2}))

        assert machines_in(second)[0].production > machines_in(first)[0].production


class TestHiring:
    def test_two_new_workers_cost_600_and_both_produce(self):
        result = play(plant(), plan(workers=[18, 26, *PAYROLL[2:]]))

        assert result.weekly_report.weekly_costs.overhead.hiring_cost == 600.0
        assert [m.operator_id for m in machines_in(result)[:2]] == [18, 26]
        assert all(m.production > 0 for m in machines_in(result)[:2])

    def test_worker_26_has_the_same_pace_in_two_plants(self):
        makes_x_parts = play(plant(), plan(workers=[26, *PAYROLL[1:]]))
        makes_z = play(plant(), plan(workers=[*PAYROLL[:8], 26], parts=[X] * 8 + [Z]))

        on_parts = machines_in(makes_x_parts)[0]
        on_products = machines_in(makes_z)[8]
        assert on_parts.gross_production / (40 * 60) == pytest.approx(
            on_products.gross_production / (40 * 20)
        )

    @pytest.mark.parametrize(("number", "pace"), [(26, 0.72), (18, 0.68), (13, 0.25)])
    def test_the_three_known_first_weeks(self, number, pace):
        result = play(plant(), plan(workers=[number, *PAYROLL[1:]]))

        assert result.staffing_result.paces[number] == pytest.approx(pace, abs=0.005)


class TestLeftOff:
    def test_three_workers_left_off_cost_600(self):
        hours = [0.0 if worker in (5, 8, 9) else 40.0 for worker in PAYROLL]
        result = play(plant(), plan(hours=hours))

        overhead = result.weekly_report.weekly_costs.overhead
        assert overhead.layoff_firing_cost == 600.0

    def test_after_two_weeks_they_leave_for_400(self):
        without_9 = plan(hours=[40.0] * 8 + [0.0])
        first = play(plant(), without_9)
        second = play(first.updated_company, without_9.model_copy(update={"week": 2}))
        third = play(second.updated_company, plan().model_copy(update={"week": 3}))

        costs = [
            week.weekly_report.weekly_costs.overhead.layoff_firing_cost
            for week in (first, second, third)
        ]
        assert costs == [200.0, 400.0, 0.0]
        assert machines_in(third)[8].operator_id == 0
        assert machines_in(third)[8].production == 0.0

    def test_the_weeks_before_they_leave_can_be_set(self):
        config = ProsimConfig(workforce=WorkforceConfig(weeks_off_before_leaving=1))
        result = Simulation(config, random_seed=1).process_week(
            plant(), plan(hours=[40.0] * 8 + [0.0])
        )

        overhead = result.weekly_report.weekly_costs.overhead
        assert overhead.layoff_firing_cost == 400.0
        assert result.updated_company.workforce.let_go == [9]


class TestNoOneShowsUp:
    def test_worker_82(self):
        company = plant(last_part="X")
        result = play(
            company,
            plan(workers=[*PAYROLL[:8], 82], parts=[X] * 8 + [Z], training=(82,)),
            odds=1.0,
        )

        empty = machines_in(result)[8]
        assert empty == MachineProduction(
            machine_id=9,
            operator_id=0,
            part_type="Z",
            scheduled_hours=0.0,
            productive_hours=0.0,
            production=0.0,
            rejects=0.0,
        )
        costs = result.weekly_report.weekly_costs
        assert costs.z_costs.labor == 0.0
        assert costs.z_costs.equipment_usage == 0.0
        assert costs.z_costs.machine_setup == 0.0
        assert costs.z_costs.machine_repair == 0.0
        assert costs.overhead.training_cost == 0.0
        assert costs.overhead.hiring_cost == 0.0
        assert costs.overhead.layoff_firing_cost == 200.0
        assert result.updated_company.machines.machines[9].last_part_type == "X"

    def test_a_machine_that_is_off_shows_its_planned_part(self):
        result = play(plant(), plan(parts=[X] * 8 + [Z], hours=[40.0] * 8 + [0.0]))

        machine = machines_in(result)[8]
        assert (machine.operator_id, machine.part_type) == (0, "Z")
        assert (machine.scheduled_hours, machine.productive_hours) == (0.0, 0.0)


class TestHoursOnAMachine:
    def test_ten_hours_is_refused(self):
        result = validate_decisions(plan(hours=[10.0] + [40.0] * 8), plant())

        assert not result.valid
        assert "20 is the least" in result.errors[0].message

    def test_hours_above_40_are_paid_time_and_a_half(self):
        labor = {
            hours: play(
                plant(), plan(hours=[hours] + [40.0] * 8)
            ).weekly_report.weekly_costs.x_costs.labor
            for hours in (40.0, 60.0)
        }

        assert labor[60.0] - labor[40.0] == 300.0


class TestHoursWorked:
    def test_a_changeover_to_y_takes_three_hours(self):
        result = play(
            plant(last_part="X"),
            plan(parts=[X] * 5 + [Y] + [X] * 3, hours=[40.0] * 5 + [50.0] + [40.0] * 3),
        )

        assert machines_in(result)[5].productive_hours == 47.0
        assert result.weekly_report.weekly_costs.y_costs.machine_setup == 60.0

    def test_a_first_run_needs_no_setup(self):
        result = play(plant(), plan(parts=[Y] * 9))

        assert result.weekly_report.weekly_costs.y_costs.machine_setup == 0.0
        assert machines_in(result)[0].productive_hours == 40.0

    def test_a_breakdown_loses_a_tenth_of_the_scheduled_hours(self):
        result = play(plant(last_part="X"), plan(parts=[Y] + ALL_X[1:]), odds=1.0)

        machines = machines_in(result)
        assert machines[0].productive_hours == pytest.approx(33.0)
        assert machines[1].productive_hours == pytest.approx(36.0)
        costs = result.weekly_report.weekly_costs
        assert costs.y_costs.machine_repair == 400.0
        assert costs.x_costs.machine_repair == 3200.0

    def test_an_idle_machine_that_draws_a_breakdown_pays_no_repair(self):
        result = play(
            plant(),
            plan(parts=[X] * 8 + [Z], hours=[40.0] * 8 + [0.0]),
            odds=1.0,
        )

        costs = result.weekly_report.weekly_costs
        assert costs.z_costs.machine_repair == 0.0
        assert costs.x_costs.machine_repair == 3200.0

    @pytest.mark.parametrize("seed", range(5))
    def test_a_plan_never_shifts_another_machines_luck(self, seed):
        def broken(decisions: Decisions) -> list[bool]:
            simulation = Simulation(breakdown_odds(0.5), random_seed=seed)
            result = simulation.process_week(plant(), decisions)
            return [m.productive_hours == 36.0 for m in machines_in(result)]

        everyone = broken(plan())
        without_the_first = broken(plan(hours=[0.0] + [40.0] * 8))
        assert everyone[1:] == without_the_first[1:]
        assert not without_the_first[0]


class TestRunningShort:
    def test_too_few_y_parts_cuts_y_and_z_alike(self):
        parts = [X] * 4 + [X, X, Y, Z, Z]
        result = play(plant(stock(1e6, 1e6, 500.0, 1e6)), plan(parts=parts))

        hours = [m.productive_hours for m in machines_in(result)]
        assert hours[4:6] == [40.0, 40.0]
        assert hours[6] < 40.0
        assert hours[6:] == pytest.approx([hours[6]] * 3)
        assert result.weekly_report.inventory.parts_y.ending_inventory == (
            pytest.approx(0.0, abs=1e-6)
        )

    def test_short_raw_material_cuts_every_parts_machine_alike(self):
        result = play(plant(stock(5000.0, 1e6, 1e6, 1e6)), plan())

        hours = [m.productive_hours for m in machines_in(result)]
        assert hours[0] < 40.0
        assert hours[:4] == pytest.approx([hours[0]] * 4)
        assert hours[4:] == [40.0] * 5
        raw_materials = result.weekly_report.inventory.raw_materials
        assert raw_materials.used_in_production == pytest.approx(5000.0)

    def test_assembly_uses_80_percent_of_the_weeks_good_parts(self):
        result = play(plant(stock(1e6, 0.0, 0.0, 0.0)), plan())

        x_parts = result.weekly_report.inventory.parts_x
        assert x_parts.used_in_production == pytest.approx(
            0.8 * x_parts.production_this_week
        )

    def test_nothing_is_made_from_nothing(self):
        result = play(plant(stock(0.0, 0.0, 0.0, 0.0)), plan())

        assert all(m.gross_production == 0.0 for m in machines_in(result))


class TestLeadTimes:
    @pytest.mark.parametrize("lead_time", [1, 3])
    def test_a_regular_order_arrives_after_the_set_number_of_weeks(self, lead_time):
        lead_times = {**LEAD_TIMES, "raw_materials_regular": lead_time}
        config = ProsimConfig(logistics=LogisticsConfig(lead_times=lead_times))
        simulation = Simulation(config, random_seed=1)
        company = plant()
        received = []
        for week in range(1, 5):
            ordered = 1000.0 if week == 1 else 0.0
            decisions = plan(raw_materials_regular=ordered)
            result = simulation.process_week(
                company, decisions.model_copy(update={"week": week})
            )
            company = result.updated_company
            raw_materials = result.weekly_report.inventory.raw_materials
            received.append(raw_materials.orders_received)

        expected = [0.0] * 4
        expected[lead_time] = 1000.0
        assert received == expected


class TestPrices:
    def test_ordering(self):
        result = play(
            plant(),
            plan(
                raw_materials_regular=1000.0,
                raw_materials_expedited=1000.0,
                part_orders=PartOrders(x_prime=1.0, y_prime=1.0, z_prime=1.0),
            ),
        )

        assert result.weekly_report.weekly_costs.overhead.ordering_cost == 3600.0

    @pytest.mark.parametrize(("part", "cost"), [(X, 40.0), (Y, 60.0), (Z, 80.0)])
    @pytest.mark.parametrize("machine", [0, 5])
    def test_setup(self, part, cost, machine):
        last_part = "Y" if part == X else "X"
        others = Y if part == X else X
        parts = [others] * 9
        parts[machine] = part

        costs = play(
            plant(last_part=last_part), plan(parts=parts)
        ).weekly_report.weekly_costs

        by_product = [costs.x_costs, costs.y_costs, costs.z_costs]
        assert by_product[part - 1].machine_setup == cost
        assert by_product[others - 1].machine_setup == 0.0

    def test_the_fifth_assembly_machine(self):
        result = play(plant(), plan(parts=[X] * 8 + [Z]))

        costs = result.weekly_report.weekly_costs
        assert costs.z_costs.equipment_usage == 1600.0
        assert costs.x_costs.equipment_usage == 8 * 40 * 20.0


class TestBoughtParts:
    PRICES = get_default_config().costs.purchased_parts

    @pytest.mark.parametrize("company", [12, 13, 14])
    def test_the_week_2_reports_pay_for_what_was_used(self, company):
        report = parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT")
        costs = report.weekly_costs
        for line, product_costs in (
            (report.inventory.parts_x, costs.x_costs),
            (report.inventory.parts_y, costs.y_costs),
            (report.inventory.parts_z, costs.z_costs),
        ):
            part = PartsInventory(
                part_type=line.part_type,
                beginning=line.beginning_inventory,
                orders_received=line.orders_received,
                used_in_assembly=line.used_in_production,
            )
            charge = part.bought_parts_charged * self.PRICES[line.part_type]
            assert charge == pytest.approx(product_costs.purchased_parts, abs=0.5)

    def test_parts_wait_to_be_charged_until_they_are_used(self):
        part = PartsInventory(part_type="Z'", beginning=1000.0, orders_received=400.0)
        assert part.bought_parts_charged == 0.0

        next_week = part.advance_week().model_copy(update={"used_in_assembly": 300.0})
        assert next_week.bought_parts_charged == 300.0

        last_week = next_week.advance_week().model_copy(
            update={"used_in_assembly": 300.0}
        )
        assert last_week.bought_parts_charged == 100.0


class TestWorkers:
    def test_there_are_28_and_every_one_is_marked_an_estimate(self):
        assert list(WORKERS) == list(range(1, 29))
        assert all(worker.is_estimate for worker in WORKERS.values())

    @pytest.mark.parametrize(("number", "tier", "level", "proficiency"), WORKER_TABLE)
    def test_each_worker_matches_the_table(self, number, tier, level, proficiency):
        worker = WORKERS[number]

        assert worker.quality_tier == tier
        assert worker.starting_level == level
        assert worker.proficiency == proficiency

    @pytest.mark.parametrize(
        ("number", "part", "hours", "good", "rejects"), WEEK_1_WORKED
    )
    def test_first_week_pace_matches_week_1(self, number, part, hours, good, rejects):
        original = (good + rejects) / (hours * RATES[part])
        result = play(plant(), plan())

        assert result.staffing_result.paces[number] == pytest.approx(
            original, abs=0.001
        )

    @pytest.mark.parametrize(("number", "pace"), HIRED_IN_2004)
    def test_a_hired_workers_first_pace_matches_the_week_2_reports(self, number, pace):
        worker = WORKERS[number]
        first = get_operator_efficiency(worker.quality_tier, worker.starting_level)

        assert first * worker.proficiency == pytest.approx(pace, abs=0.002)

    def test_worker_3_is_fast_and_worker_8_is_slow(self):
        paces = play(plant(), plan()).staffing_result.paces

        assert paces[3] > 1.0
        assert paces[8] == pytest.approx(0.6, abs=0.02)


@pytest.mark.parametrize(
    ("company", "assembly_hours"),
    [
        (12, [43.1, 44.9, 42.2, 43.1, 0.0]),
        (13, [21.2, 38.5, 40.0, 38.0, 38.5]),
        (14, [48.0, 34.2, 50.0, 32.1, 11.6]),
    ],
)
def test_the_week_2_reports_hours(company, assembly_hours):
    report = parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT")
    printed = report.production.parts_department + report.production.assembly_department
    good = sum(line.production for line in printed)
    rejects = sum(line.rejects for line in printed)
    floor = MachineFloor.create_default()
    production_inputs = []
    for line, last_part in zip(printed, LAST_PART_TYPES, strict=True):
        machine = floor.machines[line.machine_id].model_copy(
            update={"last_part_type": last_part}
        )
        made = line.gross_production
        full_pace = line.productive_hours * RATES[line.part_type]
        production_inputs.append(
            ProductionInput(
                machine=machine.assign(
                    line.operator_id, line.part_type, line.scheduled_hours
                ),
                pace=made / full_pace if full_pace else 0.0,
                reject_rate=rejects / (good + rejects),
            )
        )
    inventory = report.inventory
    on_hand = MaterialsOnHand(
        raw_materials=inventory.raw_materials.beginning_inventory
        + inventory.raw_materials.orders_received,
        parts={
            line.part_type: line.beginning_inventory + line.orders_received
            for line in (inventory.parts_x, inventory.parts_y, inventory.parts_z)
        },
    )

    result = ProductionEngine().calculate_production(production_inputs, on_hand)

    parts = [m.productive_hours for m in result.parts_department.machine_results]
    assembly = [m.productive_hours for m in result.assembly_department.machine_results]
    printed_parts = [line.productive_hours for line in printed[:4]]
    assert parts == pytest.approx(printed_parts, abs=0.1)
    assert assembly == pytest.approx(assembly_hours, abs=0.1)


def test_week_1_ran_out_of_raw_material():
    engine = ProductionEngine()
    production_inputs = []
    for number, part, hours, good, rejects in WEEK_1_WORKED[:4]:
        machine = MachineFloor.create_default().machines[number]
        machine = machine.assign(number, part, 40.0).model_copy(
            update={"needs_repair": number == 2}
        )
        pace = (good + rejects) / (hours * RATES[part])
        production_inputs.append(
            ProductionInput(machine=machine, reject_rate=0.0, pace=pace)
        )

    result = engine.calculate_production(
        production_inputs, MaterialsOnHand(raw_materials=11099.0, parts={})
    )

    hours = [m.productive_hours for m in result.parts_department.machine_results]
    assert hours == pytest.approx([37.0, 33.3, 37.0, 37.0], abs=0.1)
