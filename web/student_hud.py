from dataclasses import dataclass

from web.game_calendar import CalendarWeek, calendar_of, when_line
from web.games import clock
from web.games.models import Game, Kind, Plant
from web.games.running import is_past_due
from web.games.views import is_unseen
from web.student_week import Stage, StudentWeek
from web.week_view import zone_of
from web.when import short_time


@dataclass(frozen=True)
class Sign:
    label: str
    words: str


@dataclass(frozen=True)
class Hud:
    who: str
    when: str
    calendar: list[CalendarWeek]
    sign: Sign | None
    report_link: str


def view_hud(plant: Plant, this_week: StudentWeek) -> Hud:
    game = plant.game
    last_week = game.week - 1
    return Hud(
        who="Single player" if game.kind == Kind.SOLO else plant.student_name or "",
        when=when_line(game),
        calendar=calendar_of(game),
        sign=_sign(game, this_week),
        report_link=watch_link(plant, last_week)
        if is_unseen(plant)
        else report_link(plant, last_week),
    )


def report_link(plant: Plant, week: int) -> str:
    return f"/s/{plant.key}/reports/{week}"


def watch_link(plant: Plant, week: int) -> str:
    return f"/s/{plant.key}/weeks/{week}/watch"


def _sign(game: Game, this_week: StudentWeek) -> Sign | None:
    if game.kind == Kind.SOLO or this_week.stage == Stage.OVER:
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
