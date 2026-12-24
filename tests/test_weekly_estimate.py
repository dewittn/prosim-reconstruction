import io
from statistics import fmean, pstdev

import pytest

from prosim.config.schema import get_default_config
from prosim.engine.demand import DemandManager
from prosim.engine.simulation import Simulation
from prosim.io.rept_parser import write_rept_human_readable
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision
from prosim.models.report import WeeklyReport

SEED = 5
BASE = {"X": 8467.0, "Y": 6973.0, "Z": 5475.0}


def with_products(company: Company, units: float) -> Company:
    products = company.inventory.products
    stock = {
        name: getattr(products, name).model_copy(update={"beginning": units})
        for name in ("x", "y", "z")
    }
    inventory = company.inventory.model_copy(
        update={"products": products.model_copy(update=stock)}
    )
    return company.model_copy(update={"inventory": inventory})


def play_week(company: Company, hours: float = 0.0) -> Company:
    decisions = Decisions(
        week=company.current_week,
        company_id=company.company_id,
        quality_budget=750.0,
        maintenance_budget=500.0,
        machine_decisions=[
            MachineDecision(operator_id=n, part_type=n % 3 + 1, scheduled_hours=hours)
            for n in range(1, 10)
        ],
    )
    return Simulation(random_seed=SEED).process_week(company, decisions).updated_company


def play(company: Company, weeks: int, hours: float = 0.0) -> Company:
    for _ in range(weeks):
        company = play_week(company, hours)
    return company


def printed(report: WeeklyReport) -> dict[str, float]:
    return {product: report.get_demand(product).estimated_demand for product in "XYZ"}


def real_orders(week: int) -> dict[str, float]:
    manager = DemandManager(random_seed=SEED)
    return {product: manager.real_order(product, week) for product in "XYZ"}


def numbers_in(saved: object) -> set[float]:
    if isinstance(saved, dict):
        return set().union(*(numbers_in(value) for value in saved.values()))
    if isinstance(saved, list):
        return set().union(*(numbers_in(value) for value in saved))
    return {float(saved)} if isinstance(saved, int | float) else set()


def test_the_estimate_changes_every_week_until_the_truck_leaves() -> None:
    reports = play(Company.at_opening_week(company_id=1), weeks=7).reports
    by_week = {report.week: printed(report) for report in reports}

    assert by_week[1] == BASE
    assert by_week[4] == real_orders(4)
    assert by_week[8] == real_orders(8)
    for weeks in ([1, 2, 3, 4], [5, 6, 7, 8]):
        for product in "XYZ":
            assert len({by_week[week][product] for week in weeks}) == 4


def test_a_saved_company_holds_the_estimate_on_its_report() -> None:
    company = Company.at_opening_week(company_id=1)
    for _ in range(2):
        company = play_week(company)
        assert printed(company.latest_report) == {
            forecast.product_type: forecast.estimated_demand
            for forecast in company.demand.forecasts
        }


@pytest.mark.parametrize(
    ("weeks_out", "spread"), [(6, 300), (4, 300), (3, 300), (2, 200), (1, 100)]
)
def test_the_estimate_closes_in_on_the_real_order(weeks_out, spread) -> None:
    errors = [
        manager.estimate(product, 12, 12 - weeks_out) - manager.real_order(product, 12)
        for manager in (DemandManager(random_seed=seed) for seed in range(1000))
        for product in "XYZ"
    ]

    assert pstdev(errors) == pytest.approx(spread, rel=0.05)
    assert fmean(errors) == pytest.approx(0, abs=spread * 0.07)


def test_real_orders_spread_around_the_base_demand() -> None:
    differences = [
        DemandManager(random_seed=seed).real_order(product, 4) - BASE[product]
        for seed in range(1000)
        for product in "XYZ"
    ]

    assert pstdev(differences) == pytest.approx(300, rel=0.05)
    assert fmean(differences) == pytest.approx(0, abs=21)


def test_orders_and_estimates_are_whole_and_never_negative() -> None:
    config = get_default_config().merge({"demand": {"order_std_dev": 20_000}})
    managers = [DemandManager(config, random_seed=seed) for seed in range(100)]
    orders = [manager.real_order("X", 8) for manager in managers]
    estimates = [manager.estimate("X", 8, 6) for manager in managers]

    assert min(orders) == min(estimates) == 0
    assert all(units.is_integer() for units in orders + estimates)


def test_every_company_sees_the_same_estimates_and_orders() -> None:
    idle = play(Company.at_opening_week(company_id=1), weeks=11)
    busy = play(Company.at_opening_week(company_id=2), weeks=11, hours=40.0)

    assert [printed(r) for r in idle.reports] == [printed(r) for r in busy.reports]


def test_the_truck_takes_the_real_order() -> None:
    company = play(Company.at_opening_week(company_id=1), weeks=2)
    report = play_week(with_products(company, 50_000)).latest_report

    assert {
        product: report.inventory.get_products(product).demand_this_week
        for product in "XYZ"
    } == real_orders(4)


def test_what_is_short_of_the_real_order_is_late_and_is_not_redrawn() -> None:
    company = play(Company.at_opening_week(company_id=1), weeks=2)
    company = play_week(with_products(company, 1_000))
    late = {product: units - 1_000 for product, units in real_orders(4).items()}

    for _ in range(4):
        assert {
            product: company.demand.get_forecast(product, 8).carryover
            for product in "XYZ"
        } == late
        company = play_week(company)


def test_the_real_order_is_hidden_until_the_truck_leaves() -> None:
    company = Company.at_opening_week(company_id=1)
    while company.current_week <= 12:
        company = play_week(company)
        week = company.current_week - 1
        seen = numbers_in(company.model_dump(mode="json"))
        text = io.StringIO()
        write_rept_human_readable(company.latest_report, text)
        for truck in (4, 8, 12, 16):
            for units in real_orders(truck).values():
                assert (units in seen) == (truck <= week)
                assert (f"{units:.0f}." in text.getvalue().split()) == (truck == week)
