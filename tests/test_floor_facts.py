import pytest

from prosim.models.report import MachineProduction, ProductionReport, WeeklyReport
from tests.rounds import a_class, choose_for_missing, plan_of, play_weeks, send_all
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.crew import CREW
from web.games.models import FillIn, Plant, View
from web.games.problems import FieldProblem
from web.games.rules import (
    choose_planning_help,
    choose_plant_view,
    choose_worker_pace,
)
from web.games.running import run_week, send_results, undo_run
from web.games.sending import send_plan
from web.games.weeks_played import What, what_happened

LONG_NOTE = "a" * 61
BAD_ESTIMATES = ["4", "201", "7e", "80.5", "-80", "\u0669\u0660", "1" * 5000]


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def floor(client, plant: Plant) -> dict:
    answer = client.get(f"/s/{plant.key}/floor")
    assert answer.status_code == 200
    return answer.json()


def save(client, plant: Plant, **form: str):
    return client.post(f"/s/{plant.key}/workers", data=form)


def test_the_crew_is_28_people_with_their_own_names() -> None:
    names = (
        "Walt Ines Rosa Gus Mabel Theo Nadia Earl Pim Otis Fern Hank Dot Cruz Vera"
        " Moe Lena Rudy Opal Bert Gwen Ray Sal Iris Abe June Kip Nell"
    )
    assert dict(enumerate(names.split(), start=1)) == CREW


def test_the_floor_starts_from_week_1(client, db) -> None:
    [plant] = a_class(db, 1, view=View.FLOOR).plants
    told = floor(client, plant)
    stock = plant.company.reports[0].inventory
    assert (told["week"], told["weeks"], told["truck_week"]) == (2, 16, 4)
    assert (told["view"], told["can_switch"]) == ("floor", True)
    assert (told["shows_forecasts"], told["starting_guess"]) == (True, 75)
    assert told["raw_materials"] == round(stock.raw_materials.ending_inventory)
    assert told["products"]["Z"] == round(stock.products_z.ending_inventory)
    assert told["next_orders"]["X"] == {"estimate": 8467, "owed": 0}
    workers = told["workers"]
    assert [workers[number]["standing"] for number in ("1", "9", "10", "28")] == [
        "on the payroll",
        "on the payroll",
        "to hire",
        "to hire",
    ]
    assert workers["2"]["last_weeks"] == [
        {
            "week": 1,
            "machine": 2,
            "makes": "Y'",
            "hours_worked": 33.3,
            "good": 998,
            "rejects": 178,
            "in_training": True,
        }
    ]
    assert workers["26"]["estimate"] is None
    assert workers["26"]["last_weeks"] == []


