import logging
from dataclasses import dataclass

from prosim.engine.production import RAW_MATERIALS
from prosim.engine.simulation import Simulation, SimulationWeekResult
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from web.games.forecasting import rules_without_breakdowns, what_ran_out
from web.games.snapshot import Seat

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
    rules = rules_without_breakdowns()
    week = Simulation(rules, seed).process_week(company, plan)
    truck_week = rules.simulation.next_shipping_week(plan.week)
    return Forecast(
        truck_fill=_truck_fill(company, week, truck_week),
        hours=plan.total_scheduled_hours,
        in_training=len(plan.operators_training),
        raw_materials_ordered=plan.total_raw_materials_ordered,
        quality_budget=plan.quality_budget,
        heads_up=_shortages(week),
    )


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


def _shortages(week: SimulationWeekResult) -> list[str]:
    production = week.weekly_report.production
    waiting: dict[tuple[str, str], list[str]] = {}
    for department, machines in (
        ("Parts", production.parts_department),
        ("Assembly", production.assembly_department),
    ):
        for number, machine in enumerate(machines, start=1):
            if material := what_ran_out(machine):
                waiting.setdefault((department, material), []).append(str(number))
    return [
        f"{department} {_and(numbers)} {_run(numbers)} out of {_named(material)}"
        for (department, material), numbers in waiting.items()
    ]


def _and(numbers: list[str]) -> str:
    *others, last = numbers
    return f"{', '.join(others)} and {last}" if others else last


def _run(numbers: list[str]) -> str:
    return "runs" if len(numbers) == 1 else "run"


def _named(material: str) -> str:
    return material if material == RAW_MATERIALS else f"{material} parts"
