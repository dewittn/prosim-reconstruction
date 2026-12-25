from datetime import datetime, time, timedelta

import pytest

from prosim.engine.simulation import Simulation
from tests.rounds import (
    a_class,
    choose_for_missing,
    own_states,
    play_weeks,
    send_all,
    set_clock,
    waiting_results,
)
from tests.saved_games import every_row, use_new_database
from tests.site import student_links, typed_plan
from web.database.session import get_db_context
from web.games import clock
from web.games.due import first_due, time_zones
from web.games.links import find_class
from web.games.models import Waiting
from web.games.problems import (
    FieldProblem,
    GameOver,
    PlansMissing,
    RunFailed,
    WeekBeingRun,
)
from web.games.rules import (
    choose_due_time,
    choose_names_shown,
    choose_when_missing,
    choose_when_run,
    remove_due_time,
)
from web.games.running import run_week, send_results, settle, undo_run
from web.games.sending import send_plan

MONDAY = "2027-01-11T14:00:00+00:00"
THURSDAY = 3
NEW_YORK = "America/New_York"


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


@pytest.mark.parametrize(
    ("not_before", "weekday", "at", "zone", "due"),
    [
        ("2027-03-11T22:00:01", 3, "17:00", NEW_YORK, "2027-03-18T21:00"),
        ("2027-11-04T21:00:01", 3, "17:00", NEW_YORK, "2027-11-11T22:00"),
        ("2027-03-12T00:00", 6, "02:30", NEW_YORK, "2027-03-14T07:30"),
        ("2027-11-05T00:00", 6, "01:30", NEW_YORK, "2027-11-07T05:30"),
        ("2027-01-14T22:00", 3, "17:00", NEW_YORK, "2027-01-14T22:00"),
        ("2027-01-11T14:00", 1, "08:00", "Pacific/Auckland", "2027-01-11T19:00"),
        ("2027-01-11T14:00", 0, "23:30", "Asia/Calcutta", "2027-01-11T18:00"),
    ],
)
def test_the_due_moment_follows_the_teachers_clock(
    not_before, weekday, at, zone, due
) -> None:
    found = first_due(
        weekday,
        time.fromisoformat(at),
        zone,
        datetime.fromisoformat(f"{not_before}+00:00"),
    )
    assert found == datetime.fromisoformat(f"{due}+00:00")


def test_utc_is_the_first_time_zone() -> None:
    assert time_zones()[0] == "UTC"
    assert {NEW_YORK, "Asia/Calcutta", "Asia/Kolkata"} <= set(time_zones())
    assert not {"Factory", "localtime", "EST5EDT", "Etc/GMT+5"} & set(time_zones())


