import re

import pytest

from prosim.io.printed_report import printed_report
from tests.rounds import (
    a_class,
    choose_for_missing,
    keep_file,
    now_in,
    plan_of,
    play_weeks,
    send_all,
)
from tests.site import typed_plan, words
from web.database.session import get_db_context
from web.games.models import FillIn, PlanningHelp, Plant, View
from web.games.rules import choose_planning_help
from web.games.running import run_week, send_results
from web.games.sending import send_plan
from web.games.weeks_played import Event, Truck, What
from web.report_news import tell_week, truck_words
from web.report_view import view_report

COSTS = {
    "Labor": "Wages",
    "Machine Set-Up": "Changing over",
    "Machine Repair": "Repairs",
    "Raw Materials": "Raw material used",
    "Purchased Finished Parts": "Bought parts used",
    "Equipment Usage": "Machine time",
    "Parts Carrying Cost": "Storing parts",
    "Products Carrying Cost": "Storing products",
    "Demand Penalty": "Fines for a short truck",
    "Quality Planning": "Quality checks",
    "Plant Maintenance": "Machine upkeep",
    "Training Cost": "Training",
    "Hiring Cost": "Hiring",
    "Layoff and Firing Cost": "Layoffs and firing",
    "Raw Materials Carrying Cost": "Storing raw material",
    "Ordering Cost": "Placing orders",
    "Fixed Expense": "Fixed cost",
}
ORDERS = {
    "Raw Materials (Reg)": "Raw material",
    "Raw Materials (Exp)": "Raw material, rush",
    "Finished Part X'": "Bought X'",
    "Finished Part Y'": "Bought Y'",
    "Finished Part Z'": "Bought Z'",
}
PLANS = {
    2: {"m9_operator": "26", "raw_materials_regular": "6000"},
    3: {"m2_hours": "0", "raw_materials_expedited": "2500", "part_orders_x": "250"},
    4: {"m3_operator": "0", "part_orders_z": "300"},
    5: {"m1_hours": "55", "m6_hours": "37.5"},
}
Row = list[float | str]


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def read(text: str) -> float | str:
    plain = re.sub(r"[$%,+]|Week ", "", text).replace("\N{MINUS SIGN}", "-")
    try:
        return float(plain)
    except ValueError:
        return text


def table(page: str, start: str) -> list[Row]:
    part = page.split(start, 1)[1]
    body = part.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    return [
        [read(words(cell)) for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row)]
        for row in body.split("</tr>")[:-1]
    ]


def printed_rows(text: str) -> list[Row]:
    found = []
    for line in text.splitlines():
        label, *numbers = re.split(r"\s{2,}", line.strip())
        if numbers and all(isinstance(read(each), float) for each in numbers):
            found.append([label, *map(read, numbers)])
    return found


def part_of(printed: str, start: str, end: str) -> str:
    return printed.split(start, 1)[1].split(end, 1)[0]


def play_an_eventful_game(db) -> Plant:
    [plant] = a_class(db, 1, View.FLOOR).plants
    for week, changes in PLANS.items():
        send_plan(db, plant, week, typed_plan(week, **changes))
        run_week(db, plant.game, week)
        send_results(db, plant.game, week)
    return plant


def costs_on(page: str, which: str) -> list[Row]:
    has_before = which == "week"
    found = []
    for name, *amounts in table(page, f'data-costs="{which}"'):
        kept = amounts[:-1] if has_before else amounts
        found.append([name, *(each for each in kept if each != "")])
    return found


def costs_printed(printed: str, start: str, end: str) -> list[Row]:
    names = {**COSTS, "Total Costs": "Total"}
    subtotals = iter(["By product", "Whole plant"])
    return [
        [names.get(str(name)) or next(subtotals), *amounts]
        for name, *amounts in printed_rows(part_of(printed, start, end))
    ]


