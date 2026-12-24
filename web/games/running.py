import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import case, update
from sqlalchemy.orm import Session

from prosim.config.schema import get_default_config
from prosim.engine.simulation import Simulation
from web.games import clock
from web.games.due import due_after_sending
from web.games.filled_in import fill_in_plan
from web.games.models import FillIn, Game, Kind, Plant, Waiting, WhenMissing, WhenRun
from web.games.plans import claim_week, plants_missing, start_row, why_not_open
from web.games.problems import (
    PlansMissing,
    Problem,
    ResultsAlreadySent,
    RunFailed,
    WeekAlreadyRun,
    WeekBeingRun,
    WeekNotRun,
)
from web.games.saving import all_or_nothing

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Choice:
    how: FillIn
    numbers: frozenset[int]


def run_week(db: Session, game: Game, week: int, choice: Choice | None = None) -> None:
    settle(db, game)
    moment = clock.now()
    with _nothing_moves_if_it_fails(db, week):
        if not claim_week(db, game, week, Game.run_at.is_(None), run_at=moment):
            raise _why_not_run(game, week)
        _run_every_plant(game, _what_missing_plants_do(game, choice, moment))


def undo_run(db: Session, game: Game, week: int) -> None:
    due_has_passed = Game.due_at <= clock.now()
    with all_or_nothing(db):
        undone = claim_week(
            db,
            game,
            week,
            Game.run_at.is_not(None),
            run_at=None,
            ran_by_itself=False,
            waiting=case((due_has_passed, Waiting.FOR_THE_PRESS), else_=None),
        )
        if not undone:
            raise _why_no_results(game, week)
        for plant in game.plants:
            plant.next_company = None
            _remove_filled_in_plan(plant, week)


def send_results(db: Session, game: Game, week: int) -> None:
    moment = clock.now()
    with all_or_nothing(db):
        sent = claim_week(
            db,
            game,
            week,
            Game.run_at.is_not(None),
            week=Game.week + 1,
            run_at=None,
            ran_by_itself=False,
            waiting=None,
            opened_at=moment,
        )
        if not sent:
            raise _why_no_results(game, week)
        game.due_at = due_after_sending(game, moment)
        db.execute(
            update(Plant)
            .where(Plant.game_id == game.id)
            .values(company_json=Plant.next_company_json, next_company_json=None)
            .execution_options(synchronize_session=False)
        )


def settle(db: Session, game: Game) -> None:
    moment = clock.now()
    if not _is_undecided(game, moment):
        return
    week = game.week
    undecided = (
        Game.run_at.is_(None),
        Game.waiting.is_(None),
        Game.due_at <= moment,
    )
    try:
        with _nothing_moves_if_it_fails(db, week):
            if claim_week(db, game, week, *undecided):
                _do_what_the_rules_say(game)
    except RunFailed:
        with all_or_nothing(db):
            claim_week(db, game, week, *undecided, waiting=Waiting.FAILED)


def is_past_due(game: Game, moment: datetime) -> bool:
    return game.due_at is not None and game.due_at <= moment


def needs_a_choice(game: Game, moment: datetime) -> bool:
    return game.when_missing == WhenMissing.ASK or not is_past_due(game, moment)


def _is_undecided(game: Game, moment: datetime) -> bool:
    return (
        game.kind == Kind.CLASS
        and is_past_due(game, moment)
        and not game.is_run
        and game.waiting is None
        and not game.is_over
    )


def _do_what_the_rules_say(game: Game) -> None:
    if game.when_run != WhenRun.BY_ITSELF:
        game.waiting = Waiting.FOR_THE_PRESS
    elif game.when_missing == WhenMissing.ASK and plants_missing(game):
        game.waiting = Waiting.PLANS_MISSING
    else:
        game.run_at = game.due_at
        game.ran_by_itself = True
        how = game.when_missing
        _run_every_plant(game, None if how == WhenMissing.ASK else FillIn(how))


def _what_missing_plants_do(
    game: Game, choice: Choice | None, moment: datetime
) -> FillIn | None:
    missing = [plant.number for plant in plants_missing(game)]
    if not missing:
        return None
    if choice and choice.numbers.issuperset(missing):
        return choice.how
    rule = game.when_missing
    if choice is None and not needs_a_choice(game, moment):
        return FillIn(rule)
    suggested = FillIn.REPEAT if rule == WhenMissing.ASK else FillIn(rule)
    raise PlansMissing(game.week, missing, suggested)


def _run_every_plant(game: Game, how: FillIn | None) -> None:
    simulation = Simulation(get_default_config(), game.seed)
    for plant in game.plants:
        plan = start_row(plant, game.week)
        if plan.sent_at is None and how is not None:
            plan.decisions = fill_in_plan(plant, game.week, how)
            plan.filled_in = how
        if plan.decisions is None:
            raise ValueError(f"Plant {plant.number} has no plan for week {game.week}")
        result = simulation.process_week(plant.company, plan.decisions)
        plant.next_company = result.updated_company


def _remove_filled_in_plan(plant: Plant, week: int) -> None:
    plan = plant.plan_for(week)
    if plan is None or plan.filled_in is None:
        return
    if plan.work is None:
        plant.plans.remove(plan)
    else:
        plan.decisions = None
        plan.filled_in = None


def _why_not_run(game: Game, week: int) -> Problem:
    problem = why_not_open(game, week)
    return WeekAlreadyRun(week) if isinstance(problem, WeekBeingRun) else problem


def _why_no_results(game: Game, week: int) -> Problem:
    return ResultsAlreadySent(week) if week < game.week else WeekNotRun(week)


@contextmanager
def _nothing_moves_if_it_fails(db: Session, week: int) -> Iterator[None]:
    try:
        with all_or_nothing(db):
            yield
    except Problem:
        raise
    except Exception as failure:
        log.exception("Week %s failed and was rolled back", week)
        raise RunFailed(week) from failure
