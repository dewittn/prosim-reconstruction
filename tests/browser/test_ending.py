import re
from datetime import datetime, timedelta

from playwright.sync_api import expect

from tests.browser.floors import change, new_plant, open_floor
from tests.browser.pages import OUT_OF_SIGHT, open_page, wait_for_script
from web.games.models import NamesShown, Plant

PICTURE = "document.querySelector('[data-stage]').toDataURL()"
WHEN_FONTS_ARE_IN = "document.fonts.ready.then(() => true)"
A_LONG_TIME = 600_000
UNTIL_THE_NEXT_LANDS = 1900
CUT_OFF = """() => [...document.querySelectorAll('.stage *:not(canvas, .vh)')]
  .filter(each => {
    const { left, right, bottom } = each.getBoundingClientRect();
    return left < 0 || right > innerWidth || bottom > innerHeight;
  })
  .map(each => each.outerHTML.slice(0, 80))"""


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
    page.clock.run_for(UNTIL_THE_NEXT_LANDS)
    assert page.evaluate(PICTURE) == finished
    for width, height in [(1920, 1080), (1440, 900), (768, 1000), (375, 740)]:
        page.set_viewport_size({"width": width, "height": height})
        assert page.evaluate(CUT_OFF) == []
    page.get_by_role("button", name="Full screen").click()
    page.get_by_role("button", name="Leave full screen").click()
    page.get_by_role("button", name="Leave", exact=True).click()
    expect(page.get_by_role("heading", name="Final standings")).to_be_visible()
