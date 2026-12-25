from collections.abc import Mapping
from enum import StrEnum

from pydantic import BaseModel
from sqlalchemy.orm import Session

from web.games.classes import FIRST_WEEK
from web.games.models import Kind, Plant
from web.games.problems import PlanChangedElsewhere, WalkthroughOver, WeekAlreadyRun
from web.games.saving import all_or_nothing, wait_for_turn
from web.games.week_one import check_it_is_week_1, read_sheet, starting_sheet


class Stage(StrEnum):
    OFFERED = "offered"
    PLANNING = "planning"
    SENT = "sent"
    WATCHED = "watched"


class Walkthrough(BaseModel):
    stage: Stage
    sheet: dict[str, str]
    saves: int = 0


def offer_walkthrough(plant: Plant) -> None:
    _write(plant, Walkthrough(stage=Stage.OFFERED, sheet=starting_sheet()))


def walkthrough_of(plant: Plant) -> Walkthrough | None:
    game = plant.game
    is_still_ahead = (
        game.kind == Kind.SOLO
        and game.week == FIRST_WEEK
        and plant.plan_for(FIRST_WEEK) is None
    )
    text = plant.walkthrough_json
    return Walkthrough.model_validate_json(text) if text and is_still_ahead else None


def start_walkthrough(db: Session, plant: Plant) -> None:
    with all_or_nothing(db):
        now = _in_turn(db, plant)
        if now.stage == Stage.OFFERED:
            _write(plant, now.model_copy(update={"stage": Stage.PLANNING}))


def leave_walkthrough(db: Session, plant: Plant) -> None:
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        plant.walkthrough_json = None


def keep_sheet(
    db: Session, plant: Plant, typed: Mapping[str, str], based_on: str
) -> Walkthrough:
    sheet = read_sheet(typed)
    with all_or_nothing(db):
        now = _in_turn(db, plant)
        if sheet == now.sheet:
            return now
        if now.stage != Stage.PLANNING:
            raise WeekAlreadyRun(FIRST_WEEK - 1)
        if based_on != str(now.saves):
            raise PlanChangedElsewhere
        kept = now.model_copy(update={"sheet": sheet, "saves": now.saves + 1})
        _write(plant, kept)
    return kept


def send_week_1(db: Session, plant: Plant) -> None:
    with all_or_nothing(db):
        now = _in_turn(db, plant)
        check_it_is_week_1(now.sheet)
        if now.stage == Stage.PLANNING:
            _write(plant, now.model_copy(update={"stage": Stage.SENT}))


def note_watched(db: Session, plant: Plant) -> None:
    with all_or_nothing(db):
        now = _in_turn(db, plant)
        if now.stage == Stage.SENT:
            _write(plant, now.model_copy(update={"stage": Stage.WATCHED}))


def _in_turn(db: Session, plant: Plant) -> Walkthrough:
    wait_for_turn(db, plant.game)
    now = walkthrough_of(plant)
    if now is None:
        raise WalkthroughOver(plant.key or "")
    return now


def _write(plant: Plant, walkthrough: Walkthrough) -> None:
    plant.walkthrough_json = walkthrough.model_dump_json()
