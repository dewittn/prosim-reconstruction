import re

from fastapi.testclient import TestClient
from playwright.sync_api import Locator, Page, expect

from tests.browser.floors import let_time_pass
from tests.browser.hands import cell, pick_up
from tests.browser.pages import open_page, wait_for_script
from tests.guided import bring_to
from tests.languages import make_language, marked_around_values
from tests.leftovers import CLASS, COMPANY, NAMED, STUDENTS
from tests.rounds import a_class, play_weeks
from web.app import app
from web.database.session import get_db_context
from web.games.links import find_class, find_plant
from web.games.models import NamesShown, View
from web.games.solo import start_solo

A_DAY = 1800
SHOWN = """() => {
  const WRITTEN_IN = ["aria-label", "placeholder", "title", "alt"];
  WRITTEN_IN.push("data-done", "data-said", "data-says-saved", "data-file-words");
  const words = [document.title];
  const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (texts.nextNode()) {
    const { data, parentElement } = texts.currentNode;
    if (!parentElement.closest("script, style, noscript")) words.push(data.trim());
  }
  for (const each of document.body.querySelectorAll("*")) {
    for (const name of WRITTEN_IN) {
      words.push(each.getAttribute(name) ?? "");
    }
  }
  return words;
}"""
SAID = re.compile(r"⟦[^⟦⟧]*⟧")
A_LETTER = re.compile(r"[^\W\d_]")
AN_ADDRESS = re.compile(r"https?://\S+")


def all_said(page: Page, *needed: str) -> None:
    for place in needed:
        expect(page.locator(place).first).to_contain_text("⟦")
    shown = page.evaluate(SHOWN)
    assert any("⟦" in text for text in shown)
    unsaid = [text for text in shown if A_LETTER.search(without_names(text))]
    assert unsaid == []


def without_names(text: str) -> str:
    return NAMED.sub(" ", SAID.sub(" ", AN_ADDRESS.sub(" ", text)))


def a_guided_plant() -> str:
    with get_db_context() as db:
        key = start_solo(db, COMPANY, 8, ["balanced"], has_a_guide=True).key
        find_plant(db, key).language = "eo"
        db.commit()
    return key


def look_through_the_floor(page: Page) -> None:
    all_said(page, "[data-says]", "[data-rooms]", "[data-keys]")
    for room in ["store", "shelf", "office", "gate", "truck"]:
        cell_of(page, room).click()
        all_said(page, "[data-file]")
    cell(page, 1).click()
    all_said(page, "[data-file]")
    pick_up(page).click()
    all_said(page, "[data-hand]", "[data-spoken]")
    cell(page, 2).hover()
    all_said(page, ".held .tag")
    page.keyboard.press("Escape")
    all_said(page, "[data-spoken]")


def cell_of(page: Page, room: str) -> Locator:
    return page.locator(f'.cell[data-room="{room}"]')


def watch_the_week(page: Page) -> None:
    for day in ["Lundo", "Mardo", "Merkredo", "Ĵaŭdo", "Vendredo"]:
        expect(page.locator("h2[data-day]")).to_have_text(day)
        all_said(page, "[data-log]", "[data-line]")
        let_time_pass(page, A_DAY)


def read_the_report(page: Page) -> None:
    all_said(page, "[data-says]", "[data-keys]")
    for _ in range(4):
        page.locator('[data-keys] [data-lou-act="next"]').click()
        all_said(page, "[data-says]")
    page.locator("[name=pace]").fill("80")
    page.locator("[name=pace]").press("Enter")
    all_said(page, '[data-lou-act="try again"]')


def test_every_page_is_whole_in_the_players_language(open_browser, languages) -> None:
    make_language(languages, write=marked_around_values)
    key = a_guided_plant()
    client = TestClient(app, follow_redirects=False)
    bring_to(client, f"/s/{key}", "planning")
    page = open_page(open_browser, f"/s/{key}/week-1", width=1440, height=900)
    wait_for_script(page)
    look_through_the_floor(page)

    bring_to(client, f"/s/{key}", "sent")
    page.goto(f"/s/{key}/week-1")
    wait_for_script(page)
    watch_the_week(page)
    expect(page).to_have_url(re.compile("/week-1/report$"))
    wait_for_script(page)
    read_the_report(page)
    watch_the_teachers_week(page)


def a_teachers_class() -> str:
    with get_db_context() as db:
        game = a_class(db, len(STUDENTS), View.FLOOR)
        game.name, game.language = CLASS, "eo"
        for plant, student in zip(game.plants, STUDENTS, strict=True):
            plant.student_name, plant.company_name = student, f"{COMPANY} {student}"
        db.commit()
        play_weeks(db, game, 1)
        db.commit()
        return game.teacher_key


def finish(teacher_key: str) -> None:
    with get_db_context() as db:
        game = find_class(db, teacher_key)
        game.weeks, game.names_shown = game.week - 1, NamesShown.OWN_PLACE
        db.commit()


def watch_the_teachers_week(page: Page) -> None:
    key = a_teachers_class()
    page.goto(f"/t/{key}")
    wait_for_script(page)
    all_said(page, "main")

    finish(key)
    page.emulate_media(reduced_motion="reduce")
    page.goto(f"/t/{key}/winners")
    all_said(page, "main")
    page.get_by_role("button", name="⟦Show the winners⟧").click()
    wait_for_script(page)
    expect(page.locator(".plates strong").filter(visible=True)).to_have_count(3)
    page.locator("[data-whole-screen]").click()
    expect(page.locator("[data-whole-screen]")).to_have_text("⟦Leave full screen⟧")
    all_said(page, ".plates")
