from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from prosim.config.schema import get_default_config
from prosim.io.printed_report import (
    OVERHEAD_COSTS,
    PRODUCT_COSTS,
    in_tenths,
)
from prosim.models.orders import OrderType
from prosim.models.report import (
    CostReport,
    MachineProduction,
    PerformanceMetrics,
    WeeklyReport,
)
from web.games.classes import FIRST_WEEK
from web.games.crew import name_of
from web.games.models import Plant
from web.games.results import PRODUCTS
from web.games.snapshot import Snapshot
from web.games.standings import places_by_week
from web.games.student_forecasts import PARTS
from web.games.views import has_playback
from web.games.weeks_played import Truck, expected_of, truck_of, what_happened
from web.report_news import News, tell_week, truck_words
from web.saying import say, say_count, to_say
from web.wording import nth

COST_NAMES = {
    "labor": to_say("Wages"),
    "machine_setup": to_say("Changing over"),
    "machine_repair": to_say("Repairs"),
    "raw_materials": to_say("Raw material used"),
    "purchased_parts": to_say("Bought parts used"),
    "equipment_usage": to_say("Machine time"),
    "parts_carrying": to_say("Storing parts"),
    "products_carrying": to_say("Storing products"),
    "demand_penalty": to_say("Fines for a short truck"),
    "quality_planning": to_say("Quality checks"),
    "plant_maintenance": to_say("Machine upkeep"),
    "training_cost": to_say("Training"),
    "hiring_cost": to_say("Hiring"),
    "layoff_firing_cost": to_say("Layoffs and firing"),
    "raw_materials_carrying": to_say("Storing raw material"),
    "ordering_cost": to_say("Placing orders"),
    "fixed_expense": to_say("Fixed cost"),
}
ORDER_NAMES = {
    OrderType.RAW_MATERIALS_REGULAR.label: to_say("Raw material"),
    OrderType.RAW_MATERIALS_EXPEDITED.label: to_say("Raw material, rush"),
    OrderType.PARTS_X_PRIME.label: to_say("Bought X'"),
    OrderType.PARTS_Y_PRIME.label: to_say("Bought Y'"),
    OrderType.PARTS_Z_PRIME.label: to_say("Bought Z'"),
}


@dataclass(frozen=True)
class MachineRow:
    number: int
    worker: int
    name: str
    makes: str
    hours: float
    hours_worked: float
    good: int
    rejects: int
    expected: int | None


@dataclass(frozen=True)
class StockRow:
    what: str
    monday: int
    left: int
    came_in: int | None = None
    made: int | None = None
    used: int | None = None
    shipped: int | None = None
    ordered: int | None = None


@dataclass(frozen=True)
class CostRow:
    name: str
    total: int
    products: list[int] | None = None
    before: int | None = None
    look: str = ""


@dataclass(frozen=True)
class OrderedRow:
    product: str
    order: int
    owed: int
    total: int
    in_stock: int


@dataclass(frozen=True)
class ComingRow:
    kind: str
    what: str
    week: int
    amount: int


@dataclass(frozen=True)
class Measure:
    key: str
    name: str
    week: str
    so_far: str
    look: str = ""


@dataclass(frozen=True)
class ReportView:
    week: int
    lead: str
    place: str
    output: str
    loads: list[float]
    measures: list[Measure]
    departments: list[tuple[str, list[MachineRow]]]
    has_expected: bool
    stock: list[StockRow]
    costs: list[CostRow]
    costs_so_far: list[CostRow]
    truck_week: int
    is_truck_week: bool
    is_last: bool
    ordered: list[OrderedRow]
    coming: list[ComingRow]
    news: list[News]
    can_watch: bool


