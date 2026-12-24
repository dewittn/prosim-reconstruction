import io
from pathlib import Path

import pytest

from prosim.config.defaults import STANDARD_COSTS
from prosim.config.schema import get_default_config
from prosim.engine.demand import DemandManager
from prosim.engine.scoring import rank_companies, score_since_week_1, score_week
from prosim.engine.simulation import Simulation
from prosim.io.rept_parser import (
    parse_rept,
    write_rept,
    write_rept_human_readable,
)
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision
from prosim.models.inventory import AllProductsInventory, ProductsInventory
from prosim.models.machines import product_for
from prosim.models.report import PerformanceMetrics, WeeklyReport

SEED = 1
ARCHIVE_DATA = Path(__file__).parent.parent / "archive" / "data"
WEEK_1 = score_week(STANDARD_COSTS, {"X": 1407, "Y": 927, "Z": 1247}, 44693.0)


def test_week_1_of_the_original() -> None:
    assert WEEK_1.percent_efficiency == pytest.approx(64.7, abs=0.05)
    assert WEEK_1.variance_per_unit == pytest.approx(-4.4, abs=0.05)


@pytest.mark.parametrize("company", [12, 13, 14])
def test_the_week_2_reports(company) -> None:
    report = parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT")
    made = {
        product: report.inventory.get_products(product).production_this_week
        for product in "XYZ"
    }
    week = score_week(
        STANDARD_COSTS, made, report.weekly_performance.total_actual_costs
    )
    for ours, printed in (
        (week, report.weekly_performance),
        (score_since_week_1(WEEK_1, week), report.cumulative_performance),
    ):
        assert ours.percent_efficiency == pytest.approx(
            printed.percent_efficiency, abs=0.05
        )
        assert ours.variance_per_unit == pytest.approx(
            printed.variance_per_unit, abs=0.0051
        )


def test_since_week_1_is_total_over_total() -> None:
    first = PerformanceMetrics(total_standard_costs=28909, total_actual_costs=44693)
    second = PerformanceMetrics(total_standard_costs=24395, total_actual_costs=44938)

    assert score_since_week_1(first, second).percent_efficiency == pytest.approx(
        59.5, abs=0.05
    )


def test_no_finished_products() -> None:
    score = score_week(STANDARD_COSTS, {}, 20000.0)

    assert (score.percent_efficiency, score.variance_per_unit) == (0.0, 0.0)


def with_score(company_id: int, efficiency: float) -> Company:
    report = WeeklyReport(
        week=2,
        company_id=company_id,
        weekly_performance=PerformanceMetrics(percent_efficiency=100 - efficiency),
        cumulative_performance=PerformanceMetrics(percent_efficiency=efficiency),
    )
    return Company(company_id=company_id).add_report(report)


def test_ranked_by_efficiency_since_week_1() -> None:
    companies = [with_score(1, 55.0), with_score(2, 61.0), with_score(3, 58.0)]

    assert [c.company_id for c in rank_companies(companies)] == [2, 3, 1]


def test_ties_go_to_the_lowest_company_number() -> None:
    companies = [with_score(number, 55.0) for number in (3, 1, 2)]

    assert [c.company_id for c in rank_companies(companies)] == [1, 2, 3]


def test_part_of_one_product_has_no_variance() -> None:
    assert score_week(STANDARD_COSTS, {"X": 0.4}, 20000.0).variance_per_unit == 0.0


def test_a_plant_that_runs_out_makes_nothing_at_all() -> None:
    company = Company.at_opening_week(company_id=1)
    simulation = Simulation(random_seed=1)
    week_1_machines = [
        MachineDecision(
            operator_id=line.operator_id,
            part_type="XYZ".index(product_for(line.part_type)) + 1,
            scheduled_hours=line.scheduled_hours,
        )
        for line in company.reports[0].production.all_machines
    ]
    reports = {}
    for week in range(2, 9):
        decisions = Decisions(
            week=week,
            company_id=1,
            quality_budget=750.0,
            maintenance_budget=500.0,
            machine_decisions=week_1_machines,
        )
        result = simulation.process_week(company, decisions)
        company = result.updated_company
        reports[week] = result.weekly_report

    assert reports[3].inventory.raw_materials.used_in_production > 0
    assert reports[3].inventory.raw_materials.ending_inventory == 0.0
    assert reports[5].weekly_performance.finished_products > 0
    assert reports[5].inventory.parts_x.ending_inventory == 0.0
    for week in (6, 7, 8):
        machines = reports[week].production.all_machines
        assert [m.productive_hours for m in machines] == [0.0] * 9
        assert reports[week].weekly_performance.finished_products == 0.0
        assert reports[week].weekly_performance.variance_per_unit == 0.0