@pytest.mark.parametrize(
    ("sent", "next_due"),
    [
        ("2027-01-14T21:55", "2027-01-21T22:00"),
        ("2027-01-13T22:00", "2027-01-14T22:00"),
        ("2027-01-13T22:01", "2027-01-21T22:00"),
        ("2027-01-15T09:00", "2027-01-21T22:00"),
    ],
)
def test_the_next_week_is_open_for_at_least_a_day(
    db, monkeypatch, sent, next_due
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00", NEW_YORK)
    assert game.due_at.isoformat() == "2027-01-14T22:00:00+00:00"

    now = set_clock(monkeypatch, f"{sent}+00:00")
    run_week(db, game, 2, choose_for_missing(game))
    send_results(db, game, 2)

    assert game.opened_at == now
    assert game.due_at == datetime.fromisoformat(f"{next_due}+00:00")


def test_nothing_is_due_after_the_last_week(db) -> None:
    game = a_class(db, 1)
    game.weeks = 2
    db.commit()
    choose_due_time(db, game, THURSDAY, "17:00")
    play_weeks(db, game, 1)
    assert game.is_over and game.due_at is None
    with pytest.raises(GameOver):
        choose_due_time(db, game, THURSDAY, "18:00")
    assert (game.due_time, game.due_at) == ("17:00", None)


def test_a_rule_changed_in_the_middle_of_a_week_counts_at_once(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, THURSDAY, "17:00")
    set_clock(monkeypatch, "2027-01-12T10:00:00+00:00")
    choose_due_time(db, game, 1, "9:00")
    assert game.due_time == "09:00"
    assert game.due_at.isoformat() == "2027-01-19T09:00:00+00:00"
    choose_due_time(db, game, 1, "11:00")
    choose_when_run(db, game, "auto")
    choose_when_missing(db, game, "idle")
    set_clock(monkeypatch, "2027-01-12T11:00:00+00:00")

    settle(db, game)

    assert game.run_at == game.due_at
    assert {plant.plan_for(2).filled_in for plant in game.plants} == {"idle"}


def test_choosing_the_same_due_time_again_changes_nothing(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00")
    set_clock(monkeypatch, "2027-01-15T10:00:00+00:00")
    settle(db, game)
    before = every_row()
    choose_due_time(db, game, THURSDAY, "17:00")
    assert every_row() == before


def test_a_late_plan_counts_until_the_week_runs(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    ana, ben = game.plants
    choose_due_time(db, game, THURSDAY, "17:00")
    set_clock(monkeypatch, "2027-01-15T10:00:00+00:00")

    send_plan(db, ana, 2, typed_plan(2))
    run_week(db, game, 2, choose_for_missing(game))
    with pytest.raises(WeekBeingRun):
        send_plan(db, ben, 2, typed_plan(2))

    assert ana.plan_for(2).sent_at == clock.now()
    assert ben.plan_for(2).filled_in == "repeat"


def test_missing_plans_and_ask_me_wait_for_the_press(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, THURSDAY, "17:00")
    choose_when_run(db, game, "auto")
    send_all(db, game, but=(2,))
    set_clock(monkeypatch, "2027-01-14T17:00:00+00:00")

    settle(db, game)
    assert (game.waiting, game.is_run) == (Waiting.PLANS_MISSING, False)
    send_plan(db, game.plants[1], 2, typed_plan(2))
    settle(db, game)
    assert not game.is_run

    run_week(db, game, 2)
    send_results(db, game, 2)
    assert (game.week, game.waiting) == (3, None)


def test_the_last_plan_after_the_due_time_does_not_run_the_week(
    db, monkeypatch
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00")
    choose_when_run(db, game, "auto")
    set_clock(monkeypatch, "2027-01-14T17:00:01+00:00")

    send_plan(db, game.plants[0], 2, typed_plan(2))
    settle(db, game)

    assert game.waiting == Waiting.PLANS_MISSING and not game.is_run


def test_everyone_in_runs_at_the_due_time_and_waits_to_be_sent(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, THURSDAY, "17:00")
    choose_when_run(db, game, "auto")
    send_all(db, game)
    own = own_states(game)
    due = game.due_at
    monkeypatch.setattr(clock, "now", lambda: due - timedelta(seconds=1))
    settle(db, game)
    assert not game.is_run

    set_clock(monkeypatch, "2027-01-17T08:00:00+00:00")
    settle(db, game)

    assert (game.week, game.run_at, game.ran_by_itself) == (2, due, True)
    assert own_states(game) == own
    undo_run(db, game, 2)
    settle(db, game)
    assert (game.waiting, game.is_run) == (Waiting.FOR_THE_PRESS, False)


def test_a_run_undone_before_the_due_time_still_runs_at_it(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00")
    choose_when_run(db, game, "auto")
    send_all(db, game)
    run_week(db, game, 2)
    undo_run(db, game, 2)
    set_clock(monkeypatch, "2027-01-14T17:00:00+00:00")
    settle(db, game)
    assert game.is_run


def test_the_missing_plan_rule_counts_only_after_the_due_time(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_when_missing(db, game, "idle")
    with pytest.raises(PlansMissing) as problem:
        run_week(db, game, 2)
    assert problem.value.suggested == "idle"
    choose_due_time(db, game, THURSDAY, "17:00")
    with pytest.raises(PlansMissing):
        run_week(db, game, 2)

    set_clock(monkeypatch, "2027-01-14T17:00:00+00:00")
    settle(db, game)
    assert (game.waiting, game.is_run) == (Waiting.FOR_THE_PRESS, False)
    run_week(db, game, 2)

    assert {plant.plan_for(2).filled_in for plant in game.plants} == {"idle"}


def test_switching_to_by_itself_after_the_due_time_does_not_run_this_week(
    db, monkeypatch
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00")
    send_all(db, game)
    set_clock(monkeypatch, "2027-01-15T17:00:00+00:00")
    choose_when_run(db, game, "auto")
    settle(db, game)
    assert not game.is_run


def test_a_failed_run_at_the_due_time_waits_for_the_teacher(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, THURSDAY, "17:00")
    choose_when_run(db, game, "auto")
    send_all(db, game)
    set_clock(monkeypatch, "2027-01-15T17:00:00+00:00")
    before = every_row()

    with monkeypatch.context() as broken:
        broken.setattr(Simulation, "process_week", lambda *_: 1 / 0)
        settle(db, game)
        assert (game.waiting, game.is_run) == (Waiting.FAILED, False)
        after = every_row()
        assert (after["plants"], after["plans"]) == (before["plants"], before["plans"])
        with pytest.raises(RunFailed):
            run_week(db, game, 2)

    run_week(db, game, 2)
    assert all(waiting_results(game))


def test_running_by_itself_needs_a_due_time(db) -> None:
    game = a_class(db, 1)
    before = every_row()
    with pytest.raises(FieldProblem, match="when plans are due") as problem:
        choose_when_run(db, game, "auto")
    assert problem.value.field == "when_run"
    assert every_row() == before

    choose_due_time(db, game, THURSDAY, "17:00")
    choose_when_run(db, game, "auto")
    before = every_row()
    with pytest.raises(FieldProblem, match="by themselves"):
        remove_due_time(db, game)
    assert every_row() == before
    choose_when_run(db, game, "press")
    remove_due_time(db, game)
    assert (game.due_at, game.due_weekday, game.due_time) == (None, None, None)


def test_a_choice_that_is_not_offered_is_refused(db) -> None:
    game = a_class(db, 1)
    assert (game.names_shown, game.when_missing, game.when_run, game.due_at) == (
        "company",
        "ask",
        "press",
        None,
    )
    before = every_row()
    for field, refused in [
        ("names_shown", lambda: choose_names_shown(db, game, "all")),
        ("when_missing", lambda: choose_when_missing(db, game, "")),
        ("when_run", lambda: choose_when_run(db, game, "never")),
        ("due", lambda: choose_due_time(db, game, 7, "17:00")),
        ("due", lambda: choose_due_time(db, game, 3, "25:00")),
        ("due", lambda: choose_due_time(db, game, 3, "17:00", "../etc/passwd")),
    ]:
        with pytest.raises(FieldProblem) as problem:
            refused()
        assert problem.value.field == field
    assert every_row() == before


@pytest.mark.parametrize("page", ["teacher", "student"])
def test_any_page_of_the_class_settles_the_due_time(client, monkeypatch, page) -> None:
    with get_db_context() as db:
        game = a_class(db, 1)
        choose_due_time(db, game, THURSDAY, "17:00")
        choose_when_run(db, game, "auto")
        send_all(db, game)
        due, teacher = game.due_at, f"/t/{game.teacher_key}"
        [student] = student_links(client, teacher)
        assert not game.is_run
        monkeypatch.setattr(clock, "now", lambda: due)

        address = teacher if page == "teacher" else student
        assert client.get(address).status_code == 200

        db.expire_all()
        assert game.is_run


@pytest.mark.parametrize("change", ["new", "removed"])
def test_a_changed_due_time_starts_the_wait_afresh(db, monkeypatch, change) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00")
    set_clock(monkeypatch, "2027-01-15T10:00:00+00:00")
    settle(db, game)
    assert game.waiting == Waiting.FOR_THE_PRESS

    if change == "new":
        choose_due_time(db, game, THURSDAY, "18:00")
    else:
        remove_due_time(db, game)

    assert game.waiting is None


def test_a_rule_changed_after_the_due_time_does_not_reach_back(db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    waits, ran = a_class(db, 1), a_class(db, 1)
    for game in (waits, ran):
        choose_due_time(db, game, THURSDAY, "17:00")
        choose_when_run(db, game, "auto")
    send_all(db, ran)
    due = ran.due_at
    set_clock(monkeypatch, "2027-01-15T10:00:00+00:00")

    choose_when_missing(db, waits, "repeat")
    choose_due_time(db, ran, THURSDAY, "18:00")

    assert (waits.waiting, waits.is_run) == (Waiting.PLANS_MISSING, False)
    assert (ran.run_at, ran.ran_by_itself) == (due, True)


def test_a_due_time_at_this_very_moment_means_next_week(db, monkeypatch) -> None:
    set_clock(monkeypatch, "2027-01-14T17:00:00+00:00")
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00")
    assert game.due_at.isoformat() == "2027-01-21T17:00:00+00:00"


def test_a_visit_that_read_too_early_does_not_run_a_waiting_week(
    db, monkeypatch
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, THURSDAY, "17:00")
    choose_when_run(db, game, "auto")
    set_clock(monkeypatch, "2027-01-15T10:00:00+00:00")
    assert (game.waiting, game.week, game.is_run) == (None, 2, False)
    with get_db_context() as other_db:
        first = find_class(other_db, game.teacher_key)
        settle(other_db, first)
        send_plan(other_db, first.plants[0], 2, typed_plan(2))

    settle(db, game)

    assert (game.waiting, game.is_run) == (Waiting.PLANS_MISSING, False)
