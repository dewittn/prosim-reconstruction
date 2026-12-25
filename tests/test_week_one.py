import json
import re

import pytest
from sqlalchemy import select

from prosim.config.schema import get_default_config
from prosim.models.opening import opening_plan, opening_report
from tests.saved_games import every_row
from tests.site import (
    new_class,
    new_solo_with_offer,
    student_links,
    typed_plan,
    words,
)
from tests.visits import PARTS, PRACTICE
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import Game
from web.games.plan_form import values_from_plan
from web.games.solo import play_again, start_solo
from web.games.walkthrough import offer_walkthrough, walkthrough_of
from web.games.week_one import starting_sheet

STAGES = ["offered", "planning", "partway", "sent", "watched"]
FINISHED = "Start week 2"


def week_1_plan(**changes: str) -> dict[str, str]:
    plan = opening_plan(opening_report(1), get_default_config())
    return {**starting_sheet(), **values_from_plan(plan), **changes}


def save(client, home: str, saves: int = 0, **changes: str):
    form = {**week_1_plan(**changes), "do": "save", "based_on": str(saves)}
    return client.post(f"{home}/plan", data=form)


def send(client, home: str, saves: int | str = 0, **changes: str):
    form = {**week_1_plan(**changes), "do": "send", "based_on": str(saves)}
    return client.post(f"{home}/plan", data=form)


def bring_to(client, plant: str, stage: str) -> None:
    home, step = f"{plant}/week-1", STAGES.index(stage)
    if step >= 1:
        client.post(home, data={"do": "start"})
    if step == 2:
        save(client, home, m9_operator="0")
    if step >= 3:
        saves = client.get(f"{home}/news").json()["saves"]
        assert send(client, home, saves).status_code == 303
    if step >= 4:
        client.post(f"{home}/watched")


def stored(plant: str) -> dict:
    with get_db_context() as db:
        find_plant(db, plant.removeprefix("/s/")).last_visit = None
        db.commit()
    return every_row()


def value_on(page: str, field: str) -> str:
    [found] = re.findall(rf'name="{field}"[^>]*value="([^"]*)"', page)
    return found


def test_a_new_solo_game_offers_to_show_the_player_around(client) -> None:
    plant = new_solo_with_offer(client)
    for _ in range(2):
        page = client.get(plant).text
        assert "Show me around" in page
        assert "Go to week 2" in page
        assert "about five minutes" in page
        assert "tour needs JavaScript" in page
    client.post(f"{plant}/view", data={"view": "classic"})
    assert "Show me around" in client.get(plant).text


def test_week_1_opens_where_it_was_left(client) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    assert client.get(home).headers["location"] == plant

    bring_to(client, plant, "planning")
    assert client.get(plant).headers["location"] == home
    assert "Show me around" in client.get(plant, params={"offer": "1"}).text
    assert client.get(f"{home}/report").headers["location"] == home
    page = save(client, home, raw_materials_regular="123", shown="place").text
    assert value_on(page, "based_on") == "1"
    page = client.get(home).text
    assert value_on(page, "raw_materials_regular") == "123"
    assert value_on(page, "shown") == "place"

    send(client, home, saves=1)
    assert client.get(home).headers["location"] == f"{home}/watch"
    client.post(f"{home}/watched")
    assert client.get(home).headers["location"] == f"{home}/report"
    assert FINISHED in client.get(f"{home}/report").text


@pytest.mark.parametrize("stage", STAGES)
def test_a_game_is_the_same_however_week_1_was_left(client, stage) -> None:
    plant = new_solo_with_offer(client)
    with get_db_context() as db:
        find_plant(db, plant.removeprefix("/s/")).walkthrough_json = None
        db.commit()
    never_offered = stored(plant)
    with get_db_context() as db:
        offer_walkthrough(find_plant(db, plant.removeprefix("/s/")))
        db.commit()

    bring_to(client, plant, stage)
    client.post(f"{plant}/week-1/workers", data={"worker": "9", "note": "Slow"})
    assert stored(plant) != never_offered
    left = client.post(f"{plant}/week-1", data={"do": "leave"})
    assert left.headers["location"] == plant
    assert stored(plant) == never_offered
    page = client.get(plant)
    assert page.status_code == 200
    assert "week-1" not in page.text
    assert client.get(f"{plant}/week-1").headers["location"] == plant


