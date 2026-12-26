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

    def has_room_for(self, words: str) -> bool:
        lines = words.split("\n")
        is_low_enough = len(lines) <= len(self.text.split("\n"))
        return is_low_enough and max(map(len, lines)) <= self.width


Translate = Callable[[str], str]
Print = Callable[[ReportLabel], str]
Column = tuple[int, ReportLabel]
WEEKLY_COSTS = ReportLabel("Costs for Week:", 20)
CUMULATIVE_COSTS = ReportLabel("Cumulative Cost:", 20)
TOTAL_COSTS = ReportLabel("Total Costs", 58)

PRODUCT_COSTS = {
    ReportLabel("Labor", 24): "labor",
    ReportLabel("Machine Set-Up", 24): "machine_setup",
    ReportLabel("Machine Repair", 24): "machine_repair",
    ReportLabel("Raw Materials", 24): "raw_materials",
    ReportLabel("Purchased Finished Parts", 24): "purchased_parts",
    ReportLabel("Equipment Usage", 24): "equipment_usage",
    ReportLabel("Parts Carrying Cost", 24): "parts_carrying",
    ReportLabel("Products Carrying Cost", 24): "products_carrying",
    ReportLabel("Demand Penalty", 24): "demand_penalty",
}
OVERHEAD_COSTS = {
    ReportLabel("Quality Planning", 58): "quality_planning",
    ReportLabel("Plant Maintenance", 58): "plant_maintenance",
    ReportLabel("Training Cost", 58): "training_cost",
    ReportLabel("Hiring Cost", 58): "hiring_cost",
    ReportLabel("Layoff and Firing Cost", 58): "layoff_firing_cost",
    ReportLabel("Raw Materials Carrying Cost", 58): "raw_materials_carrying",
    ReportLabel("Ordering Cost", 58): "ordering_cost",
    ReportLabel("Fixed Expense", 58): "fixed_expense",
}
ORDERS = {
    OrderType.RAW_MATERIALS_EXPEDITED.label: ReportLabel("Raw Materials (Exp)", 32),
    OrderType.RAW_MATERIALS_REGULAR.label: ReportLabel("Raw Materials (Reg)", 32),
    OrderType.PARTS_X_PRIME.label: ReportLabel("Finished Part X'", 32),
    OrderType.PARTS_Y_PRIME.label: ReportLabel("Finished Part Y'", 32),
    OrderType.PARTS_Z_PRIME.label: ReportLabel("Finished Part Z'", 32),
}
ORDER_LINES = list(ORDERS)
ORDER_COLUMNS = [
    (0, ReportLabel("Types of Order", 30)),
    (31, ReportLabel("Week Due", 20)),
    (52, ReportLabel("Amounts", 17)),
]
MACHINES = [
    (0, ReportLabel("Machine", 8)),
    (9, ReportLabel("Operator", 9)),
    (29, ReportLabel("Sched.\nHours", 7)),
    (37, ReportLabel("Productive\n  Hours", 11)),
    (49, ReportLabel("Production", 12)),
    (62, ReportLabel("Rejects", 12)),
]
PART = (19, ReportLabel("  Part", 9))
PRODUCT = (19, ReportLabel("Product", 9))
RAW_MATERIAL_COLUMNS = [
    (5, ReportLabel("Beginning\nInventory", 13)),
    (19, ReportLabel(" Orders\nReceived", 11)),
    (31, ReportLabel("  Used in\nProduction", 15)),
    (47, ReportLabel("  Ending\nInventory", 14)),
]
PARTS_COLUMNS = [
    (5, ReportLabel("Beginning\nInventory", 13)),
    (19, ReportLabel(" Orders\nReceived", 11)),
    (31, ReportLabel("  Used in\nProduction", 14)),
    (46, ReportLabel("Production\nThis  Week", 13)),
    (60, ReportLabel("  Ending\nInventory", 14)),
]
PRODUCTS_COLUMNS = [
    (5, ReportLabel("Beginning\nInventory", 12)),
    (18, ReportLabel("Production\nThis  Week", 13)),
    (32, ReportLabel("  Demand\nThis Week", 13)),
    (46, ReportLabel("  Ending\nInventory", 14)),
]
DEMAND_COLUMNS = [
    (4, ReportLabel(" Estimated\n   Demand\nThis Month", 14)),
    (19, ReportLabel("Carry Over\n   From\nLast Month", 13)),
    (33, ReportLabel("  Estimated\nTotal Demand\n This Month", 14)),
]
PERFORMANCE_COLUMNS = [
    (3, ReportLabel("  Total\nStd. Costs", 13)),
    (17, ReportLabel("  Total\nAct. Costs", 13)),
    (31, ReportLabel("Percent of\nEfficiency", 13)),
    (45, ReportLabel("$ Variance\n Per Unit", 12)),
    (58, ReportLabel("% On-Time\n Delivery", 12)),
]
REGULAR_ORDER_SLOTS = LEAD_TIMES["raw_materials_regular"]