def test_every_printed_figure_is_on_the_games_report(client, db) -> None:
    plant = play_an_eventful_game(db)
    for week in range(2, 6):
        page = client.get(f"/s/{plant.key}/reports/{week}").text
        assert 'id="production"' in page
        classic = client.get(f"/s/{plant.key}/reports/{week}?view=classic").text
        report = plant.company.get_report(week)
        printed = printed_report(report)
        assert printed.strip() in words_kept(classic)

        assert costs_on(page, "week") == costs_printed(
            printed, "Costs for Week", "Cumulative Cost"
        )
        assert costs_on(page, "so-far") == costs_printed(
            printed, "Cumulative Cost", "[Order Information]"
        )

        orders = printed_rows(part_of(printed, "[Order", "[Production"))
        expected = [[ORDERS[str(name)], *rest] for name, *rest in orders]
        assert sorted(table(page, 'id="coming"') if expected else [], key=str) == (
            sorted(expected, key=str)
        )

        for title, start, end in [
            ("Parts department", "Part Department:", "Assembly Department:"),
            ("Assembly department", "Assembly Department:", "[Inventory"),
        ]:
            made = [
                [float(n), worker, what, *map(float, rest)]
                for n, worker, what, *rest in (
                    line.split()
                    for line in part_of(printed, start, end).splitlines()
                    if re.match(r"\s+\d ", line)
                )
            ]
            shown = [
                [n, str(who).split()[0].replace("Nobody", "0"), *rest[:5]]
                for n, who, *rest in table(page, f">{title}</h3>")
            ]
            assert shown == made and len(made) in (4, 5)

        raw, *lines = table(page, 'id="stock"')
        stock = part_of(printed, "[Inventory", "[Demand")
        [raw_line] = [
            [float(each) for each in line.split()]
            for line in part_of(stock, "Raw Materials:", "Parts:").splitlines()
            if re.match(r"\s+\d", line)
        ]
        assert [raw[1], raw[2], raw[4], raw[6]] == raw_line
        parts = [line.split() for line in re.findall(r"^  [XYZ]'.*", stock, re.M)]
        assert [[r[0], r[1], r[2], r[4], r[3], r[6]] for r in lines[:3]] == [
            [name, *map(float, rest)] for name, *rest in parts
        ]
        products = [line.split() for line in re.findall(r"^  [XYZ] .*", stock, re.M)]
        assert [
            [r[0], r[1], r[3], float(str(r[5]).split(" of ")[0].replace(",", "")), r[6]]
            for r in lines[3:]
        ] == [[name, *map(float, rest)] for name, *rest in products]

        demand = part_of(printed, "[Demand", "[Performance").splitlines()
        assert [row[:4] for row in table(page, 'id="ordered"')] == [
            [name, *map(float, rest)]
            for name, *rest in (line.split() for line in demand if line[:4].strip())
        ][-3:]

        measures = table(page, 'id="measures"')
        for column, start in [(1, "Current Week:"), (2, "Cumulative:")]:
            last = printed.split(start)[1].split("Delivery\n")[1].splitlines()[0]
            assert [row[column] for row in measures] == [
                "No truck" if each == "NA" else float(each) for each in last.split()
            ]


def words_kept(page: str) -> str:
    [kept] = re.findall(r"<pre[^>]*>(.*?)</pre>", page, re.DOTALL)
    return kept.replace("&#39;", "'").strip()


def test_the_weeks_compared_hold_a_truck_a_breakdown_a_shortage_and_a_hire(db) -> None:
    plant = play_an_eventful_game(db)
    reports = [plant.company.get_report(week) for week in range(2, 6)]
    hired, fines, repairs = (
        [getattr(costs, name) for costs in part]
        for name, part in [
            ("hiring_cost", [r.weekly_costs.overhead for r in reports]),
            ("demand_penalty", [r.weekly_costs.x_costs for r in reports]),
            ("machine_repair", [r.weekly_costs.x_costs for r in reports]),
        ]
    )
    machines = [row for r in reports for row in r.production.all_machines]
    assert hired[0] and fines[2] and any(repairs)
    assert any(row.ran_out_of for row in machines)
    assert any(row.repair_hours for row in machines)
    assert any("Exp" in each.order_type for each in reports[1].pending_orders)


def test_last_weeks_costs_stand_beside_this_weeks(client, db) -> None:
    plant = play_an_eventful_game(db)
    page = client.get(f"/s/{plant.key}/reports/4").text
    before = client.get(f"/s/{plant.key}/reports/3").text
    column = [[row[0], row[-1]] for row in table(page, 'data-costs="week"')]
    assert column == [[row[0], row[-1]] for row in costs_on(before, "week")]
    assert column[0][1] and "Week 3</th>" in page


