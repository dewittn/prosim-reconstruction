from collections.abc import Iterable
from pathlib import Path
from typing import TextIO

from pydantic import BaseModel

from prosim.config.defaults import SIMULATION
from prosim.models.machines import (
    CODES_BY_PRODUCT,
    PRODUCT_TYPE_CODES,
    product_for,
)
from prosim.models.report import (
    CostReport,
    DemandReport,
    InventoryReport,
    MachineProduction,
    OverheadCosts,
    PartsReport,
    PendingOrderReport,
    PerformanceMetrics,
    ProductCosts,
    ProductionReport,
    ProductsReport,
    RawMaterialsReport,
    WeeklyReport,
)

EMPTY_MACHINE_ROW = "0 1 0 0. 0. 0."
LINES_IN_A_REPORT = 42
CUMULATIVE_COLUMNS = 4

COST_FIELDS = (
    "labor",
    "machine_setup",
    "machine_repair",
    "raw_materials",
    "purchased_parts",
    "equipment_usage",
    "parts_carrying",
    "products_carrying",
    "demand_penalty",
)
OVERHEAD_FIELDS = (
    "quality_planning",
    "plant_maintenance",
    "training_cost",
    "hiring_cost",
    "layoff_firing_cost",
    "raw_materials_carrying",
    "ordering_cost",
    "fixed_expense",
)
RAW_MATERIALS_FIELDS = (
    "beginning_inventory",
    "orders_received",
    "used_in_production",
    "ending_inventory",
)
PARTS_FIELDS = (
    "beginning_inventory",
    "orders_received",
    "used_in_production",
    "production_this_week",
    "ending_inventory",
)
PRODUCTS_FIELDS = (
    "beginning_inventory",
    "production_this_week",
    "demand_this_week",
    "ending_inventory",
)
DEMAND_FIELDS = ("estimated_demand", "carryover", "total_demand")
ORDER_SLOTS = {
    "Raw Materials (Exp)": 1,
    "Raw Materials (Reg)": 3,
    "Finished Part X'": 1,
    "Finished Part Y'": 1,
    "Finished Part Z'": 1,
}


class REPTParseError(Exception):
    def __init__(self, message: str, line_number: int | None = None) -> None:
        self.line_number = line_number
        if line_number is not None:
            message = f"Line {line_number}: {message}"
        super().__init__(message)


def _parse_floats(line: str) -> list[float]:
    return [float(x.strip().rstrip(".")) for x in line.split() if x.strip()]


def _parse_ints(line: str) -> list[int]:
    return [int(float(x.strip().rstrip("."))) for x in line.split() if x.strip()]


def _parse_machine_row(
    line: str, machine_id: int, line_number: int
) -> MachineProduction:
    values = _parse_floats(line)
    if len(values) < 6:
        raise REPTParseError(
            f"Expected 6 values for a machine, got {len(values)}", line_number
        )
    operator_id, part_code = int(values[0]), int(values[1])
    if part_code not in PRODUCT_TYPE_CODES:
        raise REPTParseError(f"Unknown part code {part_code}", line_number)

    makes_parts = machine_id <= SIMULATION["parts_machines"]
    return MachineProduction(
        machine_id=machine_id,
        operator_id=operator_id,
        part_type=PRODUCT_TYPE_CODES[part_code].value + ("'" if makes_parts else ""),
        scheduled_hours=values[2],
        productive_hours=values[3],
        production=values[4],
        rejects=values[5],
    )


def _machine_rows(machines: list[MachineProduction], count: int) -> list[str]:
    rows = [
        f"{mp.operator_id} {CODES_BY_PRODUCT[product_for(mp.part_type)]} "
        f"{int(mp.scheduled_hours)} {mp.productive_hours:.1f} "
        f"{mp.production:.1f} {mp.rejects:.1f}"
        for mp in machines
    ]
    return rows + [EMPTY_MACHINE_ROW] * (count - len(rows))


# ---------- Reading ----------


