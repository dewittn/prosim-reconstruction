import json

import pytest
from sqlalchemy import select

from prosim.config.schema import get_default_config
from prosim.engine.simulation import Simulation
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.operators import Department, Operator, Workforce
from tests.rounds import SAME_LUCK, a_class, keep_file, play_weeks
from tests.saved_games import a_plan, every_row
from tests.site import new_solo, typed_plan
from web.database.session import get_db_context
from web.games import running
from web.games.crew import CREW
from web.games.forecasting import rules_without_breakdowns
from web.games.models import Plant
from web.games.rules import choose_planning_help, choose_plant_view
from web.games.running import run_week, send_results
from web.games.sending import send_plan, take_back
from web.games.student_forecasts import forecast_plan, foresee, what_a_student_knows

ORDER_OF_A_TRUCK = {"demand_this_week", "ending_inventory"}
COST_OF_AN_ORDER = {"demand_penalty", "products_carrying"}


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def a_week(week: int, **changes: str) -> Decisions:
    plan = a_plan(week, raw_materials_regular=0 if week == 3 else 9000)
    for change, value in changes.items():
        machine, field = change.split("_", 1)
        setattr(plan.machine_decisions[int(machine[1:]) - 1], field, value)
    return plan


WEEKS = [
    a_week(2, m1_send_for_training=True, m2_part_type=3, m6_part_type=1),
    a_week(3, m9_operator_id=26, m1_scheduled_hours=60.0, m2_scheduled_hours=60.0),
    a_week(4, m9_operator_id=26, m3_operator_id=13, m4_operator_id=82),
    a_week(5, m9_operator_id=26, m7_operator_id=8, m5_scheduled_hours=0.0),
]


def real_paces(company: Company) -> dict[int, float]:
    everyone = {
        number: Workforce().hire_operator(number).operators[number] for number in CREW
    }
    everyone |= company.workforce.operators
    return {number: worker.efficiency * 100 for number, worker in everyone.items()}


def figures(value: object, left_out: set[str], path: str = "") -> dict[str, object]:
    if isinstance(value, dict):
        pairs = value.items()
    elif isinstance(value, list):
        pairs = enumerate(value)
    else:
        return {path: value}
    found: dict[str, object] = {}
    for name, each in pairs:
        if name not in left_out:
            found |= figures(each, left_out, f"{path}/{name}")
    return found


def test_with_the_real_paces_the_forecast_is_the_real_week() -> None:
    company = Company.at_opening_week(1)
    seen: set[str] = set()
    for plan in WEEKS:
        foreseen = foresee(company, plan, real_paces(company))
        real = Simulation(rules_without_breakdowns(), SAME_LUCK).process_week(
            company, plan
        )
        has_truck = plan.week % 4 == 0
        for part, unknown in [
            ("production", set()),
            ("inventory", ORDER_OF_A_TRUCK),
            ("weekly_costs", COST_OF_AN_ORDER),
        ]:
            left_out = unknown if has_truck else set()
            expected, found = (
                figures(getattr(week.weekly_report, part).model_dump(), left_out)
                for week in (real, foreseen)
            )
            numbers = {name for name in expected if isinstance(expected[name], float)}
            assert {name: found[name] for name in numbers} == pytest.approx(
                {name: expected[name] for name in numbers}
            ), (plan.week, part)
            assert found.keys() == expected.keys()
            for name in expected.keys() - numbers:
                assert found[name] == expected[name], (plan.week, name)
        for name in ("hired", "trained", "left_off", "let_go"):
            happened = getattr(real.staffing_result, name)
            assert getattr(foreseen.staffing_result, name) == happened
            seen |= {name} if happened else set()
        rows = real.weekly_report.production.all_machines
        seen |= {"setup"} if any(row.setup_hours for row in rows) else set()
        seen |= {f"no {row.ran_out_of}" for row in rows if row.ran_out_of}
        company = real.updated_company
    assert seen >= {"hired", "trained", "left_off", "let_go", "setup"}
    assert "no raw materials" in seen and len(seen) > 6


def test_a_truck_week_counts_on_the_estimated_order() -> None:
    company = Company.at_opening_week(1)
    company.current_week = 4
    for order, units, owed in zip(
        company.demand.forecasts, [900, 800, 700], [5, 6, 7], strict=True
    ):
        order.estimated_demand, order.carryover = units, owed
    forecast = forecast_plan(company, a_plan(4), {})
    assert forecast.truck_week == 4
    assert {
        product: (load.ordered, load.owed) for product, load in forecast.loads.items()
    } == {"X": (900, 5), "Y": (800, 6), "Z": (700, 7)}


