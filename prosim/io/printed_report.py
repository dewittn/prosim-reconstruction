from collections.abc import Callable, Iterator
from dataclasses import dataclass

from prosim.config.defaults import LEAD_TIMES
from prosim.models.orders import OrderType
from prosim.models.report import (
    CostReport,
    InventoryReport,
    MachineProduction,
    PendingOrderReport,
    PerformanceMetrics,
    WeeklyReport,
)


@dataclass(frozen=True)
class ReportLabel:
    text: str
    width: int


Translate = Callable[[str], str]
Print = Callable[[ReportLabel], str]
WEEKLY_COSTS = ReportLabel("Costs for Week:", 20)
CUMULATIVE_COSTS = ReportLabel("Cumulative Cost:", 20)
TOTAL_COSTS = ReportLabel("Total Costs", 58)

PRODUCT_COSTS = {
    "Labor": "labor",
    "Machine Set-Up": "machine_setup",
    "Machine Repair": "machine_repair",
    "Raw Materials": "raw_materials",
    "Purchased Finished Parts": "purchased_parts",
    "Equipment Usage": "equipment_usage",
    "Parts Carrying Cost": "parts_carrying",
    "Products Carrying Cost": "products_carrying",
    "Demand Penalty": "demand_penalty",
}
OVERHEAD_COSTS = {
    "Quality Planning": "quality_planning",
    "Plant Maintenance": "plant_maintenance",
    "Training Cost": "training_cost",
    "Hiring Cost": "hiring_cost",
    "Layoff and Firing Cost": "layoff_firing_cost",
    "Raw Materials Carrying Cost": "raw_materials_carrying",
    "Ordering Cost": "ordering_cost",
    "Fixed Expense": "fixed_expense",
}
ORDER_LINES = [
    order_type.label
    for order_type in (
        OrderType.RAW_MATERIALS_EXPEDITED,
        OrderType.RAW_MATERIALS_REGULAR,
        OrderType.PARTS_X_PRIME,
        OrderType.PARTS_Y_PRIME,
        OrderType.PARTS_Z_PRIME,
    )
]
REGULAR_ORDER_SLOTS = LEAD_TIMES["raw_materials_regular"]


def printed_report(
    report: WeeklyReport, is_last: bool = False, translate: Translate = str
) -> str:
    put = _printer(translate)
    on_order = [] if is_last else report.pending_orders
    lines = [
        *["[Cost Information]", ""],
        *_costs(put(WEEKLY_COSTS), report.weekly_costs, put),
        *_costs(put(CUMULATIVE_COSTS), report.cumulative_costs, put),
        *["[Order Information]", ""],
        *_orders(on_order),
        *["[Production Information]", ""],
        *_machines("Part Department:", "  Part  ", report.production.parts_department),
        "",
        *_machines(
            "Assembly Department:", "Product ", report.production.assembly_department
        ),
        *["", "", "[Inventory Information]", ""],
        *_inventory(report.inventory),
        *["", "", "[Demand Information]", ""],
        *_demand(report),
        *["", "", "[Performance Measures]", ""],
        *_performance("Current Week:", report.weekly_performance),
        "",
        *_performance("Cumulative:", report.cumulative_performance),
    ]
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _printer(translate: Translate) -> Print:
    def put(label: ReportLabel) -> str:
        words = translate(label.text)
        fits = len(words) <= label.width
        return (words if fits else label.text).ljust(label.width)

    return put


def in_tenths(value: float) -> float:
    return round(value, 1) + 0.0


def _dollars(amount: float, width: int) -> str:
    return f" {round(amount):>{width - 3}}.0"


def _tenths(value: float, width: int) -> str:
    return f" {in_tenths(value):>{width - 1}.1f}"


def _units(count: float, width: int) -> str:
    return f" {round(count):>{width - 2}}."


def _costs(title: str, costs: CostReport, put: Print) -> Iterator[str]:
    products = [costs.x_costs, costs.y_costs, costs.z_costs]

    def line(label: str, amounts: list[float]) -> str:
        x, y, z = amounts
        columns = _dollars(x, 10) + _dollars(y, 11) + _dollars(z, 11)
        return f"{label:<24}{columns}{_dollars(sum(amounts), 13)}"

    def overhead_line(label: str, amount: float) -> str:
        return f"{label:<58}{_dollars(amount, 11)}"

    yield f"{title}{'X':>12}{'Y':>11}{'Z':>11}{'Total':>14}"
    yield ""
    for label, name in PRODUCT_COSTS.items():
        yield line(label, [getattr(product, name) for product in products])
    yield ""
    yield line("Sub-Total", [product.subtotal for product in products])
    yield ""
    for label, name in OVERHEAD_COSTS.items():
        yield overhead_line(label, getattr(costs.overhead, name))
    yield ""
    yield overhead_line("Sub-Total", costs.overhead.subtotal)
    yield ""
    yield overhead_line(put(TOTAL_COSTS), costs.total_costs)
    yield from ["", ""]