def printed_report(
    report: WeeklyReport, is_last: bool = False, translate: Translate = str
) -> str:
    put = _printer(translate)
    on_order = [] if is_last else report.pending_orders
    lines = [
        *[put(ReportLabel("[Cost Information]", 40)), ""],
        *_costs(WEEKLY_COSTS, report.weekly_costs, put),
        *_costs(CUMULATIVE_COSTS, report.cumulative_costs, put),
        *[put(ReportLabel("[Order Information]", 40)), ""],
        *_orders(on_order, put),
        *[put(ReportLabel("[Production Information]", 40)), ""],
        put(ReportLabel("Part Department:", 40)),
        *_heading(MACHINES[:2] + [PART] + MACHINES[2:], put),
        "",
        *_machines(report.production.parts_department),
        "",
        put(ReportLabel("Assembly Department:", 40)),
        *_heading(MACHINES[:2] + [PRODUCT] + MACHINES[2:], put),
        "",
        *_machines(report.production.assembly_department),
        *["", "", put(ReportLabel("[Inventory Information]", 40)), ""],
        *_inventory(report.inventory, put),
        *["", "", put(ReportLabel("[Demand Information]", 40)), ""],
        *_demand(report, put),
        *["", "", put(ReportLabel("[Performance Measures]", 40)), ""],
        put(ReportLabel("Current Week:", 40)),
        *_performance(report.weekly_performance, put),
        "",
        put(ReportLabel("Cumulative:", 40)),
        *_performance(report.cumulative_performance, put),
    ]
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _printer(translate: Translate) -> Print:
    def put(label: ReportLabel) -> str:
        words = translate(label.text)
        return words if label.has_room_for(words) else label.text

    return put


def _heading(columns: list[Column], put: Print) -> list[str]:
    texts = [(start, put(label).split("\n")) for start, label in columns]
    height = max(len(lines) for _, lines in texts)
    rows = [""] * height
    for start, lines in texts:
        for row, words in enumerate(lines, start=height - len(lines)):
            rows[row] = rows[row].ljust(start) + words
    return rows


def in_tenths(value: float) -> float:
    return round(value, 1) + 0.0


def _dollars(amount: float, width: int) -> str:
    return f" {round(amount):>{width - 3}}.0"


def _tenths(value: float, width: int) -> str:
    return f" {in_tenths(value):>{width - 1}.1f}"


def _units(count: float, width: int) -> str:
    return f" {round(count):>{width - 2}}."


def _costs(title: ReportLabel, costs: CostReport, put: Print) -> Iterator[str]:
    products = [costs.x_costs, costs.y_costs, costs.z_costs]

    def line(label: ReportLabel, amounts: list[float]) -> str:
        x, y, z = amounts
        columns = _dollars(x, 10) + _dollars(y, 11) + _dollars(z, 11)
        return f"{put(label):<24}{columns}{_dollars(sum(amounts), 13)}"

    def overhead_line(label: ReportLabel, amount: float) -> str:
        return f"{put(label):<58}{_dollars(amount, 11)}"

    total = put(ReportLabel("Total", 13))
    yield f"{put(title):<20}{'X':>12}{'Y':>11}{'Z':>11}{total:>14}"
    yield ""
    for label, name in PRODUCT_COSTS.items():
        yield line(label, [getattr(product, name) for product in products])
    yield ""
    yield line(ReportLabel("Sub-Total", 24), [product.subtotal for product in products])
    yield ""
    for label, name in OVERHEAD_COSTS.items():
        yield overhead_line(label, getattr(costs.overhead, name))
    yield ""
    yield overhead_line(ReportLabel("Sub-Total", 58), costs.overhead.subtotal)
    yield ""
    yield overhead_line(TOTAL_COSTS, costs.total_costs)
    yield from ["", ""]


