import pytest
from playwright.sync_api import Page, expect

from tests.browser.pages import OUT_OF_SIGHT, let_it_look, new_game, open_page, send
from tests.browser.test_play import copied
from tests.site import words
from web.database.session import get_db_context
from web.games.links import find_class


def open_class(open_browser) -> tuple[Page, dict[str, str]]:
    teacher = open_page(open_browser, "/class/new")
    teacher.emulate_media(reduced_motion="reduce")
    teacher.get_by_label("Class name").fill("Monday class")
    teacher.get_by_label("Students").fill("Ana Silva\nBen Okoro\nChi Park")
    teacher.get_by_role("button", name="Start the class").click()
    teacher.get_by_role("button", name="Copy all links").click()
    expect(teacher.locator(".toast")).to_contain_text("Every name and link")
    links = dict(line.split("\t") for line in copied(teacher).splitlines())
    teacher.get_by_role("link", name="This week").click()
    return teacher, links


def open_plant(open_browser, link: str, company: str) -> Page:
    student = open_page(open_browser, link)
    student.get_by_label("Company name").fill(company)
    student.get_by_role("button", name="Use this name").click()
    expect(student.get_by_role("heading", level=1)).to_have_text(company)
    return student


def send_plan(student: Page, week: int, budget: str) -> None:
    student.get_by_role("button", name=f"Plan week {week}").click()
    student.get_by_label("Quality budget").fill(budget)
    student.get_by_role("button", name=f"Send the week {week} plan").click()
    expect(student.get_by_text(f"Your week {week} plan is in.")).to_be_visible()


def efficiencies(table: str) -> list[str]:
    return [each for each in words(table).split() if each.endswith("%")]


def test_a_class_of_three_plays_two_weeks(open_browser) -> None:
    teacher, links = open_class(open_browser)
    ana = open_plant(open_browser, links["Ana Silva"], "Acme")
    ben = open_plant(open_browser, links["Ben Okoro"], "Best")

    send_plan(ana, 2, "800")
    expect(ana.get_by_text("1 of 3 companies are in.")).to_be_visible()
    ana.get_by_role("button", name="Take it back").click()
    expect(ana.get_by_label("Quality budget")).to_have_value("800")
    let_it_look(teacher)
    expect(teacher.locator("#rack-out")).to_contain_text("Plan started, not sent")
    ana.get_by_label("Quality budget").fill("850")
    ana.get_by_role("button", name="Send the week 2 plan").click()
    expect(ana.get_by_text("Your week 2 plan is in.")).to_be_visible()
    send_plan(ben, 2, "700")
    ana.clock.run_for(4100)
    expect(ana.get_by_text("2 of 3 companies are in.")).to_be_visible()
    let_it_look(teacher)
    expect(teacher.get_by_text("Chi Park isn't in yet.")).to_be_visible()

    def run_week_2() -> str:
        teacher.locator("#run").click()
        asked = teacher.get_by_role("dialog", name="Chi Park hasn't sent a plan")
        asked.get_by_role("button", name="Run week 2 anyway").click()
        ready = teacher.locator("#ready table")
        expect(ready).to_contain_text("no plan, repeated last week")
        return ready.inner_text()

    first = run_week_2()
    ana.clock.run_for(4100)
    expect(ana.get_by_text("Week 2 is being run.")).to_be_visible()
    expect(ana.get_by_role("button", name="Take it back")).to_have_count(0)
    expect(ana.get_by_role("link", name="Week 2 report")).to_have_count(0)
    teacher.get_by_role("button", name="Undo this run").click()
    expect(teacher.locator("#rack-in")).to_contain_text("Acme")
    ana.clock.run_for(4100)
    expect(ana.get_by_role("button", name="Take it back")).to_be_visible()
    assert run_week_2() == first
    teacher.get_by_role("button", name="Send results to students").click()
    expect(teacher.get_by_text("Week 2 is back with the class.")).to_be_visible()

    ana.clock.run_for(4100)
    expect(ana.get_by_text("You haven't sent your week 3 plan yet.")).to_be_visible()
    ana.get_by_role("link", name="Week 2 report").click()
    expect(ana.locator("pre")).to_contain_text("[Performance Measures]")
    expect(ana.locator("#filled-in")).to_have_count(0)
    ana.get_by_role("link", name="Back to your plant").click()
    chi = open_plant(open_browser, links["Chi Park"], "Chimera")
    chi.get_by_role("link", name="Week 2 report").click()
    expect(chi.locator("#filled-in")).to_contain_text("repeat the week before")
    chi.get_by_role("link", name="Back to your plant").click()

    for student, budget in [(ana, "900"), (chi, "650")]:
        send_plan(student, 3, budget)
    ben.clock.run_for(4100)
    send_plan(ben, 3, "750")
    let_it_look(teacher)
    expect(teacher.get_by_text("Everyone is in.")).to_be_visible()
    teacher.locator("#run").click()
    teacher.get_by_role("button", name="Send results to students").click()
    teacher.get_by_role("link", name="See standings").click()
    theirs = teacher.locator("#road tbody").inner_html()
    for student in [ana, ben, chi]:
        student.clock.run_for(4100)
        expect(student.get_by_role("link", name="Week 3 report")).to_be_visible()
        expect(student.locator("#chart svg .chosen text")).to_be_visible()
        own = student.locator("#standings table").first.inner_html()
        assert efficiencies(own) == efficiencies(theirs)


@pytest.mark.parametrize("width", [375, 768, 1440])
def test_a_plant_in_a_full_class_fits_the_page(open_browser, width) -> None:
    key = new_game(25, weeks=2)
    send(key, but=(2,))
    with get_db_context() as db:
        ana, ben = [f"/s/{plant.key}" for plant in find_class(db, key).plants[:2]]
    page = open_page(open_browser, ana, width=width, height=900)
    wide = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    assert page.evaluate(wide) <= 0
    page.get_by_role("link", name="Show all 25 companies").click()
    expect(page.locator("#standings table").first.locator("tbody tr")).to_have_count(25)
    page.goto(f"{ben}/plan")
    assert page.evaluate(wide) <= 0
    assert page.evaluate(OUT_OF_SIGHT) == []
