import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page, expect

from tests.browser.floors import new_plant as new_floor
from tests.browser.floors import open_floor, pick, saved_work, type_in, wait_until
from tests.browser.pages import (
    OUT_OF_SIGHT,
    let_it_look,
    new_game,
    open_page,
    wait_for_script,
)
from tests.guided import bring_to, note_place
from tests.languages import marked
from tests.rounds import a_class
from tests.site import typed_plan
from web.app import app
from web.database.session import get_db_context
from web.games.links import find_class, find_plant
from web.games.sending import save_work, send_plan
from web.games.solo import start_solo

KEEP_FOR_ANOTHER_PAGE = """sessionStorage.setItem(
  "typed before the page reopened", JSON.stringify(["/elsewhere", "Zoe"])
)"""
TYPE_WHILE_LEAVING = """more => navigation.addEventListener("navigate", () => {
  document.getElementById("students").value += more;
}, { once: true })"""
WIDER = "document.documentElement.scrollWidth > innerWidth"

pytestmark = pytest.mark.usefixtures("languages")


def new_classic() -> str:
    with get_db_context() as db:
        return a_class(db, 2).plants[0].key


def choose(page: Page, language: str) -> None:
    page.get_by_role("button", name="Language: ").click()
    page.get_by_role("dialog").get_by_role("button", name=language, exact=True).click()


def speaks(page: Page, code: str) -> None:
    expect(page.locator(f"html[lang='{code}']")).to_be_attached()


def set_language(key: str, code: str) -> None:
    with get_db_context() as db:
        find_plant(db, key).language = code
        db.commit()


def test_a_half_typed_plan_survives_the_change_in_classic(open_browser) -> None:
    key = new_classic()
    page = open_page(open_browser, f"/s/{key}", width=375, height=812)
    wait_for_script(page)
    page.get_by_label("Part machine 3 hours").fill("lots")
    choose(page, "Esperanto")
    speaks(page, "eo")
    expect(page.get_by_label("Part machine 3 hours")).to_have_value("lots")
    wait_for_script(page)
    opener = page.get_by_role("button", name="Language: Esperanto")
    opener.focus()
    opener.press("Enter")
    chosen = page.get_by_role("dialog").locator("[aria-current]")
    expect(chosen).to_have_text("Esperanto")
    assert not page.evaluate(WIDER)
    page.keyboard.press("Escape")
    expect(chosen).to_be_hidden()

    page.get_by_label("Part machine 3 hours").fill("7")
    set_language(key, "en")
    let_it_look(page)
    speaks(page, "en")
    expect(page.get_by_label("Part machine 3 hours")).to_have_value("7")


def test_a_half_typed_plan_survives_the_change_on_the_floor(open_browser) -> None:
    key = new_floor()
    page = open_floor(open_browser, key, width=375, height=812)
    assert page.evaluate(OUT_OF_SIGHT) == []
    pick(page, "Office")
    type_in(page, "Quality checks", "812.5")
    choose(page, "Esperanto")
    speaks(page, "eo")
    assert saved_work(key)["quality_budget"] == "812.5"
    wait_for_script(page)
    assert page.evaluate(OUT_OF_SIGHT) == []

    pick(page, "«Office»")
    type_in(page, "«Quality checks»", "640")
    set_language(key, "en")
    let_it_look(page)
    speaks(page, "en")
    wait_until(lambda: saved_work(key)["quality_budget"] == "640", "Not saved")


def test_the_language_changes_without_scripts(chromium, site) -> None:
    classic, floor = new_classic(), new_floor()
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    for key in (classic, floor):
        page.goto(f"/s/{key}")
        page.get_by_label("Part machine 3 hours").fill("lots")
        choose(page, "Esperanto")
        speaks(page, "eo")
        expect(page.get_by_label("Part machine 3 hours")).to_have_value("lots")
        page.get_by_label("Part machine 3 hours").fill("7")
        page.get_by_label("Part machine 3 hours").press("Enter")
        expect(page.get_by_text(marked("Saved."), exact=True)).to_be_visible()
        assert saved_work(key)["m3_hours"] == "7"
        speaks(page, "eo")
    page.goto("/")
    page.get_by_role("button", name="Esperanto").click()
    speaks(page, "eo")
    change_on_the_naming_page(page, new_student())
    context.close()


def new_student() -> str:
    with get_db_context() as db:
        plant = a_class(db, 1).plants[0]
        plant.company_name = None
        db.commit()
        return plant.key


