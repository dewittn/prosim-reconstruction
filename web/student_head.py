from dataclasses import dataclass

from prosim.config.schema import get_default_config
from web.games.models import Kind, Plant


@dataclass(frozen=True)
class Tab:
    name: str
    words: str
    link: str


@dataclass(frozen=True)
class Head:
    line: str
    tabs: list[Tab]


def view_head(plant: Plant) -> Head:
    game, home = plant.game, f"/s/{plant.key}"
    last_report = game.week - 1
    who = "Single player" if game.kind == Kind.SOLO else plant.student_name
    report = f"{home}/reports/{last_report}"
    if game.is_over:
        return Head(
            line=f"{who}, finished after {game.weeks} weeks",
            tabs=[
                Tab("report", "Reports", report),
                Tab("standings", "Final standings", f"{home}/standings"),
            ],
        )
    return Head(
        line=f"{who}, week {game.week} of {game.weeks}{_truck(game.week, game.weeks)}",
        tabs=[
            Tab("plan", f"Week {game.week} plan", home),
            Tab("report", f"Week {last_report} report", report),
            Tab("standings", "Standings", f"{home}/standings"),
        ],
    )


def _truck(week: int, last_week: int) -> str:
    truck = get_default_config().simulation.next_shipping_week(week)
    if truck > last_week:
        return ""
    weeks = truck - week
    if weeks == 0:
        return ", the truck leaves this week"
    return f", the truck leaves in {weeks} week{'' if weeks == 1 else 's'}"
