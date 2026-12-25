import re

from playwright.sync_api import Page, expect

from tests.browser.pages import let_it_look, open_page, use_classic
from tests.browser.test_play import copied
from tests.site import words


def open_class(open_browser, length: str = "") -> tuple[Page, dict[str, str]]:
    teacher = open_page(open_browser, "/class/new")
    teacher.emulate_media(reduced_motion="reduce")
    teacher.get_by_label("Class name").fill("Monday class")
    teacher.get_by_label("Students").fill("Ana Silva\nBen Okoro\nChi Park")
    if length:
        teacher.get_by_text(length).click()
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


def open_classic(open_browser, link: str, company: str) -> Page:
    student = open_plant(open_browser, link, company)
    use_classic(student)
    return student


def send_plan(student: Page, week: int, budget: str) -> None:
    student.get_by_label("Quality Planning").fill(budget)
    student.get_by_role("button", name=f"Send week {week} plan").click()
    expect(student.get_by_text(f"Your week {week} plan is in.")).to_be_visible()


def efficiencies(table: str) -> list[str]:
    return [
        each for each in words(table).split() if re.fullmatch(r"[\d.]+[.]\d%", each)
    ]


def test_a_class_of_three_plays_two_weeks(open_browser) -> None:
    teacher, links = open_class(open_browser)
    ana = open_plant(open_browser, links["Ana Silva"], "Acme")
    ben = open_classic(open_browser, links["Ben Okoro"], "Best")

    ana.get_by_role("button", name="Office").click()
    ana.get_by_label("Quality checks", exact=True).fill("800")
    ana.get_by_role("button", name="Rosa, parts machine 3").click()
    ana.get_by_label("Worker").select_option("8")
    ana.get_by_role("button", name="Change").click()
    ana.get_by_role("button", name="Send week 2 plan").click()
    expect(ana.get_by_text("1 of 3 companies are in.")).to_be_visible()
    ana.get_by_role("button", name="Take it back").click()
    expect(ana.get_by_role("button", name="Send week 2 plan")).to_be_visible()
    let_it_look(teacher)
    expect(teacher.locator("#rack-out")).to_contain_text("Plan started, not sent")
    ana.get_by_role("button", name="Earl, parts machine 3").click()
    ana.get_by_label("Hours", exact=True).fill("50")
    use_classic(ana)
    expect(ana.get_by_label("Quality Planning")).to_have_value("800")
    expect(ana.get_by_label("Part machine 3 operator")).to_have_value("8")
    expect(ana.get_by_label("Part machine 3 hours")).to_have_value("50")
    expect(ana.get_by_label("Assembly machine 4 operator")).to_have_value("3")
    ana.get_by_label("Quality Planning").fill("850")
    ana.get_by_role("button", name="Send week 2 plan").click()
    expect(ana.get_by_text("Your week 2 plan is in.")).to_be_visible()
    send_plan(ben, 2, "700")
    let_it_look(ana)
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
    let_it_look(ana)
    expect(ana.get_by_text("Week 2 is being run.")).to_be_visible()
    expect(ana.get_by_role("button", name="Take it back")).to_have_count(0)
    expect(ana.get_by_role("link", name="Week 2 report")).to_have_count(0)
    teacher.get_by_role("button", name="Undo this run").click()
    expect(teacher.locator("#rack-in")).to_contain_text("Acme")
    let_it_look(ana)
    expect(ana.get_by_role("button", name="Take it back")).to_be_visible()
    assert run_week_2() == first
    teacher.get_by_role("button", name="Send results to students").click()
    expect(teacher.get_by_text("Week 2 is back with the class.")).to_be_visible()

    let_it_look(ana)
    expect(ana.get_by_text("You haven't sent your week 3 plan yet.")).to_be_visible()
    ana.get_by_role("link", name="Week 2 report").click()
    expect(ana.locator("pre")).to_contain_text("[Performance Measures]")
    expect(ana.locator("#filled-in")).to_have_count(0)
    ana.get_by_role("link", name="Week 3 plan").click()
    chi = open_classic(open_browser, links["Chi Park"], "Chimera")
    chi.get_by_role("link", name="Week 2 report").click()
    expect(chi.locator("#filled-in")).to_contain_text("repeat the week before")
    chi.get_by_role("link", name="Week 3 plan").click()

    for student, budget in [(ana, "900"), (chi, "650")]:
        send_plan(student, 3, budget)
    let_it_look(ben)
    send_plan(ben, 3, "750")
    let_it_look(teacher)
    expect(teacher.get_by_text("Everyone is in.")).to_be_visible()
    teacher.locator("#run").click()
    teacher.get_by_role("button", name="Send results to students").click()
    teacher.get_by_role("link", name="See standings").click()
    theirs = teacher.locator("#road tbody").inner_html()
    for student in [ana, ben, chi]:
        let_it_look(student)
        student.get_by_role("link", name="Week 3 report").click()
        expect(student.locator("pre")).to_contain_text("[Performance Measures]")
        student.get_by_role("link", name="Standings").click()
        expect(student.locator("#chart svg .chosen text")).to_be_visible()
        own = student.locator("#standings table").first.inner_html()
        assert efficiencies(own) == efficiencies(theirs)


def test_a_class_of_three_plays_to_the_end(open_browser) -> None:
    teacher, links = open_class(open_browser, "12 weeks")
    week_page = teacher.url
    companies = {"Ana Silva": "Acme", "Ben Okoro": "Best", "Chi Park": "Chimera"}
    students = [
        open_classic(open_browser, links[name], company)
        for name, company in companies.items()
    ]
    budgets = ["600", "650", "700"]
    for week in range(2, 13):
        for student, link, budget in zip(
            students, links.values(), budgets, strict=True
        ):
            student.goto(link)
            send_plan(student, week, budget)
        teacher.goto(week_page)
        expect(teacher.get_by_text("Everyone is in.")).to_be_visible()
        teacher.locator("#run").click()
        if week < 12:
            teacher.get_by_role("button", name="Send results to students").click()
            told = f"Week {week} is back with the class."
            expect(teacher.get_by_text(told)).to_be_visible()

    teacher.get_by_role("button", name="Send the last results").click()
    expect(teacher.get_by_role("heading", name="Final standings")).to_be_visible()
    theirs = teacher.locator("#road tbody").inner_html()
    for student in students:
        student.goto(student.url)
        expect(student.get_by_text("finished after 12 weeks")).to_be_visible()
        expect(student.get_by_role("link", name="plan")).to_have_count(0)
        own = student.locator("#standings table").first.inner_html()
        assert efficiencies(own) == efficiencies(theirs)
        student.get_by_role("link", name="Reports").click()
        expect(student.locator("pre")).to_have_accessible_name("Week 12 report")
