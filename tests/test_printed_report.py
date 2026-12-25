import re
from pathlib import Path

import pytest

from prosim.engine.simulation import Simulation
from prosim.io.printed_report import printed_report
from prosim.io.rept_parser import parse_rept
from prosim.models.company import Company
from prosim.models.report import WeeklyReport
from tests.saved_games import a_plan

ORIGINALS = Path(__file__).parent.parent / "archive" / "data"
WEEK_1 = (ORIGINALS / "week1.txt").read_text()
WEEK_2_REPORTS = ["REPT12.DAT", "REPT13.DAT", "REPT14.DAT"]
NUMBER = re.compile(r"-?\d+\.\d?|NA$")
TITLE = re.compile(r"\[.*\]|.*:$|.*: ")


def lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.rstrip().splitlines()]


def our_week(week: int) -> WeeklyReport:
    company = Company.at_opening_week(company_id=1)
    simulation = Simulation(random_seed=1)
    while company.current_week <= week:
        plan = a_plan(company.current_week)
        company = simulation.process_week(company, plan).updated_company
    report = company.get_report(week)
    assert report is not None
    return report


def columns(text: str) -> dict[str, set[tuple[int, ...]]]:
    found: dict[str, set[tuple[int, ...]]] = {}
    title = ""
    for line in lines(text):
        if TITLE.match(line):
            title = line.split(":")[0]
        if ends := tuple(number.end() for number in NUMBER.finditer(line)):
            found.setdefault(title, set()).add(ends)
    return found


def rows(text: str, title: str) -> list[list[str]]:
    section = text.split(title)[1].split("\n\n\n")[0]
    return [line.split() for line in section.splitlines()]


def test_the_finished_week_1_is_the_original_line_for_line() -> None:
    ours = printed_report(Company.at_opening_week(company_id=7).reports[0])
    assert lines(ours) == lines(WEEK_1)


@pytest.mark.parametrize("name", WEEK_2_REPORTS)
def test_the_week_2_reports_keep_the_columns_of_week_1(name) -> None:
    assert columns(printed_report(parse_rept(ORIGINALS / name))) == columns(WEEK_1)


@pytest.mark.parametrize("week", [2, 3, 4, 5, 8])
def test_our_own_weeks_keep_the_columns_of_week_1(week) -> None:
    ours = printed_report(our_week(week))
    expected = columns(WEEK_1)
    for title, ends in columns(ours).items():
        assert ends <= expected[title], title
    on_time = [row[-1] for row in rows(ours, "[Performance Measures]") if len(row) == 5]
    assert len(on_time) == 2
    assert (on_time[0] == "NA") == (week not in (4, 8))
    assert (on_time[1] == "NA") == (week < 4)


def test_a_week_2_report_prints_the_figures_in_its_file() -> None:
    printed = printed_report(parse_rept(ORIGINALS / "REPT12.DAT"))
    words = [line.split() for line in lines(printed)]
    for row in [
        "Labor 2200.0 2200.0 0.0 4400.0",
        "Labor 3400.0 3000.0 1600.0 8000.0",
        "1 1 X' 50.0 50.0 2253. 267.",
        "1 26 X 50.0 43.1 1112. 132.",
        "0. 22000. 15004. 6996.",
        "X' 1139. 600. 4991. 4065. 813.",
        "X 1472. 2152. 0. 3624.",
        "X 8127. 0. 8127.",
    ]:
        assert row.split() in words


def test_a_machine_with_nobody_on_it_shows_no_worker_and_no_output() -> None:
    original = printed_report(parse_rept(ORIGINALS / "REPT12.DAT"))
    empty = ["5", "0", "Z", "0.0", "0.0", "0.", "0."]
    assert empty in rows(original, "Assembly Department:")

    plan = a_plan(2)
    plan.machine_decisions[8].operator_id = 99
    company = Company.at_opening_week(company_id=1)
    result = Simulation(random_seed=1).process_week(company, plan)
    ours = printed_report(result.weekly_report)
    assert empty in rows(ours, "Assembly Department:")


def test_orders_are_listed_the_way_the_original_listed_them() -> None:
    def listed(report: WeeklyReport) -> list[tuple[str, str]]:
        found = re.findall(r"\((Exp|Reg)\) +(\d+)\.", printed_report(report))
        return [(kind, week) for kind, week in found]

    opening = Company.at_opening_week(company_id=1).reports[0]
    assert listed(opening) == [("Exp", "2"), ("Reg", "4"), ("Reg", "2")]
    week_2 = parse_rept(ORIGINALS / "REPT12.DAT")
    assert listed(week_2) == [("Exp", "3"), ("Reg", "4"), ("Reg", "5")]
    assert listed(our_week(2)) == [("Reg", "4"), ("Reg", "5")]
    assert listed(our_week(3)) == [("Reg", "4"), ("Reg", "5"), ("Reg", "6")]
    assert listed(our_week(4)) == [("Reg", "7"), ("Reg", "5"), ("Reg", "6")]


def test_a_week_without_orders_still_says_that_nothing_more_comes() -> None:
    company = Company.at_opening_week(company_id=1)
    nothing = company.reports[0].model_copy(update={"pending_orders": []})
    section = printed_report(nothing).split("Amounts")[1].split("[Production")[0]
    assert section.split("\n") == [
        *["", "", "* * No (More) Scheduled Receipt * *", "", "", ""]
    ]


@pytest.mark.parametrize("name", WEEK_2_REPORTS)
def test_the_original_counted_on_from_28909_not_from_the_28913_it_printed(
    name,
) -> None:
    original = parse_rept(ORIGINALS / name)
    since_week_1 = original.cumulative_performance.total_standard_costs
    assert since_week_1 - original.weekly_performance.total_standard_costs == 28909

    ours = our_week(2)
    carried = (
        ours.cumulative_performance.total_standard_costs
        - ours.weekly_performance.total_standard_costs
    )
    assert carried == pytest.approx(28909, abs=0.5)
    assert ours.cumulative_performance.printed_standard_costs is None
