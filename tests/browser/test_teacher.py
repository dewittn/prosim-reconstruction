import re

import pytest
from playwright.sync_api import Locator, Route, expect

from tests.browser.pages import (
    A_LOOK,
    HIDE,
    OUT_OF_SIGHT,
    in_one_step,
    let_it_look,
    new_game,
    only_presses,
    open_page,
    send,
)
from tests.rounds import SAME_LUCK, choose_for_missing, play_weeks
from web.database.session import get_db_context
from web.games.classes import name_company, start_class
from web.games.links import find_class
from web.games.running import run_week, send_results
from web.games.sending import take_back

STAND_STILL = """addEventListener('DOMContentLoaded', () => {
  const still = document.createElement('style');
  still.textContent = '* { animation-play-state: paused !important }';
  document.head.append(still);
})"""
MOST_ANNOUNCED = """() => {
  window.announced = [];
  for (const live of document.querySelectorAll('[role="status"], [role="alert"]')) {
    new MutationObserver(() => announced.push(live.textContent.trim())).observe(
      live, { childList: true, characterData: true, subtree: true });
  }
}"""


def test_a_teacher_runs_a_week(open_browser) -> None:
    key = new_game(3)
    page = open_page(open_browser, f"/t/{key}")
    run = page.locator("#run")
    expect(run).to_be_disabled()
    page.get_by_role("button", name="Run it without any plans").click()
    question = page.get_by_role("dialog", name="3 students haven't sent a plan")
    question.get_by_role("button", name="Wait for them").click()
    expect(question).to_be_hidden()

    page.evaluate(MOST_ANNOUNCED)
    send(key, but=(2,))
    let_it_look(page)
    expect(run).to_be_enabled()
    expect(page.locator("#rack-in")).to_contain_text("Company 1")
    let_it_look(page)
    let_it_look(page)
    assert page.evaluate("announced") == [
        "Student 2 isn't in yet. Running now would skip a week of their decisions."
    ]

    page.get_by_role("button", name="Remind Student 2").click()
    expect(page.locator(".toast")).to_contain_text("Student 2 is copied")
    text = page.evaluate("navigator.clipboard.readText()")
    assert text.startswith("Hi Student 2, your week 2 plan for Monday class")
    assert "/s/" in text and text.count("http") == 1
    told = page.locator("#rack-out .slot:not(.empty)")
    expect(told).to_contain_text("Reminder copied. Hasn't opened week 2")
    let_it_look(page)
    expect(told).to_contain_text("Reminder copied. Hasn't opened week 2")

    run.click()
    question = page.get_by_role("dialog", name="Student 2 hasn't sent a plan")
    question.get_by_label("Leave the plant idle").check()
    with get_db_context() as db:
        take_back(db, find_class(db, key).plants[0], 2)
    let_it_look(page)
    expect(question.get_by_label("Leave the plant idle")).to_be_checked()
    question.get_by_role("button", name="Run week 2 anyway").click()
    asked_again = page.get_by_role("dialog", name="2 students haven't sent a plan")
    expect(asked_again).to_contain_text("The list changed")
    expect(page.locator("dialog:modal")).to_be_visible()
    page.add_init_script(STAND_STILL)
    asked_again.get_by_role("button", name="Run week 2 anyway").click()

    expect(page.locator("#running")).to_be_visible()
    page.emulate_media(reduced_motion="reduce")
    expect(page.get_by_role("button", name="Undo this run")).to_be_visible()
    expect(page).not_to_have_url(re.compile("just"))
    page.get_by_role("button", name="Undo this run").click()
    page.locator("#run").click()
    page.get_by_role("button", name="Run week 2 anyway").click()
    page.get_by_role("button", name="Send results to students").click()
    expect(page.get_by_text("Week 2 is back with the class.")).to_be_visible()


