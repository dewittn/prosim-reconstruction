from dataclasses import asdict

from prosim.engine import costs as engine_costs
from prosim.engine.costs import CumulativeCostReport, WeeklyCostReport
from prosim.engine.production import MachineProductionResult, ProductionResult
from prosim.models.inventory import Inventory, PartsInventory, ProductsInventory
from prosim.models.orders import DemandSchedule, OrderBook
from prosim.models.report import (
    CostReport,
    DemandReport,
    InventoryReport,
    MachineProduction,
    OverheadCosts,
    PartsReport,
    PendingOrderReport,
    ProductCosts,
    ProductionReport,
    ProductsReport,
    RawMaterialsReport,
    WeeklyReport,
)


def build_inventory_report(inventory: Inventory) -> InventoryReport:
    raw_materials = inventory.raw_materials
    parts = inventory.parts
    products = inventory.products
    return InventoryReport(
        raw_materials=RawMaterialsReport(
            beginning_inventory=raw_materials.beginning,
            orders_received=raw_materials.orders_received,
            used_in_production=raw_materials.used_in_production,
            ending_inventory=raw_materials.ending,
        ),
        parts_x=_build_parts_report(parts.x_prime),
        parts_y=_build_parts_report(parts.y_prime),
        parts_z=_build_parts_report(parts.z_prime),
        products_x=_build_products_report(products.x),
        products_y=_build_products_report(products.y),
        products_z=_build_products_report(products.z),
    )


def _build_parts_report(part: PartsInventory) -> PartsReport:
    return PartsReport(
        part_type=part.part_type,
        beginning_inventory=part.beginning,
        orders_received=part.orders_received,
        used_in_production=part.used_in_assembly,
        production_this_week=part.production,
        ending_inventory=part.ending,
    )


def _build_products_report(product: ProductsInventory) -> ProductsReport:
    return ProductsReport(
        product_type=product.product_type,
        beginning_inventory=product.beginning,
        production_this_week=product.production,
        demand_this_week=product.demand_fulfilled,
        ending_inventory=product.ending,
    )


def build_production_report(production_result: ProductionResult) -> ProductionReport:
    return ProductionReport(
        parts_department=[
            _build_machine_production(result, "X'")
            for result in production_result.parts_department.machine_results
        ],
        assembly_department=[
            _build_machine_production(result, "X")
            for result in production_result.assembly_department.machine_results
        ],
    )


def _build_machine_production(
    result: MachineProductionResult, unplanned_part_type: str
) -> MachineProduction:
    return MachineProduction(
        machine_id=result.machine_id,
        operator_id=result.operator_id or 0,
        part_type=result.part_type or unplanned_part_type,
        scheduled_hours=result.scheduled_hours,
        productive_hours=result.productive_hours,
        production=result.net_production,
        rejects=result.rejects,
        setup_hours=result.setup_hours,
        repair_hours=result.repair_hours,
        ran_out_of=result.ran_out_of,
    )


def build_pending_orders_report(order_book: OrderBook) -> list[PendingOrderReport]:
    return [
        PendingOrderReport(
            order_type=order.order_type.label,
            week_due=order.week_due,
            amount=order.amount,
        )
        for order in order_book.orders
    ]


def build_demand_report(
    demand_schedule: DemandSchedule, shipping_week: int, product_type: str
) -> DemandReport:
    for forecast in demand_schedule.get_forecasts_for_week(shipping_week):
        if forecast.product_type == product_type:
            return DemandReport(
                product_type=product_type,
                estimated_demand=forecast.latest_demand,
                carryover=forecast.carryover,
                total_demand=forecast.total_demand,
            )
    return DemandReport(
        product_type=product_type,
        estimated_demand=0.0,
        carryover=0.0,
        total_demand=0.0,
    )


def build_cost_report(costs: WeeklyCostReport | CumulativeCostReport) -> CostReport:
    return CostReport(
        x_costs=ProductCosts(**asdict(costs.product_costs["X"])),
        y_costs=ProductCosts(**asdict(costs.product_costs["Y"])),
        z_costs=ProductCosts(**asdict(costs.product_costs["Z"])),
        overhead=OverheadCosts(**asdict(costs.overhead_costs)),
    )


def read_cumulative_costs(report: WeeklyReport | None) -> CumulativeCostReport | None:
    if report is None:
        return None
    costs = report.cumulative_costs
    return CumulativeCostReport(
        through_week=report.week,
        product_costs={
            line.product_type: engine_costs.ProductCosts(**line.model_dump())
            for line in (costs.x_costs, costs.y_costs, costs.z_costs)
        },
        overhead_costs=engine_costs.OverheadCosts(**costs.overhead.model_dump()),
        product_subtotal=costs.product_subtotal,
        overhead_subtotal=costs.overhead.subtotal,
        total_costs=costs.total_costs,
    )