def test_only_the_walkthrough_changes_while_week_1_is_played(client) -> None:
    plant = new_solo_with_offer(client)

    def without_the_walkthrough() -> dict:
        with get_db_context() as db:
            row = find_plant(db, plant.removeprefix("/s/"))
            kept, row.walkthrough_json = row.walkthrough_json, None
            db.commit()
            rows = stored(plant)
            row.walkthrough_json = kept
            db.commit()
        return rows

    before = without_the_walkthrough()
    for stage in STAGES[1:]:
        bring_to(client, plant, stage)
        assert without_the_walkthrough() == before


def test_only_the_plan_of_week_1_is_run(client) -> None:
    home = f"{new_solo_with_offer(client)}/week-1"
    client.post(home, data={"do": "start"})
    for saves, change in enumerate(
        [
            {"raw_materials_regular": "9999"},
            {"m9_operator": "10"},
            {"m1_training": "1"},
            {"m4_hours": "lots"},
            {"quality_budget": ""},
        ]
    ):
        answer = send(client, home, saves, **change)
        assert answer.status_code == 200
        assert "Week 1 wasn&#39;t run" in answer.text
        assert client.get(home).status_code == 200
    assert send(client, home, 5).headers["location"] == f"{home}/watch"


def test_the_plan_can_be_written_another_way(client) -> None:
    assert send(client, "/week-1", raw_materials_regular="10000.0").status_code == 303


def test_another_window_cant_overwrite_week_1(client) -> None:
    home = f"{new_solo_with_offer(client)}/week-1"
    client.post(home, data={"do": "start"})
    save(client, home, m1_hours="41")
    page = save(client, home, m1_hours="42").text
    assert "data-waits" in page
    assert value_on(page, "m1_hours") == "42"
    assert value_on(client.get(home).text, "m1_hours") == "41"
    assert "See the newer plan" in page

    send(client, home, saves=1)
    late = save(client, home, 2, m1_hours="43").text
    assert "data-closed" in late


def test_a_plan_for_week_2_ends_the_walkthrough(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "planning")
    client.post(f"{plant}/plan", data={**typed_plan(2), "do": "save"})
    assert client.get(f"{plant}/week-1").headers["location"] == plant
    assert client.get(plant).status_code == 200


def test_play_again_and_rivals_are_never_offered_it(client) -> None:
    plant = new_solo_with_offer(client)
    with get_db_context() as db:
        player = find_plant(db, plant.removeprefix("/s/"))
        player.game.week = player.game.weeks + 1
        db.commit()
        again = play_again(db, player, "one press")
        assert [each.walkthrough_json for each in again.game.plants] == [None] * 2
        plain = start_solo(db, "Harbor", 8, ["balanced"])
        assert plain.walkthrough_json is None
        offers = [
            each.walkthrough_json is not None
            for each in db.scalars(select(Game)).first().plants
        ]
        assert offers == [True, False]


def test_a_class_never_meets_lou(client) -> None:
    ana, ben, _ = student_links(client, new_class(client))
    client.post(ana, data={"company_name": "Acme"})
    before = every_row()
    for plant in (ana, ben):
        for part in ["", *(f"/{part}" for part in PARTS)]:
            address = f"{plant}/week-1{part}"
            for query in ("", "?offer=1"):
                for form in ({"do": "start"}, week_1_plan(do="send")):
                    client.post(address + query, data=form)
                answer = client.get(address + query, follow_redirects=True)
                assert "Lou" not in answer.text
        page = client.get(plant, params={"offer": "1"}).text
        assert "Show me around" not in page
    assert every_row()["plans"] == before["plans"]
    with get_db_context() as db:
        for key in (ana, ben):
            assert find_plant(db, key.removeprefix("/s/")).walkthrough_json is None


def test_progress_on_a_plant_in_a_class_is_never_used(client) -> None:
    ana = student_links(client, new_class(client))[0]
    client.post(ana, data={"company_name": "Acme"})
    with get_db_context() as db:
        offer_walkthrough(find_plant(db, ana.removeprefix("/s/")))
        db.commit()
    assert "Show me around" not in client.get(ana).text
    assert client.get(f"{ana}/week-1").headers["location"] == ana


