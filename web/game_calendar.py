from dataclasses import dataclass

from prosim.config.schema import get_default_config
from web.games.models import Game


@dataclass(frozen=True)
class CalendarWeek:
    look: str
    has_truck: bool


def when_line(game: Game) -> str:
    if game.is_over:
        return f"Finished after {game.weeks} weeks"
    weeks_left = _truck_week(game.week) - game.week
    truck = {0: "truck leaves this week", 1: "truck in 1 week"}.get(
        weeks_left, f"truck in {weeks_left} weeks"
    )
    return f"Week {game.week} of {game.weeks}, {truck}"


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
