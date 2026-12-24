import time

import pytest
from playwright.sync_api import Page, Request, Route, expect

from tests.browser.pages import HIDE, let_it_look, open_page
from tests.rounds import a_class, choose_for_missing
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.running import run_week, undo_run
from web.games.sending import save_work

A_PAUSE = 1100
HELD_REQUESTS_CAN_GO_ON = """
  const asked = window.fetch;
  window.fetch = (address, options) =>
    asked(address, { ...options, keepalive: false });
"""


def new_plant() -> str:
    with get_db_context() as db:
        return a_class(db, 2).plants[0].key


def saved_budget(key: str) -> str:
    with get_db_context() as db:
        [plan] = find_plant(db, key).plans
        return plan.work["quality_budget"]


def wait_for_budget(key: str, amount: str) -> None:
    give_up = time.monotonic() + 5
    while not has_work(key) or saved_budget(key) != amount:
        assert time.monotonic() < give_up, "Never saved"
        time.sleep(0.02)


def has_work(key: str) -> bool:
    with get_db_context() as db:
        return bool(find_plant(db, key).plans)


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
    page.evaluate(HIDE.format("hidden"))
    replace_budget(page, "612")
    says_nothing(page)
    page.clock.run_for(A_PAUSE)
    says(page, "Saved.")
    page.evaluate(HIDE.format("visible"))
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
    wait_for_budget(key, "613")
    let_it_look(page)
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


@pytest.mark.parametrize(
    ("field", "value"),
    [("quality_budget", "999"), ("m3_training", "1"), ("m2_part_type", "3")],
)
def test_typing_before_the_script_is_ready_is_saved(open_browser, field, value) -> None:
    key = new_plant()
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="681"))
        assert find_plant(db, key).plans[0].work.get(field) != value
    context = open_browser()
    context.add_init_script(HELD_REQUESTS_CAN_GO_ON)
    context.add_init_script(HIDE.format("hidden"))
    held: list[Route] = []
    context.route("**/js/plan.js", held.append)
    page = context.new_page()
    page.goto(f"/s/{key}/plan", wait_until="commit")
    if field == "quality_budget":
        replace_budget(page, value)
    elif field == "m3_training":
        page.get_by_label("Train the worker on machine 3").check()
    else:
        page.get_by_label("Machine 2 makes").select_option(value)
    asked: list[Route] = []
    page.route("**/plan", asked.append)
    with page.expect_request(lambda request: request.method == "POST"):
        held.pop().continue_()
    says_nothing(page)
    asked.pop().continue_()
    says(page, "Saved.")
    with get_db_context() as db:
        assert find_plant(db, key).plans[0].work[field] == value


def test_an_untouched_plan_is_not_saved(open_browser) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    let_it_look(page)
    says_nothing(page)
    with get_db_context() as db:
        assert find_plant(db, key).plans == []


def test_leaving_the_page_saves_what_was_typed(open_browser) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "700")
    page.goto("/help")
    wait_for_budget(key, "700")
    page.goto(f"/s/{key}/plan")
    expect(page.get_by_label("Quality budget")).to_have_value("700")

    page.evaluate(
        "() => { const asked = window.fetch; window.kept = [];"
        " window.fetch = (address, options) => {"
        " if (options.method) kept.push(options.keepalive);"
        " return asked(address, options); }; }"
    )
    replace_budget(page, "701")
    page.evaluate("dispatchEvent(new PageTransitionEvent('pagehide'))")
    says(page, "Saved.")
    assert page.evaluate("kept") == [True]


def test_going_back_never_shows_an_older_plan(open_browser) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "710")
    page.get_by_role("button", name="Back to your plant").click()
    wait_for_budget(key, "710")
    let_it_look(page)
    expect(page.get_by_text("saved, but not sent yet")).to_be_visible()
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="711"))
    page.go_back()
    expect(page.get_by_label("Quality budget")).to_have_value("711")
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="712"))
    with page.expect_navigation():
        page.evaluate(
            "dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"
        )
    expect(page.get_by_label("Quality budget")).to_have_value("712")