def parse_rept(source: str | Path | TextIO) -> WeeklyReport:
    lines = _read_lines(source)
    if len(lines) < LINES_IN_A_REPORT:
        raise REPTParseError(f"REPT file must have at least 42 lines, got {len(lines)}")

    header = _parse_ints(lines[0])
    if len(header) < 2:
        raise REPTParseError("Invalid header format", 1)

    costs = [_parse_floats(line) for line in lines[1:11]]
    totals = _parse_floats(lines[11])
    demand_x, demand_y, demand_z = (
        DemandReport(product_type=product, **_named(DEMAND_FIELDS, line))
        for product, line in zip("XYZ", lines[37:40], strict=True)
    )
    return WeeklyReport(
        week=header[1],
        company_id=header[0],
        weekly_costs=_parse_costs(costs, 0, lines[12]),
        cumulative_costs=_parse_costs(costs, CUMULATIVE_COLUMNS, lines[13]),
        production=_parse_production(lines[14:23]),
        inventory=_parse_inventory(lines[23], lines[31:37]),
        pending_orders=_parse_orders(lines[24:31]),
        demand_x=demand_x,
        demand_y=demand_y,
        demand_z=demand_z,
        weekly_performance=_parse_performance(lines[40], totals[0]),
        cumulative_performance=_parse_performance(lines[41], totals[1]),
    )


def _read_lines(source: str | Path | TextIO) -> list[str]:
    if isinstance(source, (str, Path)):
        text = Path(source).read_text(encoding="utf-8")
    else:
        text = source.read()
    lines = [line.replace("\r", "").strip() for line in text.splitlines()]
    return [line for line in lines if line]


def _named(fields: tuple[str, ...], line: str) -> dict[str, float]:
    values = _parse_floats(line)
    return {field: values[place] for place, field in enumerate(fields)}


def _parse_costs(
    costs: list[list[float]], first_column: int, overhead: str
) -> CostReport:
    x_costs, y_costs, z_costs = (
        ProductCosts(
            product_type=product,
            **{field: costs[row][column] for row, field in enumerate(COST_FIELDS)},
        )
        for column, product in enumerate("XYZ", start=first_column)
    )
    return CostReport(
        x_costs=x_costs,
        y_costs=y_costs,
        z_costs=z_costs,
        overhead=OverheadCosts(**_named(OVERHEAD_FIELDS, overhead)),
    )


def _parse_production(lines: list[str]) -> ProductionReport:
    first_line = 15
    machines = [
        _parse_machine_row(line, machine_id, first_line + machine_id - 1)
        for machine_id, line in enumerate(lines, start=1)
    ]
    parts_machines = SIMULATION["parts_machines"]
    return ProductionReport(
        parts_department=machines[:parts_machines],
        assembly_department=machines[parts_machines:],
    )


def _parse_orders(lines: list[str]) -> list[PendingOrderReport]:
    types = [name for name, slots in ORDER_SLOTS.items() for _ in range(slots)]
    slots = zip(types, map(_parse_floats, lines), strict=True)
    return [
        PendingOrderReport(order_type=name, week_due=int(slot[0]), amount=slot[1])
        for name, slot in slots
        if len(slot) >= 2 and slot[0] > 0
    ]


def _parse_inventory(raw_materials: str, stock: list[str]) -> InventoryReport:
    parts_x, parts_y, parts_z = (
        PartsReport(part_type=f"{product}'", **_named(PARTS_FIELDS, line))
        for product, line in zip("XYZ", stock[::2], strict=True)
    )
    products_x, products_y, products_z = (
        ProductsReport(product_type=product, **_named(PRODUCTS_FIELDS, line))
        for product, line in zip("XYZ", stock[1::2], strict=True)
    )
    return InventoryReport(
        raw_materials=RawMaterialsReport(**_named(RAW_MATERIALS_FIELDS, raw_materials)),
        parts_x=parts_x,
        parts_y=parts_y,
        parts_z=parts_z,
        products_x=products_x,
        products_y=products_y,
        products_z=products_z,
    )


def _parse_performance(line: str, actual_costs: float) -> PerformanceMetrics:
    values = _parse_floats(line)
    return PerformanceMetrics(
        total_standard_costs=values[0],
        total_actual_costs=actual_costs,
        percent_efficiency=values[1],
        variance_per_unit=values[2],
        on_time_delivery=values[3] if values[3] > 0 else None,
    )