def test_the_gate_knows_who_is_off_and_who_has_left(client, db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    standings = []
    for week in (2, 3):
        send_plan(db, plant, week, typed_plan(week, m9_operator="26", m1_training="1"))
        run_week(db, game, week)
        send_results(db, game, week)
        workers = floor(client, plant)["workers"]
        standings.append((workers["9"]["standing"], workers["9"]["weeks_off"]))
    assert standings == [("on the payroll", 1), ("left for good", 0)]
    assert workers["26"]["standing"] == "on the payroll"
    walt = workers["1"]
    assert [week["week"] for week in walt["last_weeks"]] == [1, 2, 3]
    assert (walt["weeks_worked"], walt["weeks_in_training"]) == (3, 2)


def test_only_those_who_were_in_training_are_told_as_trained(client, db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    twice = {"m1_operator": "3", "m3_hours": "0", "m3_training": "1"}
    missing = {"m4_operator": "82", "m4_training": "1", "m5_training": "1"}
    send_plan(db, plant, 2, typed_plan(2, **twice, **missing))
    run_week(db, game, 2)
    send_results(db, game, 2)
    company = plant.company
    report = company.reports[-1]
    assert report.weekly_costs.overhead.training_cost == 200
    before = floor(client, plant)["workers"]
    last = {number: worker["last_weeks"] for number, worker in before.items()}
    assert last["3"][-1]["machine"] == 1
    trained = {
        number
        for number, weeks in last.items()
        if weeks and weeks[-1]["week"] == 2 and weeks[-1]["in_training"]
    }
    assert trained == {"5"}
    report.trained_workers = None
    plant.company = company
    db.commit()
    assert floor(client, plant)["workers"] == before


def test_only_the_last_three_weeks_are_on_file(client, db) -> None:
    game = a_class(db, 1)
    play_weeks(db, game, 4)
    walt = floor(client, game.plants[0])["workers"]["1"]
    assert [week["week"] for week in walt["last_weeks"]] == [3, 4, 5]
    assert walt["weeks_worked"] == 5


def test_a_file_keeps_an_estimate_and_a_note(client, db) -> None:
    [ana, ben] = a_class(db, 2).plants
    save(client, ben, worker="3", estimate="70", note="Mine", based_on="0")
    bens = floor(client, ben)["workers"]["3"]
    first = save(client, ana, worker="3", estimate="90", note="Fast?", based_on="0")
    assert first.json()["file"] == {
        "worker": 3,
        "estimate": 90,
        "note": "Fast?",
        "mark": "1",
    }
    noted = save(client, ana, worker="3", note="Slow", based_on="1")
    assert noted.json()["file"]["estimate"] == 90
    rosa = floor(client, ana)["workers"]["3"]
    assert (rosa["estimate"], rosa["note"], rosa["mark"]) == (90, "Slow", "2")
    cleared = save(client, ana, worker="3", estimate="", based_on="2").json()["file"]
    assert (cleared["estimate"], cleared["note"]) == (None, "Slow")
    assert floor(client, ben)["workers"]["3"] == bens
    assert (bens["estimate"], bens["note"], bens["mark"]) == (70, "Mine", "1")


def test_an_older_window_never_covers_a_newer_file(client, db) -> None:
    [plant] = a_class(db, 1).plants
    save(client, plant, worker="3", estimate="90", based_on="0")
    refused = save(client, plant, worker="3", estimate="60", based_on="0")
    assert refused.status_code == 409
    assert "Nothing was saved" in refused.json()["problem"]
    assert refused.json()["file"]["estimate"] == 90
    same = save(client, plant, worker="3", estimate="90", based_on="0")
    assert (same.status_code, same.json()["file"]["mark"]) == (200, "1")
    assert save(client, plant, worker="4", estimate="60", based_on="0").is_success
    mark = refused.json()["file"]["mark"]
    pressed_again = save(client, plant, worker="3", estimate="60", based_on=mark)
    assert pressed_again.json()["file"]["estimate"] == 60
    unmarked = save(client, plant, worker="3", estimate="70")
    assert (unmarked.status_code, list(unmarked.json()["mistakes"])) == (
        422,
        ["based_on"],
    )
    assert "Nothing was saved" in unmarked.json()["problem"]
    assert floor(client, plant)["workers"]["3"]["estimate"] == 60


@pytest.mark.parametrize(
    ("form", "field"),
    [
        *(({"worker": "3", "estimate": each}, "estimate") for each in BAD_ESTIMATES),
        ({"worker": "3", "note": LONG_NOTE}, "note"),
        ({"worker": "29", "estimate": "80"}, "worker"),
        ({"estimate": "80"}, "worker"),
    ],
)
def test_a_file_refuses_what_it_cannot_use(client, db, form, field) -> None:
    [plant] = a_class(db, 1).plants
    answer = save(client, plant, **form, based_on="0")
    assert (answer.status_code, list(answer.json()["mistakes"])) == (422, [field])
    assert plant.worker_files == []


def test_the_view_is_kept_until_the_class_rule_fixes_it(client, db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    view = f"/s/{plant.key}/view"
    assert client.post(view, data={"view": "classic"}).json() == {"view": "classic"}
    assert floor(client, plant)["view"] == "classic"
    assert client.post(view, data={"view": "sideways"}).status_code == 422

    choose_plant_view(db, game, "floor")
    told = floor(client, plant)
    assert (told["view"], told["can_switch"]) == ("floor", False)
    refused = client.post(view, data={"view": "classic"})
    assert refused.status_code == 409 and "Your teacher" in refused.json()["problem"]
    choose_plant_view(db, game, "any")
    assert floor(client, plant)["view"] == "classic"


def test_a_watched_week_is_remembered(client, db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    play_weeks(db, game, 2)
    watched = f"/s/{plant.key}/watched"
    assert floor(client, plant)["watched_week"] == 0
    for week, status, kept in [
        ("3", 200, 3),
        ("2", 200, 3),
        ("4", 404, 3),
        ("1", 404, 3),
    ]:
        assert client.post(watched, data={"week": week}).status_code == status
        assert floor(client, plant)["watched_week"] == kept


def test_the_teacher_sets_the_three_rules_on_the_rules_page(client, db) -> None:
    game = a_class(db, 1)
    page = f"/t/{game.teacher_key}/rules"
    assert (game.planning_help, game.worker_pace, game.plant_view) == (
        "show",
        "secret",
        "any",
    )
    for rule, choice in [
        ("planning_help", "hide"),
        ("worker_pace", "shown"),
        ("plant_view", "classic"),
    ]:
        assert client.post(page, data={"rule": rule, rule: choice}).status_code == 303
        db.expire_all()
        assert getattr(game, rule) == choice
        assert f'value="{choice}" id="{rule}-{choice}" checked' in client.get(page).text
        assert client.post(page, data={"rule": rule, rule: "?"}).status_code == 422
    told = floor(client, game.plants[0])
    assert (told["view"], told["shows_forecasts"]) == ("classic", False)
    for choose in (choose_planning_help, choose_worker_pace, choose_plant_view):
        with pytest.raises(FieldProblem):
            choose(db, game, "")


def test_pace_is_worked_out_only_when_the_rule_says_so(client, db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    secret = floor(client, plant)["workers"].values()
    assert {worker["worked_out"] for worker in secret} == {None}
    choose_worker_pace(db, game, "shown")
    workers = floor(client, plant)["workers"]
    made, hours, rate = 998 + 178, 33.3, 50
    assert workers["2"]["worked_out"] == {
        "week": 1,
        "percent": round(made / hours / rate * 100),
    }
    assert workers["26"]["worked_out"] is None


def test_a_week_is_kept_through_undo_and_never_told_early(client, db) -> None:
    game = a_class(db, 3)
    send_all(db, game)
    address = [f"/s/{plant.key}/weeks/2" for plant in game.plants]
    run_week(db, game, 2)
    waiting = [plant.next_company.reports[-1].production for plant in game.plants]
    assert [client.get(each).status_code for each in address] == [404] * 3
    undo_run(db, game, 2)
    assert [client.get(each).status_code for each in address] == [404] * 3
    send_plan_again = {**plan_of(game.plants[0], 2), "m2_part_type": "3"}
    client.post(f"/s/{game.plants[0].key}/plan", data={"do": "take back", "week": "2"})
    client.post(f"/s/{game.plants[0].key}/plan", data=send_plan_again)
    run_week(db, game, 2)
    send_results(db, game, 2)
    told = [client.get(each).json() for each in address]
    assert told[0]["machines"][1]["setup_hours"] == 4
    assert waiting[0].parts_department[1].setup_hours == 0
    for plant, week in zip(game.plants, told, strict=True):
        rows = plant.company.reports[-1].production.all_machines
        costs = plant.company.reports[-1].weekly_costs
        repairs = sum(
            costs.get_product_costs(product).machine_repair for product in "XYZ"
        )
        broken = [row for row in week["machines"] if row["repair_hours"]]
        assert len(broken) * 400 == repairs
        assert [row["good"] for row in week["machines"]] == [
            round(row.production) for row in rows
        ]


def test_what_was_filled_in_for_a_student_was_not_expected(client, db) -> None:
    game = a_class(db, 1)
    run_week(db, game, 2, choose_for_missing(game, FillIn.REPEAT))
    send_results(db, game, 2)
    rows = client.get(f"/s/{game.plants[0].key}/weeks/2").json()["machines"]
    assert {row["expected"] for row in rows} == {None}
    assert client.get(f"/s/{game.plants[0].key}/weeks/1").status_code == 404


def test_a_truck_week_matches_the_report(client, db) -> None:
    game = a_class(db, 1)
    play_weeks(db, game, 3)
    [plant] = game.plants
    told = client.get(f"/s/{plant.key}/weeks/4").json()
    report = plant.company.get_report(4)
    missed = {}
    for product, load in told["truck"]["loads"].items():
        line, order = (
            report.inventory.get_products(product),
            report.get_demand(product),
        )
        assert load["ordered"] == round(order.total_demand)
        assert load["shipped"] == round(line.demand_this_week)
        stock = told["products"][product]
        assert (stock["end"], stock["taken"]) == (
            round(line.ending_inventory),
            load["shipped"],
        )
        if load["short"]:
            missed[product] = load["fine"]
    assert missed
    assert missed == {
        event["makes"]: event["cost"]
        for event in told["happened"]
        if event["what"] == "missed the truck"
    }
    assert client.get(f"/s/{plant.key}/weeks/3").json()["truck"] is None


def test_what_happened_on_the_machines() -> None:
    def row(machine: int, **changes: object) -> MachineProduction:
        return MachineProduction(
            machine_id=machine, operator_id=machine, part_type="X'", **changes
        )

    report = WeeklyReport(
        week=2,
        company_id=1,
        production=ProductionReport(
            parts_department=[
                row(
                    1,
                    scheduled_hours=40,
                    repair_hours=4,
                    productive_hours=36,
                    production=1800,
                ),
                row(
                    2,
                    scheduled_hours=40,
                    setup_hours=3,
                    productive_hours=37,
                    production=900,
                ),
                row(
                    3,
                    scheduled_hours=40,
                    repair_hours=4,
                    productive_hours=20,
                    production=9,
                    ran_out_of="raw materials",
                ),
                row(
                    4,
                    scheduled_hours=40,
                    productive_hours=40,
                    ran_out_of="raw materials",
                ),
            ]
        ),
    )
    events = what_happened(report, None)
    assert [(each.what, each.worker, each.hours, each.units) for each in events] == [
        (What.BROKE_DOWN, 1, 4, 200),
        (What.BROKE_DOWN, 3, 4, None),
        (What.CHANGED_OVER, 2, 3, 900),
        (What.RAN_OUT, 3, 16, None),
    ]
    assert (events[0].cost, events[2].cost, events[3].material) == (
        400,
        60,
        "raw materials",
    )
