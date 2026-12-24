from datetime import UTC, datetime, time, timedelta
from functools import cache
from zoneinfo import ZoneInfo, available_timezones

from web.games.models import Game

DAYS_IN_A_WEEK = 7
SHORTEST_WEEK = timedelta(hours=24)
USUAL_ZONE = "UTC"
PARTS_OF_WORLD = {
    "Africa",
    "America",
    "Antarctica",
    "Asia",
    "Atlantic",
    "Australia",
    "Europe",
    "Indian",
    "Pacific",
}
CLOCK_TIME = "%H:%M"


@cache
def time_zones() -> tuple[str, ...]:
    places = [
        zone for zone in available_timezones() if zone.split("/")[0] in PARTS_OF_WORLD
    ]
    return (USUAL_ZONE, *sorted(places))


def first_due(weekday: int, at: time, zone: str, not_before: datetime) -> datetime:
    local = not_before.astimezone(ZoneInfo(zone))
    days = (weekday - local.weekday()) % DAYS_IN_A_WEEK
    due = _moment(local, days, at)
    return due if due >= not_before else _moment(local, days + DAYS_IN_A_WEEK, at)


def due_after_sending(game: Game, sent: datetime) -> datetime | None:
    if game.is_over or game.due_weekday is None or not game.due_time:
        return None
    return first_due(
        game.due_weekday,
        read_clock_time(game.due_time),
        game.time_zone or USUAL_ZONE,
        sent + SHORTEST_WEEK,
    )


def read_clock_time(text: str) -> time:
    return datetime.strptime(text, CLOCK_TIME).time()


def _moment(local: datetime, days: int, at: time) -> datetime:
    day = local.date() + timedelta(days=days)
    wall_clock = datetime.combine(day, at, tzinfo=local.tzinfo)
    return wall_clock.astimezone(UTC)