def view_report(plant: Plant, report: WeeklyReport, snapshot: Snapshot) -> ReportView:
    company, week = plant.company, report.week
    truck_week = get_default_config().simulation.next_shipping_week(week)
    expected = expected_of(plant, report)
    truck = truck_of(report)
    ordered = _ordered(report)
    before = company.get_report(week - 1)
    production = report.production
    is_last = week == plant.game.weeks
    return ReportView(
        week=week,
        lead=_lead(report, truck),
        place=_place(plant, snapshot, report),
        output=_output(report, truck, expected),
        loads=[_share_loaded(report, row) for row in ordered],
        measures=_measures(report),
        departments=[
            (say("Parts department"), _machines(production.parts_department, expected)),
            (
                say("Assembly department"),
                _machines(production.assembly_department, expected),
            ),
        ],
        has_expected=bool(expected),
        stock=_stock(report),
        costs=_costs(report.weekly_costs, before.weekly_costs if before else None),
        costs_so_far=_costs(report.cumulative_costs),
        truck_week=truck_week,
        is_truck_week=truck_week == week,
        is_last=is_last,
        ordered=ordered,
        coming=_coming(report),
        news=tell_week(what_happened(report, truck), has_next_truck=not is_last),
        can_watch=has_playback(plant, week),
    )


def _made(report: WeeklyReport) -> int:
    return round(
        sum(
            report.inventory.get_products(product).production_this_week
            for product in PRODUCTS
        )
    )


def _lead(report: WeeklyReport, truck: Truck | None) -> str:
    if truck:
        return truck_words(truck)
    if report.week < FIRST_WEEK:
        return say("First week done.")
    made = _made(report)
    return _what_was_made(made) if made else say("Nothing was finished.")


def _what_was_made(made: int) -> str:
    return say_count(
        "You made {count} finished product.",
        "You made {count} finished products.",
        made,
        count=f"{made:,}",
    )


def _output(
    report: WeeklyReport, truck: Truck | None, expected: Mapping[int, int]
) -> str:
    products = report.production.assembly_department
    hoped = sum(expected.get(row.machine_id, 0) for row in products)
    if not truck:
        return say("You expected {units}.", units=f"{hoped:,}") if expected else ""
    made = _made(report)
    if not expected:
        return _what_was_made(made)
    return say_count(
        "You made {count} finished product and expected {expected}.",
        "You made {count} finished products and expected {expected}.",
        made,
        count=f"{made:,}",
        expected=f"{hoped:,}",
    )


def _place(plant: Plant, snapshot: Snapshot, report: WeeklyReport) -> str:
    week = report.week
    if week < FIRST_WEEK:
        return say("Every company starts from the same week 1.")
    places = places_by_week(snapshot, plant.number)
    place, place_before = places[week], places[week - 1]
    now = nth(place)
    if week == plant.game.weeks:
        efficiency = report.cumulative_performance.percent_efficiency
        return say(
            "You finished {place}, at {efficiency}%.",
            place=now,
            efficiency=f"{efficiency:.1f}",
        )
    if place == place_before:
        return say("You are still {place}.", place=now)
    return say("You moved from {before} to {now}.", before=nth(place_before), now=now)


def _share_loaded(report: WeeklyReport, row: OrderedRow) -> float:
    line = report.inventory.get_products(row.product)
    return min(1.0, (line.demand_this_week or row.in_stock) / max(1, row.total))


def _measures(report: WeeklyReport) -> list[Measure]:
    this_week, so_far = report.weekly_performance, report.cumulative_performance

    def measure(
        key: str, name: str, write: Callable[[PerformanceMetrics], str], look: str = ""
    ) -> Measure:
        return Measure(key, name, write(this_week), write(so_far), look)

    return [
        measure(
            "standard_cost",
            say("Standard cost"),
            lambda each: f"${round(each.standard_as_printed):,}",
        ),
        measure(
            "actual_cost",
            say("Actual cost"),
            lambda each: f"${round(each.total_actual_costs):,}",
        ),
        measure(
            "efficiency",
            say("Efficiency"),
            lambda each: f"{in_tenths(each.percent_efficiency):.1f}%",
            look="main",
        ),
        measure("variance", say("Variance per unit"), _variance),
        measure("on_time", say("On-time delivery"), _on_time),
    ]


def _variance(measures: PerformanceMetrics) -> str:
    amount = in_tenths(measures.variance_per_unit)
    sign = "\N{MINUS SIGN}" if amount < 0 else "+" if amount else ""
    return f"{sign}${abs(amount):.2f}"


