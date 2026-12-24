import json
from functools import cache
from pathlib import Path
from typing import Any

from prosim.config.schema import SimulationConfig
from prosim.models.inventory import (
    AllPartsInventory,
    AllProductsInventory,
    Inventory,
    PartsInventory,
    ProductsInventory,
    RawMaterialsInventory,
)
from prosim.models.machines import MachineFloor
from prosim.models.operators import Workforce
from prosim.models.orders import (
    DemandForecast,
    DemandSchedule,
    Order,
    OrderBook,
    OrderType,
)
from prosim.models.report import (
    InventoryReport,
    PartsReport,
    ProductionReport,
    ProductsReport,
    WeeklyReport,
)

OPENING_WEEK_FILE = Path(__file__).parent.parent / "config" / "opening_week.json"


@cache
def _opening_week() -> dict[str, Any]:
    week: dict[str, Any] = json.loads(OPENING_WEEK_FILE.read_text(encoding="utf-8"))
    return week


def trained_in_opening_week() -> frozenset[int]:
    return frozenset(_opening_week()["trained_workers"])


def opening_state(company_id: int, rules: SimulationConfig) -> dict[str, Any]:
    week = _opening_week()
    report = WeeklyReport.model_validate({**week["report"], "company_id": company_id})
    first_week = report.week + 1
    return {
        "current_week": first_week,
        "inventory": _closing_stock(report.inventory),
        "machines": _machines_after(report.production),
        "workforce": _workforce_after_training(trained_in_opening_week()),
        "orders": _orders_still_to_come(report),
        "demand": _demand_due(report, rules.next_shipping_week(first_week)),
        "reports": [report],
        "total_costs": report.cumulative_costs.total_costs,
    }


def _closing_stock(inventory: InventoryReport) -> Inventory:
    def part(line: PartsReport) -> PartsInventory:
        return PartsInventory(part_type=line.part_type, beginning=line.ending_inventory)

    def product(line: ProductsReport) -> ProductsInventory:
        return ProductsInventory(
            product_type=line.product_type, beginning=line.ending_inventory
        )

    return Inventory(
        raw_materials=RawMaterialsInventory(
            beginning=inventory.raw_materials.ending_inventory
        ),
        parts=AllPartsInventory(
            x_prime=part(inventory.parts_x),
            y_prime=part(inventory.parts_y),
            z_prime=part(inventory.parts_z),
        ),
        products=AllProductsInventory(
            x=product(inventory.products_x),
            y=product(inventory.products_y),
            z=product(inventory.products_z),
        ),
    )


def _machines_after(production: ProductionReport) -> MachineFloor:
    floor = MachineFloor.create_default()
    for line in production.parts_department + production.assembly_department:
        machine = floor.machines[line.machine_id]
        floor = floor.update_machine(
            machine.model_copy(update={"last_part_type": line.part_type})
        )
    return floor


def _workforce_after_training(trained_workers: frozenset[int]) -> Workforce:
    workforce = Workforce.create_initial()
    for number in trained_workers:
        workforce = workforce.with_operator(workforce.operators[number].train())
    return workforce


def _orders_still_to_come(report: WeeklyReport) -> OrderBook:
    order_types = {order_type.label: order_type for order_type in OrderType}
    return OrderBook(
        orders=[
            Order(
                order_type=order_types[order.order_type],
                amount=order.amount,
                week_placed=report.week,
                week_due=order.week_due,
            )
            for order in report.pending_orders
        ]
    )


def _demand_due(report: WeeklyReport, shipping_week: int) -> DemandSchedule:
    return DemandSchedule(
        forecasts=[
            DemandForecast(
                product_type=line.product_type,
                shipping_week=shipping_week,
                estimated_demand=line.estimated_demand,
                carryover=line.carryover,
            )
            for line in (report.demand_x, report.demand_y, report.demand_z)
        ]
    )
