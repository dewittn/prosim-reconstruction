from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from tests.rounds import a_class, plan_of, send_all, waiting_results
from tests.saved_games import use_new_database
from web.database.session import get_db_context
from web.games.links import find_class
from web.games.models import FillIn, Game
from web.games.plans import is_in
from web.games.problems import Problem
from web.games.rules import choose_due_time, choose_when_run
from web.games.running import Choice, run_week, send_results, settle, undo_run
from web.games.sending import send_plan, take_back
from web.games.worker_files import save_file

FOR_ANA = Choice(FillIn.REPEAT, frozenset({1}))


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def at_once(teacher_key: str, *acts: Callable) -> list[str | None]:
    together = Barrier(len(acts))

    def do(act: Callable) -> str | None:
        with get_db_context() as own_db:
            game = find_class(own_db, teacher_key)
            assert [len(plant.plans) for plant in game.plants]
            together.wait()
            try:
                act(own_db, game)
            except Problem as problem:
                return type(problem).__name__
            return None

    with ThreadPoolExecutor() as pool:
        return list(pool.map(do, acts))


def at_once_for(*acts: Callable) -> list[str]:
    together = Barrier(len(acts))

    def do(act: Callable) -> str:
        with get_db_context() as own_db:
            together.wait()
            return act(own_db)

    with ThreadPoolExecutor() as pool:
        return list(pool.map(do, acts))


def run(db, game: Game) -> None:
    run_week(db, game, 2, FOR_ANA)


def send(db, game: Game) -> None:
    send_plan(db, game.plants[0], 2, plan_of(game.plants[0], 2))


def take(db, game: Game) -> None:
    take_back(db, game.plants[0], 2)


def publish(db, game: Game) -> None:
    send_results(db, game, 2)


def undo(db, game: Game) -> None:
    undo_run(db, game, 2)


def test_two_runs_at_once_run_the_week_once(db) -> None:
    game = a_class(db, 3)
    send_all(db, game)
    told = at_once(game.teacher_key, run, run)
    db.expire_all()
    assert sorted(told, key=str) == [None, "WeekAlreadyRun"]
    assert game.is_run and game.week == 2
    assert all(len(plant.next_company.reports) == 2 for plant in game.plants)


@pytest.mark.parametrize("again", range(4))
def test_a_run_against_a_plan_being_sent(db, again) -> None:
    game = a_class(db, 3)
    send_all(db, game, but=(1,))
    ran, sent = at_once(game.teacher_key, run, send)
    db.expire_all()
    plan = game.plants[0].plan_for(2)
    assert ran is None and game.is_run
    assert sent in (None, "WeekBeingRun")
    assert (plan.sent_at is not None) == (sent is None)
    assert plan.filled_in == (None if sent is None else "repeat")
    report = game.plants[0].next_company.reports[-1]
    assert (
        report.weekly_costs.overhead.quality_planning == plan.decisions.quality_budget
    )


@pytest.mark.parametrize("again", range(4))
def test_a_run_against_a_plan_being_taken_back(db, again) -> None:
    game = a_class(db, 3)
    send_all(db, game)
    ran, taken = at_once(game.teacher_key, run, take)
    db.expire_all()
    ana = game.plants[0]
    assert ran is None and game.is_run
    assert taken in (None, "WeekBeingRun")
    assert is_in(ana) == (taken is not None)
    assert ana.plan_for(2).filled_in == ("repeat" if taken is None else None)


def test_results_sent_twice_at_once_open_one_week(db) -> None:
    game = a_class(db, 3)
    send_all(db, game)
    run(db, game)
    told = at_once(game.teacher_key, publish, publish)
    db.expire_all()
    assert sorted(told, key=str) == [None, "ResultsAlreadySent"]
    assert game.week == 3
    assert all(len(plant.company.reports) == 2 for plant in game.plants)


@pytest.mark.parametrize("again", range(4))
def test_sending_results_against_undoing_the_run(db, again) -> None:
    game = a_class(db, 3)
    send_all(db, game)
    run(db, game)
    sent, undone = at_once(game.teacher_key, publish, undo)
    db.expire_all()
    reports = {len(plant.company.reports) for plant in game.plants}
    assert waiting_results(game) == [None] * 3 and not game.is_run
    if sent is None:
        assert (undone, game.week, reports) == ("ResultsAlreadySent", 3, {2})
    else:
        assert (sent, undone, game.week, reports) == ("WeekNotRun", None, 2, {1})


def test_two_visits_after_the_due_time_run_the_week_once(db, monkeypatch) -> None:
    game = a_class(db, 3)
    choose_due_time(db, game, 3, "17:00")
    choose_when_run(db, game, "auto")
    send_all(db, game)
    due = game.due_at
    monkeypatch.setattr("web.games.clock.now", lambda: due)
    assert at_once(game.teacher_key, settle, settle) == [None, None]
    db.expire_all()
    assert game.run_at == due
    assert all(len(plant.next_company.reports) == 2 for plant in game.plants)


def test_two_windows_saving_one_file_at_once_keep_the_first(db) -> None:
    game = a_class(db, 1)
    send_all(db, game)
    [plant] = game.plants

    def guess(estimate: str) -> Callable:
        return lambda own_db, own_game: save_file(
            own_db, own_game.plants[0], 3, estimate=estimate, based_on="0"
        )

    told = at_once(game.teacher_key, guess("80"), guess("90"))
    db.expire_all()
    [file] = plant.worker_files
    assert sorted(told, key=str) == ["FileChangedElsewhere", None]
    assert (file.estimate, file.saves) == (80 if told[0] is None else 90, 1)
