from dataclasses import dataclass

from prosim.config.schema import get_default_config
from web.games.models import Game, Kind, Plant
from web.saying import say, say_count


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
    who = say("Single player") if game.kind == Kind.SOLO else plant.student_name or ""
    report = f"{home}/reports/{last_report}"
    if game.is_over:
        return Head(
            line=say_count(
                "{player}, finished after {count} week",
                "{player}, finished after {count} weeks",
                game.weeks,
                player=who,
            ),
            tabs=[
                Tab("report", say("Reports"), report),
                Tab("standings", say("Final standings"), f"{home}/standings"),
            ],
        )
    return Head(
        line=_week_line(game, who),
        tabs=[
            Tab("plan", say("Week {week} plan", week=game.week), home),
            Tab("report", say("Week {week} report", week=last_report), report),
            Tab("standings", say("Standings"), f"{home}/standings"),
        ],
    )


def _week_line(game: Game, player: str) -> str:
    truck = get_default_config().simulation.next_shipping_week(game.week)
    if truck > game.weeks:
        return say(
            "{player}, week {week} of {weeks}",
            player=player,
            week=game.week,
            weeks=game.weeks,
        )
    if truck == game.week:
        return say(
            "{player}, week {week} of {weeks}, the truck leaves this week",
            player=player,
            week=game.week,
            weeks=game.weeks,
        )
    return say_count(
        "{player}, week {week} of {weeks}, the truck leaves in {count} week",
        "{player}, week {week} of {weeks}, the truck leaves in {count} weeks",
        truck - game.week,
        player=player,
        week=game.week,
        weeks=game.weeks,
    )
