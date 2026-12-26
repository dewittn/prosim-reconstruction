from dataclasses import dataclass

from prosim.config.schema import get_default_config
from prosim.models.company import Company
from prosim.models.report import WeeklyReport
from web.games.classes import FIRST_WEEK
from web.games.snapshot import Snapshot
from web.games.standings import MOST_SHOWN_WHOLE, Standing, rank
from web.saying import say, say_count

PRODUCTS = ("X", "Y", "Z")
MOST_WATCHED = 3


@dataclass(frozen=True)
class Result:
    standing: Standing
    truck_fill: float | None
    fines: float
    spent: float
    nobody_trained: bool


@dataclass(frozen=True)
class Note:
    number: int
    text: str


def week_results(snapshot: Snapshot, past_week: int | None = None) -> list[Result]:
    companies = {
        seat.number: seat.next_company or seat.company
        if past_week is None
        else _as_it_was(seat.company, past_week)
        for seat in snapshot.seats
    }
    return [
        _result(standing, companies[standing.number])
        for standing in rank(snapshot, companies, with_students=True)
    ]


def _as_it_was(company: Company, week: int) -> Company:
    so_far = [report for report in company.reports if report.week <= week]
    return company.model_copy(update={"reports": so_far})


def notes(results: list[Result]) -> list[Note]:
    facts = [
        *_truck_and_training_facts(results),
        *_movement_facts(results),
        *_lead_facts(results),
    ]
    by_company: dict[int, list[str]] = {}
    for number, fact in facts:
        by_company.setdefault(number, []).append(fact)
    return [Note(number, " ".join(texts)) for number, texts in by_company.items()]


def _result(standing: Standing, company: Company) -> Result:
    report = company.reports[-1]
    return Result(
        standing=standing,
        truck_fill=truck_fill(report),
        fines=fines_of(report),
        spent=report.weekly_costs.total_costs,
        nobody_trained=not any(
            each.weekly_costs.overhead.training_cost
            for each in company.reports
            if each.week >= FIRST_WEEK
        ),
    )


def truck_fill(report: WeeklyReport) -> float | None:
    if get_default_config().simulation.next_shipping_week(report.week) != report.week:
        return None
    ordered = sum(report.get_demand(product).total_demand for product in PRODUCTS)
    shipped = sum(
        report.inventory.get_products(product).demand_this_week for product in PRODUCTS
    )
    return shipped / ordered * 100 if ordered else 100.0


def fines_of(report: WeeklyReport) -> float:
    return sum(
        report.weekly_costs.get_product_costs(product).demand_penalty
        for product in PRODUCTS
    )


def _truck_and_training_facts(results: list[Result]) -> list[tuple[int, str]]:
    weakest_first = sorted(
        results,
        key=lambda each: (
            each.standing.efficiency if each.truck_fill is None else each.truck_fill,
            each.standing.number,
        ),
    )
    is_small = len(results) <= MOST_SHOWN_WHOLE
    facts = []
    for each in results if is_small else weakest_first[:MOST_WATCHED]:
        number = each.standing.number
        if each.truck_fill is not None and (is_small or each.fines):
            facts.append((number, _truck_fact(each.truck_fill, each.fines)))
        if each.nobody_trained:
            facts.append((number, say("Nobody has been trained since week 1.")))
    return facts


def _truck_fact(fill: float, fines: float) -> str:
    if not fines:
        return say("The truck left full.")
    return say(
        "The truck left {percent}% full, with {fines} in fines.",
        percent=int(fill),
        fines=f"${fines:,.0f}",
    )


def _movement_facts(results: list[Result]) -> list[tuple[int, str]]:
    moves = {each.standing.number: each.standing.movement or 0 for each in results}
    climb, drop = max(moves.values()), min(moves.values())
    facts = []
    for number, places in moves.items():
        if places == drop < 0:
            facts.append((number, _drop(-drop)))
        if places == climb > 0:
            facts.append((number, _climb(climb)))
    return facts


def _drop(places: int) -> str:
    return say_count(
        "Down {count} place, the biggest drop.",
        "Down {count} places, the biggest drop.",
        places,
    )


def _climb(places: int) -> str:
    return say_count(
        "Up {count} place, the biggest climb.",
        "Up {count} places, the biggest climb.",
        places,
    )


def _lead_facts(results: list[Result]) -> list[tuple[int, str]]:
    first = [each.standing for each in results if each.standing.place == 1]
    behind = [each.standing for each in results if each.standing.place > 1]
    if not behind:
        return []
    if len(first) > 1:
        return [(each.number, say("Level in first place.")) for each in first]
    lead = first[0].efficiency - behind[0].efficiency
    words = say_count(
        "In front by {count} points.",
        "In front by {count} points.",
        lead,
        count=f"{lead:.1f}",
    )
    return [(first[0].number, words)]