def test_only_the_estimates_change_a_forecast(monkeypatch) -> None:
    company = Company.at_opening_week(1)
    plan = a_week(2, m9_operator_id=26)
    before = forecast_plan(company, plan, {3: 90})

    for change in [
        {"training_level": 10, "quality_tier": 0, "proficiency": 0.5},
        {"training_level": 0, "quality_tier": 9, "proficiency": 1.5},
    ]:
        others = company.model_copy(deep=True)
        for number, worker in others.workforce.operators.items():
            others.workforce.operators[number] = worker.model_copy(update=change)
        assert forecast_plan(others, plan, {3: 90}) == before

    with monkeypatch.context() as unknown:
        unknown.setattr(Operator, "efficiency", property(lambda _: 1 / 0))
        assert forecast_plan(company, plan, {3: 90}) == before

    for worker in (3, 26):
        after = forecast_plan(company, plan, {3: 90, worker: 120})
        assert after != before, worker


def test_the_copy_a_forecast_runs_on_holds_no_secret() -> None:
    company = Company.at_opening_week(1)
    week = Simulation(random_seed=SAME_LUCK).process_week(company, a_week(2))
    known = what_a_student_knows(week.updated_company)
    assert known.reports == []
    for number, worker in known.workforce.operators.items():
        assert worker == Operator(operator_id=number)
    assert week.updated_company.workforce.operators[3] != Operator(operator_id=3)
    foreseen = foresee(week.updated_company, a_week(3), {}).updated_company
    assert foreseen.workforce.operators[3] == Operator(
        operator_id=3, department=Department.PARTS
    )
    truck = company.demand.forecasts[0].model_copy(update={"actual_demand": 8123})
    company.demand.forecasts[0] = truck
    orders = what_a_student_knows(company).demand.forecasts
    assert [order.actual_demand for order in orders] == [None] * 3


def test_an_estimate_not_given_counts_as_75() -> None:
    company = Company.at_opening_week(1)
    everyone_at_75 = dict.fromkeys(CREW, 75)
    plan = a_week(2, m9_operator_id=26)
    assert forecast_plan(company, plan, {}) == forecast_plan(
        company, plan, everyone_at_75
    )
    rates = get_default_config().production.parts_rates
    first = forecast_plan(company, plan, {}).machines[0]
    assert first.good + first.rejects == pytest.approx(
        first.hours_worked * rates["X'"] * 0.75, abs=4
    )


def test_what_runs_out_and_what_a_plan_needs() -> None:
    company = Company.at_opening_week(1)
    company.inventory.raw_materials.beginning = 1000
    company.orders.orders = []
    forecast = forecast_plan(company, a_plan(2), {})
    raw = forecast.raw_materials
    assert (raw.on_hand, raw.arriving, raw.used, raw.left) == (1000, 0, 1000, 0)
    assert raw.needed > 1000
    assert {row.runs_out_of for row in forecast.machines[:4]} == {"raw materials"}

    company.inventory.raw_materials.beginning = 1_000_000
    company.inventory.parts.x_prime.beginning = 1_000_000
    company.inventory.parts.y_prime.beginning = 1_000_000
    company.inventory.parts.z_prime.beginning = 0
    plan = a_week(2, m3_scheduled_hours=0.0)
    forecast = forecast_plan(company, plan, {})
    assert [row.runs_out_of for row in forecast.machines] == [
        "Z'" if row.makes == "Z" else None for row in forecast.machines
    ]
    z = forecast.parts["Z'"]
    assert (z.ready, z.used, z.left) == (0, 0, 0)
    assert z.needed == round(40 * 20 * 0.75 * 1) + round((40 - 4) * 20 * 0.75)


def test_the_material_that_cuts_the_hours_most_is_the_one_named() -> None:
    company = Company.at_opening_week(1)
    company.inventory.parts.x_prime.beginning = 100
    company.inventory.parts.y_prime.beginning = 1_000_000
    company.inventory.parts.z_prime.beginning = 200
    plan = a_plan(2)
    for row in plan.machine_decisions[:4]:
        row.scheduled_hours = 0
    forecast = forecast_plan(company, plan, {})
    assert {row.runs_out_of for row in forecast.machines[4:]} == {"X'"}
    assert forecast.parts["Z'"].left > 0


def test_a_fifth_of_the_new_parts_is_not_ready_this_week() -> None:
    company = Company.at_opening_week(1)
    company.inventory.raw_materials.beginning = 1_000_000
    company.inventory.parts.x_prime.beginning = 500
    company.orders.orders = []
    forecast = forecast_plan(company, a_plan(2), {})
    made = sum(row.good for row in forecast.machines if row.makes == "X'")
    assert made > 1000
    assert forecast.parts["X'"].ready == pytest.approx(500 + made * 0.8, abs=2)


def ask(client, plant: Plant, **changes: str):
    return client.post(f"/s/{plant.key}/forecast", data=typed_plan(2, **changes))


def test_the_address_answers_for_any_plan_and_saves_nothing(client, db) -> None:
    [plant] = a_class(db, 1).plants
    keep_file(db, plant, 3, estimate="90")
    before = every_row()
    answer = ask(client, plant, m9_operator="26", m1_training="1")
    assert answer.status_code == 200
    told = answer.json()
    assert told["hired"] == [{"worker": 26, "cost": 300}]
    assert told["left_off"] == [{"worker": 9, "cost": 200}]
    assert told["training"] == [{"worker": 1, "cost": 200}]
    assert told["leaving"] == []
    assert len(told["machines"]) == 9 and set(told["parts"]) == {"X'", "Y'", "Z'"}
    assert told["cost"] > 0
    nobody = ask(client, plant, m9_operator="82").json()
    assert nobody["machines"][8]["worker"] == nobody["machines"][8]["good"] == 0
    assert every_row() == before


