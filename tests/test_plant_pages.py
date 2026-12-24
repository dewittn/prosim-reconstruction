import re
from html import unescape
from pathlib import Path

import pytest

from prosim.config.schema import get_default_config
from prosim.io.printed_report import printed_report
from tests.saved_games import every_row
from tests.site import (
    new_class,
    new_solo,
    rows,
    sheet_mistakes,
    sheet_values,
    student_links,
    typed_plan,
    words,
)
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.plan_form import AMOUNTS

ARCHIVE = Path(__file__).parent.parent / "archive" / "data"
ALL_RIVALS = ["conservative", "balanced", "aggressive"]
SPEED_WORDS = ["proficiency", "tier", "training level", "untrained", "fully trained"]


def send(client, link: str, week: int, **changes: str):
    return client.post(f"{link}/plan", data=typed_plan(week, **changes))


def tabs(page: str) -> dict[str, str]:
    part = page.split('class="tabs"')[1].split("</nav>")[0]
    return {
        words(name): link
        for link, name in re.findall(r'href="(.*?)"[^>]*>(.*?)</a>', part)
    }


def open_tab(page: str) -> str:
    [name] = re.findall(r'aria-current="page">(.*?)</a>', page)
    return name


def test_running_a_week_opens_its_report(client) -> None:
    link = new_solo(client, rivals=ALL_RIVALS)

    for week in [2, 3]:
        page = client.get(link).text
        assert open_tab(page) == f"Week {week} plan"
        assert f">Run week {week}</button>" in page
        sent = send(client, link, week)
        assert sent.status_code == 303
        assert sent.headers["location"] == f"{link}/reports/{week}"
        report = client.get(sent.headers["location"])
        assert report.status_code == 200
        assert open_tab(report.text) == f"Week {week} report"
        assert "[Performance Measures]" in report.text

    assert tabs(client.get(link).text) == {
        "Week 4 plan": link,
        "Week 3 report": f"{link}/reports/3",
        "Standings": f"{link}/standings",
    }


def test_the_report_page_shows_the_printed_report_and_every_week(client) -> None:
    link = new_solo(client)
    first = client.get(f"{link}/reports").headers["location"]
    assert first == f"{link}/reports/1"
    page = client.get(first).text
    original = (ARCHIVE / "week1.txt").read_text()
    [shown] = re.findall(r"<pre[^>]*>(.*?)</pre>", page, re.DOTALL)
    assert [line.rstrip() for line in unescape(shown).strip().splitlines()] == [
        line.rstrip() for line in original.strip().splitlines()
    ]
    assert "Look back at week" not in page

    for week in [2, 3]:
        send(client, link, week)
    assert client.get(f"{link}/reports").headers["location"] == f"{link}/reports/3"
    with get_db_context() as db:
        reports = find_plant(db, link.removeprefix("/s/")).company.reports
        printed = {str(report.week): printed_report(report) for report in reports}
    assert len(set(printed.values())) == 3
    for week in ["1", "2", "3"]:
        chosen = client.get(f"{link}/reports", params={"week": week})
        assert chosen.headers["location"] == f"{link}/reports/{week}"
        page = client.get(chosen.headers["location"]).text
        [shown] = re.findall(r"<pre[^>]*>(.*?)</pre>", page, re.DOTALL)
        same = [each for each in printed if printed[each] == unescape(shown)]
        assert same == [week]
        assert re.findall(r"<option (selected)?>(\d)</option>", page) == [
            ("selected" if each == week else "", each) for each in "123"
        ]


