from dataclasses import dataclass
from enum import StrEnum

from prosim.config.schema import get_default_config
from prosim.models.report import MachineProduction, WeeklyReport
from web.games.forecasting import what_ran_out
from web.games.models import Plant
from web.games.results import PRODUCTS, truck_fill
from web.games.student_forecasts import PARTS, expected_output
from web.games.views import has_forecasts, has_playback


class What(StrEnum):
    BROKE_DOWN = "broke down"
    CHANGED_OVER = "changed over"
    RAN_OUT = "ran out"
    MISSED_THE_TRUCK = "missed the truck"


@dataclass(frozen=True)
class Event:
    what: What
    makes: str
    machine: int | None = None
    worker: int | None = None
    hours: float | None = None
    units: int | None = None
    cost: int | None = None
    material: str | None = None


@dataclass(frozen=True)
class MachineWeek:
    machine: int
    worker: int
    makes: str
    hours: float
    setup_hours: float
    repair_hours: float
    hours_worked: float
    good: int
    rejects: int
    ran_out_of: str | None
    expected: int | None
    in_training: bool


@dataclass(frozen=True)
class Stock:
    start: int
    came_in: int
    made: int
    taken: int
    end: int


@dataclass(frozen=True)
class Shipment:
    ordered: int
    shipped: int
    short: int
    fine: int


@dataclass(frozen=True)
class Truck:
    percent_full: int
    loads: dict[str, Shipment]


@dataclass(frozen=True)
class WeekPlayed:
    week: int
    machines: list[MachineWeek]
    raw_materials: Stock
    parts: dict[str, Stock]
    products: dict[str, Stock]
    ordered: dict[str, int]
    budgets: dict[str, int]
    truck: Truck | None
    happened: list[Event]


def view_week_played(plant: Plant, week: int) -> WeekPlayed | None:
    report = plant.company.get_report(week) if has_playback(plant, week) else None
    return view_playback(plant, report) if report else None


def view_playback(plant: Plant, report: WeeklyReport) -> WeekPlayed:
    expected = expected_of(plant, report)
    raw, truck = report.inventory.raw_materials, truck_of(report)
    spent = report.weekly_costs.overhead
    return WeekPlayed(
        week=report.week,
        machines=[
            _machine(
                row,
                expected.get(row.machine_id),
                in_training=row.operator_id in report.trained_workers,
            )
            for row in report.production.all_machines
        ],
        raw_materials=Stock(
            start=round(raw.beginning_inventory),
            came_in=round(raw.orders_received),
            made=0,
            taken=round(raw.used_in_production),
            end=round(raw.ending_inventory),
        ),
        parts={part: _parts(report, part) for part in PARTS},
        products={product: _products(report, product) for product in PRODUCTS},
        ordered={
            product: round(report.get_demand(product).total_demand)
            for product in PRODUCTS
        },
        budgets={
            "quality": round(spent.quality_planning),
            "maintenance": round(spent.plant_maintenance),
        },
        truck=truck,
        happened=what_happened(report, truck),
    )


def expected_of(plant: Plant, report: WeeklyReport) -> dict[int, int]:
    plan = plant.plan_for(report.week)
    if plan is None or plan.estimates is None or not has_forecasts(plant):
        return {}
    return expected_output(report, plan.estimates)


def what_happened(report: WeeklyReport, truck: Truck | None) -> list[Event]:
    machines = report.production.all_machines
    return [
        *(_breakdown(row) for row in machines if row.repair_hours),
        *(_changeover(row) for row in machines if row.setup_hours),
        *(_shortage(row) for row in machines if what_ran_out(row)),
        *(
            Event(What.MISSED_THE_TRUCK, product, units=load.short, cost=load.fine)
            for product, load in (truck.loads if truck else {}).items()
            if load.short
        ),
    ]


def _breakdown(row: MachineProduction) -> Event:
    made_less = None
    if row.productive_hours and not what_ran_out(row):
        made_less = round(row.production / row.productive_hours * row.repair_hours)
    return Event(
        What.BROKE_DOWN,
        row.part_type,
        machine=row.machine_id,
        worker=row.operator_id,
        hours=round(row.repair_hours, 1),
        units=made_less,
        cost=round(get_default_config().equipment.repair.cost_per_repair),
    )


def _changeover(row: MachineProduction) -> Event:
    return Event(
        What.CHANGED_OVER,
        row.part_type,
        machine=row.machine_id,
        worker=row.operator_id,
        hours=round(row.setup_hours, 1),
        units=round(row.production),
        cost=round(row.setup_hours * get_default_config().costs.setup_per_hour),
    )


def _shortage(row: MachineProduction) -> Event:
    return Event(
        What.RAN_OUT,
        row.part_type,
        machine=row.machine_id,
        worker=row.operator_id,
        hours=round(row.hours_short, 1),
        material=row.ran_out_of,
    )


def _machine(
    row: MachineProduction, expected: int | None, in_training: bool
) -> MachineWeek:
    return MachineWeek(
        machine=row.machine_id,
        worker=row.operator_id,
        makes=row.part_type,
        hours=row.scheduled_hours,
        setup_hours=round(row.setup_hours, 1),
        repair_hours=round(row.repair_hours, 1),
        hours_worked=round(row.productive_hours, 1),
        good=round(row.production),
        rejects=round(row.rejects),
        ran_out_of=what_ran_out(row),
        expected=expected,
        in_training=in_training,
    )


def _parts(report: WeeklyReport, part: str) -> Stock:
    line = report.inventory.get_parts(part)
    return Stock(
        start=round(line.beginning_inventory),
        came_in=round(line.orders_received),
        made=round(line.production_this_week),
        taken=round(line.used_in_production),
        end=round(line.ending_inventory),
    )


def _products(report: WeeklyReport, product: str) -> Stock:
    line = report.inventory.get_products(product)
    return Stock(
        start=round(line.beginning_inventory),
        came_in=0,
        made=round(line.production_this_week),
        taken=round(line.demand_this_week),
        end=round(line.ending_inventory),
    )


def truck_of(report: WeeklyReport) -> Truck | None:
    fill = truck_fill(report)
    if fill is None:
        return None
    return Truck(
        int(fill), {product: _shipment(report, product) for product in PRODUCTS}
    )


def _shipment(report: WeeklyReport, product: str) -> Shipment:
    ordered = report.get_demand(product).total_demand
    shipped = report.inventory.get_products(product).demand_this_week
    return Shipment(
        ordered=round(ordered),
        shipped=round(shipped),
        short=round(ordered - shipped),
        fine=round(report.weekly_costs.get_product_costs(product).demand_penalty),
    )
