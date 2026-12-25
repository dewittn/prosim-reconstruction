from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any

from prosim.config.schema import get_default_config
from web.game_calendar import CalendarWeek, calendar_of, when_line
from web.games import clock
from web.games.models import Kind, Plant
from web.games.plan_form import read_plan
from web.games.plans import MOST_TYPED_IN_ONE_BOX
from web.games.problems import PlanProblem
from web.games.running import is_past_due
from web.games.student_forecasts import forecast_plan
from web.games.views import has_forecasts
from web.games.worker_files import LONGEST_NOTE, estimates_of
from web.student_floor import view_floor
from web.student_week import Stage, StudentWeek
from web.week_view import zone_of
from web.when import short_time


@dataclass(frozen=True)
class Sign:
    label: str
    words: str


@dataclass(frozen=True)
class FloorPage:
    when: str
    calendar: list[CalendarWeek]
    sign: Sign | None
    is_late: bool
    can_switch: bool
    shows_forecasts: bool
    truck_title: str
    facts: dict[str, Any]


def view_floor_page(
    plant: Plant,
    this_week: StudentWeek,
    values: Mapping[str, str],
    mistakes: Mapping[str, str],
) -> FloorPage:
    game, floor = plant.game, view_floor(plant)
    leaves_now = floor.truck_week == floor.week
    counts = this_week.can_plan or bool(this_week.sent)
    return FloorPage(
        when=when_line(game),
        calendar=calendar_of(game),
        sign=_sign(plant, this_week),
        is_late=is_past_due(game, clock.now()),
        can_switch=floor.can_switch,
        shows_forecasts=floor.shows_forecasts and counts,
        truck_title="This week's truck"
        if leaves_now
        else f"Truck for week {floor.truck_week}",
        facts={
            "floor": asdict(floor),
            "stage": this_week.stage,
            "is_solo": game.kind == Kind.SOLO,
            "forecast": _forecast(plant, values) if counts else None,
            "mistakes": dict(mistakes),
            "rules": _rules(),
            "limits": {
                "longest_note": LONGEST_NOTE,
                "longest_box": MOST_TYPED_IN_ONE_BOX,
            },
        },
    )


def _sign(plant: Plant, this_week: StudentWeek) -> Sign | None:
    game = plant.game
    if game.kind == Kind.SOLO:
        return None
    if this_week.stage == Stage.SENT:
        count = f"{this_week.plans_in} of {this_week.companies} sent"
        return Sign("Your plan is in", count)
    if this_week.stage == Stage.BEING_RUN:
        return Sign("Plans locked", "Being run")
    if game.due_at is None:
        return Sign(f"Week {game.week} plan", "Not sent yet")
    label = "Plans were due" if is_past_due(game, clock.now()) else "Plans due"
    return Sign(label, short_time(game.due_at, zone_of(game)))


def _forecast(plant: Plant, values: Mapping[str, str]) -> dict[str, Any] | None:
    if not has_forecasts(plant):
        return None
    company = plant.company
    try:
        plan = read_plan(values, plant.game.week, company)
    except PlanProblem:
        return None
    return asdict(forecast_plan(company, plan, estimates_of(plant)))


def _rules() -> dict[str, Any]:
    rules = get_default_config()
    making, orders, staff, week = (
        rules.production,
        rules.logistics,
        rules.workforce,
        rules.simulation,
    )
    return {
        "rates": {**making.parts_rates, **making.assembly_rates},
        "raw_materials_per_part": making.raw_materials_per_part,
        "recipes": making.bom,
        "share_of_new_parts_usable": making.share_of_new_parts_usable,
        "setup_hours": making.setup_hours,
        "waits": orders.lead_times,
        "raw_material_order_cost": orders.raw_material_order_cost,
        "parts_order_cost": orders.parts_order_cost,
        "part_prices": rules.costs.purchased_parts,
        "late_products": rules.costs.late_products,
        "weeks_between_trucks": week.shipping_frequency,
        "hiring_cost": staff.costs.hiring_cost,
        "training_cost": staff.costs.training_cost_per_worker,
        "week_off_cost": staff.costs.layoff_cost_per_week,
        "leaving_cost": staff.costs.termination_cost,
        "weeks_off_before_leaving": staff.weeks_off_before_leaving,
        "repair_cost": rules.equipment.repair.cost_per_repair,
        "overtime_multiplier": rules.costs.labor.overtime_multiplier,
        "least_hours": week.min_scheduled_hours,
        "most_hours": week.max_scheduled_hours,
        "regular_hours": week.regular_hours,
    }
