import re
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect
from pypdf import PdfReader

from prosim.io.decs_parser import parse_decs
from tests.browser.pages import in_one_step, let_it_look, open_page
from tests.rounds import a_class, choose_for_missing, plan_of, play_weeks
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import Plant
from web.games.running import run_week, send_results
from web.games.sending import save_work, send_plan

DECS14 = Path(__file__).parents[2] / "archive" / "data" / "DECS14.DAT"
WIDTHS = [375, 768, 1440]
CUT_OFF = """() => {
  const wide = each => each.scrollWidth > each.clientWidth + 1;
  const found = [...document.querySelectorAll('html, .tabs, .sheet:not(.print)')]
    .filter(wide);
  const past = [...document.querySelectorAll('.s-head *, main *')]
    .filter(each => !each.closest('.print, .scroll, svg, details'))
    .filter(each => each.getBoundingClientRect().right > innerWidth + 0.5);
  const boxes = [...document.querySelectorAll('.s-head p, h1, h2, .ranks td')]
    .filter(wide);
  return [...found, ...past, ...boxes].map(each => each.outerHTML.slice(0, 90));
}"""
PAPERS = {"A4": (595, 842), "Letter": (612, 792)}
SMALLEST_MARGIN = 20
LETTER_WIDTH = 0.6


def new_plant(students: int = 5, weeks: int = 6) -> str:
    with get_db_context() as db:
        game = a_class(db, students)
        play_weeks(db, game, weeks)
        return game.plants[0].key


def change(key: str, act: Callable) -> None:
    with get_db_context() as db, in_one_step(db):
        act(db, find_plant(db, key))


def make_mistakes(db, plant: Plant) -> None:
    typed = typed_plan(8, quality_budget="lots", raw_materials_regular="1e12")
    wrong = {
        f"m{n}_{box}": "bad" for n in range(1, 10) for box in ["operator", "hours"]
    }
    save_work(db, plant, 8, {**typed, **wrong})


def send(db, plant: Plant) -> None:
    send_plan(db, plant, 8, plan_of(plant, 8))


def run(db, plant: Plant) -> None:
    send(db, plant)
    run_week(db, plant.game, 8, choose_for_missing(plant.game))


def nothing(db, plant: Plant) -> None:
    assert plant.game.week == 8


def name_it_long(db, plant: Plant) -> None:
    plant.company_name = "W" * 40
    db.commit()


STATES = {
    "planning": (nothing, "", "Send week 8 plan"),
    "mistakes": (make_mistakes, "?check=1", "20 boxes need a change."),
    "sent": (send, "", "Your week 8 plan is in."),
    "being run": (run, "", "Week 8 is being run."),
    "report": (nothing, "/reports/7", "[Cost Information]"),
    "no report": (nothing, "/reports/99", "There's no report for that week."),
    "standings": (nothing, "/standings", "Efficiency by week"),
    "all standings": (nothing, "/standings?show=all", "Show only the top"),
    "a long name": (name_it_long, "/standings", "WWWW"),
    "a long name on the sheet": (name_it_long, "", "WWWW"),
}


@pytest.mark.parametrize("state", STATES)
def test_nothing_is_cut_off_at_any_width(open_browser, trouble, state) -> None:
    act, address, told = STATES[state]
    key = new_plant(students=25, weeks=6)
    change(key, act)
    page = open_page(open_browser, f"/s/{key}{address}")
    expect(page.get_by_text(told).first).to_be_visible()
    for width in WIDTHS:
        page.set_viewport_size({"width": width, "height": 900})
        page.evaluate("() => document.fonts.ready")
        assert page.evaluate(CUT_OFF) == [], width
    if state == "no report":
        trouble.clear()