def test_the_standings_show_place_company_efficiency_and_change_only(client) -> None:
    link = new_solo(client, rivals=ALL_RIVALS)
    page = client.get(f"{link}/standings").text
    assert rows(page, "After week 1")[0][:2] == ["1", "Harbor Works (you)"]
    assert {(row[0], len(row)) for row in rows(page, "After week 1")} == {("1", 3)}
    assert "Efficiency by week" not in page

    for week in [2, 3]:
        send(client, link, week)
    page = client.get(f"{link}/standings").text
    assert "Efficiency by week" in page
    with get_db_context() as db:
        plants = find_plant(db, link.removeprefix("/s/")).game.plants
        companies = {plant.shown_name: plant.company for plant in plants}
    table = rows(page, "After week 3")
    assert {len(row) for row in table} == {4}
    for place, name, efficiency, change in table:
        assert re.fullmatch(r"[1-4]( (up|down) [123])?", place)
        company = companies.pop(name.removesuffix(" (you)"))
        before, now = (
            each.cumulative_performance.percent_efficiency
            for each in company.reports[-2:]
        )
        assert efficiency == f"{now:.1f}%"
        assert float(change.replace("−", "-")) == pytest.approx(now - before, abs=0.11)
        if company.company_id != 1:
            assert f"{company.reports[-1].weekly_costs.total_costs:,.0f}" not in page
    assert not companies


def test_the_link_is_the_way_back_and_the_page_says_so(client) -> None:
    solo = new_solo(client)
    assert "It's the only way back to your game" in words(client.get(solo).text)
    ana = student_links(client, new_class(client))[0]
    client.post(ana, data={"company_name": "Acme"})
    assert "ask your teacher" in words(client.get(ana).text)


@pytest.mark.parametrize("weeks", ["8", "16"])
def test_after_the_last_week_only_the_plan_form_is_gone(client, weeks) -> None:
    link = new_solo(client, weeks=weeks, rivals=ALL_RIVALS)
    last = int(weeks)
    for week in range(2, last + 1):
        assert send(client, link, week).status_code == 303

    home = client.get(link)
    assert (home.status_code, home.headers["location"]) == (303, f"{link}/standings")
    page = client.get(f"{link}/standings").text
    assert f"Single player, finished after {weeks} weeks" in page
    assert tabs(page) == {
        "Reports": f"{link}/reports/{weeks}",
        "Final standings": f"{link}/standings",
    }
    assert "Keep this page's link." in page
    assert f"{link}/plan" not in page
    assert len(rows(page, "Final standings")) == 4
    form = client.get(f"{link}/plan")
    assert (form.status_code, form.headers["location"]) == (303, link)
    for week in range(1, last + 1):
        report = client.get(f"{link}/reports/{week}")
        assert report.status_code == 200
        assert f"{link}/plan" not in report.text
    before = every_row()
    late = send(client, link, last + 1)
    assert late.status_code == 409
    assert f"The game ended after week {weeks}." in late.text
    assert every_row()["plans"] == before["plans"]


def test_a_plan_sent_twice_changes_nothing(client) -> None:
    link = new_solo(client)
    send(client, link, 2)
    before = every_row()

    for changes in [{}, {"quality_budget": "-5"}, {"quality_budget": "0"}]:
        again = send(client, link, 2, **changes)
        assert again.status_code == 409
        assert "Week 2 has already been run. Nothing was changed." in again.text
        assert f"{link}/reports/2" in again.text
    early = send(client, link, 4)
    assert early.status_code == 409
    assert "Send a plan for week 3" in unescape(early.text)

    assert every_row() == before


def test_a_refused_plan_shows_every_mistake_and_keeps_what_was_typed(client) -> None:
    link = new_solo(client)
    amount = "Enter a number, 0 or more, like 10000."
    wrong = {
        "quality_budget": ("lots", amount),
        "raw_materials_regular": ("10,000", amount),
        "part_orders_z": ("2e9", "Enter 1000000000 or less."),
        "m3_operator": ('"><b>', "Operator: Enter a whole number, or 0 for nobody."),
        "m3_hours": ("7", "Hours: Enter 0, or 20 to 60."),
        "m9_hours": ("61", "Hours: Enter 0, or 20 to 60."),
    }
    typed = typed_plan(
        2,
        maintenance_budget="0",
        m1_operator="26",
        m4_operator="82",
        m6_training="1",
        **{field: value for field, (value, _) in wrong.items()},
    )

    refused = client.post(f"{link}/plan", data=typed)

    assert refused.headers["location"] == f"{link}?check=1"
    page = client.get(refused.headers["location"])
    assert page.status_code == 200
    assert sheet_mistakes(page.text) == {
        field: told for field, (_, told) in wrong.items()
    }
    nobody_else_trains = {f"m{machine}_training": "0" for machine in range(1, 10)}
    assert sheet_values(page.text) == {**nobody_else_trains, **typed}
    [alert] = re.findall(r'role="alert".*?</p>', page.text)
    assert "Week 2 wasn't run." in alert
    assert "6 boxes need a change. Each is marked below." in alert
    assert sheet_mistakes(client.get(link).text) == {}
    with get_db_context() as db:
        [plan] = find_plant(db, link.removeprefix("/s/")).plans
        assert (plan.decisions, plan.sent_at) == (None, None)

    client.post(f"{link}/plan", data={**typed_plan(2), "do": "save"})
    corrected = client.get(f"{link}?check=1").text
    assert 'role="alert"' not in corrected
    assert sheet_mistakes(corrected) == {}


