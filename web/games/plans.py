import hashlib
from collections.abc import Mapping
from datetime import datetime
from enum import StrEnum

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from prosim.config.schema import ProsimConfig
from prosim.engine.validation import validate_decisions
from prosim.models.decisions import Decisions
from web.games.models import Game, Plan, Plant
from web.games.plan_form import AMOUNTS
from web.games.problems import (
    GameOver,
    PlanProblem,
    Problem,
    WeekAlreadyRun,
    WeekBeingRun,
    WeekNotOpen,
)
from web.games.saving import claim
from web.games.snapshot import Seat

LARGEST_AMOUNT = 1_000_000_000
MACHINES = 9
MACHINE_FIELDS = ("operator", "training", "part_type", "hours")
PLAN_FIELDS = (
    *AMOUNTS,
    *(
        f"m{machine}_{field}"
        for machine in range(1, MACHINES + 1)
        for field in MACHINE_FIELDS
    ),
)
MOST_TYPED_IN_ONE_BOX = 100


class Progress(StrEnum):
    NOT_OPENED = "not opened"
    OPENED = "opened"
    STARTED = "started"
    SENT = "sent"


def claim_week(
    db: Session,
    game: Game,
    open_week: int,
    *only_if: ColumnElement[bool],
    **changes: object,
) -> bool:
    is_a_week = 0 < open_week <= game.weeks
    return is_a_week and claim(db, game, Game.week == open_week, *only_if, **changes)


def why_not_open(game: Game, week: int) -> Problem:
    if week < game.week:
        return WeekAlreadyRun(week)
    if game.is_over:
        return GameOver(game.weeks)
    if week > game.week:
        return WeekNotOpen(week, game.week)
    return WeekBeingRun(week)


def is_in(plant: Plant) -> bool:
    plan = plant.plan_for(plant.game.week)
    return plan is not None and plan.sent_at is not None


def count_plans_in(db: Session, game: Game) -> int:
    sent = (
        select(func.count(Plan.id))
        .join(Plant)
        .where(
            Plant.game_id == game.id, Plan.week == game.week, Plan.sent_at.is_not(None)
        )
    )
    return db.scalar(sent) or 0


def plants_missing(game: Game) -> list[Plant]:
    return [plant for plant in game.plants if not is_in(plant)]


def progress(seat: Seat, opened_at: datetime) -> Progress:
    if seat.is_in:
        return Progress.SENT
    if seat.has_work:
        return Progress.STARTED
    if seat.last_visit and seat.last_visit >= opened_at:
        return Progress.OPENED
    return Progress.NOT_OPENED


def last_plan(plant: Plant) -> Decisions | None:
    past = [plan for plan in plant.plans if plan.week < plant.game.week]
    return next((plan.decisions for plan in reversed(past) if plan.decisions), None)


def never_sent_work(plant: Plant) -> dict[str, str] | None:
    plan = plant.plan_for(plant.game.week - 1)
    return plan.work if plan and plan.filled_in else None


def start_row(plant: Plant, week: int) -> Plan:
    plan = plant.plan_for(week)
    if plan is None:
        plan = Plan(week=week)
        plant.plans.append(plan)
    return plan


def mark_of(work_json: str | None) -> str:
    return hashlib.sha256(work_json.encode()).hexdigest()[:16] if work_json else ""


def read_work(typed: Mapping[str, str]) -> dict[str, str]:
    work = {field: typed[field] for field in PLAN_FIELDS if field in typed}
    if any(len(value) > MOST_TYPED_IN_ONE_BOX for value in work.values()):
        raise PlanProblem(
            [f"One box can hold at most {MOST_TYPED_IN_ONE_BOX} characters"]
        )
    return work


def check_plan(decisions: Decisions, plant: Plant, config: ProsimConfig) -> Decisions:
    plan = decisions.model_copy(update={"company_id": plant.number})
    problems = [
        f"{error.field.split('.')[0].replace('_', ' ').capitalize()}: {error.message}"
        for error in validate_decisions(plan, plant.company, config=config).errors
    ]
    amounts = [
        plan.quality_budget,
        plan.maintenance_budget,
        plan.raw_materials_regular,
        plan.raw_materials_expedited,
        *plan.part_orders.model_dump().values(),
    ]
    if max(amounts) > LARGEST_AMOUNT:
        problems.append(f"{LARGEST_AMOUNT:,} is the most for one budget or order")
    if problems:
        raise PlanProblem(problems)
    return plan
