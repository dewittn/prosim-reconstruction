import re

import pytest
from playwright.sync_api import Page, Route, expect

from tests.browser.floors import let_time_pass, pick, type_in, wait_until
from tests.browser.hands import cell, drag_from_the_gate
from tests.browser.pages import OUT_OF_SIGHT, open_page, wait_for_script
from tests.guided import week_1_plan

RINGED = """() => [...document.querySelectorAll('main *')]
  .filter(each => getComputedStyle(each).animationName === 'beckon'
    || getComputedStyle(each).outlineColor === 'rgb(255, 193, 59)')
  .filter(each => getComputedStyle(each).outlineStyle === 'solid')
  .map(each => each.id || each.dataset.room || each.dataset.machine
    || each.dataset.check || each.className)"""
COUNT_WHAT_LOU_SAYS = """() => {
  window.timesLouSpoke = 0;
  new MutationObserver(() => { window.timesLouSpoke += 1; }).observe(
    document.querySelector('[data-says]'),
    { childList: true, characterData: true, subtree: true });
}"""
LOU_IS_FIXED = """() =>
  getComputedStyle(document.querySelector('.lou')).position === 'fixed'"""
RING_MOVES = "id => getComputedStyle(document.getElementById(id)).animationName"
NOTE_HOW_IT_SCROLLS = """() => {
  window.waysScrolled = [];
  for (const [owner, name] of [[Element.prototype, 'scrollIntoView'],
                               [window, 'scrollBy']]) {
    const scroll = owner[name];
    owner[name] = function note(way) {
      window.waysScrolled.push(way.behavior);
      return scroll.call(this, way);
    };
  }
}"""
SHOWN_ABOVE_LOU = """place => {
  const { top, bottom } = document.querySelector(place).getBoundingClientRect();
  const lou = document.querySelector('.lou').getBoundingClientRect().top;
  return Math.min(bottom, lou) - Math.max(top, 0);
}"""
UNDER_LOU = """() => {
  const box = document.activeElement.getBoundingClientRect();
  const lou = document.querySelector('.lou').getBoundingClientRect();
  return box.bottom > lou.top && box.top < lou.bottom
    && box.right > lou.left && box.left < lou.right;
}"""


def new_game(open_browser, **options) -> Page:
    page = open_page(open_browser, "/solo/new", **options)
    page.get_by_label("Company name").fill("Harbor Works")
    page.get_by_role("button", name="Start the game").click()
    page.get_by_role("button", name="Show me around").click()
    wait_for_script(page)
    return page


def lou_says(page: Page, text: str) -> None:
    expect(page.locator("[data-says]")).to_contain_text(text)


def press(page: Page, name: str) -> None:
    page.locator(".lou").get_by_role("button", name=name).click()


def fits(page: Page) -> None:
    assert page.evaluate(OUT_OF_SIGHT) == []


def scrolled(page: Page) -> None:
    before = None
    while (now := page.evaluate("scrollY")) != before:
        before = now
        page.wait_for_timeout(100)


def saved_place(page: Page) -> None:
    page.wait_for_load_state("networkidle")


def read_the_report(page: Page, use, ring: str = "beckon") -> None:
    for text, place in [
        ("parts machine 2 was set for 40 hours and worked 33.3", "production"),
        ("The week cost $44,693.", "measures"),
        ("There's no raw material left.", "stock"),
        ("10,000 in week 4", "coming"),
    ]:
        lou_says(page, text)
        assert page.evaluate(RINGED) == [place]
        assert page.evaluate(RING_MOVES, place) == ring
        fits(page)
        use("Next")
        scrolled(page)
    lou_says(page, "Try it for Mabel")
    fits(page)


def explained(page: Page, use) -> None:
    for text, window, place in [
        ("The office has two budgets", "Office", "office"),
        ("A truck collects", "Truck, week 4", "truck"),
        ("a forecast of", "", "dock"),
    ]:
        lou_says(page, text)
        if window:
            assert page.evaluate(RINGED) == [place]
            use("Show me")
            expect(page.locator(".file h2")).to_have_text(window)
        else:
            assert place in page.evaluate(RINGED)[0]
        fits(page)
        use("Next")
    lou_says(page, "That's the whole plan for week 1.")