def test_presses_work_again_after_a_send_that_was_stopped(
    open_browser, trouble
) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    page.evaluate(f"() => {{ {HELD_REQUESTS_CAN_GO_ON} }}")
    held: list[Route] = []

    def hold_sending(route: Route) -> None:
        if "do=send" in (route.request.post_data or ""):
            held.append(route)
        else:
            route.continue_()

    page.route("**/plan", hold_sending)
    send = page.get_by_role("button", name="Send the week 2 plan")
    replace_budget(page, "720")
    with page.expect_request(lambda asked: "do=send" in (asked.post_data or "")):
        send.click()
    page.evaluate("window.stop()")
    says(page, "The site didn't answer")
    replace_budget(page, "721")
    page.get_by_role("button", name="Save for later").click()
    says(page, "Saved.")
    assert saved_budget(key) == "721"
    with page.expect_request(lambda asked: "do=send" in (asked.post_data or "")):
        send.click()
    page.clock.run_for(16000)
    says(page, "The site didn't answer")
    page.unroute("**/plan")
    send.click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    trouble.clear()


def is_a_post(request: Request) -> bool:
    return request.method == "POST"


def hold_the_next_save(page: Page) -> list[Route]:
    page.evaluate(f"() => {{ {HELD_REQUESTS_CAN_GO_ON} }}")
    held: list[Route] = []
    page.route("**/plan", held.append, times=1)
    return held


def test_a_send_pressed_during_a_save_is_sent_once_after_it(open_browser) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "730")
    page.clock.run_for(A_PAUSE)
    says(page, "Saved.")
    held = hold_the_next_save(page)
    with page.expect_request(is_a_post):
        page.get_by_role("button", name="Save for later").click()
    sends: list[str] = []
    page.on(
        "request",
        lambda asked: sends.extend(
            ["send"] if "do=send" in (asked.post_data or "") else []
        ),
    )
    page.get_by_role("button", name="Send the week 2 plan").dblclick()
    assert not is_sent(key)
    held.pop().continue_()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    assert saved_budget(key) == "730"
    assert sends == ["send"]


def test_a_send_pressed_before_a_save_is_refused_is_not_a_second_yes(
    open_browser, trouble
) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="900"))
    held = hold_the_next_save(page)
    with page.expect_request(is_a_post):
        page.get_by_role("button", name="Save for later").click()
    page.get_by_role("button", name="Send the week 2 plan").click()
    held.pop().continue_()
    says(page, "changed in another window")
    let_it_look(page)
    says(page, "changed in another window")
    assert (saved_budget(key), is_sent(key)) == ("900", False)
    trouble.clear()


def test_a_refused_plan_shows_its_mistake_and_can_be_corrected(
    open_browser, trouble
) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    hours = page.get_by_label("Machine 3 hours")
    hours.fill("7")
    page.get_by_role("button", name="Send the week 2 plan").click()
    mistake = page.locator("#plan-problem")
    expect(mistake).to_contain_text("This plan wasn't sent")
    expect(hours).to_have_value("7")
    assert not is_sent(key)
    hours.fill("40")
    page.get_by_role("button", name="Send the week 2 plan").click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    assert is_sent(key)
    trouble.clear()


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
    let_it_look(older)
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
    let_it_look(older)
    says(older, "has been sent")
    replace_budget(older, "102")
    let_it_look(older)
    says(older, "has been sent")
    assert saved_budget(key) == "201"
    trouble.clear()


@pytest.mark.parametrize("press", ["Send the week 2 plan", "Save for later"])
def test_an_untouched_old_window_never_covers_newer_work(
    open_browser, trouble, press
) -> None:
    key = new_plant()
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="681"))
    older, newer = open_plan(open_browser, key), open_plan(open_browser, key)
    replace_budget(newer, "900")
    newer.clock.run_for(A_PAUSE)
    says(newer, "Saved.")

    with older.expect_response(lambda answer: answer.status == 409):
        older.get_by_role("button", name=press).click()
    says(older, "changed in another window")
    let_it_look(older)
    says(older, "changed in another window")
    assert (saved_budget(key), is_sent(key)) == ("900", False)

    older.get_by_role("button", name=press).click()
    if press == "Save for later":
        says(older, "Saved.")
    else:
        expect(older.get_by_text("Your week 2 plan is in.")).to_be_visible()
    assert saved_budget(key) == "681"
    assert is_sent(key) == (press != "Save for later")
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
    with page.expect_event("requestfailed"):
        page.get_by_role("button", name="Send the week 2 plan").click()
    says(page, "Not saved yet. The site can't be reached")
    page.unroute("**/s/**")
    let_it_look(page)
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
    let_it_look(page)
    says(page, "Week 2 is being run")
    replace_budget(page, "401")
    let_it_look(page)
    says(page, "Week 2 is being run")
    page.get_by_role("button", name="Send the week 2 plan").click()
    expect(page.get_by_label("Quality budget")).to_have_value("401")
    assert saved_budget(key) == "400"
    with get_db_context() as db:
        undo_run(db, find_plant(db, key).game, 2)
    let_it_look(page)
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
