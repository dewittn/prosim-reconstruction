from datetime import timedelta

import pytest

from tests.rounds import (
    a_class,
    choose_for_missing,
    counted,
    how_far,
    play_weeks,
    send_all,
    set_clock,
)
from tests.saved_games import a_plan, every_row, use_new_database
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games import clock
from web.games.links import record_visit
from web.games.plans import (
    Progress,
    last_plan,
    mark_of,
    never_sent_work,
    plants_missing,
)
from web.games.problems import (
    GameOver,
    PlanAlreadySent,
    PlanChangedElsewhere,
    PlanNotSent,
    PlanProblem,
    WeekAlreadyRun,
    WeekBeingRun,
    WeekNotOpen,
)
from web.games.running import run_week, send_results, undo_run
from web.games.sending import save_work, send_plan, take_back
from web.games.solo import play_week, start_solo


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def test_sending_does_not_run_the_week(db) -> None:
    game = a_class(db, 2)
    send_all(db, game)

    assert plants_missing(game) == []
    assert (game.week, game.is_run) == (2, False)
    assert all(len(plant.company.reports) == 1 for plant in game.plants)


def test_send_take_back_and_send_again_leaves_the_latest_plan(db) -> None:
    plant = a_class(db, 2).plants[0]

    send_plan(db, plant, 2, typed_plan(2, quality_budget="100"))
    assert how_far(plant) == Progress.SENT
    take_back(db, plant, 2)
    assert how_far(plant) == Progress.STARTED
    assert plant.plans[0].decisions is None
    assert plant.plans[0].work["quality_budget"] == "100"
    assert plants_missing(plant.game) == plant.game.plants
    send_plan(db, plant, 2, typed_plan(2, quality_budget="200"))

    assert [plan.week for plan in plant.plans] == [2]
    assert counted(plant, 2).quality_budget == 200
    assert len(every_row()["plans"]) == 1


def test_a_second_press_changes_nothing(db) -> None:
    plant = a_class(db, 1).plants[0]
    with pytest.raises(PlanNotSent, match="Nothing was changed"):
        take_back(db, plant, 2)
    send_plan(db, plant, 2, typed_plan(2))
    before = every_row()

    with pytest.raises(PlanAlreadySent, match="Take it back"):
        send_plan(db, plant, 2, typed_plan(2, quality_budget="1"))
    with pytest.raises(PlanAlreadySent):
        save_work(db, plant, 2, typed_plan(2, quality_budget="1"))

    assert every_row() == before


def test_work_is_kept_as_it_was_typed(db) -> None:
    plant = a_class(db, 1).plants[0]
    typed = {"quality_budget": "7e", "m1_hours": "", "m9_operator": "\u0663"}

    save_work(db, plant, 2, {**typed, "company_id": "2", "week": "2"})

    db.expire_all()
    assert plant.plans[0].work == typed
    assert how_far(plant) == Progress.STARTED
    with pytest.raises(PlanProblem):
        send_plan(db, plant, 2, typed)
    assert plant.plans[0].work == typed
    with pytest.raises(PlanProblem, match="at most 100"):
        save_work(db, plant, 2, {"m1_hours": "4" * 101})


def test_a_plan_with_mistakes_is_kept_but_not_sent(db) -> None:
    plant = a_class(db, 1).plants[0]
    for changes, message in [
        ({"m3_hours": "61"}, "m3_hours: Enter 0, or 20 to 60"),
        ({"quality_budget": "1e300"}, "quality_budget: Enter 1000000000 or less"),
        ({"quality_budget": "lots"}, "quality_budget: Enter a number"),
    ]:
        with pytest.raises(PlanProblem, match=message):
            send_plan(db, plant, 2, typed_plan(2, **changes))
        db.expire_all()
        [plan] = plant.plans
        assert (plan.decisions, plan.sent_at) == (None, None)
        assert changes.items() <= plan.work.items()
        assert how_far(plant) == Progress.STARTED


@pytest.mark.parametrize("week", [-(10**30), 0, 1, 3, 10**30])
def test_only_the_open_week_takes_plans(db, week) -> None:
    plant = a_class(db, 1).plants[0]
    before = every_row()
    expected = WeekAlreadyRun if week < 2 else WeekNotOpen
    for act in [
        lambda: save_work(db, plant, week, {}),
        lambda: send_plan(db, plant, week, typed_plan(2)),
        lambda: take_back(db, plant, week),
    ]:
        with pytest.raises(expected):
            act()
    assert every_row() == before


