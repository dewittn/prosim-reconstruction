import pytest

from prosim.config.defaults import BOM
from prosim.config.schema import RivalStyle, get_default_config
from prosim.engine.ai_player import create_ai_player, parts_needed
from prosim.engine.simulation import Simulation
from prosim.engine.validation import validate_decisions
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.orders import DemandSchedule, OrderBook, OrderType

STYLES = ["conservative", "balanced", "aggressive"]
LAST_WEEK = 16


def plan(
    style: str, company: Company, config=None, last_week: int = LAST_WEEK
) -> Decisions:
    rival = create_ai_player(style, company, last_week, config)
    return rival.generate_decisions(company.current_week)


def with_parts(company: Company, **on_hand: float) -> Company:
    parts = company.inventory.parts
    changed = {
        name: getattr(parts, name).model_copy(update={"beginning": units})
        for name, units in on_hand.items()
    }
    return company.model_copy(
        update={
            "inventory": company.inventory.model_copy(
                update={"parts": parts.model_copy(update=changed)}
            )
        }
    )


def with_products(company: Company, on_hand: float) -> Company:
    products = company.inventory.products
    changed = {
        name: getattr(products, name).model_copy(update={"beginning": on_hand})
        for name in ("x", "y", "z")
    }
    return company.model_copy(
        update={
            "inventory": company.inventory.model_copy(
                update={"products": products.model_copy(update=changed)}
            )
        }
    )


def with_raw_materials(company: Company, on_hand: float) -> Company:
    raw_materials = company.inventory.raw_materials.model_copy(
        update={"beginning": on_hand}
    )
    return company.model_copy(
        update={
            "inventory": company.inventory.model_copy(
                update={"raw_materials": raw_materials}
            )
        }
    )


def with_late_products(company: Company, late: float) -> Company:
    forecasts = [
        forecast.model_copy(update={"carryover": late})
        for forecast in company.demand.forecasts
    ]
    demand: DemandSchedule = company.demand.model_copy(update={"forecasts": forecasts})
    return company.model_copy(update={"demand": demand})


def well_stocked_company() -> Company:
    return with_parts(
        Company.at_opening_week(company_id=1),
        x_prime=50_000,
        y_prime=50_000,
        z_prime=50_000,
    )


def assembly_hours(decisions: Decisions) -> list[float]:
    return [row.scheduled_hours for row in decisions.assembly_department_decisions]


@pytest.mark.parametrize(
    ("products", "in_stock", "needed"),
    [
        ({"Z": 100}, {}, {"X'": 100, "Y'": 100, "Z'": 100}),
        ({"Z": 100}, {"X'": 30, "Y'": 250}, {"X'": 70, "Y'": 0, "Z'": 100}),
        ({"X": 10, "Y": 20, "Z": 40}, {}, {"X'": 70, "Y'": 60, "Z'": 40}),
    ],
)
def test_parts_needed(products, in_stock, needed) -> None:
    assert parts_needed(products, in_stock, BOM) == needed


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("style", STYLES)
def test_a_rival_plays_the_whole_game(style, seed) -> None:
    simulation = Simulation(random_seed=seed)
    company = Company.at_opening_week(company_id=1)

    while company.current_week <= LAST_WEEK:
        decisions = plan(style, company)
        assert validate_decisions(decisions, company).errors == []
        company = simulation.process_week(company, decisions).updated_company

    score = company.latest_report.cumulative_performance.percent_efficiency
    assert score > 45


@pytest.mark.parametrize("last_week", [9, LAST_WEEK])
@pytest.mark.parametrize("style", STYLES)
def test_no_order_is_due_after_the_last_week(style, last_week) -> None:
    simulation = Simulation(random_seed=1)
    company = Company.at_opening_week(company_id=1)
    due = set()

    while company.current_week <= last_week:
        decisions = plan(style, company, last_week=last_week)
        company = simulation.process_week(company, decisions).updated_company
        due |= {order.week_due for order in company.orders.orders}

    assert max(due) <= last_week


