from datetime import datetime

import pytest
from sqlalchemy.orm import Session, object_session

from prosim.models.decisions import Decisions
from tests.site import typed_plan
from web.games import clock
from web.games.classes import name_company, start_class
from web.games.models import FillIn, Game, Plant, View
from web.games.plans import Progress, plants_missing, progress
from web.games.running import Choice, run_week, send_results
from web.games.sending import send_plan
from web.games.snapshot import Snapshot, take_snapshot
from web.games.worker_files import file_of, mark_of_file, save_file

SAME_LUCK = 2004


def a_class(db: Session, students: int = 3, view: View = View.CLASSIC) -> Game:
    names = "\n".join(f"Student {number}" for number in range(1, students + 1))
    game = start_class(db, "Monday class", names)
    game.seed = SAME_LUCK
    db.commit()
    for plant in game.plants:
        name_company(db, plant, f"Company {plant.number}")
    for plant in game.plants:
        plant.view = view
    db.commit()
    return game


def now_in(game: Game) -> Snapshot:
    db = object_session(game)
    assert db is not None
    return take_snapshot(db, game)


def how_far(plant: Plant) -> Progress:
    now = now_in(plant.game)
    return progress(now.seat(plant.number), plant.game.opened_at)


def plan_of(plant: Plant, week: int) -> dict[str, str]:
    mixed = plant.number * week * 3
    plan = typed_plan(
        week,
        quality_budget=str(400 + 90 * (mixed % 11)),
        m5_hours=str(20 + mixed % 25),
        m6_hours=str(50 - mixed % 27),
    )
    return {**plan, f"m{1 + plant.number % 9}_training": "1"}


def keep_file(db: Session, plant: Plant, worker: int, **changes: str) -> None:
    mark = mark_of_file(file_of(plant, worker))
    save_file(db, plant, worker, based_on=mark, **changes)


def send_all(db: Session, game: Game, but: tuple[int, ...] = ()) -> None:
    for plant in game.plants:
        if plant.number not in but:
            send_plan(db, plant, game.week, plan_of(plant, game.week))


def play_weeks(db: Session, game: Game, weeks: int) -> None:
    for _ in range(weeks):
        week = game.week
        send_all(db, game)
        run_week(db, game, week)
        send_results(db, game, week)


def choose_for_missing(game: Game, how: FillIn = FillIn.REPEAT) -> Choice:
    return Choice(how, frozenset(plant.number for plant in plants_missing(game)))


def own_states(game: Game) -> list[str]:
    return [plant.company_json for plant in game.plants]


def waiting_results(game: Game) -> list[str | None]:
    return [plant.next_company_json for plant in game.plants]


def counted(plant: Plant, week: int) -> Decisions:
    plan = plant.plan_for(week)
    assert plan is not None and plan.decisions is not None
    return plan.decisions


def set_clock(monkeypatch: pytest.MonkeyPatch, moment: str) -> datetime:
    now = datetime.fromisoformat(moment)
    monkeypatch.setattr(clock, "now", lambda: now)
    return now
