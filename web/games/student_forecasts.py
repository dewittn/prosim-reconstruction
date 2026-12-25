from collections.abc import Mapping
from dataclasses import dataclass

from prosim.config.defaults import calculate_reject_rate
from prosim.config.schema import DemandConfig, ProsimConfig
from prosim.engine.inventory import InventoryManager
from prosim.engine.production import MaterialsOnHand, ProductionEngine, ProductionInput
from prosim.engine.simulation import Simulation, SimulationWeekResult
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.machines import Machine, MachineFloor
from prosim.models.operators import Department, Operator, Workforce
from prosim.models.orders import DemandSchedule
from prosim.models.report import MachineProduction, WeeklyReport
from web.games.forecasting import rules_without_breakdowns, what_ran_out
from web.games.worker_files import STARTING_GUESS

PARTS = ("X'", "Y'", "Z'")
PRODUCTS = ("X", "Y", "Z")
NOT_THE_GAMES_SEED = 0
Estimates = Mapping[int, float]


@dataclass(frozen=True)
class Load:
    ordered: int
    owed: int
    on_hand: int
    made: int


@dataclass(frozen=True)
class MachineForecast:
    machine: int
    worker: int
    makes: str
    hours: float
    setup_hours: float
    hours_worked: float
    good: int
    rejects: int
    runs_out_of: str | None


@dataclass(frozen=True)
class Supply:
    on_hand: int
    arriving: int
    ready: int
    needed: int
    used: int
    left: int


@dataclass(frozen=True)
class StaffCost:
    worker: int
    cost: float


@dataclass(frozen=True)
class StudentForecast:
    week: int
    truck_week: int
    loads: dict[str, Load]
    cost: int
    reject_rate: float
    machines: list[MachineForecast]
    raw_materials: Supply
    parts: dict[str, Supply]
    hired: list[StaffCost]
    left_off: list[StaffCost]
    leaving: list[StaffCost]
    training: list[StaffCost]


def forecast_plan(
    company: Company, plan: Decisions, estimates: Estimates
) -> StudentForecast:
    rules = rules_without_breakdowns()
    week = foresee(company, plan, estimates)
    report, staffing, prices = (
        week.weekly_report,
        week.staffing_result,
        rules.workforce.costs,
    )
    raw_materials, parts = _supplies(report, estimates, rules)
    return StudentForecast(
        week=report.week,
        truck_week=rules.simulation.next_shipping_week(report.week),
        loads={product: _load(report, product) for product in PRODUCTS},
        cost=round(report.weekly_costs.total_costs),
        reject_rate=round(calculate_reject_rate(plan.quality_budget), 4),
        machines=[_machine(row) for row in report.production.all_machines],
        raw_materials=raw_materials,
        parts=parts,
        hired=_each(staffing.hired, prices.hiring_cost),
        left_off=_each(staffing.left_off, prices.layoff_cost_per_week),
        leaving=_each(staffing.let_go, prices.termination_cost),
        training=_each(staffing.trained, prices.training_cost_per_worker),
    )


def foresee(
    company: Company, plan: Decisions, estimates: Estimates
) -> SimulationWeekResult:
    known = what_a_student_knows(company)
    simulation = Simulation(
        _rules_with_estimated_orders(known),
        NOT_THE_GAMES_SEED,
        pace_of=lambda worker: _pace(estimates, worker.operator_id),
    )
    return simulation.process_week(known, plan)


def what_a_student_knows(company: Company) -> Company:
    truck_week = rules_without_breakdowns().simulation.next_shipping_week(
        company.current_week
    )
    return Company(
        company_id=company.company_id,
        current_week=company.current_week,
        inventory=company.inventory,
        machines=MachineFloor(
            machines={
                number: Machine(
                    machine_id=number,
                    department=machine.department,
                    last_part_type=machine.last_part_type,
                )
                for number, machine in company.machines.machines.items()
            }
        ),
        workforce=Workforce(
            operators={
                number: Operator(
                    operator_id=number,
                    consecutive_weeks_unscheduled=worker.consecutive_weeks_unscheduled,
                )
                for number, worker in company.workforce.operators.items()
            },
            let_go=company.workforce.let_go,
        ),
        orders=company.orders,
        demand=DemandSchedule(
            forecasts=[
                order.model_copy(update={"actual_demand": None})
                for order in company.demand.get_forecasts_for_week(truck_week)
            ]
        ),
    )


