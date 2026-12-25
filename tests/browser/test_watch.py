import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.floors import (
    change,
    let_time_pass,
    new_plant,
    open_floor,
)
from tests.browser.pages import OUT_OF_SIGHT, wait_for_script
from tests.rounds import choose_for_missing, play_weeks, send_all
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import FillIn, Plant
from web.games.running import run_week, send_results
from web.games.weeks_played import What, view_week_played

A_DAY = 1800
WHOLE_WEEK = 9200
WITH_ITS_TRUCK = 11000
SKIP = "Skip to the report"


def now_showing(page: Page) -> str:
    return page.locator(".dock h2").inner_text()


def on_the_report(page: Page, week: int) -> None:
    expect(page).to_have_url(re.compile(rf"/reports/{week}$"))
    wait_for_script(page)
    expect(page.locator("#measures")).to_contain_text(f"Week {week}")


def watched(key: str) -> int:
    with get_db_context() as db:
        return find_plant(db, key).watched_week


def with_a_breakdown() -> tuple[str, str]:
    for students in range(1, 6):
        key = new_plant(students, weeks=1, is_watched=False)
        with get_db_context() as db:
            for plant in find_plant(db, key).game.plants:
                played = view_week_played(plant, 2)
                assert played
                for event in played.happened:
                    if event.what == What.BROKE_DOWN:
                        return plant.key, "machine has stopped. The repair takes"
    raise AssertionError("No breakdown in any plant")


def test_the_week_plays_once_from_monday_to_friday(open_browser) -> None:
    key, stopped = with_a_breakdown()
    page = open_floor(open_browser, key)
    expect(page).to_have_url(re.compile(r"/weeks/2/watch$"))
    expect(page.locator(".dock h2")).to_have_text("Monday")
    expect(page.locator("[data-log]")).not_to_contain_text("Tuesday")
    for day in ["Tuesday", "Wednesday", "Thursday"]:
        let_time_pass(page, A_DAY)
        expect(page.locator(".dock h2")).to_have_text(day)
        if day == "Wednesday":
            expect(page.locator("[data-line]")).to_contain_text(stopped)
    assert watched(key) == 0
    let_time_pass(page, WITH_ITS_TRUCK)
    on_the_report(page, 2)
    assert watched(key) == 2
    page.get_by_role("link", name="Plan week 3").click()
    expect(page.get_by_role("button", name="Send week 3 plan")).to_be_visible()

    page.goto(f"/s/{key}/reports/2")
    wait_for_script(page)
    page.get_by_role("link", name="Watch week 2 again").click()
    expect(page.locator(".dock h2")).to_have_text("Monday")
    wait_for_script(page)
    page.get_by_role("link", name=SKIP).click()
    on_the_report(page, 2)
    page.goto(f"/s/{key}")
    expect(page.get_by_role("button", name="Send week 3 plan")).to_be_visible()


def test_it_ends_with_the_reports_stock_and_a_loaded_truck(open_browser) -> None:
    key = new_plant(1, weeks=3, is_watched=False)
    page = open_floor(open_browser, key)
    expect(page).to_have_url(re.compile(r"/weeks/4/watch$"))
    with get_db_context() as db:
        played = view_week_played(find_plant(db, key), 4)
    assert played and played.truck
    expect(page.locator('[data-stock="X"]')).to_have_text(
        f"{played.products['X'].start:,}"
    )
    let_time_pass(page, 8600)
    for product, stock in played.products.items():
        expect(page.locator(f'[data-stock="{product}"]')).to_have_text(f"{stock.end:,}")
    expect(page.locator('[data-stock="raw"]')).to_have_text(
        f"{played.raw_materials.end:,}"
    )
    short = played.truck.loads["X"].short
    expect(page.locator("[data-loads]")).to_contain_text(f"{short:,} short")
    expect(page.locator("[data-line]")).to_contain_text(
        f"leaves {played.truck.percent_full}% full"
    )


def test_only_the_latest_of_several_weeks_plays(open_browser) -> None:
    key = new_plant(1, weeks=3, is_watched=False)
    page = open_floor(open_browser, key)
    expect(page).to_have_url(re.compile(r"/weeks/4/watch$"))
    page.get_by_role("link", name=SKIP).click()
    on_the_report(page, 4)
    page.goto(f"/s/{key}")
    expect(page.get_by_role("button", name="Send week 5 plan")).to_be_visible()