def test_week_1_by_mouse_with_a_change_put_back(open_browser) -> None:
    page = new_game(open_browser, width=1440, height=900)
    lou_says(page, "I'm Lou.")
    press(page, "Next")
    lou_says(page, "10000 in the regular order")
    assert page.evaluate(RINGED) == ["store"]
    pick(page, "Storeroom")
    type_in(page, "Regular order, arrives week 4", "10000")
    lou_says(page, "Pim is at the gate")
    drag_from_the_gate(page, 9, 9)
    lou_says(page, "set the hours to 40")
    cell(page, 1).click()
    type_in(page, "Hours", "50")
    lou_says(page, "Your other changes are kept.")
    let_time_pass(page, 1000)
    expect(page.locator("[data-save-state]")).to_contain_text("Saved.")

    page.reload()
    wait_for_script(page)
    lou_says(page, "I'm still waiting for 40 hours on assembly machine 5.")
    cell(page, 9).click()
    type_in(page, "Hours", "40")
    page.locator('[data-check="m9_training"]').click()
    for _ in range(3):
        press(page, "Next")
    assert page.evaluate(RINGED) == ["1"]
    lou_says(page, "Still to change: the hours on parts machine 1.")
    page.get_by_role("button", name="Run week 1").click()
    expect(page.get_by_text("Week 1 wasn't run")).to_be_visible()
    wait_for_script(page)
    press(page, "Put it back")
    lou_says(page, "That's the whole plan for week 1.")
    page.get_by_role("button", name="Run week 1").click()
    expect(page).to_have_url(re.compile("/week-1/watch$"))
    wait_for_script(page)
    page.clock.run_for(9500)
    wait_for_script(page)
    read_the_report(page, lambda name: press(page, name))
    page.get_by_label("Mabel's pace").fill("fast")
    press(page, "Check")
    expect(page.get_by_role("alert")).to_have_text("Type your answer as a number.")
    page.get_by_label("Mabel's pace").fill("80")
    press(page, "Check")
    lou_says(page, "It isn't 80%.")
    saved_place(page)
    page.reload()
    wait_for_script(page)
    lou_says(page, "It isn't 80%.")
    press(page, "Try again")
    expect(page.get_by_label("Mabel's pace")).to_be_focused()
    page.get_by_label("Mabel's pace").fill("65")
    press(page, "Check")
    lou_says(page, "That's right: 65%.")
    scrolled(page)
    page.get_by_role("link", name="5 Mabel").click()
    expect(page).to_have_url(re.compile("/week-1/file$"))
    wait_for_script(page)
    lou_says(page, "In Mabel's file, type 65")
    expect(page.get_by_label("Hours", exact=True)).to_be_disabled()
    page.get_by_label("Your estimate").fill("65")
    page.get_by_label("Your estimate").blur()
    lou_says(page, "What you wrote in the workers' files goes with you")
    fits(page)
    page.get_by_role("button", name="Start week 2").click()
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()
    cell(page, 5).click()
    expect(page.get_by_label("Your estimate")).to_have_value("65")
    expect(page.locator(".lou")).to_have_count(0)