def test_the_sheet_has_the_boxes_of_the_original_in_its_order(client) -> None:
    page = client.get(new_solo(client)).text
    machines = [
        f"m{machine}_{column}"
        for machine in range(1, 10)
        for column in ["operator", "training", "part_type", "hours"]
    ]
    assert list(sheet_values(page)) == ["week", *AMOUNTS, *machines]
    labels = re.findall(r'<th scope="row"><label for="(.*?)">(.*?)</label>', page)
    assert [(field, unescape(label)) for field, label in labels] == list(
        AMOUNTS.items()
    )
    for told in [
        "Part Department",
        "Assembly Department",
        "Operator",
        "Work/<wbr>Train",
    ]:
        assert told in page


def test_week_2_starts_from_the_original_week_1_with_no_orders(client) -> None:
    page = client.get(new_solo(client)).text
    values = sheet_values(page)
    original = (ARCHIVE / "week1.txt").read_text()
    made = original.split("[Production Information]")[1].split("[Inventory")[0]
    lines = [line.split() for line in made.splitlines() if re.match(r"\s+\d", line)]
    codes = {"X": "1", "Y": "2", "Z": "3"}
    assert len(lines) == 9
    for machine, (_, worker, part, hours, *_) in enumerate(lines, start=1):
        assert values[f"m{machine}_operator"] == worker
        assert values[f"m{machine}_part_type"] == codes[part[0]]
        assert float(values[f"m{machine}_hours"]) == float(hours)
    trained = [n for n in range(1, 10) if values[f"m{n}_training"] == "1"]
    assert len(trained) * 200 == 1000
    amounts = [values[field] for field in AMOUNTS]
    assert amounts == ["750", "500", "0", "0", "0", "0", "0"]


def test_a_week_starts_from_the_last_plan_exactly_as_it_stood(client) -> None:
    link = new_solo(client)
    odd = {
        "m3_operator": "0",
        "m4_operator": "26",
        "m5_operator": "4",
        "m2_hours": "0",
        "m6_training": "1",
        "quality_budget": "0",
        "raw_materials_expedited": "500",
    }
    sent = send(client, link, 2, **odd)
    report = unescape(client.get(sent.headers["location"]).text)
    assert re.findall(r"Hiring Cost +(\S+)", report)[0] == "300.0"
    assert re.search(r"^ +4 +26 +X' +40\.0 ", report, re.MULTILINE)

    nobody_else_trains = {f"m{machine}_training": "0" for machine in range(1, 10)}
    expected = {**nobody_else_trains, **typed_plan(3, **odd)}
    expected |= {field: "0" for field in AMOUNTS if not field.endswith("_budget")}
    assert sheet_values(client.get(link).text) == expected


def test_the_plan_page_works_nothing_out(client) -> None:
    link = new_solo(client)
    for week in [2, 3]:
        send(client, link, week)
    page = words(client.get(link).text)
    for told in ["Stock", "Demand", "Estimated", "Due", "Set up", "Set-Up", "$", "%"]:
        assert told.lower() not in page.lower().replace("work/ train", ""), told


