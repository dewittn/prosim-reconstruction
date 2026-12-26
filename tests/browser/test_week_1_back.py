import json
import re

import pytest
from playwright.sync_api import expect

from tests.browser.floors import pick, type_in
from tests.browser.guide import RINGED, fits, lou_says, new_game, press, scrolled
from tests.browser.hands import drag_from_the_gate
from tests.browser.pages import open_page, wait_for_script
from tests.guided import week_1_plan

PUT_AT_LOUS_EDGE = """place => {
  const box = () => document.querySelector(place).getBoundingClientRect();
  const lou = document.querySelector('.lou').getBoundingClientRect().top;
  const { top, height } = box();
  scrollBy({ top: top + height * 0.75 - lou, behavior: 'instant' });
  const { left, width, top: now } = box();
  return [left + width / 2, now + height * 0.4];
}"""


def test_going_back_on_the_floor_changes_nothing(open_browser) -> None:
    page = new_game(open_browser, width=1440, height=900)
    back = page.locator(".lou").get_by_role("button", name="Back")
    expect(back).to_be_disabled()
    press(page, "Next")
    pick(page, "Storeroom")
    type_in(page, "Regular order, arrives week 4", "10000")
    drag_from_the_gate(page, 9, 9)
    lou_says(page, "set the hours to 40")
    press(page, "Back")
    lou_says(page, "Done: Z on assembly machine 5.")
    press(page, "Back")
    lou_says(page, "Done: Pim on assembly machine 5.")
    fits(page)
    press(page, "Back")
    lou_says(page, "Done: 10000 in the regular order.")
    assert page.evaluate(RINGED) == ["store"]
    back.focus()
    page.keyboard.press("Enter")
    lou_says(page, "I'm Lou.")
    expect(back).to_be_disabled()
    expect(page.locator(".lou")).to_be_focused()
    for text in ["Done: 10000", "Done: Pim", "Done: Z", "set the hours to 40"]:
        press(page, "Next")
        lou_says(page, text)
    expect(page.locator(".lou").get_by_role("button", name="Next")).to_have_count(0)

    for _ in range(3):
        press(page, "Back")
    press(page, "Show me")
    page.keyboard.press("Enter")
    press(page, "Show me")
    page.keyboard.type("9000")
    lou_says(page, "Open the storeroom")
    expect(page.locator("[data-says]")).not_to_contain_text("Done:")
    page.keyboard.press("Enter")
    lou_says(page, "The regular order says 9000. Make it 10000.")
    type_in(page, "Regular order, arrives week 4", "10000")
    lou_says(page, "set the hours to 40")


def test_going_back_through_the_report_and_the_file(open_browser) -> None:
    page = open_page(open_browser, "/week-1/report", width=375, height=812)
    wait_for_script(page)
    expect(page.locator(".lou").get_by_role("button", name="Back")).to_be_disabled()
    for _ in range(4):
        press(page, "Next")
    press(page, "Move on")
    lou_says(page, "That's all I have to show you.")
    fits(page)
    press(page, "Back")
    page.get_by_label("Mabel's pace").fill("80")
    press(page, "Check")
    press(page, "Back")
    lou_says(page, "10,000 in week 4")
    expect(page.get_by_label("Mabel's pace")).to_be_hidden()
    press(page, "Next")
    lou_says(page, "It isn't 80%.")
    press(page, "Try again")
    page.get_by_label("Mabel's pace").fill("65")
    press(page, "Check")
    lou_says(page, "That's right: 65%.")
    press(page, "Back")
    lou_says(page, "Here's how Mabel's pace works out:")
    fits(page)
    page.reload()
    wait_for_script(page)
    lou_says(page, "That's right: 65%.")

    scrolled(page)
    page.get_by_role("link", name="5 Mabel").click()
    expect(page).to_have_url(re.compile("/week-1/file$"))
    wait_for_script(page)
    page.get_by_label("Your estimate").fill("65")
    page.get_by_label("Your estimate").blur()
    lou_says(page, "That's all I have to show you.")
    press(page, "Back")
    lou_says(page, "This is where you keep what you find out.")
    press(page, "Next")
    lou_says(page, "That's all I have to show you.")
    press(page, "Back")
    page.get_by_label("Notes").fill("Steady")
    press(page, "Back")
    expect(page).to_have_url(re.compile("/week-1/report$"))
    wait_for_script(page)
    lou_says(page, "That's right: 65%.")
    scrolled(page)
    page.get_by_role("link", name="5 Mabel").click()
    expect(page).to_have_url(re.compile("/week-1/file$"))
    wait_for_script(page)
    expect(page.get_by_label("Notes")).to_have_value("Steady")
    lou_says(page, "That's all I have to show you.")


@pytest.mark.parametrize("how", ["mouse", "touch"])
@pytest.mark.parametrize("place", ["[data-their-file]", ".dock .go"])
def test_a_press_at_the_edge_of_lou_counts(open_browser, how, place) -> None:
    size = {"width": 375, "height": 667}
    page = open_page(open_browser, "/week-1", has_touch=True, **size)
    if place == ".dock .go":
        plan = {**week_1_plan(), "shown": "place office truck forecast"}
        keep = "plan => sessionStorage.setItem('week 1 practice', plan)"
        page.evaluate(keep, json.dumps(list(plan.items())))
        page.reload()
        lou_says(page, "That's the whole plan for week 1.")
    else:
        page.emulate_media(reduced_motion="reduce")
        page.goto("/week-1/report")
        for _ in range(4):
            press(page, "Next")
        page.get_by_label("Mabel's pace").fill("65")
        press(page, "Check")
        lou_says(page, "That's right: 65%.")
    wait_for_script(page)
    scrolled(page)
    x, y = page.evaluate(PUT_AT_LOUS_EDGE, place)
    (page.mouse.click if how == "mouse" else page.touchscreen.tap)(x, y)
    expect(page).to_have_url(re.compile("/week-1/(file|watch)$"))