@pytest.mark.parametrize(
    ("last_week", "ordered"),
    [
        (2, {"regular": False, "rush": False, "parts": False}),
        (3, {"regular": False, "rush": True, "parts": True}),
        (4, {"regular": False, "rush": True, "parts": True}),
        (5, {"regular": True, "rush": True, "parts": True}),
    ],
)
def test_a_rival_orders_only_what_can_arrive_in_time(last_week, ordered) -> None:
    company = Company.at_opening_week(company_id=1).model_copy(
        update={"orders": OrderBook()}
    )
    decisions = plan("aggressive", company, last_week=last_week)

    assert {
        "regular": decisions.raw_materials_regular > 0,
        "rush": decisions.raw_materials_expedited > 0,
        "parts": decisions.total_parts_ordered > 0,
    } == ordered


def test_a_regular_order_covers_only_the_weeks_that_are_left() -> None:
    company = Company.at_opening_week(company_id=1)
    orders = [
        plan("aggressive", company, last_week=last_week).raw_materials_regular
        for last_week in (5, 6, 7, 8)
    ]

    assert orders[0] < orders[1] < orders[2] == orders[3]


def test_a_rival_takes_finished_stock_off_its_plan() -> None:
    company = well_stocked_company()
    some = assembly_hours(plan("aggressive", with_products(company, 3_000)))
    plenty = assembly_hours(plan("aggressive", with_products(company, 50_000)))

    assert sum(plenty) < sum(some) < sum(assembly_hours(plan("aggressive", company)))


def test_a_rival_runs_every_machine_at_least_20_hours() -> None:
    decisions = plan("aggressive", with_products(well_stocked_company(), 50_000))

    assert [row.scheduled_hours for row in decisions.machine_decisions] == [20.0] * 9


def test_a_rival_plans_for_the_products_it_owes() -> None:
    company = with_products(well_stocked_company(), 10_000)
    owing = with_late_products(company, 8_000)

    assert assembly_hours(plan("aggressive", company)) == [20.0] * 5
    assert sum(assembly_hours(plan("aggressive", owing))) > 100


@pytest.mark.parametrize("frequency", [3, 6])
def test_rivals_plan_for_the_truck_the_engine_sends(frequency) -> None:
    config = get_default_config().merge(
        {"simulation": {"shipping_frequency": frequency}}
    )
    company = Company.at_opening_week(company_id=1, config=config)
    simulation = Simulation(config, random_seed=1)
    trucks = []

    while company.current_week <= 2 * frequency:
        week = company.current_week
        supplied = with_parts(
            company, x_prime=500_000, y_prime=500_000, z_prime=500_000
        )
        stocked = with_products(supplied, 50_000)
        owing = with_late_products(stocked, 100_000)
        assert assembly_hours(plan("aggressive", stocked, config)) == [20.0] * 5
        assert sum(assembly_hours(plan("aggressive", owing, config))) > 100

        result = simulation.process_week(company, plan("aggressive", company, config))
        company = result.updated_company
        if result.fulfillment_result:
            trucks.append(week)
            assert sum(result.fulfillment_result.units_shipped.values()) > 0

    assert trucks == [frequency, 2 * frequency]


def test_a_rival_adds_the_hours_a_changeover_takes() -> None:
    company = with_products(well_stocked_company(), 2_000)
    longer = get_default_config().merge(
        {"production": {"setup_hours": {"X": 7.0, "Y": 8.0, "Z": 9.0}}}
    )
    floor = company.machines
    for machine in floor.assembly_machines:
        floor = floor.update_machine(machine.model_copy(update={"last_part_type": "X"}))
    company = company.model_copy(update={"machines": floor})

    usual = plan("aggressive", company).assembly_department_decisions
    slower = plan("aggressive", company, longer).assembly_department_decisions

    extra_hours = [
        later.scheduled_hours - row.scheduled_hours
        for row, later in zip(usual, slower, strict=True)
    ]
    assert extra_hours == [0.0 if row.part_type == 1 else 5.0 for row in usual]


def test_a_rival_counts_on_only_part_of_the_new_parts() -> None:
    company = with_raw_materials(
        with_parts(
            Company.at_opening_week(company_id=1), x_prime=0, y_prime=0, z_prime=0
        ).model_copy(update={"orders": OrderBook()}),
        50_000,
    )
    hours = {
        share: sum(
            assembly_hours(
                plan(
                    "aggressive",
                    company,
                    get_default_config().merge(
                        {"production": {"share_of_new_parts_usable": share}}
                    ),
                )
            )
        )
        for share in (0.0, 0.8, 1.0)
    }

    assert hours[0.0] == 100.0
    assert hours[0.0] < hours[0.8] < hours[1.0]


