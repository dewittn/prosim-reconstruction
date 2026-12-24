import pytest
from playwright.sync_api import Page, Route, expect

from tests.browser.pages import A_LOOK, open_page
from tests.rounds import a_class, choose_for_missing
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.running import run_week, undo_run

A_PAUSE = 1100


def new_plant() -> str:
    with get_db_context() as db:
        return a_class(db, 2).plants[0].key


def saved_budget(key: str) -> str:
    with get_db_context() as db:
        [plan] = find_plant(db, key).plans
        return plan.work["quality_budget"]


def is_sent(key: str) -> bool:
    with get_db_context() as db:
        return any(plan.sent_at for plan in find_plant(db, key).plans)


def open_plan(open_browser, key: str) -> Page:
    return open_page(open_browser, f"/s/{key}/plan")


def says(page: Page, text: str) -> None:
    expect(page.locator("[data-save-state]")).to_contain_text(text)


def says_nothing(page: Page) -> None:
    expect(page.locator("[data-save-state]")).to_have_text("")


def type_budget(page: Page, amount: str) -> None:
    page.get_by_label("Quality budget").press_sequentially(amount)


def replace_budget(page: Page, amount: str) -> None:
    page.get_by_label("Quality budget").select_text()
    type_budget(page, amount)


def test_a_plan_saves_itself_and_says_so_only_then(open_browser) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    says_nothing(page)
    replace_budget(page, "612")
    says_nothing(page)
    page.clock.run_for(A_PAUSE)
    says(page, "Saved.")
    assert saved_budget(key) == "612"
    page.get_by_label("Machine 1 hours").press("ArrowUp")
    says_nothing(page)
    page.get_by_label("Machine 2 makes").select_option("Z'")
    says(page, "Saved.")
    page.reload()
    says(page, "Saved.")
    expect(page.get_by_label("Quality budget")).to_have_value("612")
    expect(page.get_by_label("Machine 2 makes")).to_have_value("3")

    replace_budget(page, "613")
    page.get_by_role("button", name="Back to your plant").click()
    expect(page.get_by_text("saved, but not sent yet")).to_be_visible()
    assert saved_budget(key) == "613"
    page.get_by_role("button", name="Plan week 2").click()
    replace_budget(page, "614")
    page.get_by_label("Quality budget").press("Enter")
    expect(page.get_by_label("Quality budget")).to_have_value("614")
    says(page, "Saved.")
    assert not is_sent(key)
    replace_budget(page, "615")
    page.get_by_role("button", name="Send the week 2 plan").click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    assert saved_budget(key) == "615"


def test_two_windows_do_not_undo_each_other(open_browser, trouble) -> None:
    key = new_plant()
    older, newer = open_plan(open_browser, key), open_plan(open_browser, key)
    replace_budget(newer, "200")
    newer.clock.run_for(A_PAUSE)
    says(newer, "Saved.")

    replace_budget(older, "100")
    older.clock.run_for(A_PAUSE)
    says(older, "changed in another window")
    replace_budget(older, "101")
    older.clock.run_for(A_LOOK)
    says(older, "changed in another window")
    assert saved_budget(key) == "200"
    older.get_by_role("button", name="Save for later").click()
    says(older, "Saved.")
    expect(older.get_by_label("Quality budget")).to_have_value("101")
    assert saved_budget(key) == "101"

    replace_budget(newer, "201")
    newer.get_by_role("button", name="Send the week 2 plan").click()
    says(newer, "changed in another window")
    assert not is_sent(key)
    newer.get_by_role("button", name="Send the week 2 plan").click()
    expect(newer.get_by_text("Your week 2 plan is in.")).to_be_visible()
    older.clock.run_for(A_LOOK)
    says(older, "has been sent")
    replace_budget(older, "102")
    older.clock.run_for(A_LOOK)
    says(older, "has been sent")
    assert saved_budget(key) == "201"
    trouble.clear()


@pytest.mark.parametrize("reaches_the_site", [True, False])
def test_a_save_without_an_answer_is_tried_again(
    open_browser, trouble, reaches_the_site
) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)

    def lose(route: Route) -> None:
        if reaches_the_site and route.request.method == "POST":
            route.fetch(max_redirects=0)
        route.abort()

    page.route("**/s/**", lose)
    replace_budget(page, "300")
    page.clock.run_for(A_PAUSE)
    says(page, "Not saved yet. The site can't be reached")
    replace_budget(page, "301")
    page.get_by_role("button", name="Send the week 2 plan").click()
    says(page, "Not saved yet. The site can't be reached")
    page.unroute("**/s/**")
    page.clock.run_for(A_LOOK)
    says(page, "Saved.")
    assert saved_budget(key) == "301"
    assert not is_sent(key)
    trouble.clear()


def test_an_open_plan_is_told_when_the_week_is_run(open_browser, trouble) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "400")
    page.clock.run_for(A_PAUSE)
    says(page, "Saved.")
    with get_db_context() as db:
        game = find_plant(db, key).game
        run_week(db, game, 2, choose_for_missing(game))
    page.clock.run_for(A_LOOK)
    says(page, "Week 2 is being run")
    replace_budget(page, "401")
    page.clock.run_for(A_LOOK)
    says(page, "Week 2 is being run")
    page.get_by_role("button", name="Send the week 2 plan").click()
    expect(page.get_by_label("Quality budget")).to_have_value("401")
    assert saved_budget(key) == "400"
    with get_db_context() as db:
        undo_run(db, find_plant(db, key).game, 2)
    page.clock.run_for(A_LOOK)
    says(page, "Saved.")
    assert saved_budget(key) == "401"


def test_a_plan_works_without_scripts(chromium, site) -> None:
    key = new_plant()
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    page.goto(f"/s/{key}/plan")
    says_nothing(page)
    replace_budget(page, "500")
    page.get_by_role("button", name="Save for later").click()
    says(page, "Saved.")
    expect(page.get_by_label("Quality budget")).to_have_value("500")
    page.get_by_role("button", name="Send the week 2 plan").click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    page.get_by_role("button", name="Take it back").click()
    expect(page.get_by_label("Quality budget")).to_have_value("500")
    assert not is_sent(key)
    context.close()
