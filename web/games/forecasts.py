import logging
from dataclasses import dataclass
from functools import cache

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.production import MachineProductionResult
from prosim.engine.simulation import Simulation, SimulationWeekResult
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.operators import Department
from prosim.models.report import PartsReport
from web.games.snapshot import Seat

SMALLEST_SHORTAGE = 0.01
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Forecast:
    truck_fill: float
    hours: float
    in_training: int
    raw_materials_ordered: float
    quality_budget: float
    heads_up: list[str]


def forecast(seat: Seat, seed: int) -> Forecast | None:
    if seat.decisions is None:
        return None
    try:
        return forecast_week(seat.company, seat.decisions, seed)
    except Exception:
        log.exception("No forecast for plant %s", seat.number)
        return None


def forecast_week(company: Company, plan: Decisions, seed: int) -> Forecast:
    rules = _rules_without_breakdowns()
    week = Simulation(rules, seed).process_week(company, plan)
    truck_week = rules.simulation.next_shipping_week(plan.week)
    return Forecast(
        truck_fill=_truck_fill(company, week, truck_week),
        hours=plan.total_scheduled_hours,
        in_training=len(plan.operators_training),
        raw_materials_ordered=plan.total_raw_materials_ordered,
        quality_budget=plan.quality_budget,
        heads_up=_shortages(week, rules),
    )


@cache
def _rules_without_breakdowns() -> ProsimConfig:
    never = {"probability_per_machine_per_week": 0.0}
    return get_default_config().merge({"equipment": {"repair": never}})


def _truck_fill(company: Company, week: SimulationWeekResult, truck_week: int) -> float:
    stock = week.weekly_report.inventory
    needed = on_hand = 0.0
    for order in company.demand.get_forecasts_for_week(truck_week):
        line = stock.get_products(order.product_type)
        made_or_kept = line.beginning_inventory + line.production_this_week
        estimated = order.estimated_demand + order.carryover
        needed += estimated
        on_hand += min(estimated, made_or_kept)
    return on_hand / needed * 100 if needed else 100.0


def _shortages(week: SimulationWeekResult, rules: ProsimConfig) -> list[str]:
    production = week.production_result
    machines = [
        *enumerate(production.parts_department.machine_results, start=1),
        *enumerate(production.assembly_department.machine_results, start=1),
    ]
    waiting: dict[tuple[str, str], list[str]] = {}
    for number, machine in machines:
        if _hours_lost(machine) > SMALLEST_SHORTAGE:
            lack = _department(machine), _ran_out_of(machine, week, rules)
            waiting.setdefault(lack, []).append(str(number))
    return [
        f"{department} {_and(numbers)} {_run(numbers)} out of {material}"
        for (department, material), numbers in waiting.items()
    ]


def _and(numbers: list[str]) -> str:
    *others, last = numbers
    return f"{', '.join(others)} and {last}" if others else last


def _run(numbers: list[str]) -> str:
    return "runs" if len(numbers) == 1 else "run"


def _hours_lost(machine: MachineProductionResult) -> float:
    can_work = max(0.0, machine.scheduled_hours - machine.setup_hours)
    return can_work - machine.productive_hours


def _department(machine: MachineProductionResult) -> str:
    return "Parts" if machine.department == Department.PARTS else "Assembly"


def _ran_out_of(
    machine: MachineProductionResult, week: SimulationWeekResult, rules: ProsimConfig
) -> str:
    if machine.department == Department.PARTS:
        return "raw materials"
    stock = week.weekly_report.inventory
    share = rules.production.share_of_new_parts_usable
    recipe = rules.production.bom[machine.part_type or ""]
    scarcest = max(recipe, key=lambda part: _share_used(stock.get_parts(part), share))
    return f"{scarcest} parts"


def _share_used(part: PartsReport, share_of_new_parts_usable: float) -> float:
    usable = (
        part.beginning_inventory
        + part.orders_received
        + part.production_this_week * share_of_new_parts_usable
    )
    return part.used_in_production / usable if usable else 1.0