# ---------- Writing ----------


def write_rept(report: WeeklyReport, destination: str | Path | TextIO) -> None:
    week, so_far = report.weekly_costs, report.cumulative_costs
    machines = report.production
    lines = [
        f"{report.company_id} {report.week} 4 4 5",
        *(_cost_row(field, week, so_far) for field in COST_FIELDS),
        _subtotal_row(week, so_far),
        _row([week.total_costs, so_far.total_costs]),
        _overhead_row(week.overhead),
        _overhead_row(so_far.overhead),
        *_machine_rows(machines.parts_department, SIMULATION["parts_machines"]),
        *_machine_rows(machines.assembly_department, SIMULATION["assembly_machines"]),
        _fields_row(report.inventory.raw_materials, RAW_MATERIALS_FIELDS),
        *_order_rows(report.pending_orders),
        *_stock_rows(report.inventory),
        *(
            _fields_row(demand, DEMAND_FIELDS)
            for demand in (report.demand_x, report.demand_y, report.demand_z)
        ),
        _performance_row(report.weekly_performance),
        _performance_row(report.cumulative_performance),
    ]
    content = "\n".join(lines) + "\n"

    if isinstance(destination, (str, Path)):
        with open(destination, "w", encoding="utf-8") as f:
            f.write(content)
    else:
        destination.write(content)


def _row(values: Iterable[float]) -> str:
    return " ".join(f"{value:.1f}" for value in values)


def _fields_row(figures: BaseModel, fields: tuple[str, ...]) -> str:
    return _row(getattr(figures, field) for field in fields)


def _cost_row(field: str, *reports: CostReport) -> str:
    cells: list[float] = []
    for report in reports:
        by_product = [
            getattr(costs, field)
            for costs in (report.x_costs, report.y_costs, report.z_costs)
        ]
        cells += [*by_product, sum(by_product)]
    return _row(cells)


def _subtotal_row(*reports: CostReport) -> str:
    return _row(
        subtotal
        for report in reports
        for subtotal in (
            report.x_costs.subtotal,
            report.y_costs.subtotal,
            report.z_costs.subtotal,
            report.product_subtotal,
        )
    )


def _overhead_row(overhead: OverheadCosts) -> str:
    return f"{_fields_row(overhead, OVERHEAD_FIELDS)} {overhead.subtotal:.1f}"


def _order_rows(orders: list[PendingOrderReport]) -> list[str]:
    lines: list[str] = []
    for order_type, slots in ORDER_SLOTS.items():
        rows = [
            f"{order.week_due}. {order.amount:.1f}"
            for order in orders
            if order.order_type == order_type
        ]
        lines.extend((rows + ["0. 0."] * slots)[:slots])
    return lines


def _stock_rows(stock: InventoryReport) -> list[str]:
    return [
        row
        for parts, products in (
            (stock.parts_x, stock.products_x),
            (stock.parts_y, stock.products_y),
            (stock.parts_z, stock.products_z),
        )
        for row in (
            _fields_row(parts, PARTS_FIELDS),
            _fields_row(products, PRODUCTS_FIELDS),
        )
    ]


def _performance_row(measures: PerformanceMetrics) -> str:
    return (
        f"{measures.total_standard_costs:.1f} {measures.percent_efficiency:.2f} "
        f"{measures.variance_per_unit:.2f} {measures.on_time_delivery or 0:.1f}"
    )


# ---------- A folder of reports ----------


class REPTParser:
    def __init__(self, strict: bool = True) -> None:
        self.strict = strict

    def parse_file(self, path: str | Path) -> WeeklyReport:
        return parse_rept(path)

    def parse_directory(
        self, directory: str | Path, pattern: str = "REPT*.DAT"
    ) -> list[WeeklyReport]:
        directory = Path(directory)
        reports: list[WeeklyReport] = []

        for file_path in sorted(directory.glob(pattern)):
            try:
                report = parse_rept(file_path)
                reports.append(report)
            except REPTParseError as e:
                if self.strict:
                    raise REPTParseError(f"Error parsing {file_path}: {e}") from e

        reports.sort(key=lambda r: (r.company_id, r.week))
        return reports