@pytest.mark.parametrize("width", [375, 1440])
def test_a_plan_from_2004_can_be_typed_in_box_by_box(open_browser, width) -> None:
    original = parse_decs(DECS14)
    with get_db_context() as db:
        key = a_class(db, 1).plants[0].key
    page = open_page(open_browser, f"/s/{key}", width=width, height=900)
    left = {
        box.get_attribute("name"): box for box in page.locator("form.sheet .c").all()
    }
    assert len(left) == 43

    def fill(label: str, value: float) -> None:
        box = page.get_by_label(label, exact=True)
        left.pop(box.get_attribute("name"))
        box.fill(f"{value:g}")

    def pick(label: str, words: str) -> None:
        box = page.get_by_label(label, exact=True)
        left.pop(box.get_attribute("name"))
        box.select_option(label=words)

    fill("Quality Planning", original.quality_budget)
    fill("Plant Maintenance", original.maintenance_budget)
    fill("Raw Materials (Reg)", original.raw_materials_regular)
    fill("Raw Materials (Exp)", original.raw_materials_expedited)
    fill("Finished Part X'", original.part_orders.x_prime)
    fill("Finished Part Y'", original.part_orders.y_prime)
    fill("Finished Part Z'", original.part_orders.z_prime)
    for index, row in enumerate(original.machine_decisions):
        is_part = index < 4
        machine = (
            f"Part machine {index + 1}" if is_part else f"Assembly machine {index - 3}"
        )
        fill(f"{machine} operator", row.operator_id)
        pick(f"{machine} work or train", "Train" if row.send_for_training else "Work")
        made = "XYZ"[row.part_type - 1]
        if is_part:
            pick(f"{machine} part", f"{made}'")
        else:
            pick(f"{machine} product", made)
        fill(f"{machine} hours", row.scheduled_hours)
    assert left == {}

    page.get_by_role("button", name="Send week 2 plan").click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    with get_db_context() as db:
        [plan] = find_plant(db, key).plans
        sent = plan.decisions
    same = {"week": original.week, "company_id": original.company_id}
    assert sent.model_copy(update=same) == original


def line_ends(pdf: PdfReader) -> list[tuple[float, float]]:
    found: list[tuple[float, float]] = []

    def note(text, place, _, __, size) -> None:
        if line := text.rstrip():
            left = place[4]
            found.append((left, left + len(line) * size * place[0] * LETTER_WIDTH))

    for sheet in pdf.pages:
        sheet.extract_text(visitor_text=note)
    return found


@pytest.mark.parametrize("paper", PAPERS)
def test_the_printed_page_is_the_whole_report_and_nothing_else(
    open_browser, paper
) -> None:
    key = new_plant(students=1)
    page = open_page(open_browser, f"/s/{key}/reports/7", width=375, height=900)
    shown = page.locator("pre").inner_text()

    pdf = PdfReader(BytesIO(page.pdf(format=paper)))

    text = "\n".join(sheet.extract_text() for sheet in pdf.pages)
    assert text.split() == shown.split()
    width, height = PAPERS[paper]
    for sheet in pdf.pages:
        assert sheet.mediabox.width == pytest.approx(width, abs=1)
        assert sheet.mediabox.height == pytest.approx(height, abs=1)
    ends = line_ends(pdf)
    assert len(ends) == len([line for line in shown.splitlines() if line.strip()])
    assert max(right - left for left, right in ends) > 400
    assert min(left for left, _ in ends) >= SMALLEST_MARGIN
    assert max(right for _, right in ends) <= width - SMALLEST_MARGIN


def test_a_report_prints_black_on_white(open_browser) -> None:
    key = new_plant(students=1, weeks=1)
    page = open_page(open_browser, f"/s/{key}/reports/2")
    page.emulate_media(media="print")
    for part in ["body", ".paper", "pre"]:
        expect(page.locator(part)).to_have_css("color", "rgb(0, 0, 0)")
        expect(page.locator(part)).to_have_css("background-color", "rgba(0, 0, 0, 0)")
        expect(page.locator(part)).to_have_css("background-image", "none")
    for part in page.locator("html, body, main, .paper, pre").all():
        expect(part).to_have_css("overflow", "visible")
    for part in page.locator(".s-head, .note").all():
        expect(part).to_be_hidden()


def test_an_earlier_report_is_one_choice_away(open_browser) -> None:
    key = new_plant(students=2, weeks=3)
    page = open_page(open_browser, f"/s/{key}")
    page.get_by_role("link", name="Week 4 report").click()
    report = page.locator("pre")
    expect(report).to_have_accessible_name("Week 4 report")
    page.get_by_label("Look back at week").select_option("1")
    expect(report).to_have_accessible_name("Week 1 report")
    expect(report).to_contain_text("28913.0")
    page.go_back()
    expect(report).to_have_accessible_name("Week 4 report")
    expect(page.get_by_label("Look back at week")).to_have_value("4")


def finish_the_week(db, plant: Plant) -> None:
    week = plant.game.week
    run_week(db, plant.game, week, choose_for_missing(plant.game))
    send_results(db, plant.game, week)


