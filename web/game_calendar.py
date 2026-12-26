from dataclasses import dataclass

from prosim.config.schema import get_default_config
from web.games.models import Game
from web.saying import say, say_count


@dataclass(frozen=True)
class CalendarWeek:
    look: str
    has_truck: bool


def when_line(game: Game) -> str:
    if game.is_over:
        return say_count(
            "Finished after {count} week", "Finished after {count} weeks", game.weeks
        )
    weeks_left = _truck_week(game.week) - game.week
    if not weeks_left:
        return say(
            "Week {week} of {weeks}, truck leaves this week",
            week=game.week,
            weeks=game.weeks,
        )
    return say_count(
        "Week {week} of {weeks}, truck in {count} week",
        "Week {week} of {weeks}, truck in {count} weeks",
        weeks_left,
        week=game.week,
        weeks=game.weeks,
    )


def calendar_of(game: Game) -> list[CalendarWeek]:
    return [
        CalendarWeek(_look(week, game.week), _truck_week(week) == week)
        for week in range(1, game.weeks + 1)
    ]


def _look(week: int, this_week: int) -> str:
    if week == this_week:
        return "now"
    return "past" if week < this_week else "later"


def _truck_week(week: int) -> int:
    return get_default_config().simulation.next_shipping_week(week)
