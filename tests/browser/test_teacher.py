import pytest
from playwright.sync_api import Page, expect

from tests.rounds import a_class, play_weeks, send_all
from web.database.session import get_db_context
from web.games.links import find_class
from web.games.sending import take_back

A_LOOK = 4100
MOST_ANNOUNCED = """() => {
  window.announced = [];
  for (const live of document.querySelectorAll('[role="status"], [role="alert"]')) {
    new MutationObserver(() => announced.push(live.textContent.trim())).observe(
      live, { childList: true, characterData: true, subtree: true });
  }
}"""


PAST_THE_EDGE = """() => [...document.querySelectorAll('.hud *, .win, .win *')]
  .filter(each => !each.closest('.scroll, .vh, svg'))
  .filter(each => each.getBoundingClientRect().right > innerWidth)
  .map(each => each.outerHTML.slice(0, 80))"""


def new_game(students: int, weeks: int = 0) -> str:
    with get_db_context() as db:
        game = a_class(db, students)
        play_weeks(db, game, weeks)
        return game.teacher_key


def send(key: str, but: tuple[int, ...] = ()) -> None:
    with get_db_context() as db:
        send_all(db, find_class(db, key), but)


def open_page(open_browser, address: str, **sizes: int) -> Page:
    page = open_browser().new_page()
    if sizes:
        page.set_viewport_size(sizes)
    page.clock.install()
    page.goto(address)
    return page


def let_it_look(page: Page) -> None:
    with page.expect_response(lambda answer: answer.request.method == "GET"):
        page.clock.run_for(A_LOOK)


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
    expect(asked_again).to_contain_text("Someone took their plan back")
    asked_again.get_by_role("button", name="Run week 2 anyway").click()

    expect(page.locator("#running")).to_be_visible()
    expect(page.get_by_role("button", name="Undo this run")).to_be_visible()
    assert "just" not in page.url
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


def test_a_hidden_page_does_not_ask_and_a_lost_one_goes_on(
    open_browser, trouble
) -> None:
    key = new_game(1)
    page = open_page(open_browser, f"/t/{key}")
    asked: list[str] = []
    page.on("request", lambda request: asked.append(request.url))
    hide = "Object.defineProperty(document, 'visibilityState', {{value: '{}', configurable: true}})"
    page.evaluate(hide.format("hidden"))
    page.clock.run_for(A_LOOK * 3)
    assert asked == []
    page.evaluate(hide.format("visible"))
    page.route("**/t/**", lambda route: route.abort())
    page.clock.run_for(A_LOOK)
    page.wait_for_function("true")
    page.unroute("**/t/**")
    send(key)
    let_it_look(page)
    expect(page.get_by_text("Everyone is in.")).to_be_visible()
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
    page.get_by_text("Show these numbers in a table").click()
    let_it_look(page)
    expect(page.locator("#numbers tbody tr")).to_have_count(9)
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


@pytest.mark.parametrize("width", [375, 768, 1440])
@pytest.mark.parametrize("students", [5, 25])
def test_nothing_is_wider_than_the_page(open_browser, width, students) -> None:
    key = new_game(students, weeks=2)
    send(key, but=(1, 2))
    page = open_page(open_browser, f"/t/{key}", width=width, height=900)
    for address in ["", "/standings", "/students", "/rules"]:
        page.goto(f"/t/{key}{address}")
        assert page.evaluate(PAST_THE_EDGE) == [], address
