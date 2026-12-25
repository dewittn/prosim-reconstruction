import re
from threading import Event

import pytest
from playwright.sync_api import Page, Request, Route, expect

from tests.browser.floors import (
    change,
    file_on,
    forecast_says,
    let_time_pass,
    new_plant,
    open_floor,
    pick,
    saved_work,
    says,
    station,
    type_in,
    wait_until,
)
from tests.browser.hands import cell, drag, sheet_of
from tests.browser.pages import let_it_look, use_classic, wait_for_script
from tests.rounds import choose_for_missing, keep_file, plan_of
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import Plant
from web.games.running import run_week, send_results
from web.games.sending import save_work, send_plan, take_back
from web.games.views import mark_watched
from web.games.worker_files import save_file

SEND = "Send week 2 plan"
ROSA = "Rosa, parts machine 3"


def estimates_sent(key: str) -> dict[int, int] | None:
    with get_db_context() as db:
        plan = find_plant(db, key).plan_for(2)
        return plan.estimates if plan and plan.sent_at else None


def toast_says(page: Page, words: str) -> None:
    expect(page.locator(".toast")).to_contain_text(words)


def good(page: Page) -> str:
    return page.locator(".out").inner_text()


def test_a_refused_estimate_holds_the_page_and_the_plan(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, ROSA)
    estimate = page.get_by_label("Your estimate")
    estimate.fill("750")
    pick(page, "Office")
    for name, held in [("Classic", "the view wasn't"), (SEND, "the plan wasn't sent")]:
        page.get_by_role("button", name=name).click()
        toast_says(page, f"Rosa's file isn't saved, so {held}")
        toast_says(page, "Enter a whole number from 5 to 200")
        expect(estimate).to_have_value("750")
        let_time_pass(page, 9500)
    assert estimates_sent(key) is None
    estimate.fill("120")
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_role("button", name="Take it back")).to_be_visible()
    assert estimates_sent(key) == {3: 120}
    trouble.clear()


def test_a_note_changed_elsewhere_holds_the_page(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, ROSA)
    change(key, lambda db, plant: keep_file(db, plant, 3, note="Theirs"))
    page.get_by_label("Notes").fill("Mine")
    page.get_by_role("button", name="Classic").click()
    toast_says(page, "Choose which one to keep.")
    expect(page.get_by_label("Notes")).to_have_value("Mine")
    page.get_by_role("button", name="Keep mine").press("Enter")
    expect(page.locator(".file")).to_be_focused()
    wait_until(lambda: file_on(key, 3)[1] == "Mine", "Mine was not kept")
    use_classic(page)
    trouble.clear()


def test_sending_waits_for_a_file_that_is_being_saved(
    open_browser, monkeypatch
) -> None:
    let_go = Event()

    def save_slowly(*given, **changes) -> object:
        let_go.wait(5)
        return save_file(*given, **changes)

    monkeypatch.setattr("web.routes.floor.save_file", save_slowly)
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, ROSA)
    sent: list[Request] = []
    page.on(
        "request",
        lambda request: (
            sent.append(request) if "do=send" in (request.post_data or "") else None
        ),
    )
    with page.expect_request("**/workers"):
        page.get_by_label("Your estimate").fill("120")
        page.get_by_label("Your estimate").blur()
    page.get_by_role("button", name=SEND).click()
    page.wait_for_timeout(400)
    assert sent == []
    let_go.set()
    expect(page.get_by_role("button", name="Take it back")).to_be_visible()
    assert estimates_sent(key) == {3: 120}