def test_an_answer_that_cannot_be_given_says_why(client, db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    wrong = ask(client, plant, m1_hours="9", quality_budget="lots")
    assert wrong.status_code == 422
    assert set(wrong.json()["mistakes"]) == {"m1_hours", "quality_budget"}
    late = client.post(f"/s/{plant.key}/forecast", data=typed_plan(1))
    assert (late.status_code, "already been run" in late.json()["problem"]) == (
        409,
        True,
    )
    for week in ["", "0", "-1", "soon"]:
        unclear = client.post(
            f"/s/{plant.key}/forecast", data={**typed_plan(2), "week": week}
        )
        assert unclear.status_code == 422
        assert unclear.json()["mistakes"] == {
            "week": "Say which week this plan is for."
        }


@pytest.mark.parametrize(
    ("choose", "choice"),
    [(choose_planning_help, "hide"), (choose_plant_view, "classic")],
)
def test_a_class_without_forecasts_is_told_none(client, db, choose, choice) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    play_weeks(db, game, 1)
    played = f"/s/{plant.key}/weeks/2"
    plan = typed_plan(3)
    address = f"/s/{plant.key}/forecast"
    assert client.post(address, data=plan).status_code == 200
    rows = client.get(played).json()["machines"]
    assert None not in {row["expected"] for row in rows}
    choose(db, game, choice)
    hidden = client.post(address, data=plan)
    assert hidden.status_code == 403
    assert hidden.json() == {"problem": "This class plays without forecasts."}
    rows = client.get(played).json()["machines"]
    assert {row["expected"] for row in rows} == {None}
    floor = client.get(f"/s/{plant.key}/floor").json()
    assert floor["shows_forecasts"] is False


def give_whole_paces(plant: Plant) -> dict[int, int]:
    company = plant.company
    for number, worker in company.workforce.operators.items():
        company.workforce.operators[number] = worker.model_copy(
            update={"quality_tier": number, "proficiency": 1.0}
        )
    plant.company = company
    return {
        number: round(worker.efficiency * 100)
        for number, worker in company.workforce.operators.items()
    }


def test_a_right_guess_is_what_happens_on_the_site(client, db, monkeypatch) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    paces = give_whole_paces(plant)
    db.commit()
    for worker, pace in paces.items():
        keep_file(db, plant, worker, estimate=str(pace))
    monkeypatch.setattr(running, "get_default_config", rules_without_breakdowns)
    plan = typed_plan(2, raw_materials_regular="0", m2_part_type="3", m5_hours="60")
    forecast = client.post(f"/s/{plant.key}/forecast", data=plan).json()
    send_plan(db, plant, 2, plan)
    for worker in paces:
        keep_file(db, plant, worker, estimate="40")
    run_week(db, game, 2)
    send_results(db, game, 2)

    played = client.get(f"/s/{plant.key}/weeks/2").json()
    good = [row["good"] for row in forecast["machines"]]
    assert [row["good"] for row in played["machines"]] == good
    assert [row["expected"] for row in played["machines"]] == good
    assert forecast["cost"] == round(plant.company.reports[-1].weekly_costs.total_costs)
    assert forecast["raw_materials"]["left"] == played["raw_materials"]["end"]
    assert any(row["runs_out_of"] for row in forecast["machines"])
    assert any(row["setup_hours"] for row in forecast["machines"])


def test_a_sent_plan_keeps_the_estimates_it_was_sent_with(client, db) -> None:
    [plant] = a_class(db, 1).plants
    keep_file(db, plant, 3, estimate="90")
    send_plan(db, plant, 2, typed_plan(2))
    keep_file(db, plant, 3, estimate="60")
    db.expire_all()
    assert plant.plan_for(2).estimates == {3: 90}
    take_back(db, plant, 2)
    assert plant.plan_for(2).estimates is None
    send_plan(db, plant, 2, typed_plan(2))
    assert plant.plan_for(2).estimates == {3: 60}


def test_a_solo_plan_keeps_its_estimates_too(client, db) -> None:
    link = new_solo(client)
    client.post(
        f"{link}/workers", data={"worker": "3", "estimate": "90", "based_on": "0"}
    )
    assert client.post(f"{link}/plan", data=typed_plan(2)).status_code == 303
    client.post(
        f"{link}/workers", data={"worker": "3", "estimate": "60", "based_on": "1"}
    )
    plant = db.scalars(select(Plant).where(Plant.key == link[3:])).one()
    assert json.loads(plant.plan_for(2).estimates_json) == {"3": 90}
    assert client.get(f"{link}/weeks/2").json()["machines"][2]["expected"] > 0