@pytest.mark.parametrize("style", STYLES)
def test_a_rival_plans_only_from_what_its_reports_show(style) -> None:
    company = Company.at_opening_week(company_id=1)
    strangers = {
        number: worker.model_copy(
            update={"quality_tier": 0, "training_level": 0, "proficiency": 0.5}
        )
        for number, worker in company.workforce.operators.items()
    }
    disguised = company.model_copy(
        update={
            "workforce": company.workforce.model_copy(update={"operators": strangers})
        }
    )

    assert plan(style, disguised) == plan(style, company)


def test_a_rival_can_put_any_worker_on_any_machine() -> None:
    decisions = plan("balanced", Company.at_opening_week(company_id=1))
    workers = [row.operator_id for row in decisions.machine_decisions]

    assert sorted(workers) == list(range(1, 10))
    assert workers != list(range(1, 10))


def test_a_rival_replaces_workers_who_have_left() -> None:
    company = Company.at_opening_week(company_id=1)
    workforce = company.workforce.terminate_operator(4).terminate_operator(8)
    company = company.model_copy(update={"workforce": workforce})

    workers = {row.operator_id for row in plan("balanced", company).machine_decisions}

    assert workers == {1, 2, 3, 5, 6, 7, 9, 10, 11}


def test_a_rival_leaves_a_machine_empty_when_nobody_can_be_hired() -> None:
    company = Company.at_opening_week(company_id=1)
    workforce = company.workforce.terminate_operator(4)
    workforce = workforce.model_copy(
        update={"let_go": [*workforce.let_go, *range(10, 29)]}
    )
    company = company.model_copy(update={"workforce": workforce})

    workers = [row.operator_id for row in plan("balanced", company).machine_decisions]

    assert len(workers) == 9
    assert workers.count(0) == 1


def test_a_rival_counts_material_on_the_way() -> None:
    company = Company.at_opening_week(company_id=1)
    orders, _ = company.orders.place_order(
        OrderType.RAW_MATERIALS_REGULAR, 200_000, company.current_week
    )
    supplied = company.model_copy(update={"orders": orders})

    assert plan("balanced", company).raw_materials_regular > 0
    assert plan("balanced", supplied).raw_materials_regular == 0


def test_a_rival_buys_only_the_parts_it_lacks() -> None:
    company = Company.at_opening_week(company_id=1)
    stocked = with_parts(company, x_prime=50_000, y_prime=50_000, z_prime=50_000)

    assert plan("balanced", company).total_parts_ordered > 0
    assert plan("balanced", stocked).total_parts_ordered == 0


def test_a_rival_plans_with_the_recipe_in_the_settings() -> None:
    company = with_parts(
        Company.at_opening_week(company_id=1), x_prime=50_000, y_prime=50_000
    )
    config = get_default_config().merge(
        {"production": {"bom": {"Z": {"X'": 1, "Y'": 1, "Z'": 3}}}}
    )

    assert (
        plan("balanced", company, config).part_orders.z_prime
        > plan("balanced", company).part_orders.z_prime
    )


@pytest.mark.parametrize("style", STYLES)
def test_a_rival_follows_its_style(style) -> None:
    company = Company.at_opening_week(company_id=1)
    settings: RivalStyle = get_default_config().rivals[style]
    decisions = plan(style, company)

    assert decisions.quality_budget == settings.quality_budget
    assert decisions.maintenance_budget == settings.maintenance_budget
    assert len(decisions.operators_training) == settings.trainees_per_week
    assert (
        max(row.scheduled_hours for row in decisions.machine_decisions)
        == settings.most_hours
    )


def test_training_ends_after_the_last_training_week() -> None:
    company = Company.at_opening_week(company_id=1)
    last_week = get_default_config().rivals["balanced"].last_training_week
    rival = create_ai_player("balanced", company, LAST_WEEK)

    assert rival.generate_decisions(last_week).operators_training
    assert not rival.generate_decisions(last_week + 1).operators_training


def test_an_unknown_style_is_refused() -> None:
    with pytest.raises(ValueError, match="Unknown strategy"):
        create_ai_player("reckless", Company.at_opening_week(company_id=1), LAST_WEEK)