def test_a_locked_floor_is_all_from_one_moment(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    page.get_by_role("button", name=SEND).click()
    expect(page.locator(".timecard")).to_be_visible()
    wait_for_script(page)
    pick(page, ROSA)
    before = good(page)

    def send_again(db, plant: Plant) -> None:
        take_back(db, plant, 2)
        keep_file(db, plant, 3, note="Quick")
        send_plan(db, plant, 2, {**plan_of(plant, 2), "m3_hours": "60"})

    change(key, send_again)
    let_it_look(page)
    expect(station(page, "parts machine 3")).to_contain_text("60h")
    expect(page.get_by_label("Notes")).to_have_value("Quick")
    shown = good(page)
    assert shown != before
    page.reload()
    wait_for_script(page)
    pick(page, ROSA)
    assert good(page) == shown

    def play_on(db, plant: Plant) -> None:
        run_week(db, plant.game, 2, choose_for_missing(plant.game))
        send_results(db, plant.game, 2)
        send_plan(db, plant, 3, plan_of(plant, 3))
        mark_watched(db, plant, 2)

    change(key, play_on)
    let_it_look(page)
    expect(page.locator(".hud")).to_contain_text("Week 3")
    seen = [page.locator(each).inner_text() for each in [".scene", ".file", ".loads"]]
    page.reload()
    wait_for_script(page)
    pick(page, ROSA)
    again = [page.locator(each).inner_text() for each in [".scene", ".file", ".loads"]]
    assert seen == again


@pytest.mark.parametrize("way", ["refused", "asked for"])
def test_the_floor_button_always_works(open_browser, trouble, way) -> None:
    key = new_plant()
    if way == "asked for":
        page = open_floor(open_browser, f"{key}?view=classic")
    else:
        change(key, lambda db, plant: send_plan(db, plant, 2, plan_of(plant, 2)))
        page = open_floor(open_browser, key)

        def run(db, plant: Plant) -> None:
            run_week(db, plant.game, 2, choose_for_missing(plant.game))

        change(key, run)
        page.get_by_role("button", name="Take it back").click()
    expect(page.get_by_label("Quality Planning")).to_be_visible()
    wait_for_script(page)
    floor = page.get_by_role("button", name="Floor")
    expect(floor).to_have_attribute("aria-pressed", "false")
    expect(page.get_by_role("button", name="Classic")).to_have_attribute(
        "aria-pressed", "true"
    )
    floor.click()
    expect(page.locator(".scene")).to_be_visible()
    trouble.clear()


def test_an_old_forecast_never_stands_beside_a_new_plan(open_browser, trouble) -> None:
    page = open_floor(open_browser, new_plant())
    pick(page, ROSA)
    expect(page.locator(".out")).to_contain_text(re.compile(r"[\d,]+ good\s+Z'"))
    held: list[Route] = []
    page.route("**/forecast", held.append)
    page.get_by_role("button", name=re.compile("^Y'")).click()
    expect(page.locator(".out")).to_contain_text("? good Y'")
    with page.expect_request("**/forecast"):
        let_time_pass(page)
    wait_until(lambda: bool(page.wait_for_timeout(10) or held), "Never asked")
    held.pop().abort()
    forecast_says(page, "this forecast is waiting")
    expect(page.locator(".out")).to_contain_text("? good Y'")
    page.unroute("**/forecast")
    let_time_pass(page, 4100)
    expect(page.locator(".out")).to_contain_text(re.compile(r"[\d,]+ good\s+Y'"))
    trouble.clear()


def test_a_refused_forecast_takes_the_old_one_away(open_browser, trouble) -> None:
    page = open_floor(open_browser, new_plant())
    pick(page, ROSA)
    expect(page.locator("[data-cost]")).to_contain_text("$")
    answer = {"problem": "Your teacher has hidden forecasts."}
    page.route("**/forecast", lambda route: route.fulfill(status=409, json=answer))
    type_in(page, "Hours", "50")
    let_time_pass(page)
    forecast_says(page, answer["problem"])
    expect(page.locator("[data-cost]")).to_contain_text("?")
    expect(page.locator(".out")).to_have_count(0)
    trouble.clear()


def test_a_blank_worker_box_can_be_set_to_nobody(open_browser, trouble) -> None:
    key = new_plant()
    blank = typed_plan(2, m3_operator="")
    change(key, lambda db, plant: save_work(db, plant, 2, blank))
    page = open_floor(open_browser, key)
    let_time_pass(page)
    forecast_says(page, "1 box needs a change.")
    page.locator(".station[data-machine='3']").click()
    expect(page.locator(".file")).to_contain_text("Enter a whole number, or 0")
    page.get_by_role("button", name="Leave it empty").press("Enter")
    expect(page.locator(".file")).to_be_focused()
    expect(page.locator(".file .problem")).to_have_count(0)
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_role("button", name="Take it back")).to_be_visible()
    assert saved_work(key)["m3_operator"] == "0"
    trouble.clear()


def test_a_chosen_start_goes_along_to_the_other_view(open_browser) -> None:
    key = new_plant()

    def miss_a_week(db, plant: Plant) -> None:
        save_work(db, plant, 2, typed_plan(2, quality_budget="431"))
        run_week(db, plant.game, 2, choose_for_missing(plant.game))
        send_results(db, plant.game, 2)
        mark_watched(db, plant, 2)

    change(key, miss_a_week)
    page = open_floor(open_browser, key)
    page.get_by_role("link", name="Start from that plan").click()
    expect(page.get_by_text("You started a week 2 plan")).to_have_count(0)
    wait_for_script(page)
    use_classic(page)
    expect(page.get_by_label("Quality Planning")).to_have_value("431")


def test_the_same_wrong_value_is_marked_again_at_once(open_browser, trouble) -> None:
    page = open_floor(open_browser, new_plant())
    pick(page, ROSA)
    type_in(page, "Hours", "7")
    let_time_pass(page)
    hours = page.get_by_label("Hours", exact=True)
    expect(hours).to_have_attribute("aria-invalid", "true")
    page.route("**/forecast", lambda route: None)
    type_in(page, "Hours", "40")
    expect(hours).not_to_have_attribute("aria-invalid", "true")
    type_in(page, "Hours", "7")
    expect(hours).to_have_attribute("aria-invalid", "true")
    trouble.clear()


def test_what_is_typed_during_a_switch_goes_along(open_browser) -> None:
    page = open_floor(open_browser, new_plant())
    pick(page, "Office")
    held: list[Route] = []
    page.route("**/view", held.append, times=1)
    with page.expect_request("**/view"):
        page.get_by_role("button", name="Classic").click()
    page.get_by_label("Quality checks", exact=True).fill("640")
    wait_until(lambda: bool(page.wait_for_timeout(10) or held), "Never asked")
    held.pop().continue_()
    expect(page.get_by_label("Quality Planning")).to_have_value("640")


def test_a_worker_moved_elsewhere_is_not_at_the_gate(open_browser) -> None:
    page = open_floor(open_browser, new_plant())
    pick(page, ROSA)
    type_in(page, "Hours", "0")
    expect(page.locator(".file")).to_contain_text("Rosa waits at the gate")
    drag(page, 3, 1)
    assert sheet_of(page)["m1_operator"] == "3"
    cell(page, 3).click()
    expect(page.locator(".file")).not_to_contain_text("Rosa waits at the gate")
    says(page, "Saved.")