def _on_time(measures: PerformanceMetrics) -> str:
    share = measures.on_time_delivery
    return say("No truck") if share is None else f"{share:.1f}%"


def _machines(
    rows: Sequence[MachineProduction], expected: Mapping[int, int]
) -> list[MachineRow]:
    return [
        MachineRow(
            number=number,
            worker=row.operator_id,
            name=name_of(row.operator_id),
            makes=row.part_type,
            hours=in_tenths(row.scheduled_hours),
            hours_worked=in_tenths(row.productive_hours),
            good=round(row.production),
            rejects=round(row.rejects),
            expected=expected.get(row.machine_id),
        )
        for number, row in enumerate(rows, start=1)
    ]


def _stock(report: WeeklyReport) -> list[StockRow]:
    stock = report.inventory
    raw = stock.raw_materials
    parts = [stock.get_parts(part) for part in PARTS]
    products = [stock.get_products(product) for product in PRODUCTS]
    has_truck = truck_of(report) is not None
    return [
        StockRow(
            say("Raw material"),
            monday=round(raw.beginning_inventory),
            came_in=round(raw.orders_received),
            used=round(raw.used_in_production),
            left=round(raw.ending_inventory),
        ),
        *(
            StockRow(
                line.part_type,
                monday=round(line.beginning_inventory),
                came_in=round(line.orders_received),
                made=round(line.production_this_week),
                used=round(line.used_in_production),
                left=round(line.ending_inventory),
            )
            for line in parts
        ),
        *(
            StockRow(
                line.product_type,
                monday=round(line.beginning_inventory),
                made=round(line.production_this_week),
                shipped=round(line.demand_this_week),
                ordered=round(report.get_demand(line.product_type).total_demand)
                if has_truck
                else None,
                left=round(line.ending_inventory),
            )
            for line in products
        ),
    ]


def _costs(costs: CostReport, before: CostReport | None = None) -> list[CostRow]:
    def by_product(report: CostReport, name: str) -> list[float]:
        return [
            getattr(report.get_product_costs(product), name) for product in PRODUCTS
        ]

    def shared(name: str, field: str, look: str) -> CostRow:
        return CostRow(
            name,
            total=round(getattr(costs.overhead, field)),
            before=round(getattr(before.overhead, field)) if before else None,
            look=look,
        )

    def split(name: str, field: str, look: str) -> CostRow:
        amounts = by_product(costs, field)
        return CostRow(
            name,
            total=round(sum(amounts)),
            products=[round(amount) for amount in amounts],
            before=round(sum(by_product(before, field))) if before else None,
            look=look,
        )

    return [
        *(
            split(COST_NAMES[field].said(), field, "")
            for field in PRODUCT_COSTS.values()
        ),
        split(say("By product"), "subtotal", "sub"),
        *(
            shared(COST_NAMES[field].said(), field, "")
            for field in OVERHEAD_COSTS.values()
        ),
        shared(say("Whole plant"), "subtotal", "sub"),
        CostRow(
            say("Total"),
            total=round(costs.total_costs),
            before=round(before.total_costs) if before else None,
            look="sum",
        ),
    ]


def _coming(report: WeeklyReport) -> list[ComingRow]:
    kinds = list(ORDER_NAMES)
    orders = sorted(
        report.pending_orders,
        key=lambda order: (kinds.index(order.order_type), order.week_due),
    )
    return [
        ComingRow(
            kind=order.order_type,
            what=ORDER_NAMES[order.order_type].said(),
            week=order.week_due,
            amount=round(order.amount),
        )
        for order in orders
    ]


def _ordered(report: WeeklyReport) -> list[OrderedRow]:
    return [
        OrderedRow(
            product,
            order=round(line.estimated_demand),
            owed=round(line.carryover),
            total=round(line.total_demand),
            in_stock=round(report.inventory.get_products(product).ending_inventory),
        )
        for product, line in (
            (product, report.get_demand(product)) for product in PRODUCTS
        )
    ]
