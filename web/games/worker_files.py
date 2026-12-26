from sqlalchemy.orm import Session

from web.games.crew import CREW
from web.games.models import Plant, WorkerFile
from web.games.problems import FieldProblem, FileChangedElsewhere, GameOver
from web.games.saving import all_or_nothing, wait_for_turn
from web.saying import say, say_count

STARTING_GUESS = 75
LOWEST_ESTIMATE = 5
HIGHEST_ESTIMATE = 200
LONGEST_NOTE = 60


def estimates_of(plant: Plant) -> dict[int, int]:
    return {
        file.worker: file.estimate
        for file in plant.worker_files
        if file.estimate is not None
    }


def file_of(plant: Plant, worker: int) -> WorkerFile | None:
    return next((file for file in plant.worker_files if file.worker == worker), None)


def mark_of_file(file: WorkerFile | None) -> str:
    return str(file.saves) if file else "0"


def save_file(
    db: Session,
    plant: Plant,
    worker: int,
    based_on: str,
    estimate: str | None = None,
    note: str | None = None,
) -> None:
    new_estimate = check_changes(worker, estimate, note)
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        if plant.game.is_over:
            raise GameOver(plant.game.weeks)
        file = file_of(plant, worker)
        old = (file.estimate, file.note) if file else (None, "")
        new = (
            old[0] if estimate is None else new_estimate,
            old[1] if note is None else note,
        )
        if new == old:
            return
        if based_on != mark_of_file(file):
            raise FileChangedElsewhere
        _write(plant, worker, new)


def fill_in_file(plant: Plant, worker: int, estimate: int | None, note: str) -> None:
    file = file_of(plant, worker)
    old = (file.estimate, file.note) if file else (None, "")
    new = (estimate if old[0] is None else old[0], old[1] or note)
    if new != old:
        _write(plant, worker, new)


def _write(plant: Plant, worker: int, new: tuple[int | None, str]) -> None:
    file = file_of(plant, worker)
    if file is None:
        file = WorkerFile(worker=worker, saves=0)
        plant.worker_files.append(file)
    file.estimate, file.note = new
    file.saves += 1


def check_changes(worker: int, estimate: str | None, note: str | None) -> int | None:
    if worker not in CREW:
        raise FieldProblem(
            "worker", say("Pick a worker from 1 to {last}.", last=max(CREW))
        )
    new_estimate = None if estimate is None else _read_estimate(estimate)
    if note is not None and len(note) > LONGEST_NOTE:
        raise FieldProblem(
            "note",
            say_count(
                "A note can be at most {count} character.",
                "A note can be at most {count} characters.",
                LONGEST_NOTE,
            ),
        )
    return new_estimate


def _read_estimate(typed: str) -> int | None:
    typed = typed.strip()
    if not typed:
        return None
    if typed.isascii() and typed.isdigit() and len(typed) <= len(str(HIGHEST_ESTIMATE)):
        estimate = int(typed)
        if LOWEST_ESTIMATE <= estimate <= HIGHEST_ESTIMATE:
            return estimate
    raise FieldProblem(
        "estimate",
        say(
            "Enter a whole number from {least} to {most}, or leave it empty.",
            least=LOWEST_ESTIMATE,
            most=HIGHEST_ESTIMATE,
        ),
    )
