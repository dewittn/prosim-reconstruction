import hashlib
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from sqlalchemy.orm import Session

from web.games import clock
from web.games.due import USUAL_ZONE
from web.games.models import FillIn, Kind, Plant
from web.games.plans import count_plans_in, mark_of
from web.games.running import is_past_due
from web.saying import say, say_count, to_say
from web.week_view import zone_of
from web.when import full_date, short_time
from web.wording import in_words

FILLED_IN = {
    FillIn.REPEAT: to_say(
        "You didn't send a plan for week {week}. Your teacher ran the week without one,"
        " and chose to repeat the week before: the same workers, jobs, hours, training"
        " and budgets, and no new orders."
    ),
    FillIn.IDLE: to_say(
        "You didn't send a plan for week {week}. Your teacher ran the week without one,"
        " and chose to leave your plant idle: nobody worked and nothing was ordered."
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
    due_at: datetime | None = None
    is_late: bool = False
    sent_at: datetime | None = None
    zone: str = USUAL_ZONE
    plans_in: int = 0
    companies: int = 0
    names_shown: str = ""
    version: str = ""

    @property
    def can_plan(self) -> bool:
        return self.stage == Stage.OPEN

    @property
    def due(self) -> str:
        if self.due_at is None:
            return ""
        due = full_date(self.due_at, self.zone)
        if self.is_late:
            return say(
                "Plans were due {time}. A late plan still counts until your teacher"
                " runs the week.",
                time=due,
            )
        return say("Plans are due {time}.", time=due)

    @property
    def sent(self) -> str:
        return short_time(self.sent_at, self.zone) if self.sent_at else ""

    @property
    def mark(self) -> str:
        return hashlib.sha256(repr(self).encode()).hexdigest()[:16]


def view_student_week(db: Session, plant: Plant) -> StudentWeek:
    game = plant.game
    now = StudentWeek(
        game.week, _stage(plant), names_shown=game.names_shown, zone=zone_of(game)
    )
    if now.stage == Stage.OVER:
        return now
    plan = plant.plan_for(game.week)
    if now.stage != Stage.OPEN and plan:
        now = replace(now, sent_at=plan.sent_at)
    if now.stage != Stage.BEING_RUN and game.kind == Kind.CLASS:
        is_late = is_past_due(game, clock.now())
        now = replace(now, due_at=game.due_at, is_late=is_late)
    if now.stage != Stage.SENT:
        return now
    return replace(
        now,
        plans_in=count_plans_in(db, game),
        companies=len(game.plants),
        version=mark_of(plan),
    )


def why_plan_is_closed(plant: Plant, week: int) -> str:
    game = plant.game
    if week < game.week:
        return say("Week {week} is over.", week=week)
    stage = _stage(plant)
    if stage == Stage.BEING_RUN:
        return say(
            "Week {week} is being run, so this plan can't be changed or sent now.",
            week=week,
        )
    if stage == Stage.SENT:
        return say(
            "Your week {week} plan has been sent from another window.", week=week
        )
    return ""


def what_was_filled_in(plant: Plant, week: int) -> str:
    plan = plant.plan_for(week)
    if plan is None or plan.filled_in is None or week >= plant.game.week:
        return ""
    return FILLED_IN[FillIn(plan.filled_in)].said(week=week)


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
    weeks = in_words(earlier)
    if not last:
        return [
            say_count(
                "Your teacher ran week {weeks} without a plan from you.",
                "Your teacher ran weeks {weeks} without a plan from you.",
                len(earlier),
                weeks=weeks,
            )
        ]
    also = say_count(
        "Your teacher also ran week {weeks} without a plan from you.",
        "Your teacher also ran weeks {weeks} without a plan from you.",
        len(earlier),
        weeks=weeks,
    )
    return [last, also]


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