def test_practice_by_touch_on_a_phone(open_browser) -> None:
    page = open_page(open_browser, "/rules", has_touch=True, width=375, height=553)
    page.get_by_role("link", name="Play week 1 with a guide").tap()
    wait_for_script(page)
    fits(page)
    page.locator(".lou").get_by_role("button", name="Next").tap()
    show = page.locator(".lou").get_by_role("button", name="Show me")

    def tap(name: str) -> None:
        page.locator(".lou").get_by_role("button", name=name).tap()

    def tap_what_lou_shows() -> None:
        show.tap()
        let_time_pass(page)
        scrolled(page)
        page.wait_for_function(f"!({UNDER_LOU})()")
        page.locator(":focus").tap()

    tap_what_lou_shows()
    type_in(page, "Regular order, arrives week 4", "10000")
    page.reload()
    wait_for_script(page)
    lou_says(page, "Pim is at the gate")
    expect(page.locator("[data-save-state]")).to_have_text("Kept in this browser tab.")
    for _ in range(4):
        fits(page)
        tap_what_lou_shows()
    lou_says(page, "set the hours to 40")
    type_in(page, "Hours", "40")
    lou_says(page, "Train while working")
    for control in page.locator(".file :is(button, input), .dock button").all():
        control.focus()
        assert not page.evaluate(UNDER_LOU), control
    tap_what_lou_shows()
    explained(page, tap)
    page.get_by_role("button", name="Run week 1").tap()
    expect(page).to_have_url(re.compile("/week-1/watch$"))
    wait_for_script(page)
    page.get_by_role("link", name="Skip to the report").tap()
    expect(page).to_have_url(re.compile("/week-1/report$"))
    wait_for_script(page)
    read_the_report(page, tap)
    page.get_by_label("Mabel's pace").fill("65,2")
    tap("Check")
    lou_says(page, "That's right: 65.2%.")
    let_time_pass(page, 9000)
    scrolled(page)
    page.get_by_role("link", name="5 Mabel").tap()
    expect(page).to_have_url(re.compile("/week-1/file$"))
    page.goto("/week-1")
    expect(page).to_have_url(re.compile("/week-1/file$"))
    wait_for_script(page)
    lou_says(page, "This is practice, so the file isn't kept.")
    fits(page)
    tap_what_lou_shows()
    page.keyboard.type("65")
    let_time_pass(page, 1500)
    lou_says(page, "This was practice, so nothing is kept.")
    expect(page.locator(".file")).to_contain_text(
        "This is practice, so the file isn't kept."
    )
    expect(page.get_by_role("link", name="Back to the rules")).to_have_count(1)
    page.get_by_role("link", name="Play alone").tap()
    expect(page).to_have_url(re.compile("/solo/new$"))
    page.goto("/week-1")
    wait_for_script(page)
    lou_says(page, "I'm Lou.")


def test_week_1_by_keyboard_without_motion(open_browser) -> None:
    page = new_game(open_browser, width=768, height=1024)
    page.emulate_media(reduced_motion="reduce")
    keys = page.keyboard

    def go_to(name: str) -> None:
        page.locator(".lou").get_by_role("button", name=name).focus()
        keys.press("Enter")

    def use_what_lou_shows(key: str = "Enter") -> None:
        go_to("Show me")
        keys.press(key)

    go_to("Next")
    expect(page.locator(".lou")).to_be_focused()
    lou_says(page, "10000 in the regular order")
    use_what_lou_shows()
    go_to("Show me")
    expect(page.locator("#raw_materials_regular")).to_be_focused()
    page.evaluate(COUNT_WHAT_LOU_SAYS)
    keys.type("1000")
    let_time_pass(page, 1000)
    assert page.evaluate("timesLouSpoke") == 0
    keys.type("00")
    keys.press("Enter")
    lou_says(page, "The regular order says 100000. Make it 10000.")
    go_to("Show me")
    keys.type("5")
    expect(page.locator("[data-says]")).not_to_contain_text("The regular order says")
    keys.press("Enter")
    lou_says(page, "The regular order says 5. Make it 10000.")
    go_to("Show me")
    keys.type("1000")
    page.evaluate("timesLouSpoke = 0")
    keys.type("0")
    lou_says(page, "Pim is at the gate")
    expect(page.locator("#raw_materials_regular")).to_be_focused()
    for _ in range(4):
        use_what_lou_shows()
    lou_says(page, "set the hours to 40")
    assert page.evaluate("timesLouSpoke") == 2
    go_to("Show me")
    keys.type("40")
    lou_says(page, "Train while working")
    use_what_lou_shows("Space")
    explained(page, go_to)
    motion = "getComputedStyle(document.querySelector('.dock .go')).animationName"
    assert page.evaluate(motion) == "none"
    use_what_lou_shows()
    expect(page).to_have_url(re.compile("/week-1/report$"))
    wait_for_script(page)
    page.evaluate(COUNT_WHAT_LOU_SAYS)
    page.evaluate(NOTE_HOW_IT_SCROLLS)
    let_time_pass(page, 9000)
    assert page.evaluate("timesLouSpoke") == 0
    read_the_report(page, go_to, ring="none")
    go_to("Show me")
    ways = page.evaluate("waysScrolled")
    assert len(ways) > 4
    assert set(ways) == {"auto"}
    page.emulate_media(media="print")
    expect(page.locator(".lou")).to_be_hidden()
    expect(page.locator("#measures")).to_be_visible()
    page.emulate_media(media="screen")
    page.get_by_label("Mabel's pace").focus()
    keys.type("13")
    keys.press("Enter")
    lou_says(page, "It isn't 13%.")
    expect(page.locator(".lou")).to_be_focused()
    go_to("Move on")
    lou_says(page, "Your game starts at week 2")
    page.get_by_role("button", name="Start week 2").focus()
    keys.press("Enter")
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()


