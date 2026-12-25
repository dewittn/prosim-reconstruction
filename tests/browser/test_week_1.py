import re

from playwright.sync_api import Page, expect

from tests.browser.floors import let_time_pass, pick, type_in
from tests.browser.hands import cell, drag_from_the_gate
from tests.browser.pages import OUT_OF_SIGHT, open_page, wait_for_script

RINGED = """() => [...document.querySelectorAll('main *')]
  .filter(each => getComputedStyle(each).outlineColor === 'rgb(255, 193, 59)')
  .filter(each => getComputedStyle(each).outlineStyle === 'solid')
  .map(each => each.id || each.dataset.room || each.dataset.machine
    || each.dataset.check || each.className)"""
COUNT_WHAT_LOU_SAYS = """() => {
  window.timesLouSpoke = 0;
  new MutationObserver(() => { window.timesLouSpoke += 1; }).observe(
    document.querySelector('[data-says]'),
    { childList: true, characterData: true, subtree: true });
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


def explained(page: Page) -> None:
    for text in ["The office has two budgets", "A truck collects", "a forecast of"]:
        lou_says(page, text)
        fits(page)
        press(page, "Next")
    lou_says(page, "That's the whole plan for week 1.")


def test_week_1_by_mouse_with_a_change_put_back(open_browser) -> None:
    page = new_game(open_browser, width=1440, height=900)
    lou_says(page, "I'm Lou.")
    press(page, "Next")
    lou_says(page, "10,000 in the regular order")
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
    expect(page.locator("#measures")).to_contain_text("$44,693")
    page.get_by_role("button", name="Start week 2").click()
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()
    expect(page.locator(".lou")).to_have_count(0)


def test_practice_by_touch_on_a_phone(open_browser) -> None:
    page = open_page(open_browser, "/rules", has_touch=True, width=375, height=553)
    page.get_by_role("link", name="Play week 1 with a guide").tap()
    wait_for_script(page)
    fits(page)
    page.locator(".lou").get_by_role("button", name="Next").tap()
    show = page.locator(".lou").get_by_role("button", name="Show me")

    def tap_what_lou_shows() -> None:
        show.tap()
        let_time_pass(page)
        page.wait_for_function(f"!({UNDER_LOU})()")
        page.locator(":focus").tap()

    tap_what_lou_shows()
    type_in(page, "Regular order, arrives week 4", "10000")
    page.reload()
    wait_for_script(page)
    lou_says(page, "Pim is at the gate")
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
    explained(page)
    page.get_by_role("button", name="Run week 1").tap()
    expect(page).to_have_url(re.compile("/week-1/watch$"))
    wait_for_script(page)
    page.get_by_role("link", name="Skip to the report").tap()
    expect(page.get_by_role("link", name="Play alone")).to_be_visible()
    expect(page.locator("#measures")).to_contain_text("$44,693")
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
    lou_says(page, "10,000 in the regular order")
    use_what_lou_shows()
    go_to("Show me")
    expect(page.locator("#raw_materials_regular")).to_be_focused()
    page.evaluate(COUNT_WHAT_LOU_SAYS)
    keys.press("ControlOrMeta+A")
    keys.type("1000")
    let_time_pass(page, 1000)
    assert page.evaluate("timesLouSpoke") == 0
    keys.type("0")
    lou_says(page, "Pim is at the gate")
    expect(page.locator("#raw_materials_regular")).to_be_focused()
    for _ in range(4):
        use_what_lou_shows()
    lou_says(page, "set the hours to 40")
    assert page.evaluate("timesLouSpoke") == 2
    go_to("Show me")
    keys.press("ControlOrMeta+A")
    keys.type("40")
    lou_says(page, "Train while working")
    use_what_lou_shows("Space")
    explained(page)
    motion = "getComputedStyle(document.querySelector('.dock .go')).animationName"
    assert page.evaluate(motion) == "none"
    use_what_lou_shows()
    expect(page.locator("#measures")).to_contain_text("$44,693")
    page.get_by_role("button", name="Start week 2").focus()
    keys.press("Enter")
    expect(page.get_by_role("button", name="Run week 2")).to_be_visible()