def test_the_page_keeps_its_place_while_it_changes(open_browser) -> None:
    key = new_game(25, weeks=1)
    page = open_page(open_browser, f"/t/{key}", width=1440, height=900)
    lowest = page.evaluate(
        "Math.max(...[...document.querySelectorAll('.rack, .run')]"
        ".map(each => each.getBoundingClientRect().bottom))"
    )
    assert lowest <= 900
    card = page.locator("#card-7")
    card.click()
    expect(page.locator("#about")).to_contain_text("Student 7")
    page.set_viewport_size({"width": 1440, "height": 500})
    page.evaluate("scrollTo(0, 120)")
    send(key, but=(3,))
    let_it_look(page)
    expect(page.locator("#rack-in #card-7")).to_be_focused()
    expect(card).to_have_class("card picked")
    expect(page.locator("#about")).to_contain_text("Truck forecast")
    assert page.evaluate("scrollY") == 120
    page.get_by_role("link", name="Show all 24 plans").click()
    expect(page.locator("#plans tbody tr")).to_have_count(24)
    let_it_look(page)
    expect(page.locator("#plans tbody tr")).to_have_count(24)
    expect(card).to_have_class("card picked")


def test_a_long_name_wraps_on_its_card(open_browser) -> None:
    key = new_game(2)
    with get_db_context() as db, in_one_step(db):
        for plant in find_class(db, key).plants:
            plant.student_name = "María Fernanda Rodríguez"
            plant.company_name = "Industrias Rodríguez y Compañía"
    send(key, but=(2,))
    page = open_page(open_browser, f"/t/{key}", width=375, height=812)
    expect(page.locator(".card")).to_have_count(2)
    cut_off = """[...document.querySelectorAll('.slot, .card, .who > *')]
      .filter(each => getComputedStyle(each).display !== 'inline')
      .filter(each => each.scrollWidth > each.clientWidth
        || !each.closest('.who') && each.scrollHeight > each.clientHeight)
      .map(each => each.outerHTML.slice(0, 80))"""
    assert page.evaluate(cut_off) == []


def test_an_open_question_and_a_notice_outlast_a_look(open_browser, trouble) -> None:
    key = new_game(2)
    send(key, but=(2,))
    page = open_page(open_browser, f"/t/{key}")
    page.get_by_role("button", name="Remind Student 2").click()
    card = page.locator("#rack-out [data-key=out-2]")
    expect(card).to_contain_text("Reminder copied. Hasn't opened week 2")
    page.locator("#run").click()
    question = page.get_by_role("dialog", name="Student 2 hasn't sent a plan")
    send(key, but=(1,))
    let_it_look(page)
    expect(page.get_by_text("Everyone is in.")).to_be_visible()
    expect(question).to_be_visible()
    page.route("**/t/**", only_presses)
    question.get_by_role("button", name="Wait for Student").click()
    expect(page.locator("#missing-plans")).to_have_count(0)

    with get_db_context() as db:
        run_week(db, find_class(db, key), 2)
    page.locator("#run").click()
    notice = page.locator("#problem")
    expect(notice).to_contain_text("already been run")
    page.unroute("**/t/**")
    let_it_look(page)
    let_it_look(page)
    expect(notice).to_be_visible()
    with get_db_context() as db:
        send_results(db, find_class(db, key), 2)
    let_it_look(page)
    expect(page.get_by_text("Week 3 is open. No plans yet.")).to_be_visible()
    expect(notice).to_have_count(0)
    expect(card).not_to_contain_text("Reminder copied")
    page.get_by_role("button", name="Remind Student 2").click()
    expect(card).to_contain_text("Reminder copied. Hasn't opened week 3")
    trouble.clear()


def test_a_finished_class_is_followed_to_the_standings(open_browser) -> None:
    key = new_game(2)
    page = open_page(open_browser, f"/t/{key}")
    with get_db_context() as db, in_one_step(db):
        game = find_class(db, key)
        game.weeks = 2
        db.commit()
        play_weeks(db, game, 1)
    page.clock.run_for(A_LOOK)
    expect(page.get_by_role("heading", name="Final standings")).to_be_visible()
    assert page.url.endswith("/standings")