def change_on_the_naming_page(page: Page, key: str) -> None:
    page.goto(f"/s/{key}")
    box = page.locator("[name=company_name]")
    box.fill("Half typ")
    page.get_by_role("button", name="Esperanto").click()
    speaks(page, "eo")
    expect(box).to_have_value("Half typ")
    with get_db_context() as db:
        plant = find_plant(db, key)
        assert (plant.company_name, plant.language) == (None, "eo")


def test_what_is_typed_in_week_1_outlasts_a_change(open_browser) -> None:
    page = open_browser().new_page()
    change_on_the_naming_page(page, new_student())
    with get_db_context() as db:
        plant = start_solo(db, "Harbor Works", 8, ["balanced"], has_a_guide=True)
        key = plant.key
    client = TestClient(app, follow_redirects=False)
    bring_to(client, f"/s/{key}", "watched")
    note_place(client, f"/s/{key}/week-1", "sum")
    page.goto(f"/s/{key}/week-1/report")
    wait_for_script(page)
    pace = page.locator("[name=pace]")
    expect(pace).to_be_visible()
    pace.fill("88")
    posts: list[str] = []
    page.on(
        "request",
        lambda request: posts.append(request.url) if request.method == "POST" else None,
    )
    choose(page, "Esperanto")
    speaks(page, "eo")
    assert [each.rpartition("/")[2] for each in posts] == ["language"]
    expect(pace).to_have_value("88")
    page.reload()
    wait_for_script(page)
    expect(pace).to_have_value("")


def test_a_change_that_cannot_be_saved_leaves_the_page(open_browser, trouble) -> None:
    key = new_classic()
    page = open_page(open_browser, f"/s/{key}")
    wait_for_script(page)
    page.get_by_label("Quality Planning").fill("600")
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2))
    page.route("**/language", lambda route: route.abort())
    page.route("**/plan", lambda route: route.abort())
    choose(page, "Esperanto")
    expect(page.locator("[data-message]")).to_contain_text("language wasn't changed")
    speaks(page, "en")
    expect(page.get_by_label("Quality Planning")).to_have_value("600")
    trouble.clear()


def test_a_newer_plan_and_a_new_language_lose_nothing_and_never_mix(
    open_browser, trouble
) -> None:
    key = new_classic()
    page = open_page(open_browser, f"/s/{key}")
    wait_for_script(page)
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="900"))
    set_language(key, "eo")
    page.get_by_label("Quality Planning").fill("600")
    for _ in range(2):
        let_it_look(page)
        state = page.locator("[data-save-state]")
        expect(state).to_contain_text("changed in another window")
        expect(state).to_contain_text("See the newer plan")
        speaks(page, "en")
        expect(page.locator("body")).not_to_contain_text("«")
        expect(page.get_by_label("Quality Planning")).to_have_value("600")
    assert saved_work(key)["quality_budget"] == "900"
    page.get_by_role("button", name="Save for later").click()
    let_it_look(page)
    speaks(page, "eo")
    expect(page.get_by_label("Quality Planning")).to_have_value("600")
    assert saved_work(key)["quality_budget"] == "600"

    wait_for_script(page)
    newer = typed_plan(2, quality_budget="901")
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, newer)
    set_language(key, "en")
    page.get_by_label("Quality Planning").fill("601")
    let_it_look(page)
    with get_db_context() as db:
        send_plan(db, find_plant(db, key), 2, newer)
    let_it_look(page)
    expect(page.locator("[data-save-state]")).to_contain_text("has been sent")
    speaks(page, "eo")
    expect(page.get_by_label("Quality Planning")).to_have_value("601")
    trouble.clear()


def test_names_being_typed_outlast_a_change_of_the_class(open_browser) -> None:
    key = new_game(2)
    page = open_page(open_browser, f"/t/{key}")
    wait_for_script(page)
    page.get_by_role("link", name="Students").click()
    box = page.locator("#students")
    box.fill("Dee")
    with get_db_context() as db:
        find_class(db, key).language = "eo"
        db.commit()
    page.evaluate(TYPE_WHILE_LEAVING, " and Eli")
    let_it_look(page)
    speaks(page, "eo")
    expect(box).to_have_value("Dee and Eli")

    wait_for_script(page)
    page.evaluate(KEEP_FOR_ANOTHER_PAGE)
    page.goto(f"/t/{key}/students")
    wait_for_script(page)
    expect(box).to_have_value("")
