import re

import pytest
from playwright.sync_api import expect

from tests.browser.floors import (
    change,
    let_time_pass,
    new_plant,
    open_floor,
    pick,
    saved_work,
    says,
    wait_until,
)
from tests.browser.hands import (
    card,
    cell,
    drag,
    drag_from_the_gate,
    hold,
    middle_of,
    on,
    pick_up,
    sheet_of,
)
from tests.browser.pages import use_classic, wait_for_script
from tests.rounds import plan_of
from tests.site import typed_plan
from web.games.models import PlanningHelp, Plant
from web.games.rules import choose_planning_help
from web.games.running import run_week, send_results
from web.games.sending import save_work, send_plan
from web.games.views import mark_watched

LEAVES = "Leaves for good this week, $400"


def play_without_pim(db, plant: Plant) -> None:
    game = plant.game
    week = game.week
    for each in game.plants:
        plan = typed_plan(week, m9_operator="26") if each is plant else None
        send_plan(db, each, week, plan or plan_of(each, week))
    run_week(db, game, week)
    send_results(db, game, week)
    mark_watched(db, plant, week)


def test_a_worker_is_left_off_and_comes_back(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    drag(page, 9, "gate")
    expect(cell(page, 9)).to_have_accessible_name(
        "Pim, assembly machine 5, not working"
    )
    expect(cell(page, "gate")).to_have_accessible_name(
        "Gate, 1 of your workers off the plan"
    )
    expect(page.locator(".file h2")).to_have_text("Gate")
    expect(card(page, 9)).to_contain_text("Left off this week, $200")
    wait_until(lambda: saved_work(key).get("m9_hours") == "0", "Never saved")
    use_classic(page)
    expect(page.get_by_label("Assembly machine 5 hours")).to_have_value("0")
    page.get_by_role("button", name="Floor").click()
    cell(page, "gate").focus()
    page.keyboard.press("Enter")
    card(page, 9).focus()
    page.keyboard.press("Enter")
    pick_up(page).focus()
    page.keyboard.press("Enter")
    expect(cell(page, 9)).to_be_focused()
    page.keyboard.press("Enter")
    expect(cell(page, 9)).to_have_accessible_name(re.compile("^Pim.*for 40 hours"))
    pick_up(page).focus()
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(cell(page, "gate")).to_be_focused()
    expect(cell(page, 9)).to_have_accessible_name(
        "Pim, assembly machine 5, not working"
    )


def test_a_hire_is_undone_before_the_plan_is_sent(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    before = sheet_of(page)
    drag_from_the_gate(page, 26, 9)
    drag_from_the_gate(page, 27, 5)
    hold(page, on(page, 9))
    page.mouse.move(*on(page, "gate"))
    expect(page.locator(".tag")).to_have_text(
        re.compile("June isn't hired after all.*Pim takes the machine back", re.S)
    )
    page.mouse.up()
    expect(cell(page, 9)).to_have_accessible_name(re.compile("^Pim"))
    pick(page, "Kip, assembly machine 1")
    page.get_by_role("button", name="Undo").focus()
    page.keyboard.press("Enter")
    expect(page.locator(".file h2")).to_have_text("Mabel")
    expect(page.locator(".file")).to_be_focused()
    assert sheet_of(page) == before
    drag_from_the_gate(page, 26, 9)
    wait_until(lambda: saved_work(key).get("m9_operator") == "26", "Never saved")
    page.reload()
    drag(page, 9, "gate")
    expect(cell(page, 9)).to_have_accessible_name(re.compile("^Pim"))


def test_undoing_a_hire_brings_back_the_one_they_replaced(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    drag(page, 9, 8)
    drag_from_the_gate(page, 26, 8)
    drag_from_the_gate(page, 27, 3)
    drag(page, 8, "gate")
    expect(cell(page, 8)).to_have_accessible_name(re.compile("^Pim"))
    drag(page, 3, "gate")
    expect(cell(page, 3)).to_have_accessible_name(re.compile("^Rosa"))


def test_a_hire_on_a_hire_remembers_who_was_there_first(open_browser) -> None:
    page = open_floor(open_browser, new_plant())
    drag(page, 9, 8)
    drag_from_the_gate(page, 27, 3)
    drag_from_the_gate(page, 26, 8)
    drag_from_the_gate(page, 28, 8)
    drag(page, 8, "gate")
    expect(cell(page, 8)).to_have_accessible_name(re.compile("^Pim"))


def test_undoing_a_hire_leaves_the_machine_off(open_browser) -> None:
    key = new_plant()
    typed = typed_plan(2, m3_hours="55")
    change(key, lambda db, plant: save_work(db, plant, 2, typed))
    page = open_floor(open_browser, key)
    drag(page, 3, "gate")
    before = sheet_of(page)
    drag_from_the_gate(page, 27, 5)
    drag_from_the_gate(page, 26, 3)
    assert sheet_of(page)["m3_hours"] == "40"
    wait_until(lambda: saved_work(key).get("m3_operator") == "26", "Never saved")
    page.reload()
    wait_for_script(page)
    pick(page, "June")
    page.get_by_role("button", name="Undo").click()
    expect(cell(page, 3)).to_have_accessible_name("Rosa, parts machine 3, not working")
    drag(page, 5, "gate")
    assert sheet_of(page) == before


REFUSED = """Object.defineProperty(window, 'sessionStorage', {
  get() { throw new DOMException('Refused', 'SecurityError'); }
})"""
BROKEN = """if (location.host) {
  sessionStorage.setItem(`hired ${location.pathname} 2`, '[null, {');
}"""


@pytest.mark.parametrize("storage", [REFUSED, BROKEN])
def test_the_floor_works_without_the_browsers_storage(open_browser, storage) -> None:
    context = open_browser()
    context.add_init_script(storage)
    page = open_floor(lambda **_: context, new_plant())
    drag_from_the_gate(page, 26, 9)
    expect(cell(page, 9)).to_have_accessible_name(re.compile("^June"))
    spoken = page.locator("[data-spoken]")
    expect(spoken).to_contain_text("June is now on assembly machine 5.")
    drag(page, 9, "gate")
    expect(spoken).to_contain_text("June isn't hired after all.")
    expect(cell(page, 9)).to_have_accessible_name(re.compile("^Pim.*for 40 hours"))


def test_the_gate_warns_before_someone_leaves_for_good(open_browser) -> None:
    key = new_plant()
    change(key, play_without_pim)
    page = open_floor(open_browser, key)
    expect(cell(page, "gate")).to_contain_text("1 leaving")
    pick(page, "Gate")
    expect(card(page, 9)).to_contain_text(LEAVES)
    drag_from_the_gate(page, 9, 9)
    expect(cell(page, "gate")).not_to_contain_text("leaving")
    pick(page, "Gate")
    expect(card(page, 26)).to_contain_text("Left off this week, $200")
    hold(page, on(page, 9))
    page.mouse.move(*on(page, "gate"))
    expect(page.locator(".tag")).to_contain_text("Pim leaves for good, $400")
    page.mouse.up()
    expect(page.locator("[data-spoken]")).to_have_text(
        "Pim is at the gate, and leaves for good this week."
    )
    pick(page, "Pim, assembly machine 5")
    expect(page.locator(".file")).to_contain_text("Pim leaves for good this week")

    let_time_pass(page)
    says(page, "Saved.")
    page.goto("about:blank")
    change(key, play_without_pim)
    page.goto(f"/s/{key}")
    pick(page, "Gate")
    expect(page.locator(".file")).to_contain_text("Left for good: Pim.")
    expect(card(page, 9)).to_have_count(0)
    expect(card(page, 26)).to_have_count(0)


def test_hidden_forecasts_say_nothing_about_a_trade(open_browser) -> None:
    key = new_plant()
    change(key, play_without_pim)
    change(
        key,
        lambda db, plant: choose_planning_help(db, plant.game, PlanningHelp.HIDE),
    )
    page = open_floor(open_browser, key)
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    hold(page, on(page, 1))
    for place in [8, "gate"]:
        page.mouse.move(*on(page, place))
        let_time_pass(page)
        expect(page.locator(".tag")).to_be_hidden()
        assert "leav" not in page.locator(".scene").inner_text()
        assert "$" not in page.locator(".dock").inner_text()
    page.mouse.up()
    page.mouse.move(*middle_of(card(page, 9)))
    expect(card(page, 9)).to_contain_text("Left off this week")
    assert "$" not in page.locator(".wait").inner_text()
    expect(page.locator("[data-spoken]")).to_have_text("Walt is at the gate.")
    cell(page, 2).click()
    pick_up(page).focus()
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowRight")
    expect(cell(page, 3)).to_be_focused()
    expect(page.locator("[data-spoken]")).to_have_text(
        re.compile("^Ines picked up from parts machine 2.*put them back.$")
    )
    page.keyboard.press("Escape")
    assert [url for url in asked if "/forecast" in url] == []
