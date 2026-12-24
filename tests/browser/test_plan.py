import re
import time

import pytest
from playwright.sync_api import Locator, Page, Request, Route, expect

from tests.browser.pages import A_LOOK, HIDE, let_it_look, open_page, wait_for_script
from tests.rounds import a_class, choose_for_missing
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.rules import choose_due_time
from web.games.running import run_week, send_results, undo_run
from web.games.sending import save_work, send_plan

A_PAUSE = 1100
SEND = "Send week 2 plan"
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
    return open_page(open_browser, f"/s/{key}")


def says(page: Page, text: str) -> None:
    expect(page.locator("[data-save-state]")).to_contain_text(text)


def says_nothing(page: Page) -> None:
    expect(page.locator("[data-save-state]")).to_have_text("")


def type_budget(page: Page, amount: str) -> None:
    page.get_by_label("Quality Planning").press_sequentially(amount)


def replace_budget(page: Page, amount: str) -> None:
    page.get_by_label("Quality Planning").select_text()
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
    page.get_by_label("Part machine 1 hours").press("End")
    page.get_by_label("Part machine 1 hours").press_sequentially(".5")
    says_nothing(page)
    page.get_by_label("Part machine 2 part").select_option("Z'")
    says(page, "Saved.")
    page.reload()
    says(page, "Saved.")
    expect(page.get_by_label("Quality Planning")).to_have_value("612")
    expect(page.get_by_label("Part machine 2 part")).to_have_value("3")

    replace_budget(page, "613")
    page.get_by_role("link", name="Week 1 report").click()
    wait_for_budget(key, "613")
    expect(page.locator("pre")).to_be_visible()
    page.get_by_role("link", name="Week 2 plan").click()
    expect(page.get_by_label("Quality Planning")).to_have_value("613")
    replace_budget(page, "614")
    page.get_by_label("Quality Planning").press("Enter")
    expect(page.get_by_label("Quality Planning")).to_have_value("614")
    says(page, "Saved.")
    assert not is_sent(key)
    replace_budget(page, "615")
    page.get_by_role("button", name=SEND).click()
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
    page.goto(f"/s/{key}", wait_until="commit")
    if field == "quality_budget":
        replace_budget(page, value)
    elif field == "m3_training":
        page.get_by_label("Part machine 3 work or train").select_option("Train")
    else:
        page.get_by_label("Part machine 2 part").select_option(value)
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
    page.goto("/rules")
    wait_for_budget(key, "700")
    page.goto(f"/s/{key}")
    expect(page.get_by_label("Quality Planning")).to_have_value("700")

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
    page.get_by_role("link", name="Week 1 report").click()
    wait_for_budget(key, "710")
    expect(page.locator("pre")).to_be_visible()
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="711"))
    page.go_back()
    expect(page.get_by_label("Quality Planning")).to_have_value("711")
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="712"))
    with page.expect_navigation():
        page.evaluate(
            "dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"
        )
    expect(page.get_by_label("Quality Planning")).to_have_value("712")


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
    send = page.get_by_role("button", name=SEND)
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
    page.get_by_role("button", name=SEND).dblclick()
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
    page.get_by_role("button", name=SEND).click()
    held.pop().continue_()
    says(page, "changed in another window")
    let_it_look(page)
    says(page, "changed in another window")
    assert (saved_budget(key), is_sent(key)) == ("900", False)
    trouble.clear()