def _orders(orders: list[PendingOrderReport], put: Print) -> Iterator[str]:
    def slot(order: PendingOrderReport) -> tuple[int, int]:
        line = ORDER_LINES.index(order.order_type)
        return line, (order.week_due - 1) % REGULAR_ORDER_SLOTS

    yield from _heading(ORDER_COLUMNS, put)
    yield ""
    for order in sorted(orders, key=slot):
        yield (
            f"{put(ORDERS[order.order_type]):<32}{_units(order.week_due, 4)}"
            f"{_units(order.amount, 23)}"
        )
    if orders:
        yield ""
    yield put(ReportLabel("* * No (More) Scheduled Receipt * *", 60))
    yield from ["", ""]


def _machines(machines: list[MachineProduction]) -> list[str]:
    return [
        f"{number:>4}{machine.operator_id:>10}{machine.part_type[:1]:>9}"
        f"{machine.part_type[1:]:<1}{_tenths(machine.scheduled_hours, 10)}"
        f"{_tenths(machine.productive_hours, 10)}{_units(machine.production, 13)}"
        f"{_units(machine.rejects, 11)}"
        for number, machine in enumerate(machines, start=1)
    ]


def _inventory(stock: InventoryReport, put: Print) -> Iterator[str]:
    raw = stock.raw_materials
    yield put(ReportLabel("Raw Materials:", 40))
    yield from _heading(RAW_MATERIAL_COLUMNS, put)
    yield (
        f"{_units(raw.beginning_inventory, 12)}{_units(raw.orders_received, 14)}"
        f"{_units(raw.used_in_production, 13)}{_units(raw.ending_inventory, 16)}"
    )
    yield from ["", put(ReportLabel("Parts:", 40))]
    yield from _heading(PARTS_COLUMNS, put)
    for part in (stock.parts_x, stock.parts_y, stock.parts_z):
        yield (
            f"  {part.part_type}{_units(part.beginning_inventory, 8)}"
            f"{_units(part.orders_received, 14)}{_units(part.used_in_production, 13)}"
            f"{_units(part.production_this_week, 15)}{_units(part.ending_inventory, 13)}"
        )
    yield from ["", put(ReportLabel("Products:", 40))]
    yield from _heading(PRODUCTS_COLUMNS, put)
    for product in (stock.products_x, stock.products_y, stock.products_z):
        yield (
            f"  {product.product_type}{_units(product.beginning_inventory, 9)}"
            f"{_units(product.production_this_week, 14)}"
            f"{_units(product.demand_this_week, 13)}"
            f"{_units(product.ending_inventory, 15)}"
        )


def _demand(report: WeeklyReport, put: Print) -> Iterator[str]:
    yield from _heading(DEMAND_COLUMNS, put)
    for line in (report.demand_x, report.demand_y, report.demand_z):
        yield (
            f"  {line.product_type}{_units(line.estimated_demand, 9)}"
            f"{_units(line.carryover, 13)}{_units(line.total_demand, 17)}"
        )


def _performance(measures: PerformanceMetrics, put: Print) -> list[str]:
    share = measures.on_time_delivery
    on_time = put(ReportLabel("NA", 11)) if share is None else f"{share:.1f}"
    return [
        "",
        *_heading(PERFORMANCE_COLUMNS, put),
        f"{_dollars(measures.standard_as_printed, 12)}{_dollars(measures.total_actual_costs, 14)}"
        f"{_tenths(measures.percent_efficiency, 12)}"
        f"{_tenths(measures.variance_per_unit, 14)}"
        f"{on_time:>12}",
    ]