def test_a_look_that_is_never_answered_holds_nothing_up(open_browser) -> None:
    key = new_game(9)
    page = open_page(open_browser, f"/t/{key}")
    held: list[Route] = []

    def hold(route: Route) -> None:
        held.append(route)

    def wait_until_held(count: int) -> None:
        while len(held) < count:
            page.wait_for_timeout(10)

    page.route("**/t/**", hold, times=1)
    page.clock.run_for(A_LOOK)
    wait_until_held(1)
    page.locator("#card-7").click()
    expect(page.locator("#about")).to_contain_text("Student 7")

    page.route("**/t/**", hold, times=1)
    page.clock.run_for(A_LOOK)
    wait_until_held(2)
    send(key)
    page.clock.run_for(A_LOOK * 2)
    let_it_look(page)
    expect(page.get_by_text("Everyone is in.")).to_be_visible()
    expect(page.locator("#about")).to_contain_text("Student 7")


def test_a_site_out_of_reach_is_told_once_until_it_is_back(
    open_browser, trouble
) -> None:
    key = new_game(1)
    page = open_page(open_browser, f"/t/{key}")
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    page.evaluate(HIDE.format("hidden"))
    page.clock.run_for(A_LOOK * 3)
    assert asked == []
    page.evaluate(HIDE.format("visible"))

    said = page.locator(".toast")
    page.route("**/t/**", lambda route: route.abort())
    page.evaluate(MOST_ANNOUNCED)
    for _ in range(5):
        let_it_look(page)
    expect(said).to_contain_text("The site can't be reached")
    assert len(page.evaluate("announced")) == 1
    page.get_by_role("button", name="Run it without any plans").click()
    page.get_by_role("button", name="Run week 2 anyway").click()
    page.unroute("**/t/**")
    page.goto(f"/t/{key}")
    send(key)
    page.route("**/t/**", lambda route: route.abort())
    for _ in range(3):
        let_it_look(page)
    expect(said).to_contain_text("The site can't be reached")
    page.unroute("**/t/**")
    let_it_look(page)
    expect(said).to_have_text("")
    expect(page.get_by_text("Everyone is in.")).to_be_visible()
    trouble.clear()


def test_typed_names_and_what_was_wrong_outlast_a_look(open_browser, trouble) -> None:
    key = new_game(2)
    page = open_page(open_browser, f"/t/{key}/students")
    names = page.get_by_label("New students")
    names.fill("Student 1")
    page.get_by_role("button", name="Add to the class").click()
    wrong = page.locator("#students-problem")
    expect(wrong).to_be_visible()
    names.fill("Zoe\nYan")
    let_it_look(page)
    expect(wrong).to_be_visible()
    expect(names).to_have_value("Zoe\nYan")
    assert len(trouble) == 2 and all("422" in each for each in trouble)
    trouble.clear()


def test_rules_are_saved_as_they_are_picked(open_browser, trouble) -> None:
    key = new_game(2)
    page = open_browser().new_page()
    page.goto(f"/t/{key}/rules")
    expect(page.get_by_role("button", name="Save")).to_have_count(0)
    page.get_by_label("Repeat last week's plan").check()
    expect(page.locator("#when_missing")).to_contain_text("Saved.")

    page.get_by_label("By itself at the due time").check()
    expect(page.locator("#when_run")).to_contain_text("First set when plans are due")
    expect(page.get_by_label("When I press run")).to_be_checked()
    assert len(trouble) == 2 and all("422" in each for each in trouble)
    trouble.clear()

    page.get_by_label("Day").select_option("Friday")
    expect(page.locator("#due")).to_contain_text("Next: Friday,")
    page.get_by_label("Time", exact=True).fill("09:30")
    expect(page.locator("#due")).to_contain_text("at 9:30 am")
    zone = page.evaluate("Intl.DateTimeFormat().resolvedOptions().timeZone")
    page.reload()
    expect(page.get_by_label("Every week")).to_be_checked()
    expect(page.get_by_label("Time zone")).to_have_value(zone)


