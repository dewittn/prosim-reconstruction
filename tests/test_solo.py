from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy.exc import IntegrityError

from prosim.engine.ai_player import create_ai_player
from tests.saved_games import a_plan, every_row, use_new_database
from web.database.session import get_db_context
from web.games.classes import start_class
from web.games.links import find_plant
from web.games.models import Plan
from web.games.problems import (
    FieldProblem,
    GameOver,
    PlanProblem,
    WeekAlreadyRun,
    WeekNotOpen,
)
from web.games.solo import play_week, start_solo

ALL_RIVALS = ["conservative", "balanced", "aggressive"]


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def test_a_solo_game_starts_after_week_1(db) -> None:
    player = start_solo(db, " Harbor  Works ", 8, ["aggressive", "balanced"])
    game = player.game

    assert (game.kind, game.weeks, game.week) == ("solo", 8, 2)
    assert game.teacher_key is None
    assert [
        (plant.number, plant.shown_name, plant.rival_style, plant.key is None)
        for plant in game.plants
    ] == [
        (1, "Harbor Works", None, False),
        (2, "Overtime Inc.", "aggressive", True),
        (3, "Midway Mfg.", "balanced", True),
    ]
    assert [plant.company.name for plant in game.plants] == [
        plant.shown_name for plant in game.plants
    ]


@pytest.mark.parametrize(
    ("name", "weeks", "rivals", "field"),
    [
        ("", 8, ["balanced"], "company_name"),
        ("x" * 41, 8, ["balanced"], "company_name"),
        ("midway mfg.", 8, ["balanced"], "company_name"),
        ("Harbor", 12, ["balanced"], "weeks"),
        ("Harbor", 8, [], "rivals"),
        ("Harbor", 8, ["balanced", "balanced"], "rivals"),
        ("Harbor", 8, ["unknown"], "rivals"),
    ],
)
def test_mistakes_in_a_new_solo_game_are_explained(
    db, name, weeks, rivals, field
) -> None:
    with pytest.raises(FieldProblem) as problem:
        start_solo(db, name, weeks, rivals)
    assert problem.value.field == field
    assert not any(every_row().values())


@pytest.mark.parametrize("weeks", [8, 16])
def test_a_solo_game_plays_to_its_last_week_and_stops(db, weeks) -> None:
    key = start_solo(db, "Harbor Works", weeks, ALL_RIVALS).key

    for week in range(2, weeks + 1):
        with get_db_context() as own_db:
            player = find_plant(own_db, key)
            assert player.game.week == week
            assert not player.game.is_over
            report = play_week(own_db, player, a_plan(week))
            assert (report.week, report.company_id) == (week, 1)

    with get_db_context() as own_db:
        player = find_plant(own_db, key)
        assert player.game.is_over
        for plant in player.game.plants:
            assert [plan.week for plan in plant.plans] == list(range(2, weeks + 1))
            assert {plan.decisions.company_id for plan in plant.plans} == {plant.number}
            assert [report.week for report in plant.company.reports] == list(
                range(1, weeks + 1)
            )
        before = every_row()
        with pytest.raises(GameOver, match=f"ended after week {weeks}"):
            play_week(own_db, player, a_plan(weeks + 1))
        with pytest.raises(WeekAlreadyRun):
            play_week(own_db, player, a_plan(weeks))
        assert every_row() == before


def test_everyone_in_a_solo_game_sees_the_same_orders(db) -> None:
    player = start_solo(db, "Harbor Works", 16, ALL_RIVALS)

    for week in range(2, 17):
        play_week(db, player, a_plan(week))
        schedules = {
            tuple(
                (
                    order.product_type,
                    order.shipping_week,
                    round(order.estimated_demand, 6),
                    round(order.actual_demand or 0, 6),
                )
                for order in plant.company.demand.forecasts
            )
            for plant in player.game.plants
        }
        assert len(schedules) == 1
        assert schedules != {()}


