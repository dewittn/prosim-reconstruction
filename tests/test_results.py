import pytest

from tests.rounds import a_class, choose_for_missing, now_in, play_weeks, send_all
from tests.saved_games import use_new_database
from web.database.session import get_db_context
from web.games.models import FillIn
from web.games.results import Result, notes, week_results
from web.games.running import run_week
from web.games.standings import Standing


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def a_result(number: int, place: int, efficiency: float, **changes: object) -> Result:
    movement = changes.pop("movement", 0)
    facts = {"truck_fill": None, "fines": 0.0, "spent": 1.0, "nobody_trained": False}
    standing = Standing(place, number, f"Company {number}", efficiency, movement)
    return Result(standing=standing, **{**facts, **changes})


def said(results: list[Result]) -> dict[int, str]:
    return {note.number: note.text for note in notes(results)}


def test_the_results_of_a_truck_week_come_from_the_reports(db) -> None:
    game = a_class(db, 3)
    play_weeks(db, game, 2)
    send_all(db, game, but=(3,))
    run_week(db, game, 4, choose_for_missing(game, FillIn.IDLE))

    results = {each.standing.number: each for each in week_results(now_in(game))}
    for plant in game.plants:
        report = plant.next_company.reports[-1]
        orders = [
            each
            for each in plant.next_company.demand.forecasts
            if each.shipping_week == 4
        ]
        left_behind = sum(
            each.carryover
            for each in plant.next_company.demand.forecasts
            if each.shipping_week == 8
        )
        ordered = sum(each.actual_demand + each.carryover for each in orders)
        result = results[plant.number]
        assert result.truck_fill == pytest.approx((1 - left_behind / ordered) * 100)
        assert result.spent == report.weekly_costs.total_costs
        assert result.fines == (
            report.weekly_costs.x_costs.demand_penalty
            + report.weekly_costs.y_costs.demand_penalty
            + report.weekly_costs.z_costs.demand_penalty
        )
        assert (result.fines > 0) == (left_behind > 0)
        assert not result.nobody_trained


def test_the_training_of_week_1_does_not_count(db) -> None:
    game = a_class(db, 2)
    send_all(db, game, but=(2,))
    run_week(db, game, 2, choose_for_missing(game, FillIn.IDLE))
    results = {each.standing.number: each for each in week_results(now_in(game))}
    assert (results[1].nobody_trained, results[2].nobody_trained) == (False, True)
    assert results[1].truck_fill is None


def test_notes_say_what_happened() -> None:
    full = {"truck_fill": 100.0}
    short = {"truck_fill": 55.9, "fines": 19525.0, "nobody_trained": True}
    results = [
        a_result(2, 1, 70.0, movement=2, **full),
        a_result(1, 2, 67.7, movement=-1, **short),
        a_result(3, 3, 60.0, movement=-1, **full),
    ]
    assert said(results) == {
        2: "The truck left full. Up 2 places, the biggest climb."
        " In front by 2.3 points.",
        1: "The truck left 55% full, with $19,525 in fines."
        " Nobody has been trained since week 1. Down 1 place, the biggest drop.",
        3: "The truck left full. Down 1 place, the biggest drop.",
    }


def test_level_companies_share_the_lead() -> None:
    level = [a_result(1, 1, 50.0), a_result(2, 1, 50.0)]
    assert said(level) == {}
    assert said([*level, a_result(3, 3, 40.0)]) == {
        1: "Level in first place.",
        2: "Level in first place.",
    }


def test_a_big_class_gets_notes_on_the_three_weakest_trucks() -> None:
    results = [
        a_result(
            number, number, 90.0 - number, truck_fill=float(number * 10), fines=5.0
        )
        for number in range(1, 10)
    ]
    assert set(said(results)) == {1, 2, 3}
    assert "10% full" in said(results)[1]
