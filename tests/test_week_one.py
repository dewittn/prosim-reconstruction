import json
import re
from pathlib import Path

import pytest
from sqlalchemy import inspect, select

from prosim.config.schema import get_default_config
from prosim.models.company import Company
from prosim.models.opening import opening_report
from tests.guided import (
    STAGES,
    bring_to,
    note_place,
    save,
    send,
    week_1_plan,
)
from tests.saved_games import every_row
from tests.site import (
    every_route,
    new_class,
    new_solo_with_offer,
    student_links,
    typed_plan,
    words,
)
from tests.visits import PARTS, PRACTICE
from web.app import app
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import Game
from web.games.solo import play_again, start_solo
from web.games.walkthrough import offer_walkthrough, walkthrough_of

FINISHED = "Start week 2"
ROOT = Path(__file__).parent
PRINTED = (ROOT.parent / "archive/data/week1.txt").read_text(encoding="latin-1")


def facts_of(page: str) -> dict:
    [found] = re.findall(r"data-reading>(.*?)</script>", page, re.DOTALL)
    return json.loads(found)


def files_in(plant: str) -> list[tuple]:
    with get_db_context() as db:
        files = find_plant(db, plant.removeprefix("/s/")).worker_files
        return [(each.worker, each.estimate, each.note) for each in files]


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
    assert files_in(plant) == ([(5, 65, "")] if stage == "filed" else [])
    now = stored(plant)
    assert {**now, "worker_files": []} == {**never_offered, "worker_files": []}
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
    everywhere = [
        route.path.removeprefix("/s/{key}")
        for route in every_route(app)
        if route.path.startswith("/s/{key}/week-1")
    ]
    assert set(everywhere) == {"/week-1", *(f"/week-1/{part}" for part in PARTS)}
    forms = [{"do": "start"}, {"do": "leave"}, week_1_plan(do="send")]
    forms += [{"place": "sum"}, {"worker": "5", "estimate": "65"}]
    for plant in (ana, ben):
        for part in everywhere:
            for address in (f"{plant}{part}", f"{plant}{part}?offer=1"):
                answers = [client.get(address), client.head(address)]
                answers += [client.post(address, data=form) for form in forms]
                for answer in answers:
                    assert answer.status_code in (200, 303, 404, 405, 409), address
                    assert answer.headers.get("location", plant) == plant
                    assert "Lou" not in answer.text
                assert "Lou" not in client.get(address, follow_redirects=True).text
        page = client.get(plant, params={"offer": "1"}).text
        assert "Show me around" not in page
    after = every_row()
    assert after["plans"] == before["plans"]
    assert after["worker_files"] == before["worker_files"]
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
    for part in ("forecast", "workers", "watched", "reading", "file"):
        assert client.post(f"{home}/{part}", data=week_1_plan()).status_code == 409
    assert send(client, home).headers["location"] == plant
    assert client.post(home, data={"do": "start"}).headers["location"] == plant


def test_a_page_in_a_class_never_asks_for_the_walkthrough(client) -> None:
    ana = student_links(client, new_class(client))[0]
    with get_db_context() as db:
        plant = find_plant(db, ana.removeprefix("/s/"))
        assert walkthrough_of(plant) is None
        assert "walkthrough_json" in inspect(plant).unloaded


def test_every_figure_lou_reads_out_is_on_the_printed_report(client) -> None:
    facts = facts_of(client.get("/week-1/report").text)
    kept = (ROOT / "js/week-1-report.json").read_text(encoding="utf-8")
    assert facts == json.loads(kept)

    printed = {float(each) for each in re.findall(r"\d+(?:\.\d+)?", PRINTED)}
    worker, slowed = facts["worker"], facts["slowed"]
    figures = [facts[each] for each in ("actual_cost", "standard_cost", "efficiency")]
    figures += [facts["raw_materials"], *facts["products"].values()]
    figures += [each[what] for each in facts["coming"] for what in ("week", "amount")]
    figures += [worker[what] for what in ("number", "good", "rejects", "hours")]
    figures += [slowed["hours"], slowed["hours_worked"]]
    for figure in figures:
        assert float(re.sub(r"[$,%]", "", str(figure))) in printed, figure


