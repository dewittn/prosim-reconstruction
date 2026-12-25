import re
from datetime import datetime, timedelta

import pytest
from playwright.sync_api import expect

from tests.browser.floors import change, new_plant, open_floor
from tests.browser.pages import OUT_OF_SIGHT, open_page, wait_for_script
from tests.test_ending import finished
from web.database.session import get_db_context
from web.games.models import NamesShown, Plant

PICTURE = "document.querySelector('[data-stage]').toDataURL()"
WHEN_FONTS_ARE_IN = "document.fonts.ready.then(() => true)"
A_LONG_TIME = 600_000
UNTIL_THE_NEXT_LANDS = 1900
UNTIL_NOTHING_IS_SAID = 6000
CUT_OFF = """() => [...document.querySelectorAll('.stage *:not(canvas, .vh)')]
  .filter(each => {
    const { left, right, bottom } = each.getBoundingClientRect();
    const isTooLow = bottom + scrollY > document.documentElement.scrollHeight;
    return left < 0 || right > innerWidth || isTooLow;
  })
  .map(each => each.outerHTML.slice(0, 80))"""
IS_DRAWN = """() => {
  const stage = document.querySelector('[data-stage]');
  const copy = new OffscreenCanvas(1, stage.height);
  const pen = copy.getContext('2d', { willReadFrequently: true });
  pen.drawImage(stage, 0, 0);
  const { data } = pen.getImageData(0, 0, 1, stage.height);
  return data.every((value, index) => index % 4 < 3 || value === 255);
}"""
ABOVE_THE_PLACE = """() => [...document.querySelectorAll('.nth')].map(each =>
  each.getBoundingClientRect().top
  - each.parentElement.getBoundingClientRect().top)"""
WRITE_DOWN_WHAT_IS_SAID = """() => {
  const place = document.querySelector('[data-said-aloud]');
  window.heard = [];
  new MutationObserver(() => heard.push(place.textContent))
    .observe(place, { childList: true });
}"""
SIZES = [(1920, 1080, 480), (1440, 900, 360), (768, 1000, 256), (375, 740, 188)]
NO_CANVAS = "HTMLCanvasElement.prototype.getContext = () => null"
COME_BACK_FROM_MEMORY = (
    "dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))"
)
NEVER = "new Promise(() => {})"
FONTS_THAT_NEVER_COME = (
    f"Object.defineProperty(document, 'fonts', {{ value: {{ ready: {NEVER} }} }})"
)


def finish(key: str, names: NamesShown = NamesShown.COMPANY) -> str:
    told = []

    def end_it(db, plant: Plant) -> None:
        plant.game.weeks = plant.game.week - 1
        plant.game.names_shown = names
        told.append(f"/t/{plant.game.teacher_key}")

    change(key, end_it)
    return told[0]