@pytest.mark.parametrize("weeks", [0, 1])
def test_new_results_join_the_choice_of_weeks(open_browser, weeks) -> None:
    key = new_plant(students=2, weeks=weeks)
    page = open_page(open_browser, f"/s/{key}/reports/1")
    picker = page.get_by_label("Look back at week")
    expect(picker).to_have_count(weeks)
    change(key, finish_the_week)
    let_it_look(page)
    expect(picker.locator("option")).to_have_text(
        [str(week) for week in range(1, weeks + 3)]
    )
    expect(picker).to_have_value("1")
    picker.select_option(str(weeks + 2))
    expect(page.locator("pre")).to_have_accessible_name(f"Week {weeks + 2} report")


def test_new_results_leave_a_choice_being_made_alone(open_browser) -> None:
    key = new_plant(students=2, weeks=2)
    page = open_page(open_browser, f"/s/{key}/reports/1")
    picker = page.get_by_label("Look back at week")
    picker.evaluate("select => { select.focus(); select.value = '2'; }")
    change(key, finish_the_week)
    let_it_look(page)
    expect(picker.locator("option")).to_have_count(4)
    expect(picker).to_have_value("2")
    expect(picker).to_be_focused()


def test_a_week_chosen_before_the_script_is_ready_is_opened(open_browser) -> None:
    key = new_plant(students=1, weeks=2)
    context = open_browser()
    held: list[Route] = []
    context.route("**/js/plant.js", held.append)
    page = context.new_page()
    page.goto(f"/s/{key}/reports/3", wait_until="commit")
    page.get_by_label("Look back at week").select_option("2")
    held.pop().continue_()
    expect(page.locator("pre")).to_have_accessible_name("Week 2 report")


def test_the_report_and_standings_work_without_scripts(
    chromium: Browser, site: str
) -> None:
    key = new_plant(students=12, weeks=2)
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    page.goto(f"/s/{key}/reports/3")
    page.get_by_label("Look back at week").select_option("2")
    page.get_by_role("button", name="Show").click()
    expect(page.locator("pre")).to_have_accessible_name("Week 2 report")
    page.get_by_role("link", name="Standings").click()
    rows = page.locator("#standings table").first.locator("tbody tr")
    assert rows.count() < 12
    page.get_by_role("link", name="Show all 12 companies").click()
    expect(rows).to_have_count(12)
    expect(page.locator("#chart")).to_be_hidden()
    context.close()


def test_an_open_report_or_standings_page_notices_new_results(open_browser) -> None:
    key = new_plant(students=2, weeks=1)
    report = open_page(open_browser, f"/s/{key}/reports/2")
    standings = open_page(open_browser, f"/s/{key}/standings")
    expect(standings.get_by_role("heading", name="After week 2")).to_be_visible()

    change(key, finish_the_week)
    let_it_look(report)
    expect(report.get_by_role("link", name="Week 3 report")).to_be_visible()
    expect(report.locator("pre")).to_have_accessible_name("Week 2 report")
    let_it_look(standings)
    expect(standings.get_by_role("heading", name="After week 3")).to_be_visible()
    expect(standings.locator("#chart svg .chosen text")).to_be_visible()


def test_enter_saves_and_only_the_main_button_sends(open_browser) -> None:
    key = new_plant(students=1, weeks=0)
    page = open_page(open_browser, f"/s/{key}")
    box = page.get_by_label("Part machine 1 operator")
    box.fill("26")
    box.press("Enter")
    expect(page.locator("[data-save-state]")).to_have_text("Saved.")
    expect(
        page.get_by_text(re.compile("haven't sent your week 2 plan"))
    ).to_be_visible()


def speak_spanish(db, plant: Plant) -> None:
    plant.language = "es"


@pytest.mark.parametrize("width", [1280, 1440])
def test_the_plan_sheet_stands_the_same_in_spanish(open_browser, width) -> None:
    key = new_plant()
    tops = "[...document.querySelectorAll('.cols > *')].map(each => each.offsetTop)"
    page = open_page(open_browser, f"/s/{key}", width=width, height=900)
    english = page.evaluate(tops)
    assert len(set(english)) == 1
    change(key, speak_spanish)
    page.reload()
    expect(page.get_by_text("Departamento de ensamblaje")).to_be_visible()
    assert page.evaluate(tops) == english