def ship(company: Company, products: float) -> tuple[Company, WeeklyReport]:
    stock = AllProductsInventory(
        **{
            product.lower(): ProductsInventory(product_type=product, beginning=products)
            for product in "XYZ"
        }
    )
    inventory = company.inventory.model_copy(update={"products": stock})
    idle_plan = Decisions(
        week=company.current_week,
        company_id=company.company_id,
        quality_budget=0.0,
        maintenance_budget=0.0,
        machine_decisions=[
            MachineDecision(operator_id=number, part_type=1, scheduled_hours=0.0)
            for number in range(1, 10)
        ],
    )
    result = Simulation(random_seed=SEED).process_week(
        company.model_copy(update={"inventory": inventory}), idle_plan
    )
    return result.updated_company, result.weekly_report


def real_orders(week: int) -> dict[str, float]:
    manager = DemandManager(random_seed=SEED)
    return {product: manager.real_order(product, week) for product in "XYZ"}


def test_on_time_counts_each_unit_ordered_once() -> None:
    company = Company.at_opening_week(company_id=1)
    company, week_2 = ship(company, 0.0)
    company, week_3 = ship(company, 0.0)
    company, week_4 = ship(company, 3000.0)
    for _ in range(3):
        company, _ = ship(company, 0.0)
    company, week_8 = ship(company, 7000.0)

    assert week_2.cumulative_performance.on_time_delivery is None
    assert week_3.cumulative_performance.on_time_delivery is None

    first_orders = real_orders(week=4)
    first_order = sum(first_orders.values())
    assert week_4.weekly_performance.on_time_delivery == pytest.approx(
        9000 / first_order * 100
    )
    assert week_4.cumulative_performance.on_time_delivery == pytest.approx(
        9000 / first_order * 100
    )

    late = {product: units - 3000 for product, units in first_orders.items()}
    on_time = sum(7000 - units for units in late.values())
    second_order = sum(week_8.get_demand(p).estimated_demand for p in "XYZ")
    assert [week_8.get_demand(p).carryover for p in "XYZ"] == list(late.values())
    assert week_8.weekly_performance.on_time_delivery == pytest.approx(
        on_time / second_order * 100
    )
    assert week_8.cumulative_performance.on_time_delivery == pytest.approx(
        (9000 + on_time) / (first_order + second_order) * 100
    )


def test_late_products_are_charged_for_each_unit_short() -> None:
    company = Company.at_opening_week(company_id=1)
    ordered = real_orders(week=4)
    prices = get_default_config().costs.late_products
    reports = []
    for _ in range(3):
        company, report = ship(company, 0.0)
        reports.append(report.weekly_costs)

    for product in "XYZ":
        assert [
            costs.get_product_costs(product).demand_penalty for costs in reports
        ] == pytest.approx([0.0, 0.0, ordered[product] * prices[product]])
        assert reports[2].get_product_costs(product).demand_penalty > 0


def test_what_ships_late_is_what_was_ordered_less_what_shipped() -> None:
    company = Company.at_opening_week(company_id=1)
    for _ in range(6):
        company, _ = ship(company, 0.0)
    company, week_8 = ship(company, 9000.0)

    for product in "XYZ":
        demand = week_8.get_demand(product)
        shipped = week_8.inventory.get_products(product).demand_this_week
        next_month = company.demand.get_forecast(product, 12)
        assert next_month.carryover == pytest.approx(demand.total_demand - shipped)


def test_nothing_on_time_prints_as_zero_not_na() -> None:
    company = Company.at_opening_week(company_id=1)
    for _ in range(3):
        company, week_4 = ship(company, 0.0)
    human, machine = io.StringIO(), io.StringIO()
    write_rept_human_readable(week_4, human)
    write_rept(week_4, machine)

    measures = human.getvalue().split("[Performance Measures]")[1]
    figures = [line.split() for line in measures.splitlines() if "." in line]
    assert [row[-1] for row in figures if len(row) == 5] == ["0.0", "0.0"]
    assert [line.split()[-1] for line in machine.getvalue().splitlines()[-2:]] == [
        "0.0",
        "0.0",
    ]