def expected_output(report: WeeklyReport, estimates: Estimates) -> dict[int, int]:
    rules = rules_without_breakdowns()
    reject_rate = calculate_reject_rate(report.weekly_costs.overhead.quality_planning)
    stock = report.inventory
    parts = [stock.get_parts(part) for part in PARTS]
    production = ProductionEngine(rules).calculate_production(
        [
            ProductionInput(
                machine=_machine_that_ran(row, department),
                pace=_pace(estimates, row.operator_id),
                reject_rate=reject_rate,
                hours_worked=row.scheduled_hours - row.setup_hours,
            )
            for department, rows in (
                (Department.PARTS, report.production.parts_department),
                (Department.ASSEMBLY, report.production.assembly_department),
            )
            for row in rows
        ],
        MaterialsOnHand(
            raw_materials=stock.raw_materials.beginning_inventory
            + stock.raw_materials.orders_received,
            parts={
                line.part_type: line.beginning_inventory + line.orders_received
                for line in parts
            },
        ),
    )
    return {
        result.machine_id: round(result.net_production)
        for department in (production.parts_department, production.assembly_department)
        for result in department.machine_results
    }


def _machine_that_ran(row: MachineProduction, department: Department) -> Machine:
    machine = Machine(machine_id=row.machine_id, department=department)
    return machine.assign(row.operator_id, row.part_type, row.scheduled_hours)


def _pace(estimates: Estimates, worker: int) -> float:
    return estimates.get(worker, STARTING_GUESS) / 100


def _rules_with_estimated_orders(known: Company) -> ProsimConfig:
    estimated = {
        order.product_type: order.estimated_demand for order in known.demand.forecasts
    }
    certain = DemandConfig(
        base_demand=estimated, order_std_dev=0, forecast_std_dev_weeks_out={0: 0}
    )
    return rules_without_breakdowns().model_copy(update={"demand": certain})


def _each(workers: list[int], cost: float) -> list[StaffCost]:
    return [StaffCost(worker, cost) for worker in workers]


def _load(report: WeeklyReport, product: str) -> Load:
    order, stock = report.get_demand(product), report.inventory.get_products(product)
    return Load(
        ordered=round(order.estimated_demand),
        owed=round(order.carryover),
        on_hand=round(stock.beginning_inventory),
        made=round(stock.production_this_week),
    )


def _machine(row: MachineProduction) -> MachineForecast:
    return MachineForecast(
        machine=row.machine_id,
        worker=row.operator_id,
        makes=row.part_type,
        hours=row.scheduled_hours,
        setup_hours=row.setup_hours,
        hours_worked=round(row.productive_hours, 1),
        good=round(row.production),
        rejects=round(row.rejects),
        runs_out_of=what_ran_out(row),
    )


def _supplies(
    report: WeeklyReport, estimates: Estimates, rules: ProsimConfig
) -> tuple[Supply, dict[str, Supply]]:
    recipes, stock = InventoryManager(rules), report.inventory
    raw = stock.raw_materials
    raw_materials = Supply(
        on_hand=round(raw.beginning_inventory),
        arriving=round(raw.orders_received),
        ready=round(raw.beginning_inventory + raw.orders_received),
        needed=round(
            recipes.calculate_raw_material_consumption(
                _wanted(
                    report.production.parts_department,
                    rules.production.parts_rates,
                    estimates,
                )
            )
        ),
        used=round(raw.used_in_production),
        left=round(raw.ending_inventory),
    )
    needed = recipes.calculate_parts_consumption(
        _wanted(
            report.production.assembly_department,
            rules.production.assembly_rates,
            estimates,
        )
    )
    usable = rules.production.share_of_new_parts_usable
    parts = {
        line.part_type: Supply(
            on_hand=round(line.beginning_inventory),
            arriving=round(line.orders_received),
            ready=round(
                line.beginning_inventory
                + line.orders_received
                + line.production_this_week * usable
            ),
            needed=round(needed[line.part_type]),
            used=round(line.used_in_production),
            left=round(line.ending_inventory),
        )
        for line in (stock.get_parts(part) for part in PARTS)
    }
    return raw_materials, parts


def _wanted(
    machines: list[MachineProduction], rates: Mapping[str, float], estimates: Estimates
) -> dict[str, float]:
    wanted: dict[str, float] = {}
    for row in machines:
        hours = row.scheduled_hours - row.setup_hours
        units = hours * rates[row.part_type] * _pace(estimates, row.operator_id)
        wanted[row.part_type] = wanted.get(row.part_type, 0.0) + units
    return wanted
