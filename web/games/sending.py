from collections.abc import Mapping

from sqlalchemy.orm import Session

from prosim.config.schema import get_default_config
from web.games import clock
from web.games.models import Game, Plant
from web.games.plan_form import read_plan
from web.games.plans import (
    check_plan,
    claim_week,
    read_work,
    start_row,
    why_not_open,
)
from web.games.problems import PlanAlreadySent, PlanNotSent, PlanProblem
from web.games.running import settle
from web.games.saving import all_or_nothing


def save_work(db: Session, plant: Plant, week: int, typed: Mapping[str, str]) -> None:
    work = read_work(typed)
    settle(db, plant.game)
    with all_or_nothing(db):
        _claim_open_week(db, plant.game, week)
        plan = start_row(plant, week)
        if plan.sent_at:
            raise PlanAlreadySent(week)
        plan.work = work


def send_plan(db: Session, plant: Plant, week: int, typed: Mapping[str, str]) -> None:
    work = read_work(typed)
    settle(db, plant.game)
    mistakes = None
    with all_or_nothing(db):
        _claim_open_week(db, plant.game, week)
        plan = start_row(plant, week)
        if plan.sent_at:
            raise PlanAlreadySent(week)
        plan.work = work
        try:
            decisions = read_plan(typed, week, plant.company)
            plan.decisions = check_plan(decisions, plant, get_default_config())
            plan.sent_at = clock.now()
        except PlanProblem as problem:
            mistakes = problem
    if mistakes:
        raise mistakes


def take_back(db: Session, plant: Plant, week: int) -> None:
    settle(db, plant.game)
    with all_or_nothing(db):
        _claim_open_week(db, plant.game, week)
        plan = plant.plan_for(week)
        if plan is None or plan.sent_at is None:
            raise PlanNotSent(week)
        plan.decisions = None
        plan.sent_at = None


def _claim_open_week(db: Session, game: Game, week: int) -> None:
    if not claim_week(db, game, week, Game.run_at.is_(None)):
        raise why_not_open(game, week)
