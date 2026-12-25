from collections.abc import Iterator
from dataclasses import asdict

import pytest
from sqlalchemy.orm import Session

from prosim.config.defaults import calculate_reject_rate
from prosim.config.schema import get_default_config
from prosim.engine.simulation import Simulation
from prosim.models.company import Company
from prosim.models.decisions import PartOrders
from prosim.models.report import WeeklyReport
from tests.rounds import SAME_LUCK, a_class, play_weeks
from tests.saved_games import a_plan
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.models import Plant
from web.games.rules import choose_worker_pace
from web.games.running import run_week, send_results
from web.games.sending import send_plan
from web.games.student_forecasts import forecast_plan, foresee

PARTS = ["X'", "Y'", "Z'"]
PRODUCTS = ["X", "Y", "Z"]
RULES = get_default_config()
RATES = {**RULES.production.parts_rates, **RULES.production.assembly_rates}


@pytest.fixture
def db(client) -> Iterator[Session]:
    with get_db_context() as db:
        yield db


def play_to_the_first_truck(db: Session) -> Plant:
    game = a_class(db, 1)
    [plant] = game.plants
    play_weeks(db, game, 1)
    plans = [
        {"part_orders_x": "300", "m1_part_type": "2", "m2_training": "1"},
        {"raw_materials_expedited": "4000", "m9_operator": "26", "m2_hours": "55"},
    ]
    for week, changes in enumerate(plans, start=3):
        send_plan(db, plant, week, typed_plan(week, **changes))
        run_week(db, game, week)
        send_results(db, game, week)
    return plant


def tell_stock(line, came_in: float, made: float, taken: float) -> dict[str, int]:
    return {
        "start": round(line.beginning_inventory),
        "came_in": round(came_in),
        "made": round(made),
        "taken": round(taken),
        "end": round(line.ending_inventory),
    }


def tell_week(report: WeeklyReport) -> dict:
    stock, raw = report.inventory, report.inventory.raw_materials
    parts = {part: stock.get_parts(part) for part in PARTS}
    products = {product: stock.get_products(product) for product in PRODUCTS}
    orders = {product: report.get_demand(product).total_demand for product in PRODUCTS}
    shipped = {product: products[product].demand_this_week for product in PRODUCTS}
    return {
        "week": report.week,
        "ordered": {product: round(orders[product]) for product in PRODUCTS},
        "budgets": {
            "quality": round(report.weekly_costs.overhead.quality_planning),
            "maintenance": round(report.weekly_costs.overhead.plant_maintenance),
        },
        "machines": [
            {
                "machine": row.machine_id,
                "worker": row.operator_id,
                "makes": row.part_type,
                "hours": row.scheduled_hours,
                "setup_hours": round(row.setup_hours, 1),
                "repair_hours": round(row.repair_hours, 1),
                "hours_worked": round(row.productive_hours, 1),
                "good": round(row.production),
                "rejects": round(row.rejects),
            }
            for row in report.production.all_machines
        ],
        "raw_materials": tell_stock(
            raw, raw.orders_received, 0, raw.used_in_production
        ),
        "parts": {
            part: tell_stock(
                line,
                line.orders_received,
                line.production_this_week,
                line.used_in_production,
            )
            for part, line in parts.items()
        },
        "products": {
            product: tell_stock(
                line, 0, line.production_this_week, line.demand_this_week
            )
            for product, line in products.items()
        },
        "truck": {
            "percent_full": int(sum(shipped.values()) / sum(orders.values()) * 100),
            "loads": {
                product: {
                    "ordered": round(orders[product]),
                    "shipped": round(shipped[product]),
                    "short": round(orders[product] - shipped[product]),
                    "fine": round(
                        report.weekly_costs.get_product_costs(product).demand_penalty
                    ),
                }
                for product in PRODUCTS
            },
        },
    }


def test_a_played_week_is_told_as_its_report_has_it(client, db) -> None:
    plant = play_to_the_first_truck(db)
    report = plant.company.get_report(4)
    told = client.get(f"/s/{plant.key}/weeks/4").json()
    missed = [each for each in told.pop("happened") if "truck" in each["what"]]
    for row in told["machines"]:
        del row["ran_out_of"], row["expected"], row["in_training"]
    assert told == tell_week(report)
    loads = told["truck"]["loads"]
    assert {each["makes"]: each["units"] for each in missed} == {
        product: load["short"] for product, load in loads.items() if load["short"]
    }
    before = client.get(f"/s/{plant.key}/weeks/3").json()["machines"]
    assert [row["worker"] for row in before if row["in_training"]] == [2]
    assert missed and 0 < told["truck"]["percent_full"] < 100
    assert told["parts"]["X'"]["came_in"] == 300
    assert told["parts"]["X'"]["taken"] and told["products"]["Z"]["start"]


