import hashlib
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from web.games import clock
from web.games.models import FillIn, Game, Kind, Plant
from web.games.plans import count_plans_in, mark_of
from web.games.running import is_past_due
from web.week_view import zone_of
from web.when import full_date, short_time
from web.wording import in_words

WHAT_A_FILLED_IN_PLANT_DID = {
    FillIn.REPEAT: (
        "chose to repeat the week before: the same workers, jobs, hours, training"
        " and budgets, and no new orders"
    ),
    FillIn.IDLE: (
        "chose to leave your plant idle: nobody worked and nothing was ordered"
    ),
}


class Stage(StrEnum):
    OPEN = "open"
    SENT = "sent"
    BEING_RUN = "being run"
    OVER = "over"


@dataclass(frozen=True)
class StudentWeek:
    week: int
    stage: Stage
    due: str = ""
    sent: str = ""
    plans_in: int = 0
    companies: int = 0
    names_shown: str = ""
    version: str = ""

    @property
    def can_plan(self) -> bool:
        return self.stage == Stage.OPEN

    @property
    def mark(self) -> str:
        return hashlib.sha256(repr(self).encode()).hexdigest()[:16]


def view_student_week(db: Session, plant: Plant) -> StudentWeek:
    game = plant.game
    stage = _stage(plant)
    names_shown = game.names_shown
    if stage == Stage.OVER:
        return StudentWeek(game.week, stage, names_shown=names_shown)
    plan = plant.plan_for(game.week)
    sent = short_time(plan.sent_at, zone_of(game)) if plan and plan.sent_at else ""
    if stage == Stage.BEING_RUN:
        return StudentWeek(game.week, stage, sent=sent, names_shown=names_shown)
    if stage == Stage.SENT:
        return StudentWeek(
            game.week,
            stage,
            due=_due(game),
            sent=sent,
            plans_in=count_plans_in(db, game),
            companies=len(game.plants),
            names_shown=names_shown,
            version=mark_of(plan),
        )
    return StudentWeek(game.week, stage, due=_due(game), names_shown=names_shown)


def why_plan_is_closed(plant: Plant, week: int) -> str:
    game = plant.game
    if week < game.week:
        return f"Week {week} is over."
    stage = _stage(plant)
    if stage == Stage.BEING_RUN:
        return f"Week {week} is being run, so this plan can't be changed or sent now."
    if stage == Stage.SENT:
        return f"Your week {week} plan has been sent from another window."
    return ""


def what_was_filled_in(plant: Plant, week: int) -> str:
    plan = plant.plan_for(week)
    if plan is None or plan.filled_in is None or week >= plant.game.week:
        return ""
    did = WHAT_A_FILLED_IN_PLANT_DID[FillIn(plan.filled_in)]
    return (
        f"You didn't send a plan for week {week}. Your teacher ran the week without"
        f" one, and {did}."
    )


def weeks_without_a_plan(plant: Plant) -> list[str]:
    game = plant.game
    last = what_was_filled_in(plant, game.weeks)
    earlier = [
        str(plan.week)
        for plan in plant.plans
        if plan.filled_in and plan.week < min(game.week, game.weeks)
    ]
    if not earlier:
        return [last] if last else []
    weeks = f"week{'' if len(earlier) == 1 else 's'} {in_words(earlier)}"
    also = " also" if last else ""
    told = f"Your teacher{also} ran {weeks} without a plan from you."
    return [last, told] if last else [told]


def _stage(plant: Plant) -> Stage:
    game = plant.game
    if game.is_over:
        return Stage.OVER
    if game.is_run:
        return Stage.BEING_RUN
    plan = plant.plan_for(game.week)
    if plan and plan.sent_at:
        return Stage.SENT
    return Stage.OPEN


def _due(game: Game) -> str:
    if game.kind != Kind.CLASS or game.due_at is None:
        return ""
    due = full_date(game.due_at, zone_of(game))
    if is_past_due(game, clock.now()):
        return (
            f"Plans were due {due}. A late plan still counts until your teacher runs"
            " the week."
        )
    return f"Plans are due {due}."