def test_practice_keeps_nothing_and_shows_everyone_the_same(client) -> None:
    def visit_everything() -> list[str]:
        forms = [week_1_plan(do="send"), week_1_plan(do="save", m1_hours="7"), {}]
        forms += [{"worker": "3", "estimate": "80"}, {"do": "start"}, {"do": "leave"}]
        return [
            client.request(method, address, data=form).text
            for address in PRACTICE
            for method in ("GET", "POST")
            for form in (forms if method == "POST" else [None])
        ]

    alone = visit_everything()
    assert not any(every_row().values())
    new_solo_with_offer(client)
    before = every_row()
    assert visit_everything() == alone
    assert every_row() == before


def test_practice_goes_from_the_rules_and_back(client) -> None:
    assert 'href="/week-1"' in client.get("/rules").text
    page = client.get("/week-1").text
    assert "Back to the rules" in page
    assert "Skip to week 2" not in page
    assert send(client, "/week-1").headers["location"] == "/week-1/watch"
    report = client.get("/week-1/report").text
    assert 'href="/rules">Back to the rules' in report
    assert 'href="/solo/new">Play alone' in report


@pytest.mark.parametrize("home", ["/week-1", "game"])
def test_a_forecast_of_week_1_uses_the_estimates_typed_in_it(client, home) -> None:
    if home == "game":
        plant = new_solo_with_offer(client)
        bring_to(client, plant, "planning")
        home = f"{plant}/week-1"
    plain = client.post(f"{home}/forecast", data=week_1_plan()).json()
    assert plain["loads"]["X"]["on_hand"] == 65
    assert {each["cost"] for each in plain["hired"]} == {300.0}
    assert len(plain["hired"]) == 9

    form = {**week_1_plan(), "worker": "7", "estimate": "120", "note": "Quick"}
    answer = client.post(f"{home}/workers", data=form).json()
    assert answer["file"] == {
        "worker": 7,
        "estimate": 120,
        "note": "Quick",
        "mark": "0",
    }
    typed = week_1_plan(files=answer["files"])
    faster = client.post(f"{home}/forecast", data=typed).json()
    assert faster["loads"]["X"]["made"] > plain["loads"]["X"]["made"]

    wrong = client.post(f"{home}/workers", data={**form, "estimate": "900"})
    assert wrong.status_code == 422
    assert set(wrong.json()["mistakes"]) == {"estimate"}
    unread = client.post(f"{home}/forecast", data=week_1_plan(m1_hours="lots"))
    assert unread.status_code == 422


def test_files_that_make_no_sense_are_left_out(client) -> None:
    for files in ["nonsense", "[1]", '{"3": {"estimate": 9999}}', '{"x": 1}']:
        page = save(client, "/week-1", files=files).text
        assert value_on(page, "files") == "{}"
    odd = save(client, "/week-1", files='{"99": {"estimate": 80}}').text
    assert value_on(odd, "files") == "{}"


def test_a_full_set_of_files_fits(client) -> None:
    files = json.dumps(
        {worker: {"estimate": 200, "note": "\u00e9" * 60} for worker in range(1, 29)}
    )
    home = f"{new_solo_with_offer(client)}/week-1"
    client.post(home, data={"do": "start"})
    assert send(client, home, files=files).status_code == 303
    with get_db_context() as db:
        plant = find_plant(db, home.split("/")[2])
        assert len(json.loads(walkthrough_of(plant).sheet["files"])) == 28


def test_the_floor_of_week_1_starts_with_one_worker_at_the_gate(client) -> None:
    page = client.get("/week-1").text
    assert "Week 1 of 8, truck in 3 weeks" in words(page)
    assert value_on(page, "m9_operator") == "0"
    different = {
        field
        for field, value in week_1_plan().items()
        if value_on(page, field) != value and field not in ("shown", "files")
    }
    assert different == {
        "raw_materials_regular",
        "m9_operator",
        "m9_hours",
        "m9_training",
    }


def test_week_1_plays_back_and_reports_what_really_happened(client) -> None:
    played = client.get("/week-1/watch").text
    assert "Week 1" in played
    report = words(client.get("/week-1/report").text)
    for figure in ["$44,693", "$28,913", "64.7%", "1,407", "394"]:
        assert figure in report


def test_leaving_in_one_window_ends_week_1_in_another(client) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    bring_to(client, plant, "planning")
    client.post(home, data={"do": "leave"})
    assert client.get(f"{home}/news").json()["plan"]
    for part in ("forecast", "workers", "watched"):
        assert client.post(f"{home}/{part}", data=week_1_plan()).status_code == 409
    assert send(client, home).headers["location"] == plant
    assert client.post(home, data={"do": "start"}).headers["location"] == plant