def test_steps_wait_for_the_end_of_a_press_on_a_short_screen(
    open_browser, trouble
) -> None:
    page = new_game(open_browser, width=667, height=375)
    assert page.evaluate(LOU_IS_FIXED) is False
    scrolled(page)
    expect(page.locator(".lou .bar")).to_be_in_viewport()
    press(page, "Next")
    pick(page, "Storeroom")
    page.evaluate("dispatchEvent(new PointerEvent('pointerdown'))")
    type_in(page, "Regular order, arrives week 4", "10000")
    lou_says(page, "Parts are made from raw material")
    page.evaluate("dispatchEvent(new PointerEvent('pointerup'))")
    lou_says(page, "Pim is at the gate")

    cell(page, 5).click()
    hours = page.get_by_label("Hours", exact=True)
    hours.fill("5")
    hours.press("Tab")
    let_time_pass(page, 1000)
    expect(page.locator("#m5_hours-problem")).to_be_visible()
    trouble[:] = [each for each in trouble if "422" not in each]
    hours.press("ControlOrMeta+A")
    hours.press("0")
    expect(hours).to_be_focused()
    expect(hours).to_have_value("0")
    page.get_by_label("Notes").fill("Steady")
    press(page, "Skip to week 2")
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()
    cell(page, 5).click()
    expect(page.get_by_label("Notes")).to_have_value("Steady")


@pytest.mark.parametrize("place", ["floor", "file"])
def test_what_was_just_typed_goes_along_when_nothing_answers(
    open_browser, place
) -> None:
    page = new_game(open_browser, width=1440, height=900)
    game = page.url.removesuffix("/week-1")
    if place == "file":
        forms = [{**week_1_plan(), "do": "send", "based_on": "0"}]
        page.request.post(f"{page.url}/plan", form=forms[0])
        page.goto(f"{game}/week-1/file")
        wait_for_script(page)
    page.route(re.compile("/week-1/(workers|plan)$"), lambda _: None)
    cell(page, 5).click()
    page.get_by_label("Notes").fill("Steady")
    page.get_by_label("Your estimate").fill("900")
    let_time_pass(page, 1500)
    cell(page, 4).click()
    page.get_by_label("Your estimate").fill("85")
    press(page, "Skip to week 2")
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()
    cell(page, 5).click()
    expect(page.get_by_label("Notes")).to_have_value("Steady")
    expect(page.get_by_label("Your estimate")).to_have_value("")
    cell(page, 4).click()
    expect(page.get_by_label("Your estimate")).to_have_value("85")


def test_moving_on_in_practice_and_starting_over_on_a_phone(open_browser) -> None:
    page = open_page(open_browser, "/week-1/report", width=375, height=812)
    wait_for_script(page)
    for place in ("#production", "#measures", "#stock", "#coming"):
        scrolled(page)
        assert page.evaluate(SHOWN_ABOVE_LOU, place) > 100, place
        press(page, "Next")
    press(page, "Move on")
    lou_says(page, "This was practice, so nothing is kept.")
    page.get_by_role("link", name="Play alone").click()
    expect(page).to_have_url(re.compile("/solo/new$"))
    page.goto("/week-1")
    wait_for_script(page)
    lou_says(page, "I'm Lou.")

    page.set_viewport_size({"width": 667, "height": 375})
    page.goto("/week-1/report")
    wait_for_script(page)
    scrolled(page)
    expect(page.locator(".lou .bar")).to_be_in_viewport()


