import json
from functools import cache
from pathlib import Path
from typing import Any

from prosim.config.schema import ProsimConfig, SimulationConfig
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.inventory import (
    AllPartsInventory,
    AllProductsInventory,
    Inventory,
    PartsInventory,
    ProductsInventory,
    RawMaterialsInventory,
)
from prosim.models.machines import CODES_BY_PRODUCT, MachineFloor, product_for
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
    MachineProduction,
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


def opening_report(company_id: int) -> WeeklyReport:
    week = _opening_week()
    return WeeklyReport.model_validate(
        {
            **week["report"],
            "company_id": company_id,
            "trained_workers": week["trained_workers"],
        }
    )


def opening_state(company_id: int, rules: SimulationConfig) -> dict[str, Any]:
    report = opening_report(company_id)
    first_week = report.week + 1
    return {
        "current_week": first_week,
        "inventory": _stock(report.inventory, "ending_inventory"),
        "machines": _machines_after(report.production),
        "workforce": _workforce_after_training(report.trained_workers),
        "orders": _orders_still_to_come(report),
        "demand": _demand_due(report, rules.next_shipping_week(first_week)),
        "reports": [report],
        "total_costs": report.cumulative_costs.total_costs,
    }


def state_before_opening_week(company_id: int, rules: ProsimConfig) -> dict[str, Any]:
    report = opening_report(company_id)
    earlier = [
        order
        for order in _orders_on_the_report(report)
        if not _was_placed_that_week(order, report, rules)
    ]
    return {
        "current_week": report.week,
        "inventory": _stock(report.inventory, "beginning_inventory"),
        "machines": _machines_before(report, rules),
        "workforce": Workforce(),
        "orders": OrderBook(orders=[*_arrivals(report), *earlier]),
        "demand": _demand_due(report, rules.simulation.next_shipping_week(report.week)),
    }


def opening_plan(report: WeeklyReport, rules: ProsimConfig) -> Decisions:
    budgets = report.weekly_costs.overhead
    ordered = dict.fromkeys(OrderType, 0.0)
    for order in _orders_on_the_report(report):
        if _was_placed_that_week(order, report, rules):
            ordered[order.order_type] += order.amount
    return Decisions(
        week=report.week,
        company_id=report.company_id,
        quality_budget=budgets.quality_planning,
        maintenance_budget=budgets.plant_maintenance,
        raw_materials_regular=ordered[OrderType.RAW_MATERIALS_REGULAR],
        raw_materials_expedited=ordered[OrderType.RAW_MATERIALS_EXPEDITED],
        part_orders=PartOrders(
            x_prime=ordered[OrderType.PARTS_X_PRIME],
            y_prime=ordered[OrderType.PARTS_Y_PRIME],
            z_prime=ordered[OrderType.PARTS_Z_PRIME],
        ),
        machine_decisions=[
            MachineDecision(
                operator_id=row.operator_id,
                send_for_training=row.operator_id in report.trained_workers,
                part_type=CODES_BY_PRODUCT[product_for(row.part_type)],
                scheduled_hours=row.scheduled_hours,
            )
            for row in sorted(
                report.production.all_machines, key=lambda row: row.machine_id
            )
        ],
    )


def _was_placed_that_week(
    order: Order, report: WeeklyReport, rules: ProsimConfig
) -> bool:
    wait = rules.logistics.lead_times[order.order_type.lead_time_name]
    return order.week_due - wait == report.week


def _arrivals(report: WeeklyReport) -> list[Order]:
    stock = report.inventory
    came_in = {
        OrderType.RAW_MATERIALS_REGULAR: stock.raw_materials.orders_received,
        OrderType.PARTS_X_PRIME: stock.parts_x.orders_received,
        OrderType.PARTS_Y_PRIME: stock.parts_y.orders_received,
        OrderType.PARTS_Z_PRIME: stock.parts_z.orders_received,
    }
    return [
        Order(
            order_type=order_type,
            amount=amount,
            week_placed=report.week,
            week_due=report.week,
        )
        for order_type, amount in came_in.items()
    ]


def _machines_before(report: WeeklyReport, rules: ProsimConfig) -> MachineFloor:
    floor = _machines_after(report.production)
    for row in report.production.all_machines:
        if _was_changed_over(row, report, rules):
            machine = floor.machines[row.machine_id]
            floor = floor.update_machine(
                machine.model_copy(update={"last_part_type": None})
            )
    return floor


def _was_changed_over(
    row: MachineProduction, report: WeeklyReport, rules: ProsimConfig
) -> bool:
    product = product_for(row.part_type)
    lost = rules.production.setup_hours[product]
    is_charged = report.weekly_costs.get_product_costs(product).machine_setup > 0
    return is_charged and row.productive_hours == row.scheduled_hours - lost


def _stock(inventory: InventoryReport, when: str) -> Inventory:
    def part(line: PartsReport) -> PartsInventory:
        return PartsInventory(part_type=line.part_type, beginning=getattr(line, when))

    def product(line: ProductsReport) -> ProductsInventory:
        return ProductsInventory(
            product_type=line.product_type, beginning=getattr(line, when)
        )

    return Inventory(
        raw_materials=RawMaterialsInventory(
            beginning=getattr(inventory.raw_materials, when)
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


def _workforce_after_training(trained_workers: list[int]) -> Workforce:
    workforce = Workforce.create_initial()
    for number in trained_workers:
        workforce = workforce.with_operator(workforce.operators[number].train())
    return workforce


def _orders_still_to_come(report: WeeklyReport) -> OrderBook:
    return OrderBook(orders=_orders_on_the_report(report))


def _orders_on_the_report(report: WeeklyReport) -> list[Order]:
    order_types = {order_type.label: order_type for order_type in OrderType}
    return [
        Order(
            order_type=order_types[order.order_type],
            amount=order.amount,
            week_placed=report.week,
            week_due=order.week_due,
        )
        for order in report.pending_orders
    ]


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
