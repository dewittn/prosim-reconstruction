from datetime import timedelta
from enum import StrEnum
from typing import TypeVar

from sqlalchemy import ColumnElement, or_, true
from sqlalchemy.orm import Session

from web.games import clock
from web.games.due import (
    CLOCK_TIME,
    DAYS_IN_A_WEEK,
    USUAL_ZONE,
    first_due,
    read_clock_time,
    time_zones,
)
from web.games.languages import read_language
from web.games.models import (
    Game,
    NamesShown,
    PlanningHelp,
    PlantView,
    WhenMissing,
    WhenRun,
    WorkerPace,
)
from web.games.problems import FieldProblem, GameOver
from web.games.running import settle
from web.games.saving import all_or_nothing, claim
from web.saying import say

JUST_AFTER = timedelta(microseconds=1)
Rule = TypeVar("Rule", bound=StrEnum)


def choose_names_shown(db: Session, game: Game, choice: str) -> None:
    _choose(db, game, NamesShown, "names_shown", choice)


def choose_when_missing(db: Session, game: Game, choice: str) -> None:
    _choose(db, game, WhenMissing, "when_missing", choice)


def choose_planning_help(db: Session, game: Game, choice: str) -> None:
    _choose(db, game, PlanningHelp, "planning_help", choice)


def choose_worker_pace(db: Session, game: Game, choice: str) -> None:
    _choose(db, game, WorkerPace, "worker_pace", choice)


def choose_plant_view(db: Session, game: Game, choice: str) -> None:
    _choose(db, game, PlantView, "plant_view", choice)


def choose_class_language(db: Session, game: Game, choice: str) -> None:
    language = read_language("language", choice)
    settle(db, game)
    with all_or_nothing(db):
        _change(db, game, true(), language=language)


def choose_when_run(db: Session, game: Game, choice: str) -> None:
    when_run = _read(WhenRun, "when_run", choice)
    by_itself = when_run == WhenRun.BY_ITSELF
    is_possible = Game.due_time.is_not(None) if by_itself else true()
    settle(db, game)
    with all_or_nothing(db):
        if not _change(db, game, is_possible, when_run=when_run):
            raise FieldProblem(
                "when_run",
                say("First set when plans are due. The week runs at that time."),
            )


def choose_due_time(
    db: Session, game: Game, weekday: int, at: str, zone: str = USUAL_ZONE
) -> None:
    if not 0 <= weekday < DAYS_IN_A_WEEK:
        raise FieldProblem("due", say("Pick a day of the week."))
    if zone not in time_zones():
        raise FieldProblem("due", say("Pick a time zone from the list."))
    try:
        clock_time = read_clock_time(at)
    except ValueError:
        raise FieldProblem("due", say("Enter a time, such as 17:00.")) from None
    due_time = clock_time.strftime(CLOCK_TIME)
    settle(db, game)
    is_new = or_(
        Game.due_weekday.is_distinct_from(weekday),
        Game.due_time.is_distinct_from(due_time),
        Game.time_zone.is_distinct_from(zone),
    )
    due = first_due(weekday, clock_time, zone, clock.now() + JUST_AFTER)
    with all_or_nothing(db):
        _change(
            db,
            game,
            is_new,
            due_weekday=weekday,
            due_time=due_time,
            time_zone=zone,
            due_at=due,
            waiting=None,
        )


def remove_due_time(db: Session, game: Game) -> None:
    settle(db, game)
    with all_or_nothing(db):
        removed = _change(
            db,
            game,
            Game.when_run == WhenRun.PRESS,
            due_weekday=None,
            due_time=None,
            due_at=None,
            waiting=None,
        )
        if not removed:
            raise FieldProblem(
                "due",
                say(
                    "Weeks run by themselves at the due time. To remove it, first"
                    " choose to run them yourself."
                ),
            )


def _choose(
    db: Session, game: Game, rule: type[StrEnum], field: str, choice: str
) -> None:
    chosen = _read(rule, field, choice)
    settle(db, game)
    with all_or_nothing(db):
        _change(db, game, true(), **{field: chosen})


def _change(
    db: Session, game: Game, only_if: ColumnElement[bool], **changes: object
) -> bool:
    is_changed = claim(db, game, only_if, **changes)
    if game.is_over:
        raise GameOver(game.weeks)
    return is_changed


def _read(rule: type[Rule], field: str, choice: str) -> Rule:
    try:
        return rule(choice)
    except ValueError:
        raise FieldProblem(field, say("Pick one of the choices.")) from None