def test_week_1_leaves_out_what_it_does_not_know(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    page = client.get(f"/s/{plant.key}/reports/1").text
    said = words(page)
    assert "First week done." in said
    assert "Every company starts from the same week 1." in said
    for unknown in ["What happened", "You expected", "Watch week", "Week 0"]:
        assert unknown not in said
    assert "On-time delivery No truck No truck" in said
    assert (
        client.get(f"/s/{plant.key}/weeks/1/watch")
        .headers["location"]
        .endswith("/reports/1")
    )


def test_what_was_expected_stands_beside_what_was_made(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    keep_file(db, plant, 5, estimate="120")
    play_weeks(db, plant.game, 1)
    address = f"/s/{plant.key}/reports/2"
    page = client.get(address).text
    view = view_report(plant, plant.company.get_report(2), snapshot=now_in(plant.game))
    rows = [row for _, rows in view.departments for row in rows]
    assert all(row.expected for row in rows)
    shown = [
        row[-1]
        for title in ["Parts department", "Assembly department"]
        for row in table(page, f">{title}</h3>")
    ]
    assert shown == [row.expected for row in rows]
    products = sum(row.expected or 0 for row in rows[4:])
    assert f"You expected {products:,}." in words(page)

    choose_planning_help(db, plant.game, PlanningHelp.HIDE)
    hidden = client.get(address).text
    assert "xpected" not in words(hidden)
    assert "You made" in words(hidden)


def test_a_truck_week_tells_the_truck_and_what_is_owed(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    play_weeks(db, plant.game, 3)
    page = words(client.get(f"/s/{plant.key}/reports/4").text)
    report = plant.company.get_report(4)
    line = report.inventory.products_x
    ordered = round(report.demand_x.total_demand)
    short = ordered - round(line.demand_this_week)
    assert short > 0
    fine = round(report.weekly_costs.x_costs.demand_penalty)
    assert (
        f"{short:,} X missed the truck. The fine was ${fine:,}."
        " What's missing is owed on the next truck." in page
    )
    assert re.search(r"The truck left \d\d% full\.", page)
    assert f"{round(line.demand_this_week):,} of {ordered:,}" in page
    assert "This week's truck" in page


@pytest.mark.parametrize("how", list(FillIn))
def test_a_week_filled_in_for_them_says_so_on_every_page(client, db, how) -> None:
    game = a_class(db, 2, View.FLOOR)
    plant = game.plants[1]
    send_all(db, game, but=(2,))
    run_week(db, game, 2, choose_for_missing(game, how))
    send_results(db, game, 2)
    for page in ["weeks/2/watch", "reports/2"]:
        said = words(client.get(f"/s/{plant.key}/{page}").text)
        assert "You didn't send a plan for week 2. Your teacher ran the week" in said
    if how == FillIn.IDLE:
        assert "Nothing was finished." in said
        assert "Nobody" in said
        assert "broke down" not in said and "ran out" not in said


def test_the_news_groups_who_ran_out_of_the_same_thing() -> None:
    def out(worker: int, hours: float, material: str) -> Event:
        return Event(
            What.RAN_OUT, "X", 1, worker=worker, hours=hours, material=material
        )

    events = [out(1, 2.5, "raw materials"), out(2, 1.5, "raw materials")]
    news = tell_week([*events, out(5, 1.0, "X'")], has_next_truck=True)
    assert [each.text for each in news] == [
        "Walt and Ines ran out of raw materials, and lost 4 hours of work between"
        " them.",
        "Mabel ran out of X', and lost 1 hour of work.",
    ]
    assert [each.worker for each in news] == [1, 5]


def test_the_news_says_what_a_breakdown_and_a_changeover_took() -> None:
    events = [
        Event(What.CHANGED_OVER, "Y", 6, 7, hours=4.0, units=300),
        Event(What.BROKE_DOWN, "X'", 2, 3, hours=4.0, units=120, cost=400),
        Event(What.BROKE_DOWN, "Z'", 3, 4, hours=1.0, cost=400),
        Event(What.MISSED_THE_TRUCK, "Z", units=1200, cost=3360),
    ]
    assert [each.text for each in tell_week(events, has_next_truck=False)] == [
        "Rosa's machine broke down for 4 hours. The repair cost $400 and about 120 X'.",
        "Gus's machine broke down for 1 hour. The repair cost $400.",
        "Nadia lost 4 hours changing assembly machine 2 over to Y, then made 300.",
        "1,200 Z missed the truck. The fine was $3,360. There is no next truck.",
    ]


def test_a_full_an_empty_and_a_short_truck_are_told_apart() -> None:
    def truck(percent: int, shipped: int) -> Truck:
        load = type("Load", (), {"shipped": shipped})()
        return Truck(percent, {"X": load})

    assert truck_words(truck(100, 5)) == "The truck left full."
    assert truck_words(truck(99, 5)) == "The truck left 99% full."
    assert truck_words(truck(0, 0)) == "The truck left empty."


def test_a_worker_opens_from_the_report_until_the_game_is_over(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    play_weeks(db, plant.game, 1)
    address = f"/s/{plant.key}/reports/2"
    assert f'href="/s/{plant.key}?worker=3"' in client.get(address).text
    plant.game.weeks = 2
    db.commit()
    assert plant.game.is_over
    page = client.get(address).text
    assert "?worker=" not in page and "3 Rosa" in words(page)


def test_an_address_with_a_view_never_changes_what_the_plant_keeps(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    send_plan(db, plant, 2, plan_of(plant, 2))
    client.get(f"/s/{plant.key}/reports/1?view=classic")
    assert 'id="production"' in client.get(f"/s/{plant.key}/reports/1").text