def test_a_rule_that_could_not_be_saved_goes_back(open_browser, trouble) -> None:
    key = new_game(1)
    page = open_page(open_browser, f"/t/{key}/rules")
    saves: list[str] = []
    page.on(
        "request",
        lambda request: saves.append(request.url) if request.method == "POST" else None,
    )
    due = page.locator("#due")
    time = page.get_by_label("Time", exact=True)
    time.press_sequentially("0930AM")
    page.clock.run_for(1000)
    expect(due).to_contain_text("at 9:30 am")
    expect(due).to_contain_text("Saved.")
    assert len(saves) == 1
    time.press("Backspace")
    page.clock.run_for(1000)
    expect(due).not_to_contain_text("Saved.")
    expect(due).to_contain_text("Not saved yet. Fill in the whole time.")
    assert len(saves) == 1

    page.route("**/rules", lambda route: route.abort())
    page.get_by_label("Day").select_option("Monday")
    time.fill("10:15")
    page.clock.run_for(1000)
    said = page.locator(".toast")
    expect(said).to_contain_text("That choice wasn't saved")
    expect(time).to_have_value("09:30")
    expect(page.get_by_label("Day")).to_have_value("3")
    page.get_by_label("Repeat last week's plan").click()
    expect(page.get_by_label("Ask me")).to_be_checked()
    page.clock.run_for(9000)
    expect(said).to_contain_text("That choice wasn't saved")
    page.unroute("**/rules")
    page.get_by_label("Repeat last week's plan").check()
    expect(page.locator("#when_missing")).to_contain_text("Saved.")
    expect(said).to_have_text("")
    trouble.clear()


def test_standings_highlight_the_picked_company(open_browser) -> None:
    key = new_game(9, weeks=3)
    page = open_page(open_browser, f"/t/{key}/standings")
    names = page.locator("#road tbody th a").all_text_contents()
    page.get_by_role("link", name=names[4], exact=True).click()
    chart = page.locator("#chart")
    expect(chart.locator(".chosen text")).to_have_text(names[4])
    expect(chart.locator(".leader text")).to_have_text(names[0])
    expect(chart.locator(".middle text")).to_have_text("Middle of class")
    chart.hover()
    expect(chart.locator(".tip")).to_contain_text(names[4])
    page.get_by_text("Show these numbers in a table").focus()
    page.keyboard.press("Enter")
    let_it_look(page)
    expect(chart.locator(".tip")).to_contain_text(names[4])
    expect(page.locator("#numbers tbody tr")).to_have_count(12)
    expect(page.locator("#numbers tbody tr").first).to_be_visible()


def test_everything_works_without_scripts(chromium, site) -> None:
    key = new_game(2)
    context = chromium.new_context(
        base_url=site, java_script_enabled=False, reduced_motion="reduce"
    )
    page = context.new_page()
    page.goto(f"/t/{key}")
    expect(page.get_by_role("button", name="Remind")).to_have_count(0)
    page.get_by_role("button", name="Run it without any plans").click()
    page.get_by_role("button", name="Run week 2 anyway").click()
    page.get_by_role("button", name="Send results to students").click()
    expect(page.get_by_text("Week 2 is back with the class.")).to_be_visible()
    page.goto(f"/t/{key}/rules")
    form = page.locator("#names_shown")
    form.get_by_label("Everyone, with student names").check()
    form.get_by_role("button", name="Save").click()
    expect(form).to_contain_text("Saved.")
    context.close()