def _orders(orders: list[PendingOrderReport]) -> Iterator[str]:
    def slot(order: PendingOrderReport) -> tuple[int, int]:
        line = ORDER_LINES.index(order.order_type)
        return line, (order.week_due - 1) % REGULAR_ORDER_SLOTS

    yield "Types of Order                 Week Due             Amounts"
    yield ""
    for order in sorted(orders, key=slot):
        yield (
            f"{order.order_type:<32}{_units(order.week_due, 4)}"
            f"{_units(order.amount, 23)}"
        )
    if orders:
        yield ""
    yield "* * No (More) Scheduled Receipt * *"
    yield from ["", ""]


def _machines(title: str, made: str, machines: list[MachineProduction]) -> list[str]:
    return [
        title,
        "                             Sched.  Productive",
        f"Machine  Operator  {made}  Hours     Hours     Production   Rejects",
        "",
        *(
            f"{number:>4}{machine.operator_id:>10}{machine.part_type[:1]:>9}"
            f"{machine.part_type[1:]:<1}{_tenths(machine.scheduled_hours, 10)}"
            f"{_tenths(machine.productive_hours, 10)}{_units(machine.production, 13)}"
            f"{_units(machine.rejects, 11)}"
            for number, machine in enumerate(machines, start=1)
        ),
    ]


def _inventory(stock: InventoryReport) -> Iterator[str]:
    raw = stock.raw_materials
    yield "Raw Materials:"
    yield "     Beginning      Orders       Used in         Ending"
    yield "     Inventory     Received    Production      Inventory"
    yield (
        f"{_units(raw.beginning_inventory, 12)}{_units(raw.orders_received, 14)}"
        f"{_units(raw.used_in_production, 13)}{_units(raw.ending_inventory, 16)}"
    )
    yield from ["", "Parts:"]
    yield "     Beginning      Orders       Used in      Production      Ending"
    yield "     Inventory     Received    Production     This  Week    Inventory"
    for part in (stock.parts_x, stock.parts_y, stock.parts_z):
        yield (
            f"  {part.part_type}{_units(part.beginning_inventory, 8)}"
            f"{_units(part.orders_received, 14)}{_units(part.used_in_production, 13)}"
            f"{_units(part.production_this_week, 15)}{_units(part.ending_inventory, 13)}"
        )
    yield from ["", "Products:"]
    yield "     Beginning    Production      Demand        Ending"
    yield "     Inventory    This  Week    This Week     Inventory"
    for product in (stock.products_x, stock.products_y, stock.products_z):
        yield (
            f"  {product.product_type}{_units(product.beginning_inventory, 9)}"
            f"{_units(product.production_this_week, 14)}"
            f"{_units(product.demand_this_week, 13)}"
            f"{_units(product.ending_inventory, 15)}"
        )


def _demand(report: WeeklyReport) -> Iterator[str]:
    yield "     Estimated     Carry Over      Estimated"
    yield "       Demand         From       Total Demand"
    yield "    This Month     Last Month     This Month"
    for line in (report.demand_x, report.demand_y, report.demand_z):
        yield (
            f"  {line.product_type}{_units(line.estimated_demand, 9)}"
            f"{_units(line.carryover, 13)}{_units(line.total_demand, 17)}"
        )


def _performance(title: str, measures: PerformanceMetrics) -> list[str]:
    on_time = measures.on_time_delivery
    return [
        title,
        "",
        "     Total         Total       Percent of    $ Variance   % On-Time",
        "   Std. Costs    Act. Costs    Efficiency     Per Unit     Delivery",
        f"{_dollars(measures.standard_as_printed, 12)}{_dollars(measures.total_actual_costs, 14)}"
        f"{_tenths(measures.percent_efficiency, 12)}"
        f"{_tenths(measures.variance_per_unit, 14)}"
        f"{'NA' if on_time is None else f'{on_time:.1f}':>12}",
    ]
