import re

import pytest

from tests.rounds import a_class, play_weeks
from tests.site import words
from web import report_view
from web.database.session import get_db_context
from web.games.models import Plant, View


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def set_efficiencies(plant: Plant, *latest: float) -> None:
    company = plant.company
    for report, efficiency in zip(company.reports[-len(latest) :], latest, strict=True):
        report.cumulative_performance.percent_efficiency = efficiency
    plant.company = company


@pytest.mark.parametrize("written", [None, "a place"])
def test_a_report_tells_which_way_the_company_moved(
    client, db, monkeypatch, written
) -> None:
    if written:
        monkeypatch.setattr(report_view, "nth", lambda _: written)
    game = a_class(db, 2, View.FLOOR)
    play_weeks(db, game, 2)
    for plant, scores in zip(game.plants, [(50, 80), (60, 70)], strict=True):
        set_efficiencies(plant, *scores)
    db.commit()
    for plant, moved in zip(game.plants, ["2nd to 1st", "1st to 2nd"], strict=True):
        page = words(client.get(f"/s/{plant.key}/reports/3").text)
        told = f"{written} to {written}" if written else moved
        assert f"You moved from {told}." in page


def test_only_a_week_with_weeks_to_come_promises_a_next_truck(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    play_weeks(db, plant.game, 3)
    address = f"/s/{plant.key}/reports/4"
    promise, last = "is owed on the next truck.", "There is no next truck."
    page = words(client.get(address).text)
    assert promise in page and last not in page
    plant.game.weeks = 4
    db.commit()
    page = words(client.get(address).text)
    assert last in page and promise not in page


def test_the_report_draws_the_truck_as_it_was_loaded(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    play_weeks(db, plant.game, 3)
    page = client.get(f"/s/{plant.key}/reports/4").text
    report = plant.company.get_report(4)
    loads = [
        report.inventory.get_products(product).demand_this_week
        / report.get_demand(product).total_demand
        for product in ["X", "Y", "Z"]
    ]
    [strip] = re.findall(r'data-strip="([^"]*)"', page)
    assert [float(each) for each in strip.split(",")] == pytest.approx(loads)
    assert len(set(loads)) == 3


def test_each_truck_stands_at_its_efficiency_on_the_road(client, db) -> None:
    game = a_class(db, 3, View.FLOOR)
    play_weeks(db, game, 1)
    for plant, score in zip(game.plants, [90, 65, 40], strict=True):
        set_efficiencies(plant, score)
    db.commit()
    page = client.get(f"/s/{game.plants[0].key}/standings").text
    trucks = re.findall(r"<canvas data-truck[^>]*left: ([\d.]+)%", page)
    assert [float(each) for each in trucks] == [100, 50, 0]
