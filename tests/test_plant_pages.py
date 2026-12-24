import re
from html import unescape

import pytest

from prosim.config.schema import get_default_config
from tests.saved_games import every_row
from tests.site import (
    new_class,
    new_solo,
    rows,
    student_links,
    typed_plan,
    words,
)
from web.database.session import get_db_context
from web.games.links import find_plant

ALL_RIVALS = ["conservative", "balanced", "aggressive"]
SPEED_WORDS = ["proficiency", "tier", "training level", "untrained", "fully trained"]


def send(client, link: str, week: int, **changes: str):
    return client.post(f"{link}/plan", data=typed_plan(week, **changes))


def field_value(page: str, name: str) -> str:
    match = re.search(rf'<input[^>]*name="{name}"[^>]*value="([^"]*)"', page)
    assert match, name
    return match[1]


def menu(page: str, name: str) -> str:
    match = re.search(rf'<select name="{name}"[^>]*>(.*?)</select>', page, re.DOTALL)
    assert match, name
    return match[1]


def chosen(page: str, name: str) -> str:
    [value] = re.findall(r'<option value="([^"]*)" selected>', menu(page, name))
    return value


def trained(page: str) -> list[str]:
    return re.findall(r'name="(m\d_training)"[^>]*checked', page)


def test_sending_a_plan_runs_the_week_and_opens_the_report(client) -> None:
    link = new_solo(client, rivals=ALL_RIVALS)

    for week in [2, 3]:
        assert f"Week {week} Plan" in client.get(f"{link}/plan").text
        sent = send(client, link, week)
        assert sent.status_code == 303
        assert sent.headers["location"] == f"{link}/reports/{week}"
        report = client.get(sent.headers["location"])
        assert report.status_code == 200
        assert f"Week {week} Report" in report.text
        assert "[Performance Measures]" in report.text

    page = client.get(link).text
    assert "Week 4 of 8" in page
    assert re.findall(r"/reports/(\d+)", page) == ["3", "2", "1"]


def test_the_standings_show_place_company_efficiency_and_movement_only(client) -> None:
    link = new_solo(client, rivals=ALL_RIVALS)
    page = client.get(link).text
    assert [row[0] for row in rows(page, "Standings")] == ["1"] * 4
    assert rows(page, "Standings")[0][1] == "Harbor Works (you)"

    for week in [2, 3]:
        send(client, link, week)
    page = client.get(link).text
    with get_db_context() as db:
        plants = find_plant(db, link.removeprefix("/s/")).game.plants
        companies = {plant.shown_name: plant.company for plant in plants}
    table = rows(page, "Standings")
    assert {len(row) for row in table} == {4}
    for _, name, efficiency, moved in table:
        assert re.fullmatch(r"(Up|Down) [123]|No change", moved)
        company = companies.pop(name.removesuffix(" (you)"))
        report = company.latest_report
        shown = report.cumulative_performance.percent_efficiency
        assert efficiency == f"{shown:.1f}%"
        if company.company_id != 1:
            assert f"{report.weekly_costs.total_costs:,.0f}" not in page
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

    page = client.get(link).text
    assert f"Finished after {weeks} weeks" in page
    assert f"{link}/plan" not in page
    assert len(rows(page, "Standings")) == 4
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


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"m2_hours": "10"}, "Machine 2: 20 is the least hours"),
        ({"m2_hours": "61"}, "Machine 2: 60 is the most hours"),
        ({"quality_budget": "-5"}, "Quality budget: enter a number, 0 or more."),
        ({"quality_budget": "nan"}, "Quality budget: enter a number, 0 or more."),
        ({"part_orders_x": "inf"}, "X' parts: enter a number, 0 or more."),
        ({"raw_materials_regular": "lots"}, "Regular raw materials: enter a number"),
        ({"raw_materials_regular": "2e9"}, "1,000,000,000 is the most"),
        ({"m3_operator": "bob"}, "Machine 3: pick a worker from the list."),
        ({"m3_operator": '"><b>'}, "Machine 3: pick a worker from the list."),
    ],
)
def test_a_refused_plan_comes_back_as_typed(client, changes, message) -> None:
    link = new_solo(client)
    typed = typed_plan(
        2,
        **{
            "maintenance_budget": "0",
            "m1_operator": "26",
            "m4_operator": "82",
            "m5_part_type": "3",
            "m6_training": "1",
            **changes,
        },
    )

    refused = client.post(f"{link}/plan", data=typed)

    page = refused.text
    assert refused.status_code == 422
    problem = page.split('id="plan-problem"')[1].split("</div>")[0]
    assert message in words(problem)
    assert page.index(f'<form method="post" action="{link}/plan"') < page.index(
        "plan-problem"
    )
    for name, value in typed.items():
        if name.endswith("_training"):
            continue
        is_menu = name.endswith(("_operator", "_part_type"))
        read = chosen if is_menu else field_value
        assert unescape(read(page, name)) == value
    assert trained(page) == ["m6_training"]
    assert "Week 2 of 8" in client.get(link).text
    with get_db_context() as db:
        [plan] = find_plant(db, link.removeprefix("/s/")).plans
        assert (plan.decisions, plan.sent_at) == (None, None)
        assert changes.items() <= plan.work.items()


def machines_set_up_for(page: str) -> list[str]:
    parts, assembly = (
        rows(page, heading) for heading in ["Parts Department", "Assembly Department"]
    )
    return [row[1] for row in parts + assembly]


