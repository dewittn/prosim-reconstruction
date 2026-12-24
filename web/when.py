from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from web.games.due import USUAL_ZONE

DAYS_NAMED = 7


@dataclass(frozen=True)
class WallClock:
    day: str
    time: str
    hands: str


def wall_clock(moment: datetime, zone: str) -> WallClock:
    local = _local(moment, zone)
    hands = f"{local.hour}:{local.minute:02}"
    return WallClock(f"{local:%A}", _time(local, zone), hands)


def short_time(moment: datetime, zone: str) -> str:
    local = _local(moment, zone)
    return f"{local:%a} {_time(local, zone)}"


def full_time(moment: datetime, zone: str) -> str:
    local = _local(moment, zone)
    return f"{local:%A} at {_time(local, zone)}"


def full_date(moment: datetime, zone: str) -> str:
    local = _local(moment, zone)
    return f"{local:%A}, {local:%B} {local.day} at {_time(local, zone)}"


def visit_day(visit: datetime, now: datetime, zone: str) -> str:
    day = _local(visit, zone).date()
    days_ago = (_local(now, zone).date() - day).days
    if days_ago <= 0:
        return "Today"
    if days_ago == 1:
        return "Yesterday"
    if days_ago < DAYS_NAMED:
        return f"{day:%A}"
    return f"{day:%b} {day.day}, {day.year}"


def _local(moment: datetime, zone: str) -> datetime:
    return moment.astimezone(ZoneInfo(zone))


def _time(local: datetime, zone: str) -> str:
    half = "am" if local.hour < 12 else "pm"
    words = f"{local.hour % 12 or 12}:{local.minute:02} {half}"
    return f"{words} UTC" if zone == USUAL_ZONE else words