def test_a_press_that_does_not_arrive_says_so_until_the_next(
    open_browser, trouble
) -> None:
    page = open_page(open_browser, f"/t/{new_game(9)}")
    page.evaluate(HIDE.format("hidden"))
    page.route("**/t/**", lambda route: route.abort())
    page.locator("#card-7").click()
    said = page.locator(".toast")
    expect(said).to_contain_text("The page couldn't be reached")
    page.clock.run_for(A_LOOK * 3)
    expect(said).to_contain_text("The page couldn't be reached")
    page.unroute("**/t/**")
    page.locator("#card-7").click()
    expect(page.locator("#about")).to_contain_text("Student 7")
    expect(said).to_have_text("")
    trouble.clear()


def test_what_needs_a_script_waits_for_it(open_browser) -> None:
    key = new_game(2)
    context = open_browser()
    held: list[Route] = []
    context.route("**/js/teacher.js", held.append)
    page = context.new_page()
    page.goto(f"/t/{key}/students", wait_until="commit")
    expect(page.get_by_role("heading", name="Students", exact=True)).to_be_visible()
    expect(page.locator("#copy-every-link")).to_be_hidden()
    held.pop().continue_()
    page.locator("#copy-every-link").click()
    expect(page.locator(".toast")).to_contain_text("Every name and link")

    page.goto(f"/t/{key}/rules", wait_until="commit")
    page.get_by_label("Repeat last week's plan").check()
    held.pop().continue_()
    expect(page.locator("#when_missing")).to_contain_text("Saved.")
    expect(page.get_by_text("Saved.")).to_have_count(1)


def a_class_with_long_names(students: int) -> str:
    with get_db_context() as db:
        names = [f"{number:02}".ljust(60, "w") for number in range(students)]
        game = start_class(db, "Class", "\n".join(names))
        game.seed = SAME_LUCK
        db.commit()
        for plant in game.plants:
            name_company(db, plant, f"{plant.number:02}".ljust(40, "m"))
        play_weeks(db, game, 2)
        return game.teacher_key


WIDEST_NUMBERS = """() => {
  for (const row of document.querySelectorAll('#road tbody tr')) {
    const [place, , , efficiency, change] = row.cells;
    place.innerHTML = '<b class="place">24</b><em class="moved down">down 24</em>';
    efficiency.textContent = '100.0%';
    change.textContent = '\u221244.4';
  }
}"""


BROKEN_FIGURES = """() => [...document.querySelectorAll('#everyone td:not(:first-child)')]
  .filter(cell => {
    const words = document.createRange();
    words.selectNodeContents(cell);
    return words.getClientRects().length > 1;
  })
  .map(cell => cell.textContent)"""


def edges(cells: Locator) -> list[float]:
    return cells.evaluate_all(
        "cells => cells.map(each => each.getBoundingClientRect().right"
        " - each.closest('.win').getBoundingClientRect().right)"
    )


@pytest.mark.parametrize("width", [375, 768, 1024, 1440])
@pytest.mark.parametrize("students", [5, 25])
def test_nothing_is_wider_than_the_page(open_browser, width, students) -> None:
    key = a_class_with_long_names(students)
    send(key, but=(1, 2))
    page = open_page(open_browser, f"/t/{key}", width=width, height=900)
    for address in ["", "/standings", "/students", "/rules"]:
        page.goto(f"/t/{key}{address}")
        assert page.evaluate(OUT_OF_SIGHT) == [], address
    page.goto(f"/t/{key}/standings")
    page.evaluate(WIDEST_NUMBERS)
    for heading in ["Efficiency", "Since last week"]:
        at = page.locator("#road thead th").all_text_contents().index(heading) + 1
        cells = page.locator(f"#road tbody tr > :nth-child({at})")
        assert max(edges(cells)) <= 0, heading
    with get_db_context() as db:
        game = find_class(db, key)
        run_week(db, game, 4, choose_for_missing(game))
    page.goto(f"/t/{key}")
    assert page.evaluate(OUT_OF_SIGHT) == [], "results"
    if students > 8:
        assert max(edges(page.locator("#everyone td"))) <= 0
        assert page.evaluate(BROKEN_FIGURES) == []