def test_a_student_moves_around_a_finished_game(open_browser) -> None:
    key = new_plant(3, weeks=3)
    finish(key)
    page = open_floor(open_browser, key)
    expect(page).to_have_url(re.compile("/game$"))
    expect(page.locator("#chart svg .chosen text")).to_be_visible()
    expect(page.locator("[data-stage]")).to_have_attribute("height", "116")
    for width in (375, 768, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate(OUT_OF_SIGHT) == []
    page.get_by_role("link", name="Week 3").click()
    expect(page.locator("#measures")).to_contain_text("Week 3")
    page.get_by_role("link", name="Week 4").click()
    expect(page.locator("#place")).to_contain_text("You finished")
    page.get_by_role("link", name="How it went").click()
    wait_for_script(page)
    page.get_by_role("button", name="Classic").click()
    expect(page.get_by_role("heading", name="Final standings")).to_be_visible()
    wait_for_script(page)
    page.get_by_role("button", name="Floor").click()
    expect(page.locator("#how-it-went")).to_be_visible()


def test_a_teacher_takes_the_results_and_looks_back(open_browser) -> None:
    teacher = finish(new_plant(9, weeks=1))
    page = open_page(open_browser, f"{teacher}/standings")
    with page.expect_download() as download:
        page.get_by_role("link", name="Download results").click()
    assert download.value.suggested_filename == "Monday class results.csv"
    page.get_by_role("link", name="Week 2").click()
    expect(page.get_by_role("heading", name="Week 2 results")).to_be_visible()
    wait_for_script(page)
    page.get_by_role("link", name="Efficiency").click()
    expect(page).to_have_url(re.compile(r"/weeks/2\?sort=efficiency$"))


def test_the_winners_come_down_one_by_one(open_browser) -> None:
    teacher = finish(new_plant(3, weeks=1), NamesShown.OWN_PLACE)
    page = open_page(open_browser, f"{teacher}/standings", width=1920, height=1080)
    page.get_by_role("link", name="Show the winners on the big screen").click()
    page.clock.pause_at(datetime.now() + timedelta(hours=1))
    page.get_by_role("button", name="Show the winners").click()
    wait_for_script(page)
    page.evaluate(WHEN_FONTS_ARE_IN)
    page.evaluate(WRITE_DOWN_WHAT_IS_SAID)
    figures = page.locator(".plates strong")
    said = page.get_by_role("status")
    expect(page.get_by_text("3rd place")).to_be_visible()
    assert figures.filter(visible=True).count() == 0
    page.clock.run_for(UNTIL_THE_NEXT_LANDS)
    expect(said).to_contain_text("3rd place: Company")
    page.clock.fast_forward(A_LONG_TIME)
    assert figures.filter(visible=True).count() == 1
    page.emulate_media(reduced_motion="reduce")
    expect(said).to_contain_text("1st place: Company")
    expect(figures.filter(visible=True)).to_have_count(3)
    finished = page.evaluate(PICTURE)
    page.clock.run_for(UNTIL_NOTHING_IS_SAID)
    assert page.evaluate(PICTURE) == finished
    expect(said).to_be_empty()
    heard = " ".join(page.evaluate("heard"))
    assert sorted(re.findall(r"(\w+) place:", heard)) == ["1st", "2nd", "3rd"]
    page.get_by_role("button", name="Full screen").click()
    page.get_by_role("button", name="Leave full screen").click()
    page.get_by_role("button", name="Leave", exact=True).click()
    expect(page.get_by_role("heading", name="Final standings")).to_be_visible()
    page.go_back()
    expect(page.get_by_role("heading", name="Show the winners?")).to_be_visible()
    expect(page.locator(".plates")).to_have_count(0)


def a_finished_class(scores: list[float], name: str = "W" * 24) -> str:
    with get_db_context() as db:
        game = finished(db, scores, names=NamesShown.STUDENT)
        game.name = name
        game.plants[-1].company_name = "Red Kiln & Daughters Manufacturing Works"
        db.commit()
        return f"/t/{game.teacher_key}/winners"


@pytest.mark.parametrize(
    "scores",
    [[50 + number for number in range(25)], [70] * 25, [70, 60, 60, 60], [70, 70, 60]],
    ids=["25 companies", "25 level", "three level in second", "two level in first"],
)
def test_the_podium_fits_every_screen(open_browser, scores) -> None:
    page = open_page(open_browser, "/")
    page.emulate_media(reduced_motion="reduce")
    page.goto(a_finished_class(scores))
    wait_for_script(page)
    figures = page.locator(".plates strong").filter(visible=True)
    expect(figures).to_have_count(page.locator("[data-plate]").count())
    for width, height, drawn in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        stage = page.locator("[data-stage]")
        expect(stage).to_have_attribute("width", str(drawn))
        assert page.evaluate(IS_DRAWN), width
        assert page.evaluate(CUT_OFF) == [], width
        assert len(set(page.evaluate(ABOVE_THE_PLACE))) == 1, width
        if width == 1920:
            assert page.evaluate("document.documentElement.scrollHeight") == height
    with page.expect_event("domcontentloaded"):
        page.evaluate(COME_BACK_FROM_MEMORY)


@pytest.mark.parametrize(
    ("blocked", "broken"),
    [
        ("podium.css", ""),
        ("", "delete window.ResizeObserver"),
        ("", NO_CANVAS),
        ("", FONTS_THAT_NEVER_COME),
        ("winners.js", ""),
    ],
    ids=["no styles", "no observer", "no canvas", "no fonts", "no script"],
)
def test_the_names_show_even_when_the_show_can_not(
    open_browser, trouble, blocked, broken
) -> None:
    page = open_page(open_browser, "/")
    if blocked:
        page.route(f"**/{blocked}", lambda route: route.abort())
    page.add_init_script(broken)
    page.goto(a_finished_class([70, 60, 50]))
    figures = page.locator(".plates strong").filter(visible=True)
    if blocked == "winners.js":
        expect(figures).to_have_count(0)
        page.evaluate("document.getAnimations().forEach(each => each.finish())")
    else:
        wait_for_script(page)
        page.clock.run_for(9000)
    expect(figures).to_have_count(3)
    assert page.evaluate("document.documentElement.scrollHeight") < 1000
    trouble.clear()


def test_a_room_that_follows_the_canvas_has_no_show(open_browser) -> None:
    page = open_page(open_browser, "/")
    only_a_scale = {"body": ":root { --k: 2; }", "content_type": "text/css"}
    page.route("**/podium.css", lambda route: route.fulfill(**only_a_scale))
    page.goto(a_finished_class([70, 60, 50]))
    wait_for_script(page)
    expect(page.locator("[data-stage]")).to_have_count(0)
    expect(page.locator(".plates strong").filter(visible=True)).to_have_count(3)


def test_the_names_show_when_the_show_stops_halfway(open_browser) -> None:
    page = open_page(open_browser, "/")
    page.clock.pause_at(datetime.now() + timedelta(hours=1))
    page.goto(a_finished_class([70, 60, 50]))
    wait_for_script(page)
    page.evaluate(WHEN_FONTS_ARE_IN)
    page.clock.run_for(UNTIL_THE_NEXT_LANDS)
    figures = page.locator(".plates strong").filter(visible=True)
    expect(figures).to_have_count(1)
    page.evaluate(NO_CANVAS)
    page.clock.run_for(100)
    expect(figures).to_have_count(3)


def test_the_names_show_without_scripts(chromium, site) -> None:
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    page.goto(a_finished_class([70, 60, 50]))
    expect(page.locator(".plates strong").filter(visible=True)).to_have_count(3)
    context.close()


def test_how_it_went_opens_without_the_podium(open_browser, trouble) -> None:
    key = new_plant(2, weeks=1)
    finish(key)
    page = open_page(open_browser, "/")
    page.route("**/podium.css", lambda route: route.abort())
    page.goto(f"/s/{key}/game")
    expect(page.locator("#chart svg .chosen text")).to_be_visible()
    expect(page.locator("[data-stage]")).to_have_count(0)
    trouble.clear()