def test_a_refused_plan_shows_its_mistakes_and_can_be_corrected(open_browser) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    hours = page.get_by_label("Part machine 3 hours")
    budget = page.get_by_label("Quality Planning")
    hours.fill("7")
    budget.fill("lots")
    page.get_by_role("button", name=SEND).click()
    mistakes = page.locator("#mistakes")
    expect(mistakes).to_contain_text("plan wasn't sent. 2 boxes need a change.")
    expect(mistakes).to_be_focused()
    expect(hours).to_have_accessible_description("Hours: Enter 0, or 20 to 60.")
    expect(budget).to_have_accessible_description(
        "Enter a number, 0 or more, like 10000."
    )
    page.reload()
    expect(mistakes).to_be_visible()
    expect(hours).to_have_value("7")
    expect(budget).to_have_value("lots")
    page.get_by_role("link", name="Week 1 report").click()
    expect(page.locator("pre")).to_be_visible()
    page.go_back()
    expect(mistakes).to_be_visible()
    expect(hours).to_have_value("7")
    hours.fill("40")
    page.get_by_role("button", name=SEND).click()
    expect(mistakes).to_contain_text("1 box needs a change.")
    expect(hours).to_have_value("40")
    assert not is_sent(key)
    budget.fill("800")
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    assert is_sent(key)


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
    expect(older.get_by_label("Quality Planning")).to_have_value("101")
    assert saved_budget(key) == "101"

    replace_budget(newer, "201")
    newer.get_by_role("button", name=SEND).click()
    says(newer, "changed in another window")
    assert not is_sent(key)
    newer.get_by_role("button", name=SEND).click()
    expect(newer.get_by_text("Your week 2 plan is in.")).to_be_visible()
    replace_budget(older, "102")
    let_it_look(older)
    says(older, "has been sent")
    expect(older.get_by_label("Quality Planning")).to_have_value("102")
    let_it_look(older)
    says(older, "has been sent")
    assert saved_budget(key) == "201"
    trouble.clear()


@pytest.mark.parametrize("press", [SEND, "Save for later"])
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
        page.get_by_role("button", name=SEND).click()
    says(page, "Not saved yet. The site can't be reached")
    page.unroute("**/s/**")
    let_it_look(page)
    says(page, "Saved.")
    assert saved_budget(key) == "301"
    assert not is_sent(key)
    trouble.clear()


def link_in(page: Page, place: str, name: str) -> Locator:
    return page.locator(place).get_by_role("link", name=name)


def test_the_newer_plan_is_one_link_away(open_browser, trouble) -> None:
    key = new_plant()
    older = open_plan(open_browser, key)
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="900"))
    replace_budget(older, "100")
    older.clock.run_for(A_PAUSE)
    says(older, "Press the same button again to keep this one instead.")
    link_in(older, "[data-save-state]", "See the newer plan").click()
    expect(older.get_by_label("Quality Planning")).to_have_value("900")
    assert saved_budget(key) == "900"

    wait_for_script(older)
    replace_budget(older, "101")
    with get_db_context() as db:
        send_plan(db, find_plant(db, key), 2, typed_plan(2, quality_budget="901"))
    let_it_look(older)
    says(older, "has been sent from another window.")
    link_in(older, "[data-save-state]", "See this page as it is now").click()
    expect(older.get_by_text("Your week 2 plan is in.")).to_be_visible()
    expect(older.get_by_label("Quality Planning")).to_have_value("901")
    assert saved_budget(key) == "901"
    trouble.clear()


def test_the_newer_plan_is_one_link_away_without_scripts(chromium, site) -> None:
    key = new_plant()
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    page.goto(f"/s/{key}")
    with get_db_context() as db:
        save_work(db, find_plant(db, key), 2, typed_plan(2, quality_budget="900"))
    replace_budget(page, "100")
    page.get_by_role("button", name="Save for later").click()
    problem = page.locator("#plan-problem")
    expect(problem).to_contain_text("changed in another window")
    expect(problem).not_to_contain_text(re.compile("reload", re.IGNORECASE))
    link_in(page, "#plan-problem", "See the newer plan").click()
    expect(problem).to_have_count(0)
    expect(page.get_by_label("Quality Planning")).to_have_value("900")
    page.reload()
    expect(page.get_by_label("Quality Planning")).to_have_value("900")
    assert saved_budget(key) == "900"
    context.close()


def test_an_open_plan_is_told_when_the_week_is_run(open_browser, trouble) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "400")
    page.clock.run_for(A_PAUSE)
    says(page, "Saved.")
    with get_db_context() as db:
        game = find_plant(db, key).game
        run_week(db, game, 2, choose_for_missing(game))
    replace_budget(page, "401")
    let_it_look(page)
    says(page, "Week 2 is being run")
    let_it_look(page)
    says(page, "Week 2 is being run")
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_label("Quality Planning")).to_have_value("401")
    assert saved_budget(key) == "400"
    with get_db_context() as db:
        undo_run(db, find_plant(db, key).game, 2)
    let_it_look(page)
    says(page, "Saved.")
    assert saved_budget(key) == "401"
    trouble.clear()


