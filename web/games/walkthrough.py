from collections.abc import Mapping
from enum import StrEnum

from pydantic import BaseModel
from sqlalchemy.orm import Session

from web.games.classes import FIRST_WEEK
from web.games.models import Kind, Plant
from web.games.problems import (
    NotWeekOneYet,
    PlanChangedElsewhere,
    WalkthroughOver,
    WeekAlreadyRun,
)
from web.games.saving import all_or_nothing, wait_for_turn
from web.games.week_one import (
    KeptFile,
    change_file,
    check_it_is_week_1,
    read_sheet,
    starting_sheet,
    with_unsaved,
    worker_to_work_out,
)
from web.games.worker_files import fill_in_file

LONGEST_ANSWER = 10


class Stage(StrEnum):
    OFFERED = "offered"
    PLANNING = "planning"
    SENT = "sent"
    WATCHED = "watched"

    @property
    def has_results(self) -> bool:
        return self in (Stage.SENT, Stage.WATCHED)


class Place(StrEnum):
    MADE = "made"
    COST = "cost"
    STOCK = "stock"
    COMING = "coming"
    SUM = "sum"
    FILE = "file"
    GOODBYE = "goodbye"


class Walkthrough(BaseModel):
    stage: Stage
    sheet: dict[str, str]
    saves: int = 0
    place: Place = Place.MADE
    answer: str = ""
    files: dict[int, KeptFile] = {}


def offer_walkthrough(plant: Plant) -> None:
    _write(plant, Walkthrough(stage=Stage.OFFERED, sheet=starting_sheet()))


def walkthrough_of(plant: Plant) -> Walkthrough | None:
    game = plant.game
    if game.kind != Kind.SOLO or game.week != FIRST_WEEK:
        return None
    text = plant.walkthrough_json
    if text is None or plant.plan_for(FIRST_WEEK):
        return None
    return Walkthrough.model_validate_json(text)


def start_walkthrough(db: Session, plant: Plant) -> None:
    with all_or_nothing(db):
        now = _in_turn(db, plant)
        if now.stage == Stage.OFFERED:
            _write(plant, now.model_copy(update={"stage": Stage.PLANNING}))


def leave_walkthrough(db: Session, plant: Plant, unsaved: str = "") -> None:
    with all_or_nothing(db):
        now = _in_turn(db, plant)
        for worker, file in with_unsaved(now.files, unsaved).items():
            fill_in_file(plant, worker, file.estimate, file.note)
        plant.walkthrough_json = None


def keep_place(db: Session, plant: Plant, place: Place, answer: str) -> None:
    with all_or_nothing(db):
        now = _with_results(db, plant)
        answer = answer[:LONGEST_ANSWER]
        changes = {"stage": Stage.WATCHED, "place": place, "answer": answer}
        _write(plant, now.model_copy(update=changes))


def keep_file(
    db: Session, plant: Plant, worker: int, typed: Mapping[str, str]
) -> KeptFile:
    with all_or_nothing(db):
        now = _in_turn(db, plant)
        file = change_file(now.files, worker, typed)
        now = now.model_copy(update={"files": {**now.files, worker: file}})
        asked = worker_to_work_out(plant.company.reports[0]).operator_id
        if now.stage.has_results and worker == asked and typed.get("estimate"):
            now = now.model_copy(update={"place": Place.GOODBYE})
        _write(plant, now)
    return file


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


def _with_results(db: Session, plant: Plant) -> Walkthrough:
    now = _in_turn(db, plant)
    if not now.stage.has_results:
        raise NotWeekOneYet
    return now


def _write(plant: Plant, walkthrough: Walkthrough) -> None:
    plant.walkthrough_json = walkthrough.model_dump_json()
