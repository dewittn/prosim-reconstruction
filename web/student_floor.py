from dataclasses import dataclass
from enum import StrEnum

from prosim.config.schema import get_default_config
from prosim.models.company import Company
from prosim.models.opening import trained_in_opening_week
from prosim.models.report import MachineProduction, WeeklyReport
from web.games.classes import FIRST_WEEK
from web.games.crew import CREW
from web.games.models import Plant, WorkerPace
from web.games.views import can_switch, has_forecasts, view_of
from web.games.worker_files import STARTING_GUESS, file_of, mark_of_file

WEEKS_ON_FILE = 3


class Standing(StrEnum):
    ON_THE_PAYROLL = "on the payroll"
    TO_HIRE = "to hire"
    LEFT_FOR_GOOD = "left for good"


@dataclass(frozen=True)
class WeekOfWork:
    week: int
    machine: int
    makes: str
    hours_worked: float
    good: int
    rejects: int
    in_training: bool


@dataclass(frozen=True)
class WorkedOut:
    week: int
    percent: int


@dataclass(frozen=True)
class Worker:
    name: str
    standing: Standing
    weeks_off: int
    estimate: int | None
    note: str
    mark: str
    last_weeks: list[WeekOfWork]
    weeks_worked: int
    weeks_in_training: int
    worked_out: WorkedOut | None


@dataclass(frozen=True)
class Order:
    what: str
    amount: int
    week_due: int


@dataclass(frozen=True)
class NextOrder:
    estimate: int
    owed: int


@dataclass(frozen=True)
class Floor:
    week: int
    weeks: int
    view: str
    can_switch: bool
    shows_forecasts: bool
    watched_week: int
    starting_guess: int
    raw_materials: int
    parts: dict[str, int]
    products: dict[str, int]
    on_the_way: list[Order]
    truck_week: int
    next_orders: dict[str, NextOrder]
    last_made: dict[int, str | None]
    workers: dict[int, Worker]


def view_floor(plant: Plant) -> Floor:
    company, game = plant.company, plant.game
    stock = company.inventory
    parts, products = stock.parts, stock.products
    truck_week = get_default_config().simulation.next_shipping_week(
        company.current_week
    )
    return Floor(
        week=game.week,
        weeks=game.weeks,
        view=view_of(plant),
        can_switch=can_switch(plant),
        shows_forecasts=has_forecasts(plant),
        watched_week=plant.watched_week,
        starting_guess=STARTING_GUESS,
        raw_materials=round(stock.raw_materials.beginning),
        parts={
            line.part_type: round(line.beginning)
            for line in (parts.x_prime, parts.y_prime, parts.z_prime)
        },
        products={
            line.product_type: round(line.beginning)
            for line in (products.x, products.y, products.z)
        },
        on_the_way=[
            Order(order.order_type.label, round(order.amount), order.week_due)
            for order in company.orders.orders
        ],
        truck_week=truck_week,
        next_orders={
            order.product_type: NextOrder(
                round(order.estimated_demand), round(order.carryover)
            )
            for order in company.demand.get_forecasts_for_week(truck_week)
        },
        last_made={
            number: machine.last_part_type
            for number, machine in company.machines.machines.items()
        },
        workers=_workers(plant, company),
    )


def _workers(plant: Plant, company: Company) -> dict[int, Worker]:
    records = _records(plant, company)
    shows_pace = plant.game.worker_pace == WorkerPace.SHOWN
    workers = {}
    for number, name in CREW.items():
        record = records.get(number, [])
        on_the_payroll = company.workforce.operators.get(number)
        file = file_of(plant, number)
        workers[number] = Worker(
            name=name,
            standing=_standing(company, number),
            weeks_off=on_the_payroll.consecutive_weeks_unscheduled
            if on_the_payroll
            else 0,
            estimate=file.estimate if file else None,
            note=file.note if file else "",
            mark=mark_of_file(file),
            last_weeks=record[-WEEKS_ON_FILE:],
            weeks_worked=len(record),
            weeks_in_training=sum(week.in_training for week in record),
            worked_out=work_out(company, number) if shows_pace else None,
        )
    return workers


def _standing(company: Company, number: int) -> Standing:
    if number in company.workforce.operators:
        return Standing.ON_THE_PAYROLL
    if company.workforce.will_show_up(number):
        return Standing.TO_HIRE
    return Standing.LEFT_FOR_GOOD


def _records(plant: Plant, company: Company) -> dict[int, list[WeekOfWork]]:
    records: dict[int, list[WeekOfWork]] = {}
    for report in company.reports:
        trained = _trained(plant, report)
        for row in report.production.all_machines:
            if row.operator_id:
                records.setdefault(row.operator_id, []).append(
                    WeekOfWork(
                        week=report.week,
                        machine=row.machine_id,
                        makes=row.part_type,
                        hours_worked=round(row.productive_hours, 1),
                        good=round(row.production),
                        rejects=round(row.rejects),
                        in_training=row.operator_id in trained,
                    )
                )
    return records


def _trained(plant: Plant, report: WeeklyReport) -> frozenset[int]:
    if report.week < FIRST_WEEK:
        return trained_in_opening_week()
    if report.trained_workers is not None:
        return frozenset(report.trained_workers)
    plan = plant.plan_for(report.week)
    if plan is None or plan.decisions is None:
        return frozenset()
    rows = report.production.all_machines
    return frozenset(
        row.operator_id
        for row, asked in zip(rows, plan.decisions.machine_decisions, strict=True)
        if asked.send_for_training
    )


def work_out(company: Company, number: int) -> WorkedOut | None:
    for report in reversed(company.reports):
        for row in report.production.all_machines:
            if row.operator_id == number and row.productive_hours:
                return WorkedOut(report.week, _percent_of_standard(row))
    return None


def _percent_of_standard(row: MachineProduction) -> int:
    rules = get_default_config().production
    rates = {**rules.parts_rates, **rules.assembly_rates}
    in_an_hour = row.gross_production / row.productive_hours
    return round(in_an_hour / rates[row.part_type] * 100)