def test_the_sum_is_about_someone_untrained_who_lost_no_hours(client) -> None:
    worker = facts_of(client.get("/week-1/report").text)["worker"]
    assert (worker["number"], worker["name"]) == (5, "Mabel")
    assert worker["rate"] == get_default_config().production.assembly_rates["Z"]
    assert 5 not in opening_report(1).trained_workers


def test_the_place_in_the_report_is_kept_for_any_device(client) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    bring_to(client, plant, "planning")
    assert note_place(client, home, "cost") == 409
    assert client.post(f"{home}/file", data={"worker": "5"}).status_code == 409
    assert client.get(f"{home}/file").headers["location"] == home

    send(client, home)
    assert note_place(client, home, "nowhere") == 422
    assert note_place(client, home, "sum", "80") == 200
    assert client.get(home).headers["location"] == f"{home}/report"
    facts = facts_of(client.get(f"{home}/report").text)
    assert (facts["place"], facts["answer"]) == ("sum", "80")
    assert not facts["has_files"]

    note_place(client, home, "file", "65")
    assert client.get(home).headers["location"] == f"{home}/file"
    wrong = client.post(f"{home}/file", data={"worker": "5", "estimate": "900"})
    assert set(wrong.json()["mistakes"]) == {"estimate"}
    client.post(f"{home}/file", data={"worker": "5", "estimate": "65"})
    client.post(f"{home}/file", data={"worker": "5", "note": "Steady"})
    facts = facts_of(client.get(f"{home}/report").text)
    assert (facts["place"], facts["has_files"]) == ("goodbye", True)
    page = client.get(f"{home}/file").text
    assert '"estimate": 65' in page
    assert "Steady" in page


@pytest.mark.parametrize("stage", ["planning", "goodbye"])
def test_what_was_written_in_the_files_goes_along(client, stage) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    client.post(home, data={"do": "start"})
    before = stored(plant)
    earlier = json.dumps({"5": {"estimate": 90, "note": "Early"}, "2": {"note": "?"}})
    expected = [(2, None, "?"), (5, 90, "Early")]
    if stage == "planning":
        save(client, home, files=earlier)
    else:
        send(client, home, files=earlier)
        assert '"estimate": 90' in client.get(f"{home}/file").text
        note_place(client, home, "file", "65")
        client.post(f"{home}/file", data={"worker": "3", "estimate": "80"})
        client.post(f"{home}/file", data={"worker": "5", "estimate": "65"})
        expected = [(2, None, "?"), (3, 80, ""), (5, 65, "Early")]
    assert files_in(plant) == []

    for _ in range(2):
        left = client.post(home, data={"do": "leave"})
        assert left.headers["location"] == plant
        assert sorted(files_in(plant)) == expected
    after = stored(plant)
    changed = {table for table in after if after[table] != before[table]}
    assert changed == {"plants", "worker_files"}
    assert "week-1" not in client.get(plant).text


def test_an_empty_file_is_not_carried(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "watched")
    home = f"{plant}/week-1"
    client.post(f"{home}/file", data={"worker": "5", "estimate": "", "note": ""})
    note_place(client, home, "goodbye")
    assert not facts_of(client.get(f"{home}/report").text)["has_files"]
    client.post(home, data={"do": "leave"})
    assert files_in(plant) == []


def test_what_the_game_already_has_is_left_alone(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "filed")
    client.post(f"{plant}/week-1/file", data={"worker": "5", "note": "Guess"})
    form = {"worker": "5", "estimate": "70", "note": "Mine", "based_on": "0"}
    assert client.post(f"{plant}/workers", data=form).status_code == 200
    client.post(f"{plant}/week-1", data={"do": "leave"})
    assert files_in(plant) == [(5, 70, "Mine")]