def test_rivals_know_the_last_week(db) -> None:
    player = start_solo(db, "Harbor Works", 8, ALL_RIVALS)
    rivals = player.game.plants[1:]
    differs_in_a_longer_game = False

    for week in range(2, 9):
        before = [rival.company for rival in rivals]
        play_week(db, player, a_plan(week))
        for rival, company in zip(rivals, before, strict=True):
            planned = {
                last_week: create_ai_player(
                    rival.rival_style, company, last_week
                ).generate_decisions(week)
                for last_week in (8, 16)
            }
            assert rival.plans[-1].decisions == planned[8]
            differs_in_a_longer_game |= planned[8] != planned[16]

    assert differs_in_a_longer_game


def test_a_plant_has_one_plan_a_week(db) -> None:
    player = start_solo(db, "Harbor Works", 8, ["balanced"])
    play_week(db, player, a_plan(2))
    player.plans.append(Plan(week=2, decisions_json="{}"))
    with pytest.raises(IntegrityError, match="plans.plant_id, plans.week"):
        db.commit()
    db.rollback()


def test_a_week_that_fails_for_one_rival_changes_nothing(db) -> None:
    player = start_solo(db, "Harbor Works", 8, ALL_RIVALS)
    play_week(db, player, a_plan(2))
    last_rival = player.game.plants[-1]
    last_rival.rival_style = "unknown"
    db.commit()
    before = every_row()

    with pytest.raises(ValueError, match="unknown"):
        play_week(db, player, a_plan(3))

    assert every_row() == before
    last_rival.rival_style = "aggressive"
    db.commit()
    assert play_week(db, player, a_plan(3)).week == 3


def test_a_week_sent_again_changes_nothing(db) -> None:
    player = start_solo(db, "Harbor Works", 8, ALL_RIVALS)
    play_week(db, player, a_plan(2))
    before = every_row()

    with pytest.raises(WeekAlreadyRun, match="Week 2 has already been run"):
        play_week(db, player, a_plan(2, quality_budget=0))

    assert every_row() == before


def test_two_plans_sent_at_once_run_one_week(db) -> None:
    key = start_solo(db, "Harbor Works", 8, ALL_RIVALS).key
    together = Barrier(2)

    def send(quality_budget: int) -> float | None:
        with get_db_context() as own_db:
            player = find_plant(own_db, key)
            assert player.game.week == 2
            assert len(player.company.reports) == 1
            together.wait()
            try:
                play_week(own_db, player, a_plan(2, quality_budget=quality_budget))
            except WeekAlreadyRun:
                return None
            return quality_budget

    with ThreadPoolExecutor() as pool:
        sent = [each for each in pool.map(send, [700, 800]) if each is not None]

    db.expire_all()
    player = find_plant(db, key)
    assert player.game.week == 3
    assert [plan.decisions.quality_budget for plan in player.plans] == sent
    assert len(sent) == 1
    assert all(len(plant.company.reports) == 2 for plant in player.game.plants)
    assert len(every_row()["plans"]) == 4


@pytest.mark.parametrize("week", [3, 9, 10**30])
def test_a_week_that_is_not_open_is_refused(db, week) -> None:
    player = start_solo(db, "Harbor Works", 8, ["balanced"])
    before = every_row()
    with pytest.raises(WeekNotOpen, match="Send a plan for week 2"):
        play_week(db, player, a_plan(week))
    assert every_row() == before


def test_a_plan_with_mistakes_is_explained(db) -> None:
    player = start_solo(db, "Harbor Works", 8, ["balanced"])
    plan = a_plan(2)
    plan.machine_decisions[2].scheduled_hours = 61
    plan.machine_decisions[7].scheduled_hours = 7
    before = every_row()

    with pytest.raises(PlanProblem) as problem:
        play_week(db, player, plan)

    assert len(problem.value.mistakes) == 2
    assert "60 is the most hours for one machine" in str(problem.value)
    assert "20 is the least" in str(problem.value)
    assert every_row() == before


def test_a_plan_is_always_for_the_plant_that_sent_it(db) -> None:
    player = start_solo(db, "Harbor Works", 8, ["balanced"])
    play_week(db, player, a_plan(2, company_id=2))
    assert player.plans[0].decisions.company_id == 1


def test_a_class_never_runs_the_way_a_solo_game_does(db) -> None:
    game = start_class(db, "Class", "Ana")
    before = every_row()
    with pytest.raises(ValueError, match="Only a solo game"):
        play_week(db, game.plants[0], a_plan(2))
    assert every_row() == before