def test_the_pages_say_nothing_about_a_workers_real_speed(client) -> None:
    link = new_solo(client)
    for week in [2, 3]:
        send(client, link, week, m1_training="1")
    with get_db_context() as db:
        plant = find_plant(db, link.removeprefix("/s/"))
        workers = plant.company.workforce.operators.values()
        speeds = {
            f"{speed:{style}}"
            for worker in workers
            for speed in (worker.efficiency, worker.time_efficiency)
            for style in (".0%", ".1%")
        }

    for address in [link, f"{link}/reports/3", f"{link}/standings", "/help"]:
        page = client.get(address).text
        workers_part = page.split("<h2>Workers</h2>")[-1]
        for secret in SPEED_WORDS:
            assert secret not in page.lower(), (address, secret)
        for speed in speeds if not address.endswith("standings") else ():
            assert speed not in workers_part, (address, speed)


def test_a_class_plant_opens_with_a_name_and_week_1(client) -> None:
    ana = student_links(client, new_class(client))[0]
    for page in ["/reports/1", "/reports", "/standings", "/plan"]:
        unnamed = client.get(ana + page)
        assert (unnamed.status_code, unnamed.headers["location"]) == (303, ana)
    before = every_row()["plans"]
    assert send(client, ana, 2).headers["location"] == ana
    assert every_row()["plans"] == before
    client.post(ana, data={"company_name": "Acme"})

    assert "Ana, week 2 of 16, the truck leaves in 2 weeks" in client.get(ana).text
    table = rows(client.get(f"{ana}/standings").text, "After week 1")
    assert [row[1] for row in table] == ["Acme (you)", "Ben", "Chi"]
    assert "[Performance Measures]" in client.get(f"{ana}/reports/1").text


@pytest.mark.parametrize("week", ["2", "0", "99", "abc", "9" * 5000])
def test_a_report_that_does_not_exist_says_so(client, week) -> None:
    link = new_solo(client)
    missing = client.get(f"{link}/reports/{week}")
    assert missing.status_code == 404
    assert "There's no report for that week" in missing.text
    assert f'href="{link}"' in missing.text


def test_the_look_can_be_changed_without_scripts(client) -> None:
    assert 'name="back" value="/help"' in client.get("/help").text
    changed = client.post("/theme", data={"theme": "academic", "back": "/help"})
    assert changed.headers["location"] == "/help"
    assert "theme-academic.css" in client.get("/help").text


@pytest.mark.parametrize(
    "back", ["https://example.org", "//example.org", "/\\example.org", "/\t/e.org", ""]
)
def test_changing_the_look_never_leaves_the_site(client, back) -> None:
    changed = client.post("/theme", data={"theme": "none", "back": back})
    assert changed.headers["location"] == "/"
    assert "theme-win95.css" in client.get("/help").text


def test_the_help_page_shows_the_prices_in_the_settings(client) -> None:
    page = words(client.get("/help").text)
    for fact in [
        "Each Z uses 1 X' + 1 Y' + 1 Z'",
        "X $3.22, Y $7.56, Z $13.93",
        "$200 a worker each week",
        "$300 a new hire",
        "$1,200 a raw material order",
        "$400 for each kind of part",
        "machine 9 is $40",
        "X' $2.55, Y' $4.43, Z' $6.45",
        "X $0.65, Y $1.50, Z $2.80",
        "20 to 60",
    ]:
        assert fact in page, fact


def test_the_head_counts_the_weeks_to_the_truck(client) -> None:
    assert get_default_config().simulation.shipping_frequency == 4
    link = new_solo(client)
    for week, told in [
        (2, ", the truck leaves in 2 weeks"),
        (3, ", the truck leaves in 1 week"),
        (4, ", the truck leaves this week"),
        (5, ", the truck leaves in 3 weeks"),
    ]:
        assert f"<p>Single player, week {week} of 8{told}</p>" in client.get(link).text
        send(client, link, week)


def test_no_truck_is_told_after_the_last_one(client) -> None:
    link = new_solo(client)
    with get_db_context() as db:
        find_plant(db, link.removeprefix("/s/")).game.weeks = 3
        db.commit()
    assert "<p>Single player, week 2 of 3</p>" in client.get(link).text
