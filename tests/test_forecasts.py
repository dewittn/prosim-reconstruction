import pytest

from prosim.config.schema import get_default_config
from prosim.engine.simulation import Simulation
from prosim.models.company import Company
from prosim.models.decisions import Decisions, PartOrders
from tests.companies import company_with_raw_materials
from tests.rounds import a_class, choose_for_missing, play_weeks, send_all
from tests.saved_games import a_plan, every_row, use_new_database
from web.database.session import get_db_context
from web.games.forecasts import forecast, forecast_week
from web.games.models import FillIn
from web.games.running import run_week
from web.games.sending import save_work


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def without_breakdowns(company: Company, plan: Decisions, seed: int) -> Company:
    rules = get_default_config().model_copy(deep=True)
    rules.equipment.repair.probability_per_machine_per_week = 0
    return Simulation(rules, seed).process_week(company, plan).updated_company


def test_the_forecast_is_the_week_without_breakdowns(db) -> None:
    game = a_class(db, 9)
    play_weeks(db, game, 2)
    send_all(db, game)
    before = every_row()
    forecasts = {plant.number: forecast(plant) for plant in game.plants}
    assert every_row() == before

    differs = False
    for plant in game.plants:
        plan = plant.plan_for(4).decisions
        after = without_breakdowns(plant.company, plan, game.seed).reports[-1]
        need = have = 0.0
        for order in plant.company.demand.forecasts:
            if order.shipping_week == 4:
                line = after.inventory.get_products(order.product_type)
                units = order.estimated_demand + order.carryover
                need += units
                have += min(units, line.beginning_inventory + line.production_this_week)
        found = forecasts[plant.number]
        assert found.truck_fill == pytest.approx(have / need * 100)
        assert found.hours == plan.total_scheduled_hours
        assert (found.in_training, found.raw_materials_ordered) == (1, 10000)
        assert found.quality_budget == plan.quality_budget
        real = Simulation(random_seed=game.seed).process_week(plant.company, plan)
        differs |= real.weekly_report.production != after.production
    assert differs


def test_one_full_product_does_not_fill_the_truck_for_another() -> None:
    company = Company.at_opening_week(1)
    company.inventory.products.x.beginning = 1_000_000
    for order in company.demand.forecasts:
        order.estimated_demand, order.carryover = 300, 100
    for product in (company.inventory.products.y, company.inventory.products.z):
        product.beginning = 0
    plan = a_plan(2)
    for row in plan.machine_decisions:
        row.scheduled_hours = 0

    assert forecast_week(company, plan, 1).truck_fill == pytest.approx(100 / 3)


def test_the_heads_up_names_the_machine_and_what_it_runs_out_of() -> None:
    company = company_with_raw_materials(0)
    company.current_week = 2
    company.inventory.parts.x_prime.beginning = 1_000_000
    company.inventory.parts.y_prime.beginning = 1_000_000
    plan = a_plan(2, part_orders=PartOrders())
    for machine, kind in enumerate([1, 1, 1, 1, 1, 2, 3, 3, 3]):
        plan.machine_decisions[machine].part_type = kind
    plan.machine_decisions[1].scheduled_hours = 0

    recipes = get_default_config().production.bom
    short = [
        number
        for number, product in enumerate(["X", "Y", "Z", "Z", "Z"], start=1)
        if "Z'" in recipes[product]
    ]
    assert short and len(short) < 5
    assert forecast_week(company, plan, 1).heads_up == [
        *(f"Parts {number} runs out of raw materials" for number in (1, 3, 4)),
        *(f"Assembly {number} runs out of Z' parts" for number in short),
    ]
    company.inventory.raw_materials.beginning = 1_000_000
    company.inventory.parts.z_prime.beginning = 1_000_000
    assert forecast_week(company, plan, 1).heads_up == []


def test_only_a_sent_plan_has_a_forecast(db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    assert forecast(plant) is None
    save_work(db, plant, 2, {"quality_budget": "1"})
    assert forecast(plant) is None
    run_week(db, game, 2, choose_for_missing(game, FillIn.IDLE))
    assert forecast(plant).hours == 0