def test_the_floor_starts_where_the_last_report_ends(client, db) -> None:
    plant = play_to_the_first_truck(db)
    report = plant.company.get_report(4)
    told = client.get(f"/s/{plant.key}/floor").json()
    stock, demand = report.inventory, plant.company.demand
    expected = {
        "week": 5,
        "truck_week": 8,
        "raw_materials": round(stock.raw_materials.ending_inventory),
        "parts": {
            part: round(stock.get_parts(part).ending_inventory) for part in PARTS
        },
        "products": {
            product: round(stock.get_products(product).ending_inventory)
            for product in PRODUCTS
        },
        "on_the_way": [
            {
                "what": order.order_type,
                "amount": round(order.amount),
                "week_due": order.week_due,
            }
            for order in report.pending_orders
        ],
        "next_orders": {
            product: {
                "estimate": round(demand.get_forecast(product, 8).estimated_demand),
                "owed": round(
                    report.get_demand(product).total_demand
                    - stock.get_products(product).demand_this_week
                ),
            }
            for product in PRODUCTS
        },
        "last_made": {
            str(row.machine_id): row.part_type for row in report.production.all_machines
        },
    }
    assert {name: told[name] for name in expected} == expected
    assert any(told["parts"].values()) and len(told["on_the_way"]) > 2
    assert any(order["owed"] for order in told["next_orders"].values())


def test_a_worked_out_pace_is_the_latest_one(client, db) -> None:
    plant = play_to_the_first_truck(db)
    choose_worker_pace(db, plant.game, "shown")
    workers = client.get(f"/s/{plant.key}/floor").json()["workers"]
    paces = [
        {
            row.operator_id: {
                "week": report.week,
                "percent": round(
                    row.gross_production
                    / row.productive_hours
                    / RATES[row.part_type]
                    * 100
                ),
            }
            for row in report.production.all_machines
            if row.productive_hours
        }
        for report in plant.company.reports
    ]
    latest = {number: pace for week in paces for number, pace in week.items()}
    assert {
        int(number): worker["worked_out"]
        for number, worker in workers.items()
        if worker["worked_out"]
    } == latest
    assert latest[2]["percent"] != paces[0][2]["percent"]


def tell_supply(line, needed: float, usable: float = 0) -> dict[str, int]:
    ready = line.beginning_inventory + line.orders_received + usable
    return {
        "on_hand": round(line.beginning_inventory),
        "arriving": round(line.orders_received),
        "ready": round(ready),
        "needed": round(needed),
        "used": round(line.used_in_production),
        "left": round(line.ending_inventory),
    }


def material_needed(report: WeeklyReport, recipes: dict[str, dict[str, int]]) -> dict:
    needed: dict[str, float] = {}
    for row in report.production.all_machines:
        hours = row.scheduled_hours - row.setup_hours
        for material, units in recipes.get(row.part_type, {}).items():
            pieces = hours * RATES[row.part_type] * 0.75
            needed[material] = needed.get(material, 0) + pieces * units
    return needed


def test_a_forecast_tells_every_figure_of_the_week_it_ran() -> None:
    company = Company.at_opening_week(1)
    week_2 = a_plan(
        2,
        raw_materials_expedited=7000,
        part_orders=PartOrders(x_prime=500, y_prime=600, z_prime=700),
    )
    week_2.machine_decisions[8].operator_id = 26
    company = (
        Simulation(random_seed=SAME_LUCK).process_week(company, week_2).updated_company
    )
    plan = a_plan(3, quality_budget=900)
    rows = plan.machine_decisions
    rows[8].operator_id, rows[7].operator_id = 26, 27
    rows[0].send_for_training = True
    rows[1].part_type = 3

    report = foresee(company, plan, {}).weekly_report
    stock = report.inventory
    raw_needed = material_needed(
        report,
        {
            part: {"raw": units}
            for part, units in RULES.production.raw_materials_per_part.items()
        },
    )
    parts_needed = material_needed(report, RULES.production.bom)
    told = asdict(forecast_plan(company, plan, {}))
    machines = told.pop("machines")
    assert told == {
        "week": 3,
        "truck_week": 4,
        "loads": {
            product: {
                "ordered": round(report.get_demand(product).estimated_demand),
                "owed": round(report.get_demand(product).carryover),
                "on_hand": round(stock.get_products(product).beginning_inventory),
                "made": round(stock.get_products(product).production_this_week),
            }
            for product in PRODUCTS
        },
        "cost": round(report.weekly_costs.total_costs),
        "reject_rate": round(calculate_reject_rate(900), 4),
        "raw_materials": tell_supply(stock.raw_materials, raw_needed["raw"]),
        "parts": {
            part: tell_supply(
                stock.get_parts(part),
                parts_needed[part],
                stock.get_parts(part).production_this_week * 0.8,
            )
            for part in PARTS
        },
        "hired": [{"worker": 27, "cost": 300}],
        "left_off": [{"worker": 8, "cost": 200}],
        "leaving": [{"worker": 9, "cost": 400}],
        "training": [{"worker": 1, "cost": 200}],
    }
    assert told["raw_materials"]["arriving"] >= 7000
    assert all(told["parts"][part]["arriving"] for part in PARTS)
    assert any(told["parts"][part]["left"] for part in PARTS)
    assert all(load["on_hand"] and load["made"] for load in told["loads"].values())
    for row, ran in zip(machines, report.production.all_machines, strict=True):
        assert row == {
            "machine": ran.machine_id,
            "worker": ran.operator_id,
            "makes": ran.part_type,
            "hours": ran.scheduled_hours,
            "setup_hours": ran.setup_hours,
            "hours_worked": round(ran.productive_hours, 1),
            "good": round(ran.production),
            "rejects": round(ran.rejects),
            "runs_out_of": ran.ran_out_of if ran.hours_short >= 0.05 else None,
        }
    assert any(row["runs_out_of"] for row in machines)
