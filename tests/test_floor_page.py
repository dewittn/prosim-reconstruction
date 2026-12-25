import json
import re

import pytest

from prosim.config.schema import get_default_config
from tests.rounds import (
    a_class,
    choose_for_missing,
    keep_file,
    play_weeks,
    send_all,
    set_clock,
)
from tests.site import new_solo, typed_plan, words
from web.database.session import get_db_context
from web.games.models import PlanningHelp, PlantView, View
from web.games.rules import (
    choose_due_time,
    choose_planning_help,
    choose_plant_view,
)
from web.games.running import run_week, send_results
from web.games.sending import save_work
from web.games.views import mark_watched


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def open_floor(client, plant, query: str = "") -> str:
    answer = client.get(f"/s/{plant.key}{query}")
    assert answer.status_code == 200
    assert 'data-tab="floor' in answer.text
    return answer.text


def facts_on(page: str) -> dict:
    [facts] = re.findall(r"<script[^>]*data-facts>(.*?)</script>", page, re.DOTALL)
    return json.loads(facts)


def boxes_on(page: str) -> dict[str, str]:
    form = page.split('<form id="plan"')[1].split("</form>")[0]
    return dict(re.findall(r'<input type="text" name="(\w+)" value="([^"]*)">', form))


def test_the_floor_holds_every_field_of_the_classic_sheet(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    odd = typed_plan(2, quality_budget="812.5", m3_hours="37.5", m4_operator="40")
    save_work(db, plant, 2, {**odd, "m6_training": "1"})
    boxes = boxes_on(open_floor(client, plant))
    classic = client.get(f"/s/{plant.key}?view=classic").text
    names = re.findall(r'<(?:input|select) class="c"[^>]* name="(\w+)"', classic)
    assert sorted(boxes) == sorted(names)
    assert len(names) == 43
    assert (boxes["quality_budget"], boxes["m3_hours"]) == ("812.5", "37.5")
    assert (boxes["m4_operator"], boxes["m6_training"]) == ("40", "1")


def test_the_view_follows_the_choice_the_class_rule_and_the_address(client, db) -> None:
    game = a_class(db, 1, View.FLOOR)
    [plant] = game.plants
    page = open_floor(client, plant)
    assert 'data-view="classic" data-home-page' in page
    assert f'content="0; url=?view={View.CLASSIC}"' in page
    checking = open_floor(client, plant, "?check=1")
    assert "url=?check=1&amp;view=classic" in checking

    classic = client.get(f"/s/{plant.key}?view=classic").text
    assert 'class="sheet"' in classic
    assert "The factory view needs JavaScript" in classic
    choose_plant_view(db, game, PlantView.FLOOR)
    assert "How the plant looks" not in open_floor(client, plant)
    choose_plant_view(db, game, PlantView.CLASSIC)
    for query in ["", "?view=floor"]:
        page = client.get(f"/s/{plant.key}{query}").text
        assert 'class="sheet"' in page
        assert "How the plant looks" not in page


def test_a_problem_with_a_plan_is_told_in_a_form_both_views_read(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    late = {**typed_plan(2), "do": "save", "based_on": "elsewhere"}
    save_work(db, plant, 2, typed_plan(2, quality_budget="700"))
    refused = client.post(f"/s/{plant.key}/plan", data=late)
    assert refused.status_code == 409
    assert 'role="alert"' in refused.text and "data-plan" in refused.text


def test_a_refused_plan_opens_with_its_mistakes(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    sent = client.post(f"/s/{plant.key}/plan", data=typed_plan(2, m3_hours="7"))
    assert sent.headers["location"].endswith("?check=1")
    page = open_floor(client, plant, "?check=1")
    assert "Your week 2 plan wasn't sent. 1 box needs a change." in words(page)
    facts = facts_on(page)
    assert facts["mistakes"] == {"m3_hours": "Enter 0, or 20 to 60"}
    assert facts["forecast"] is None


def test_the_first_forecast_is_the_one_the_site_gives(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    keep_file(db, plant, 3, estimate="131")
    page = open_floor(client, plant)
    asked = client.post(f"/s/{plant.key}/forecast", data={"week": 2, **boxes_on(page)})
    assert facts_on(page)["forecast"] == asked.json()


def test_hidden_forecasts_leave_no_trace_on_the_floor(client, db) -> None:
    game = a_class(db, 1, View.FLOOR)
    [plant] = game.plants
    assert "this plan adds" in open_floor(client, plant)
    choose_planning_help(db, game, PlanningHelp.HIDE)
    page = open_floor(client, plant)
    assert facts_on(page)["forecast"] is None
    seen = words(re.sub(r"<script.*?</script>", "", page, flags=re.DOTALL))
    assert "Send week 2 plan" in seen
    for hint in ["this plan adds", "Plan costs", "orecast", "data-cost"]:
        assert hint not in seen


def test_the_header_tells_the_week_the_due_time_and_who_is_in(
    client, db, monkeypatch
) -> None:
    set_clock(monkeypatch, "2027-01-11T14:00:00+00:00")
    game = a_class(db, 2, View.FLOOR)
    one, two = game.plants
    assert "Week 2 plan Not sent yet" in words(open_floor(client, one))
    choose_due_time(db, game, 3, "17:00")
    page = words(open_floor(client, one))
    assert "Plans due Thu 5:00 pm UTC" in page
    assert "A late plan" not in page
    assert "Week 2 of 16, truck in 2 weeks" in page
    set_clock(monkeypatch, "2027-01-15T14:00:00+00:00")
    late = words(open_floor(client, one))
    assert "Plans were due Thu 5:00 pm" in late
    assert "A late plan still counts until your teacher runs the week." in late

    send_all(db, game, but=(2,))
    page = open_floor(client, one)
    assert "Your plan is in 1 of 2 sent" in words(page)
    assert 'data-tab="floor-locked"' in page and 'data-stage="sent"' in page
    assert facts_on(page)["forecast"] is not None
    run_week(db, game, 2, choose_for_missing(game))
    page = open_floor(client, one)
    assert "Plans locked Being run" in words(page)
    assert "Take it back" not in page
    missing = open_floor(client, two)
    assert "You didn't send a week 2 plan. The week is being run" in words(missing)
    assert facts_on(missing)["forecast"] is None


def test_a_missed_week_and_an_unsent_plan_are_told(client, db) -> None:
    game = a_class(db, 2, View.FLOOR)
    one, two = game.plants
    save_work(db, one, 2, typed_plan(2, quality_budget="700"))
    run_week(db, game, 2, choose_for_missing(game))
    assert "This is the plan you started." in words(open_floor(client, one))
    send_results(db, game, 2)
    for plant in game.plants:
        mark_watched(db, plant, 2)
    assert "You started a week 2 plan and didn't send it." in words(
        open_floor(client, one)
    )
    started = boxes_on(open_floor(client, one, "?start=unsent"))
    assert started["quality_budget"] == "700"
    assert "You didn't send a week 2 plan. Your teacher ran the week" in words(
        open_floor(client, two)
    )


def test_a_solo_floor_talks_about_running_the_week(client) -> None:
    link = new_solo(client)
    client.post(f"{link}/view", data={"view": "floor"})
    page = client.get(link).text
    assert "Run week 2" in words(page)
    assert "Single player" in words(page)
    assert "Not sent yet" not in page and "teacher" not in words(page).lower()


def test_prices_and_waits_come_from_the_settings(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    config, rules = get_default_config(), facts_on(open_floor(client, plant))["rules"]
    assert rules["hiring_cost"] == config.workforce.costs.hiring_cost
    assert rules["waits"] == config.logistics.lead_times
    assert rules["part_prices"] == config.costs.purchased_parts
    assert rules["late_products"] == config.costs.late_products
    assert rules["rates"]["Z'"] == config.production.parts_rates["Z'"]
    assert rules["rates"]["Z"] == config.production.assembly_rates["Z"]


def test_names_cannot_break_out_of_the_facts(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    play_weeks(db, plant.game, 1)
    mark_watched(db, plant, 2)
    keep_file(db, plant, 3, note="</script><script>alert(1)</script>")
    page = open_floor(client, plant)
    assert "<script>alert" not in page
    assert facts_on(page)["floor"]["workers"]["3"]["note"].startswith("</script>")
