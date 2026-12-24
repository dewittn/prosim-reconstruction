from collections.abc import Iterable, Mapping

from prosim.models.company import Company
from prosim.models.report import PerformanceMetrics


def score_week(
    standard_costs: Mapping[str, float],
    good_products: Mapping[str, float],
    actual_costs: float,
    units_ordered: float = 0.0,
    units_on_time: float = 0.0,
) -> PerformanceMetrics:
    return _measure(
        standard_costs=sum(
            standard_costs[product] * made for product, made in good_products.items()
        ),
        actual_costs=actual_costs,
        finished_products=sum(good_products.values()),
        units_ordered=units_ordered,
        units_on_time=units_on_time,
    )


def score_since_week_1(
    before: PerformanceMetrics | None, week: PerformanceMetrics
) -> PerformanceMetrics:
    before = before or PerformanceMetrics()
    return _measure(
        standard_costs=before.total_standard_costs + week.total_standard_costs,
        actual_costs=before.total_actual_costs + week.total_actual_costs,
        finished_products=before.finished_products + week.finished_products,
        units_ordered=before.units_ordered + week.units_ordered,
        units_on_time=before.units_on_time + week.units_on_time,
    )


def units_shipped_on_time(shipped: float, carried_over: float) -> float:
    return max(0.0, shipped - carried_over)


def rank_companies(companies: Iterable[Company]) -> list[Company]:
    return sorted(
        companies,
        key=lambda company: (-_efficiency_since_week_1(company), company.company_id),
    )


def _efficiency_since_week_1(company: Company) -> float:
    report = company.latest_report
    return report.cumulative_performance.percent_efficiency if report else 0.0


def _measure(
    standard_costs: float,
    actual_costs: float,
    finished_products: float,
    units_ordered: float,
    units_on_time: float,
) -> PerformanceMetrics:
    return PerformanceMetrics(
        total_standard_costs=standard_costs,
        total_actual_costs=actual_costs,
        percent_efficiency=(
            standard_costs / actual_costs * 100 if actual_costs else 0.0
        ),
        variance_per_unit=(
            (standard_costs - actual_costs) / finished_products
            if round(finished_products)
            else 0.0
        ),
        on_time_delivery=(
            units_on_time / units_ordered * 100 if units_ordered else None
        ),
        finished_products=finished_products,
        units_ordered=units_ordered,
        units_on_time=units_on_time,
    )
