import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.floors import (
    change,
    let_time_pass,
    new_plant,
    open_floor,
    pick,
    says,
    type_in,
    wait_until,
)
from tests.browser.pages import (
    OUT_OF_SIGHT,
    let_it_look,
    open_page,
    wait_for_script,
)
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
    log = page.locator("[data-log] li")
    expect(log.first).to_contain_text("Monday")
    expect(page.locator("[data-log]")).not_to_contain_text("Tuesday")
    for day in ["Tuesday", "Wednesday", "Thursday"]:
        let_time_pass(page, A_DAY)
        expect(page.locator(".dock h2")).to_have_text(day)
        expect(log.filter(has_text=day)).to_have_count(1)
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
    for product, load in played.truck.loads.items():
        row = page.locator("[data-loads] > *").filter(has_text=f"{load.ordered:,}")
        expect(row.first).to_contain_text(product)
    short = played.truck.loads["X"].short
    expect(page.locator("[data-loads]")).to_contain_text(f"{short:,} short")
    expect(page.locator("[data-line]")).to_contain_text(
        f"leaves {played.truck.percent_full}% full"
    )


def test_only_the_latest_of_several_weeks_plays(open_browser) -> None:
    key = new_plant(1, weeks=3, is_watched=False)
    page = open_floor(open_browser, key)
    expect(page).to_have_url(re.compile(r"/weeks/4/watch$"))
    pages = page.evaluate("history.length")
    page.get_by_role("link", name=SKIP).click()
    on_the_report(page, 4)
    assert page.evaluate("history.length") == pages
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
    wait_until(lambda: watched(key) == 2, "Never marked")


def test_reduced_motion_shows_the_way_on_a_slow_site(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_browser().new_page()
    page.clock.install()
    page.emulate_media(reduced_motion="reduce")
    page.route("**/watched", lambda route: None)
    page.route("**/reports/2", lambda route: route.fulfill(status=204))
    page.goto(f"/s/{key}", wait_until="commit")
    way = page.get_by_role("link", name="Open the report")
    expect(way).to_be_visible()
    expect(page.locator(".dock h2")).to_have_text("Results are in")
    expect(page.locator(".plant")).to_be_hidden()
    page.unroute("**/reports/2")
    way.click()
    on_the_report(page, 2)


def test_a_link_opened_in_a_new_tab_is_left_to_the_browser(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_floor(open_browser, key)
    for keys in ["ControlOrMeta", "Shift"]:
        with page.context.expect_page() as opened:
            page.get_by_role("link", name=SKIP).click(modifiers=[keys])
        expect(opened.value.locator("#measures")).to_be_visible()
    expect(page).to_have_url(re.compile(r"/weeks/2/watch$"))
    assert watched(key) == 0


def test_a_plan_is_changed_after_looking_back_at_new_results(open_browser) -> None:
    key = new_plant(1, weeks=1)
    page = open_page(open_browser, f"/s/{key}/reports/2")
    change(key, lambda db, plant: play_weeks(db, plant.game, 1))
    let_it_look(page)
    page.get_by_label("Look back at").select_option("3")
    on_the_report(page, 3)
    page.get_by_role("link", name="Rosa").first.click()
    change_rosas_hours(page, key)


def change_rosas_hours(page: Page, key: str) -> None:
    wait_for_script(page)
    type_in(page, "Hours", "45")
    let_time_pass(page)
    says(page, "Saved.")
    with get_db_context() as db:
        plant = find_plant(db, key)
        plan = plant.plan_for(plant.game.week)
        assert plan and plan.work and plan.work["m3_hours"] == "45"
        assert plant.watched_week < plant.game.week - 1


def run_without_plans(db, plant: Plant) -> None:
    game = plant.game
    run_week(db, game, game.week, choose_for_missing(game))


def test_a_plan_left_alone_gives_way_to_the_results(open_browser) -> None:
    key = new_plant(1)
    page = open_floor(open_browser, key)
    change(key, run_without_plans)
    change(key, lambda db, plant: send_results(db, plant.game, 2))
    let_it_look(page)
    expect(page).to_have_url(re.compile(r"/(weeks/2/watch|reports/2)$"))


def test_a_plan_closed_for_the_run_stays_on_screen(open_browser) -> None:
    key = new_plant(1, weeks=1, is_watched=False)
    page = open_page(open_browser, f"/s/{key}?stay=1")
    wait_for_script(page)
    change(key, run_without_plans)
    let_it_look(page)
    expect(page.locator("#plan[data-locked]")).to_be_attached()
    expect(page).to_have_url(re.compile(rf"/s/{key}$"))


def test_the_last_results_play_for_someone_who_is_waiting(open_browser) -> None:
    key = new_plant(1)

    def shorten(db, plant: Plant) -> None:
        plant.game.weeks = 2

    change(key, shorten)
    change(key, lambda db, plant: send_all(db, plant.game))
    page = open_floor(open_browser, key)

    def end_it(db, plant: Plant) -> None:
        run_week(db, plant.game, 2)
        send_results(db, plant.game, 2)

    change(key, end_it)
    let_it_look(page)
    expect(page).to_have_url(re.compile(r"/(weeks/2/watch|reports/2)$"))
    expect(page.get_by_role("link", name="Plan", exact=True)).to_have_count(0)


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
    expect(page.locator("#place")).to_contain_text("You finished 1st, at ")
    page.goto(f"/s/{key}")
    expect(page).to_have_url(re.compile("/game$"))
    expect(page.locator("#how-it-went h2")).to_have_text("You finished the game")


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
    page.unroute("**/watched")
    page.get_by_role("link", name="Plan week 3").click()
    expect(page.get_by_role("button", name="Send week 3 plan")).to_be_visible()
    wait_for_script(page)
    pick(page, "Rosa")
    change_rosas_hours(page, key)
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