def test_the_plan_form_shows_what_each_machine_is_set_up_for(client) -> None:
    link = new_solo(client)
    week_1 = ["X'", "Y'", "Z'", "X'", "Z", "Y", "X", "Z", "Z"]
    page = client.get(f"{link}/plan").text
    assert machines_set_up_for(page) == week_1
    codes = [chosen(page, f"m{machine}_part_type") for machine in range(1, 10)]
    assert codes == ["1", "2", "3", "1", "3", "2", "1", "3", "3"]

    changed = {"m1_part_type": "3", "m2_hours": "0", "m2_part_type": "1"}
    refused = client.post(f"{link}/plan", data=typed_plan(2, **changed, m3_hours="1"))
    assert machines_set_up_for(refused.text) == week_1

    send(client, link, 2, **changed)
    assert machines_set_up_for(client.get(f"{link}/plan").text)[:2] == ["Z'", "Y'"]


def test_a_new_hire_works_and_stays_on_the_machine(client) -> None:
    link = new_solo(client)
    sent = send(client, link, 2, m4_operator="26", m2_hours="0", quality_budget="0")

    report = client.get(sent.headers["location"]).text
    assert re.search(r"Hiring Cost\s+300", report)
    page = client.get(f"{link}/plan").text
    assert chosen(page, "m4_operator") == "26"
    assert "26 (new hire)" not in page
    assert field_value(page, "m2_hours") == "0"
    assert field_value(page, "quality_budget") == "0"


def test_a_worker_who_left_is_not_replaced_by_someone_else(client) -> None:
    link = new_solo(client)
    for week in [2, 3]:
        send(client, link, week, m3_operator="0")

    page = client.get(f"{link}/plan").text

    assert chosen(page, "m3_operator") == "0"
    offered = re.findall(r'<option value="(\d+)"', menu(page, "m3_operator"))
    assert "3" not in offered


def test_orders_are_estimated_until_the_truck_has_left(client) -> None:
    link = new_solo(client)
    seen = {}
    for week in range(2, 6):
        dashboard = client.get(link).text
        assert rows(dashboard, "Customer Orders") == rows(
            client.get(f"{link}/plan").text, "Customer Orders"
        )
        seen[week] = rows(dashboard, "Customer Orders")
        assert ("The truck leaves this week" in dashboard) == (week == 4)
        with get_db_context() as db:
            plant = find_plant(db, link.removeprefix("/s/"))
            forecasts = plant.company.demand.forecasts
        send(client, link, week)

    for week in [2, 3, 4]:
        assert [row[:2] for row in seen[week]] == [["Week 4", each] for each in "XYZ"]
        assert all(row[2].endswith("(estimated)") for row in seen[week])
    real = [each for each in forecasts if each.shipping_week == 4]
    assert [row[2] for row in seen[5][:3]] == [
        f"{order.actual_demand:,.0f} (real order)" for order in real
    ]
    assert [row[0] for row in seen[5][3:]] == ["Week 8"] * 3
    assert all(row[2].endswith("(estimated)") for row in seen[5][3:])


def test_no_orders_are_shown_for_a_truck_after_the_last_week(client) -> None:
    link = new_solo(client)
    for week in range(2, 9):
        assert "Week 12" not in client.get(link).text
        send(client, link, week)
    assert "Week 12" not in client.get(link).text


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

    for address in [link, f"{link}/plan", "/help"]:
        page = client.get(address).text
        workers_part = page.split("<h2>Workers</h2>")[-1]
        for secret in SPEED_WORDS:
            assert secret not in page.lower(), (address, secret)
        for speed in speeds:
            assert speed not in workers_part, (address, speed)


def test_a_class_plant_opens_with_a_name_and_week_1(client) -> None:
    ana = student_links(client, new_class(client))[0]
    for page in ["/reports/1", "/plan"]:
        unnamed = client.get(ana + page)
        assert (unnamed.status_code, unnamed.headers["location"]) == (303, ana)
    before = every_row()["plans"]
    assert send(client, ana, 2).headers["location"] == ana
    assert every_row()["plans"] == before
    client.post(ana, data={"company_name": "Acme"})

    page = client.get(ana).text
    assert "Week 2 of 16" in page
    assert [row[1] for row in rows(page, "Standings")] == ["Acme (you)", "Ben", "Chi"]
    assert "[Performance Measures]" in client.get(f"{ana}/reports/1").text


@pytest.mark.parametrize("week", ["2", "0", "99", "abc", "9" * 5000])
def test_a_report_that_does_not_exist_says_so(client, week) -> None:
    link = new_solo(client)
    missing = client.get(f"{link}/reports/{week}")
    assert missing.status_code == 404
    assert "There's no report for that week" in missing.text
    assert f'href="{link}"' in missing.text


def test_the_look_can_be_changed_without_scripts(client) -> None:
    link = new_solo(client)
    page = client.get(f"{link}/plan").text
    assert f'name="back" value="{link}/plan"' in page
    changed = client.post("/theme", data={"theme": "academic", "back": f"{link}/plan"})
    assert changed.headers["location"] == f"{link}/plan"
    assert "theme-academic.css" in client.get(link).text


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


def test_the_truck_comes_as_often_as_the_settings_say(client) -> None:
    frequency = get_default_config().simulation.shipping_frequency
    page = words(client.get(new_solo(client)).text)
    assert f"The next truck leaves in {frequency - 2} weeks." in page
