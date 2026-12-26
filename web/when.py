from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from babel.dates import format_time, get_day_names, get_month_names

from web.games.due import DAYS_IN_A_WEEK, USUAL_ZONE
from web.saying import language_now, say
from web.wording import capitalised

DAYS_NAMED = 7
Width = Literal["wide", "abbreviated"]


@dataclass(frozen=True)
class WallClock:
    words: str
    hands: str


def wall_clock(moment: datetime, zone: str) -> WallClock:
    local = _local(moment, zone)
    words = say("{weekday}, {time}", weekday=_weekday(local), time=_time(local, zone))
    return WallClock(capitalised(words), f"{local.hour}:{local.minute:02}")


def short_time(moment: datetime, zone: str) -> str:
    local = _local(moment, zone)
    weekday = _weekday(local, "abbreviated")
    return say("{weekday} {time}", weekday=weekday, time=_time(local, zone))


def full_time(moment: datetime, zone: str) -> str:
    local = _local(moment, zone)
    return say("{weekday} at {time}", weekday=_weekday(local), time=_time(local, zone))


def full_date(moment: datetime, zone: str) -> str:
    local = _local(moment, zone)
    return say(
        "{weekday}, {month} {day} at {time}",
        weekday=_weekday(local),
        month=_month(local),
        day=local.day,
        time=_time(local, zone),
    )


def visit_day(visit: datetime, now: datetime, zone: str) -> str:
    day = _local(visit, zone).date()
    days_ago = (_local(now, zone).date() - day).days
    if days_ago <= 0:
        return say("Today")
    if days_ago == 1:
        return say("Yesterday")
    if days_ago < DAYS_NAMED:
        return capitalised(_weekday(day))
    return capitalised(
        say(
            "{month} {day}, {year}",
            month=_month(day, "abbreviated"),
            day=day.day,
            year=day.year,
        )
    )


def weekdays(width: Width = "wide") -> list[str]:
    names = get_day_names(width, "stand-alone", language_now().locale)
    return [capitalised(names[day]) for day in range(DAYS_IN_A_WEEK)]


def _local(moment: datetime, zone: str) -> datetime:
    return moment.astimezone(ZoneInfo(zone))


def _weekday(day: date, width: Width = "wide") -> str:
    names: Mapping[int, str] = get_day_names(width, "format", language_now().locale)
    return names[day.weekday()]


def _month(day: date, width: Width = "wide") -> str:
    names: Mapping[int, str] = get_month_names(width, "format", language_now().locale)
    return names[day.month]


def _time(local: datetime, zone: str) -> str:
    language = language_now()
    if language.is_english:
        half = "am" if local.hour < 12 else "pm"
        words = f"{local.hour % 12 or 12}:{local.minute:02} {half}"
    else:
        words = format_time(local, "short", locale=language.locale)
    return say("{time} UTC", time=words) if zone == USUAL_ZONE else words