def test_a_run_week_takes_no_changes_until_it_is_undone(db) -> None:
    game = a_class(db, 2)
    plant = game.plants[0]
    send_all(db, game)
    run_week(db, game, 2)
    before = every_row()
    for act in [
        lambda: save_work(db, plant, 2, {}),
        lambda: send_plan(db, plant, 2, typed_plan(2)),
        lambda: take_back(db, plant, 2),
    ]:
        with pytest.raises(WeekBeingRun):
            act()
    assert every_row() == before

    undo_run(db, game, 2)
    take_back(db, plant, 2)
    assert plants_missing(game) == [plant]


def test_nothing_can_be_sent_after_the_last_week(db) -> None:
    game = a_class(db, 1)
    game.weeks = 2
    db.commit()
    play_weeks(db, game, 1)
    assert game.is_over
    with pytest.raises(GameOver):
        send_plan(db, game.plants[0], 3, typed_plan(3))
    with pytest.raises(WeekAlreadyRun):
        send_plan(db, game.plants[0], 2, typed_plan(2))


def test_unsent_work_survives_a_filled_in_plan(db) -> None:
    game = a_class(db, 2)
    started, _ = game.plants
    typed = typed_plan(2, quality_budget="4321")
    save_work(db, started, 2, typed)
    kept = dict(started.plans[0].work)
    send_all(db, game, but=(1,))

    run_week(db, game, 2, choose_for_missing(game))
    assert counted(started, 2).quality_budget == 750
    assert never_sent_work(started) is None
    assert last_plan(started) is None
    send_results(db, game, 2)

    assert started.plans[0].work == kept
    assert never_sent_work(started) == kept
    assert never_sent_work(game.plants[1]) is None
    assert last_plan(started).quality_budget == 750
    assert how_far(started) == Progress.NOT_OPENED


def test_how_far_a_student_got_starts_again_each_week(db, monkeypatch) -> None:
    start = set_clock(monkeypatch, "2027-01-11T14:00:00+00:00")
    game = a_class(db, 2)
    ana, _ = game.plants
    assert how_far(ana) == Progress.NOT_OPENED
    monkeypatch.setattr(clock, "now", lambda: start + timedelta(hours=1))
    record_visit(db, ana)
    assert how_far(ana) == Progress.OPENED
    monkeypatch.setattr(clock, "now", lambda: start + timedelta(hours=2))

    play_weeks(db, game, 1)

    assert how_far(ana) == Progress.NOT_OPENED
    save_work(db, ana, 3, {})
    assert how_far(ana) == Progress.STARTED


def test_a_solo_plan_can_be_saved_before_it_is_played(db) -> None:
    player = start_solo(db, "Harbor Works", 8, ["balanced"])
    save_work(db, player, 2, {"quality_budget": "12"})

    play_week(db, player, a_plan(2))

    assert [plan.week for plan in player.plans] == [2]
    assert counted(player, 2).quality_budget == 750
    with pytest.raises(WeekAlreadyRun):
        save_work(db, player, 2, {})


@pytest.mark.parametrize("act", [save_work, send_plan])
def test_older_work_never_covers_newer_work(db, act) -> None:
    plant = a_class(db, 1).plants[0]
    old, new = (typed_plan(2, quality_budget=budget) for budget in ["100", "200"])
    save_work(db, plant, 2, old, based_on="0")
    seen_by_both = mark_of(plant.plans[0])
    save_work(db, plant, 2, new, based_on=seen_by_both)
    before = every_row()

    for late in ["", "0", seen_by_both]:
        with pytest.raises(PlanChangedElsewhere, match="Nothing was saved"):
            act(db, plant, 2, old, based_on=late)
    assert every_row() == before

    save_work(db, plant, 2, new, based_on=seen_by_both)
    act(db, plant, 2, old, based_on=mark_of(plant.plans[0]))
    assert plant.plans[0].work["quality_budget"] == "100"


def test_a_save_held_up_on_the_way_never_covers_an_older_choice_made_again(db) -> None:
    plant = a_class(db, 1).plants[0]
    first, second = (typed_plan(2, quality_budget=each) for each in ["100", "200"])
    save_work(db, plant, 2, first, based_on="0")
    held_up = mark_of(plant.plans[0])
    save_work(db, plant, 2, second, based_on=held_up)
    save_work(db, plant, 2, first, based_on=mark_of(plant.plans[0]))

    with pytest.raises(PlanChangedElsewhere):
        save_work(db, plant, 2, second, based_on=held_up)
    assert plant.plans[0].work["quality_budget"] == "100"
