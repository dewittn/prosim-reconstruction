import pytest

from tests.rounds import a_class, play_weeks, send_all
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.models import Plant, View

SCRIPT = {"X-From-Script": "1"}


@pytest.fixture
def plant(client):
    with get_db_context() as db:
        game = a_class(db, 2, View.FLOOR)
        play_weeks(db, game, 1)
        yield game.plants[0]


def ask(client, address: str, **headers: str) -> str:
    answer = client.get(address, headers=headers)
    return answer.headers.get("location") or answer.text


def act(client, plant: Plant, do: str) -> str:
    form = {**typed_plan(3), "do": do, "view": "floor"}
    answer = client.post(f"/s/{plant.key}/plan", data=form)
    assert answer.status_code == 303
    return answer.headers["location"]


def test_only_a_person_opening_the_plan_is_taken_to_the_week(client, plant) -> None:
    home = f"/s/{plant.key}"
    assert ask(client, home) == f"{home}/weeks/2/watch"
    for address in [home, f"{home}?view=floor", f"{home}?worker=3"]:
        assert 'data-tab="floor"' in ask(client, address, **SCRIPT)
    assert 'data-tab="floor"' in ask(client, f"{home}?stay=1")
    assert ask(client, home) == f"{home}/weeks/2/watch"


@pytest.mark.parametrize("address", ["", "?view=floor", "?stay=1"])
def test_a_save_is_answered_with_the_plan(client, plant, address) -> None:
    home = f"/s/{plant.key}"
    assert "data-saved" not in ask(client, f"{home}{address}", **SCRIPT)
    for headers in [SCRIPT, {}]:
        assert "data-saved" in ask(client, act(client, plant, "save"), **headers)


def test_a_sent_plan_is_taken_back_without_a_playback(client, plant) -> None:
    assert "data-locked" in ask(client, act(client, plant, "send"))
    assert "data-locked" in ask(client, f"/s/{plant.key}")
    assert "data-saved" in ask(client, act(client, plant, "take back"))


def test_a_classmates_plan_leaves_a_sent_plan_on_screen(client, plant) -> None:
    act(client, plant, "send")
    before = ask(client, f"/s/{plant.key}/news?week=3")
    with get_db_context() as db:
        send_all(db, db.merge(plant.game), but=(1,))
    assert ask(client, f"/s/{plant.key}/news?week=3") != before
    assert "data-locked" in ask(client, f"/s/{plant.key}", **SCRIPT)


def test_the_way_to_the_plan_from_the_latest_report_never_plays(client, plant) -> None:
    home = f"/s/{plant.key}"
    assert f'href="{home}?stay=1"' in ask(client, f"{home}/reports/2")
    assert f'href="{home}?stay=1"' in ask(client, f"{home}/weeks/2/watch")
    assert "?stay=1" not in ask(client, f"{home}/reports/1")
