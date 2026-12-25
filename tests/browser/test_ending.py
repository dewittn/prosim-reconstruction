import re

from playwright.sync_api import expect

from tests.browser.floors import change, new_plant, open_floor
from tests.browser.pages import OUT_OF_SIGHT, open_page, wait_for_script
from web.games.models import Plant


def finish(key: str) -> str:
    told = []

    def end_it(db, plant: Plant) -> None:
        plant.game.weeks = plant.game.week - 1
        told.append(f"/t/{plant.game.teacher_key}")

    change(key, end_it)
    return told[0]


def test_a_student_moves_around_a_finished_game(open_browser) -> None:
    key = new_plant(3, weeks=3)
    finish(key)
    page = open_floor(open_browser, key)
    expect(page).to_have_url(re.compile("/game$"))
    expect(page.locator("#chart svg .chosen text")).to_be_visible()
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