@pytest.mark.parametrize("is_sent_back", [False, True])
def test_a_send_that_came_too_late_is_never_taken_for_sent(
    open_browser, trouble, is_sent_back
) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "405")
    page.clock.run_for(A_PAUSE)
    says(page, "Saved.")
    with get_db_context() as db:
        game = find_plant(db, key).game
        run_week(db, game, 2, choose_for_missing(game))
        if is_sent_back:
            send_results(db, game, 2)
    page.get_by_role("button", name=SEND).click()
    says(page, "Week 2 has already been run" if is_sent_back else "is being run")
    page.clock.run_for(A_LOOK)
    if is_sent_back:
        expect(page.get_by_text("You started a week 2 plan and didn't")).to_be_visible()
        expect(page.get_by_role("button", name="Send week 3 plan")).to_be_visible()
    else:
        expect(page.get_by_text("You didn't send a week 2 plan.")).to_be_visible()
        expect(page.get_by_text("It wasn't sent.")).to_be_visible()
        expect(page.get_by_label("Quality Planning")).to_have_value("405")
        expect(page.get_by_label("Quality Planning")).to_be_disabled()
    trouble.clear()


def test_an_open_plan_with_nothing_unsaved_turns_into_the_locked_sheet(
    open_browser,
) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "410")
    page.clock.run_for(A_PAUSE)
    says(page, "Saved.")
    with get_db_context() as db:
        game = find_plant(db, key).game
        run_week(db, game, 2, choose_for_missing(game))
    page.clock.run_for(A_LOOK)
    expect(page.get_by_text("You didn't send a week 2 plan.")).to_be_visible()
    expect(page.get_by_label("Quality Planning")).to_have_value("410")
    expect(page.get_by_label("Quality Planning")).to_be_disabled()
    wait_for_script(page)
    with get_db_context() as db:
        undo_run(db, find_plant(db, key).game, 2)
    page.clock.run_for(A_LOOK)
    expect(page.get_by_role("button", name=SEND)).to_be_visible()
    expect(page.get_by_label("Quality Planning")).to_have_value("410")
    expect(page.get_by_label("Quality Planning")).to_be_enabled()


def test_a_save_answered_after_the_week_is_over_stays_in_its_own_week(
    open_browser,
) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)

    def answer_late(route: Route) -> None:
        route.fetch(max_redirects=0)
        with get_db_context() as db:
            game = find_plant(db, key).game
            run_week(db, game, 2, choose_for_missing(game))
            send_results(db, game, 2)
        week_3 = page.request.get(f"/s/{key}")
        route.fulfill(body=week_3.text(), content_type="text/html")

    page.route("**/plan", answer_late, times=1)
    replace_budget(page, "420")
    page.clock.run_for(A_PAUSE)
    says(page, "This week can't be changed from here any more.")
    expect(page.get_by_label("Quality Planning")).to_have_value("420")
    page.clock.run_for(A_LOOK)
    expect(page.get_by_role("button", name="Send week 3 plan")).to_be_visible()
    with get_db_context() as db:
        assert find_plant(db, key).plan_for(3) is None


def test_a_new_due_time_shows_without_touching_what_is_typed(open_browser) -> None:
    key = new_plant()
    page = open_plan(open_browser, key)
    replace_budget(page, "lots")
    with get_db_context() as db:
        choose_due_time(db, find_plant(db, key).game, 4, "17:00", "America/New_York")
    let_it_look(page)
    expect(page.get_by_text("Plans are due Friday")).to_be_visible()
    expect(page.get_by_label("Quality Planning")).to_have_value("lots")
    expect(page.get_by_label("Quality Planning")).to_be_focused()


def test_a_plan_works_without_scripts(chromium, site) -> None:
    key = new_plant()
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    page.goto(f"/s/{key}")
    says_nothing(page)
    replace_budget(page, "500")
    page.get_by_role("button", name="Save for later").click()
    says(page, "Saved.")
    expect(page.get_by_label("Quality Planning")).to_have_value("500")
    page.get_by_label("Part machine 3 hours").fill("7")
    page.get_by_role("button", name=SEND).click()
    expect(page.locator("#mistakes")).to_contain_text("1 box needs a change.")
    expect(page.get_by_text("Changes save as you go.")).to_be_hidden()
    page.get_by_label("Part machine 3 hours").fill("40")
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    page.get_by_role("button", name="Take it back").click()
    expect(page.get_by_label("Quality Planning")).to_have_value("500")
    assert not is_sent(key)
    context.close()