def test_a_note_the_game_already_has_is_kept_beside_the_estimate(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "filed")
    form = {"worker": "5", "note": "Mine", "based_on": "0"}
    assert client.post(f"{plant}/workers", data=form).status_code == 200
    client.post(f"{plant}/week-1", data={"do": "leave"})
    assert files_in(plant) == [(5, 65, "Mine")]


def test_the_next_week_is_the_same_with_the_walkthrough_and_without(client) -> None:
    results = []
    for stage in ("filed", "partway", None):
        plant = new_solo_with_offer(client)
        if stage:
            bring_to(client, plant, stage)
            client.post(f"{plant}/week-1", data={"do": "leave"})
        with get_db_context() as db:
            find_plant(db, plant.removeprefix("/s/")).game.seed = 7
            db.commit()
        assert client.post(f"{plant}/plan", data=typed_plan(2)).status_code == 303
        with get_db_context() as db:
            game = find_plant(db, plant.removeprefix("/s/")).game
            played = [each.company.model_dump(mode="json") for each in game.plants]
            results.append((game.week, played))
    assert results[0][0] == 3
    assert results[0] == results[1] == results[2]


def test_the_file_page_only_opens_the_files(client) -> None:
    page = client.get("/week-1/file").text
    assert "week-1-file.js" in page
    assert "This is practice" in page
    assert "Your teacher" not in page
    assert "Run week 2" not in page
    news = client.get("/week-1/news", params={"week": "2"}).json()
    for address in ("/week-1/file", "/week-1/report"):
        assert f'data-mark="{news["plant"]}"' in client.get(address).text


def test_without_scripts_the_way_out_always_works(client) -> None:
    for stage in STAGES:
        plant = new_solo_with_offer(client)
        bring_to(client, plant, stage)
        parts = ["", "/week-1", "/week-1/watch", "/week-1/report", "/week-1/file"]
        for part in parts:
            page = client.get(f"{plant}{part}", follow_redirects=True).text
            if "Go to week 2" not in page:
                [way_out] = re.findall(
                    r'http-equiv="refresh" content="0; url=(.*?)"', page
                )
                answer = client.get(way_out)
                assert answer.status_code == 200, (stage, part)
                page = answer.text
            assert 'value="leave">Go to week 2' in page
            assert f'action="{plant}/week-1"' in page
        client.post(f"{plant}/week-1", data={"do": "leave"})
        assert "week-1" not in client.get(plant).text


def test_an_old_press_never_moves_week_1_on_or_back(client) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    client.post(f"{home}/watched")
    assert "Show me around" in client.get(plant).text
    bring_to(client, plant, "partway")
    for form in ({"do": "start"}, {}):
        client.post(home, data=form)
        client.post(f"{home}/watched")
        assert value_on(client.get(home).text, "m9_operator") == "0"
    send(client, home, 1)
    client.post(home, data={"do": "start"})
    assert client.get(home).headers["location"] == f"{home}/watch"
    client.post(f"{home}/watched")
    client.post(home, data={"do": "start"})
    assert client.get(home).headers["location"] == f"{home}/report"


def test_every_page_of_week_1_can_be_left(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "watched")
    for part in ("watch", "report", "file"):
        page = client.get(f"{plant}/week-1/{part}").text
        assert 'value="leave">Skip to week 2' in page, part
        assert "Back to the rules" in client.get(f"/week-1/{part}").text


def test_lou_is_told_the_rules_of_the_game(client) -> None:
    page = client.get("/week-1").text
    [found] = re.findall(r"data-facts>(.*?)</script>", page, re.DOTALL)
    facts, rules = json.loads(found), get_default_config()
    waits = facts["rules"]["waits"]["raw_materials_regular"]
    [ordered] = [
        order.week_due
        for order in Company.at_opening_week(1).orders.orders
        if order.week_due > 2
    ]
    assert facts["floor"]["week"] + waits == ordered
    assert facts["floor"]["truck_week"] == rules.simulation.next_shipping_week(1)
    assert facts["rules"]["hiring_cost"] == rules.workforce.costs.hiring_cost
    assert "This is practice" in page
    assert "Kept in this browser tab." in page
