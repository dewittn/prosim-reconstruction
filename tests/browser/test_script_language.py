import json
import re

from fastapi.testclient import TestClient
from playwright.sync_api import Locator, Page, expect

from tests.browser.floors import let_time_pass
from tests.browser.hands import cell, pick_up
from tests.browser.pages import open_page, wait_for_script
from tests.guided import bring_to
from tests.languages import make_language, marked_around_values
from web.app import app
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.solo import start_solo

A_DAY = 1800
WRITTEN_BY_SCRIPTS = (
    "[data-rooms], [data-file], [data-loads], [data-cost], [data-forecast],"
    " [data-hand], [data-spoken], [data-says], [data-keys], .held .tag,"
    " [data-log], [data-days], [data-line], [data-day]"
)
WORDS_IN = """places => [...document.querySelectorAll(places)].flatMap(place => {
  const kept = document.querySelector("[data-keep-link]")?.innerHTML.trim();
  const texts = document.createTreeWalker(place, NodeFilter.SHOW_TEXT);
  const words = [];
  while (texts.nextNode()) {
    const { data, parentElement } = texts.currentNode;
    const paragraph = parentElement.closest("p")?.innerHTML.trim();
    if (!kept || paragraph !== kept) words.push(data.trim());
  }
  for (const each of place.querySelectorAll("*")) {
    for (const name of ["aria-label", "placeholder", "title"]) {
      words.push(each.getAttribute(name) ?? "");
    }
  }
  return words;
})"""
SAID = re.compile(r"⟦[^⟦⟧]*⟧")
A_WORD = re.compile(r"[^\W\d_]+")


def all_said(page: Page, names: set[str], *needed: str) -> None:
    for place in needed:
        expect(page.locator(place).first).to_contain_text("⟦")
    shown = page.evaluate(WORDS_IN, WRITTEN_BY_SCRIPTS)
    unsaid = {
        text: words
        for text in shown
        if (words := set(A_WORD.findall(SAID.sub(" ", text))) - names)
    }
    assert unsaid == {}


def a_guided_plant() -> str:
    with get_db_context() as db:
        key = start_solo(db, "Harbor Works", 8, ["balanced"], has_a_guide=True).key
        find_plant(db, key).language = "eo"
        db.commit()
    return key


def names_on(page: Page) -> set[str]:
    facts = json.loads(page.locator("[data-facts]").text_content() or "{}")
    workers = facts["floor"]["workers"].values()
    return {"X", "Y", "Z", *(each["name"] for each in workers)}


def look_through_the_floor(page: Page, names: set[str]) -> None:
    all_said(page, names, "[data-says]", "[data-rooms]", "[data-keys]")
    for room in ["store", "shelf", "office", "gate", "truck"]:
        cell_of(page, room).click()
        all_said(page, names, "[data-file]")
    cell(page, 1).click()
    all_said(page, names, "[data-file]")
    pick_up(page).click()
    all_said(page, names, "[data-hand]", "[data-spoken]")
    cell(page, 2).hover()
    all_said(page, names, ".held .tag")
    page.keyboard.press("Escape")
    all_said(page, names, "[data-spoken]")


def cell_of(page: Page, room: str) -> Locator:
    return page.locator(f'.cell[data-room="{room}"]')


def watch_the_week(page: Page, names: set[str]) -> None:
    for _ in range(5):
        all_said(page, names, "[data-log]", "[data-line]", "[data-days]")
        let_time_pass(page, A_DAY)


def read_the_report(page: Page, names: set[str]) -> None:
    all_said(page, names, "[data-says]", "[data-keys]")
    for _ in range(4):
        page.locator('[data-keys] [data-lou-act="next"]').click()
        all_said(page, names, "[data-says]")
    page.locator("[name=pace]").fill("80")
    page.locator("[name=pace]").press("Enter")
    all_said(page, names, '[data-lou-act="try again"]')


def test_what_scripts_write_is_in_the_players_language(open_browser, languages) -> None:
    make_language(languages, write=marked_around_values)
    key = a_guided_plant()
    client = TestClient(app, follow_redirects=False)
    bring_to(client, f"/s/{key}", "planning")
    page = open_page(open_browser, f"/s/{key}/week-1", width=1440, height=900)
    wait_for_script(page)
    names = names_on(page)
    look_through_the_floor(page, names)

    bring_to(client, f"/s/{key}", "sent")
    page.goto(f"/s/{key}/week-1")
    wait_for_script(page)
    watch_the_week(page, names)
    expect(page).to_have_url(re.compile("/week-1/report$"))
    wait_for_script(page)
    read_the_report(page, names)