def test_what_was_watched_goes_along_to_another_device(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_floor(open_browser, key)
    page.get_by_role("link", name=SKIP).click()
    on_the_report(page, 2)
    other = open_floor(open_browser, key, width=375, height=812)
    expect(other.get_by_role("button", name="Send week 3 plan")).to_be_visible()


@pytest.mark.parametrize(
    ("tab", "seen"),
    [
        ("Plan", "Send week 3 plan"),
        ("Report", "Production"),
        ("Standings", "After week 2"),
    ],
)
def test_a_tab_works_while_the_week_plays(open_browser, tab, seen) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_floor(open_browser, key)
    page.get_by_role("link", name=tab, exact=True).click()
    expect(page.get_by_text(seen)).to_be_visible()
    assert watched(key) == 2


def test_reduced_motion_goes_straight_to_the_result(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_browser().new_page()
    page.emulate_media(reduced_motion="reduce")
    page.goto(f"/s/{key}")
    on_the_report(page, 2)
    expect(page.get_by_role("link", name="Watch week 2 again")).to_be_hidden()
    assert watched(key) == 2


def test_motion_reduced_halfway_ends_the_week(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_floor(open_browser, key)
    let_time_pass(page, A_DAY)
    page.emulate_media(reduced_motion="reduce")
    on_the_report(page, 2)


def test_the_last_week_plays_too(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)

    def end_it(db, plant: Plant) -> None:
        plant.game.weeks = 2

    change(key, end_it)
    page = open_floor(open_browser, key)
    expect(page).to_have_url(re.compile(r"/weeks/2/watch$"))
    expect(page.get_by_role("link", name="Plan", exact=True)).to_have_count(0)
    page.get_by_role("link", name=SKIP).click()
    on_the_report(page, 2)
    expect(page.locator("#place")).to_have_text("You finished 1st.")
    page.goto(f"/s/{key}")
    expect(page.get_by_text("Final standings")).to_be_visible()


@pytest.mark.parametrize("how", list(FillIn))
def test_a_filled_in_week_plays_and_says_so(open_browser, how) -> None:
    key = new_plant(2)

    def miss(db, plant: Plant) -> None:
        send_all(db, plant.game, but=(1,))
        run_week(db, plant.game, 2, choose_for_missing(plant.game, how))
        send_results(db, plant.game, 2)

    change(key, miss)
    page = open_floor(open_browser, key)
    expect(page.locator(".notices")).to_contain_text("Your teacher ran the week")
    if how == FillIn.IDLE:
        expect(page.locator("[data-line]")).to_have_text(
            "Every machine is off this week."
        )
    page.get_by_role("link", name=SKIP).click()
    on_the_report(page, 2)
    expect(page.locator("#filled-in")).to_be_visible()


def test_the_page_goes_on_when_the_mark_is_not_answered(open_browser, trouble) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_floor(open_browser, key)
    page.route("**/watched", lambda route: route.abort())
    page.get_by_role("link", name=SKIP).click()
    on_the_report(page, 2)
    assert trouble
    trouble.clear()


def test_the_switch_leaves_the_week_for_classic(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_floor(open_browser, key)
    page.get_by_role("button", name="Classic").click()
    expect(page.locator("pre")).to_have_accessible_name("Week 2 report")
    assert watched(key) == 2


def test_a_week_read_in_classic_does_not_play_later(open_browser) -> None:
    key = new_plant(1)
    page = open_floor(open_browser, key)
    page.get_by_role("button", name="Classic").click()
    expect(page.get_by_label("Quality Planning")).to_be_visible()
    change(key, lambda db, plant: play_weeks(db, plant.game, 1))
    page.goto(f"/s/{key}")
    expect(page.get_by_text("Week 3 plan").first).to_be_visible()
    page.get_by_role("button", name="Floor").click()
    expect(page.locator(".dock h2")).to_have_text("Truck for week 4")


def test_without_scripts_the_week_is_read_in_classic(chromium: Browser, site) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    page.goto(f"/s/{key}")
    expect(page.locator(".sheet")).to_be_visible()
    context.close()


@pytest.mark.parametrize("size", [(1440, 900), (768, 1024), (375, 812)])
def test_nothing_is_cut_off_while_it_plays(open_browser, size) -> None:
    key = new_plant(1, weeks=3, is_watched=False)
    page = open_floor(open_browser, key, width=size[0], height=size[1])
    expect(page.get_by_role("link", name=SKIP)).to_be_in_viewport()
    for _ in range(4):
        let_time_pass(page, A_DAY)
        assert page.evaluate(OUT_OF_SIGHT) == []
    assert page.evaluate("document.documentElement.scrollWidth") <= size[0]
