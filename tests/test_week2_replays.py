from pathlib import Path

import pytest

from prosim.config.defaults import WORKERS, WorkerProfile, get_operator_efficiency
from prosim.config.schema import EquipmentConfig, MachineRepairConfig, ProsimConfig
from prosim.engine.simulation import Simulation
from prosim.io.decs_parser import parse_decs
from prosim.io.rept_parser import parse_rept
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.machines import product_for
from prosim.models.report import CostReport, WeeklyReport

ARCHIVE_DATA = Path(__file__).parent.parent / "archive" / "data"
RATES = {"X'": 60, "Y'": 50, "Z'": 40, "X": 40, "Y": 30, "Z": 20}
PART_CODES = {"X": 1, "Y": 2, "Z": 3}
ORDERS_AND_BUDGETS = {
    12: {
        "raw_materials_expedited": 10000.0,
        "raw_materials_regular": 30000.0,
        "part_orders": PartOrders(x_prime=500.0, y_prime=600.0),
        "quality_budget": 1000.0,
        "maintenance_budget": 500.0,
    },
    13: {
        "raw_materials_regular": 15000.0,
        "quality_budget": 850.0,
        "maintenance_budget": 550.0,
    },
}
PRODUCT_LINES = [
    "labor",
    "machine_setup",
    "machine_repair",
    "purchased_parts",
    "equipment_usage",
    "parts_carrying",
    "products_carrying",
    "demand_penalty",
]


def read_decisions(company: int, report: WeeklyReport) -> Decisions:
    if company == 14:
        return parse_decs(ARCHIVE_DATA / "DECS14.DAT")
    return Decisions(
        week=2,
        company_id=company,
        machine_decisions=[
            MachineDecision(
                operator_id=line.operator_id,
                part_type=PART_CODES[product_for(line.part_type)],
                scheduled_hours=line.scheduled_hours,
                send_for_training=line.scheduled_hours > 0,
            )
            for line in report.production.all_machines
        ],
        **ORDERS_AND_BUDGETS[company],
    )


def set_paces_from(report: WeeklyReport, monkeypatch: pytest.MonkeyPatch) -> None:
    opening_workers = Company.at_opening_week(company_id=1).workforce.operators
    for line in report.production.all_machines:
        number = line.operator_id
        if not number:
            continue
        profile = WORKERS[number]
        hired_now = number not in opening_workers
        level = (
            profile.starting_level
            if hired_now
            else opening_workers[number].training_level
        )
        pace = line.gross_production / (line.productive_hours * RATES[line.part_type])
        proficiency = pace / get_operator_efficiency(profile.quality_tier, level)
        monkeypatch.setitem(
            WORKERS,
            number,
            WorkerProfile(profile.quality_tier, profile.starting_level, proficiency),
        )


def reject_rate_in(report: WeeklyReport) -> float:
    machines = report.production.all_machines
    return sum(m.rejects for m in machines) / sum(m.gross_production for m in machines)


@pytest.fixture(params=[12, 13, 14])
def replay(request, monkeypatch) -> tuple[WeeklyReport, WeeklyReport]:
    number = request.param
    printed = parse_rept(ARCHIVE_DATA / f"REPT{number}.DAT")
    set_paces_from(printed, monkeypatch)
    never = MachineRepairConfig(probability_per_machine_per_week=0.0)
    simulation = Simulation(
        ProsimConfig(equipment=EquipmentConfig(repair=never)),
        random_seed=1,
        reject_rate_for=lambda budget: reject_rate_in(printed),
    )
    company = Company.at_opening_week(company_id=number)
    result = simulation.process_week(company, read_decisions(number, printed))
    return result.weekly_report, printed


def assert_same_costs(ours: CostReport, printed: CostReport) -> None:
    for product in "XYZ":
        our_costs = ours.get_product_costs(product)
        printed_costs = printed.get_product_costs(product)
        for line in PRODUCT_LINES:
            assert getattr(our_costs, line) == pytest.approx(
                getattr(printed_costs, line), abs=1.0
            ), (product, line)
        assert our_costs.raw_materials == pytest.approx(
            printed_costs.raw_materials, rel=0.005
        )
    assert ours.overhead.model_dump() == pytest.approx(
        printed.overhead.model_dump(), abs=1.0
    )


def test_every_cost_line(replay) -> None:
    ours, printed = replay
    assert_same_costs(ours.weekly_costs, printed.weekly_costs)


def test_every_running_cost_line(replay) -> None:
    ours, printed = replay
    assert_same_costs(ours.cumulative_costs, printed.cumulative_costs)


def test_machines(replay) -> None:
    ours, printed = replay
    for our_line, line in zip(
        ours.production.all_machines, printed.production.all_machines, strict=True
    ):
        assert our_line.operator_id == line.operator_id
        assert our_line.part_type == line.part_type
        assert our_line.scheduled_hours == line.scheduled_hours
        assert our_line.productive_hours == pytest.approx(
            line.productive_hours, abs=0.1
        )


def test_stock(replay) -> None:
    ours, printed = replay
    parts_used_within = 1.5 if printed.company_id == 13 else 1.0
    raw_materials_within = 5.0 if printed.company_id == 13 else 2.0
    for product in "XYZ":
        our_part = ours.inventory.get_parts(f"{product}'")
        part = printed.inventory.get_parts(f"{product}'")
        assert our_part.beginning_inventory == part.beginning_inventory
        assert our_part.orders_received == part.orders_received
        assert our_part.used_in_production == pytest.approx(
            part.used_in_production, abs=parts_used_within
        )
        assert our_part.ending_inventory == pytest.approx(
            part.ending_inventory, abs=2.0
        )
        assert ours.inventory.get_products(product).ending_inventory == pytest.approx(
            printed.inventory.get_products(product).ending_inventory, abs=2.0
        )
    our_raw = ours.inventory.raw_materials
    raw = printed.inventory.raw_materials
    assert our_raw.orders_received == raw.orders_received
    assert our_raw.ending_inventory == pytest.approx(
        raw.ending_inventory, abs=raw_materials_within
    )


@pytest.mark.parametrize("period", ["weekly_performance", "cumulative_performance"])
def test_score(replay, period) -> None:
    ours, printed = (getattr(report, period) for report in replay)
    assert ours.percent_efficiency == pytest.approx(
        printed.percent_efficiency, abs=0.05
    )
    assert ours.variance_per_unit == pytest.approx(
        printed.variance_per_unit, abs=0.0051
    )
    assert ours.total_standard_costs == pytest.approx(
        printed.total_standard_costs, abs=6.0
    )
    assert ours.on_time_delivery is None


def test_orders_still_to_come(replay) -> None:
    ours, printed = replay

    def orders(report: WeeklyReport) -> list[tuple[str, int, float]]:
        return sorted(
            (order.order_type, order.week_due, order.amount)
            for order in report.pending_orders
        )

    assert orders(ours) == orders(printed)
