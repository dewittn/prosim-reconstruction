import logging
from dataclasses import dataclass

from prosim.engine.simulation import Simulation, SimulationWeekResult
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from web.games.forecasting import rules_without_breakdowns, what_ran_out
from web.games.snapshot import Seat
from web.saying import say_count
from web.wording import in_words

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
    without_raw_materials = [
        str(number)
        for number, machine in enumerate(production.parts_department, start=1)
        if what_ran_out(machine)
    ]
    without_part: dict[str, list[str]] = {}
    for number, machine in enumerate(production.assembly_department, start=1):
        if part := what_ran_out(machine):
            without_part.setdefault(part, []).append(str(number))
    parts = [_parts_shortage(without_raw_materials)] if without_raw_materials else []
    return [*parts, *(_assembly_shortage(*each) for each in without_part.items())]


def _parts_shortage(machines: list[str]) -> str:
    return say_count(
        "Parts {machines} runs out of raw materials",
        "Parts {machines} run out of raw materials",
        len(machines),
        machines=in_words(machines),
    )


def _assembly_shortage(part: str, machines: list[str]) -> str:
    return say_count(
        "Assembly {machines} runs out of {part} parts",
        "Assembly {machines} run out of {part} parts",
        len(machines),
        machines=in_words(machines),
        part=part,
    )