def test_leaving_the_report_waits_for_no_place(open_browser) -> None:
    page = new_game(open_browser, width=1440, height=900)
    form = {**week_1_plan(), "do": "send", "based_on": "0"}
    page.request.post(f"{page.url}/plan", form=form)
    page.request.post(f"{page.url}/watched")
    page.reload()
    expect(page).to_have_url(re.compile("/week-1/report$"))
    wait_for_script(page)
    asked: list[Route] = []
    leaving: list[Route] = []
    page.route("**/reading", asked.append)
    page.route("**/week-1", leaving.append)
    for _ in range(4):
        press(page, "Next")
    lou_says(page, "Try it for Mabel")
    skip = page.locator(".lou").get_by_role("button", name="Skip to week 2")
    skip.click(no_wait_after=True)
    page.wait_for_timeout(100)
    asked[0].fulfill(json={"place": "cost"})
    page.wait_for_timeout(300)
    leaving[0].continue_()
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()
    assert [route.request.post_data for route in asked] == ["place=cost&answer="]


def test_only_the_newest_place_is_sent_after_the_first(open_browser) -> None:
    page = new_game(open_browser, width=1440, height=900)
    form = {**week_1_plan(), "do": "send", "based_on": "0"}
    page.request.post(f"{page.url}/plan", form=form)
    page.request.post(f"{page.url}/watched")
    page.reload()
    expect(page).to_have_url(re.compile("/week-1/report$"))
    wait_for_script(page)
    asked: list[Route] = []

    def hold_the_first(route: Route) -> None:
        asked.append(route)
        if len(asked) > 1:
            route.continue_()

    page.route("**/reading", hold_the_first)
    for _ in range(4):
        press(page, "Next")
    lou_says(page, "Try it for Mabel")
    assert len(asked) == 1
    with page.expect_response(
        lambda answer: "place=sum" in str(answer.request.post_data)
    ):
        asked[0].continue_()
    assert len(asked) == 2
    page.reload()
    wait_for_script(page)
    lou_says(page, "Try it for Mabel")


def test_a_link_opened_beside_practice_changes_nothing_in_it(open_browser) -> None:
    page = open_page(open_browser, "/week-1/file?worker=5", width=1440, height=900)
    wait_for_script(page)

    def open_beside(name: str) -> None:
        with page.context.expect_page() as opened:
            link = page.locator(".lou").get_by_role("link", name=name)
            link.click(modifiers=["ControlOrMeta"])
        opened.value.close()

    open_beside("Back to the rules")
    page.get_by_label("Your estimate").fill("65")
    let_time_pass(page, 1500)
    lou_says(page, "This was practice, so nothing is kept.")
    open_beside("Play alone")
    page.reload()
    wait_for_script(page)
    expect(page.get_by_label("Your estimate")).to_have_value("65")


def test_the_browser_asks_before_a_file_is_lost(open_browser, trouble) -> None:
    page = new_game(open_browser, width=1440, height=900)
    cell(page, 5).click()
    page.get_by_label("Your estimate").fill("900")
    page.get_by_label("Your estimate").press("Tab")
    let_time_pass(page, 1500)
    expect(page.locator(".file")).to_contain_text("Enter a whole number from 5 to 200")
    asked = []

    def stay(dialog) -> None:
        asked.append(dialog.type)
        dialog.dismiss()

    page.on("dialog", stay)
    page.close(run_before_unload=True)
    wait_until(lambda: page.evaluate("1") and asked == ["beforeunload"], "No question")
    trouble[:] = [each for each in trouble if "422" not in each]
    press(page, "Skip to week 2")
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()
    assert asked == ["beforeunload"]
