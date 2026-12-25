from dataclasses import dataclass
from typing import Any

from prosim.config.defaults import (
    ASSEMBLY_PRODUCTION_RATES,
    EQUIPMENT_COST_PER_HOUR,
    FIXED_COSTS,
    LABOR_RATES,
    MACHINE_REPAIR,
    PARTS_PRODUCTION_RATES,
    WORKFORCE_COSTS,
)
from prosim.config.schema import ProsimConfig, get_default_config
from prosim.models.report import MachineProduction, WeeklyReport


@dataclass
class ProductionRateAnalysis:
    part_type: str
    total_productive_hours: float
    total_gross_production: float
    total_rejects: float
    total_net_production: float
    observed_rate: float
    expected_rate: float
    rate_ratio: float
    reject_rate: float


@dataclass
class RejectRateAnalysis:
    week: int
    company_id: int
    total_production: float
    total_rejects: float
    reject_rate: float
    quality_budget: float | None
    maintenance_budget: float | None


@dataclass
class CalibrationReport:
    production_analysis: list[ProductionRateAnalysis]
    reject_analysis: list[RejectRateAnalysis]
    efficiency_analysis: dict[str, float]
    cost_analysis: dict[str, float]
    recommended_config_updates: dict[str, Any]


def analyze_reject_rate_from_report(
    report: WeeklyReport,
    quality_budget: float | None = None,
) -> RejectRateAnalysis:
    all_production = (
        report.production.parts_department + report.production.assembly_department
    )

    total_production = sum(mp.gross_production for mp in all_production)
    total_rejects = sum(mp.rejects for mp in all_production)

    reject_rate = total_rejects / total_production if total_production > 0 else 0.0

    return RejectRateAnalysis(
        week=report.week,
        company_id=report.company_id,
        total_production=total_production,
        total_rejects=total_rejects,
        reject_rate=reject_rate,
        quality_budget=quality_budget,
        maintenance_budget=None,
    )


def analyze_production_rates_from_report(
    report: WeeklyReport,
    config: ProsimConfig | None = None,
) -> list[ProductionRateAnalysis]:
    production = (config or get_default_config()).production
    expected_rates = {**production.parts_rates, **production.assembly_rates}

    machines_by_type: dict[str, list[MachineProduction]] = {}
    for mp in _running_machines(report):
        machines_by_type.setdefault(mp.part_type, []).append(mp)

    return [
        _analyze_part_type(part_type, machines, float(expected_rates[part_type]))
        for part_type, machines in machines_by_type.items()
    ]


def _running_machines(report: WeeklyReport) -> list[MachineProduction]:
    machines = (
        report.production.parts_department + report.production.assembly_department
    )
    return [mp for mp in machines if mp.scheduled_hours > 0]


def _analyze_part_type(
    part_type: str, machines: list[MachineProduction], expected_rate: float
) -> ProductionRateAnalysis:
    productive_hours = sum(mp.productive_hours for mp in machines)
    gross = sum(mp.gross_production for mp in machines)
    rejects = sum(mp.rejects for mp in machines)
    observed_rate = gross / productive_hours if productive_hours > 0 else 0.0

    return ProductionRateAnalysis(
        part_type=part_type,
        total_productive_hours=productive_hours,
        total_gross_production=gross,
        total_rejects=rejects,
        total_net_production=gross - rejects,
        observed_rate=observed_rate,
        expected_rate=expected_rate,
        rate_ratio=observed_rate / expected_rate if expected_rate > 0 else 0.0,
        reject_rate=rejects / gross if gross > 0 else 0.0,
    )


def derive_equipment_rate_from_costs(
    total_equipment_cost: float,
    total_scheduled_hours: float,
) -> float:
    if total_scheduled_hours == 0:
        return 0.0
    return total_equipment_cost / total_scheduled_hours


def derive_raw_material_cost_per_unit(
    total_rm_cost: float,
    total_rm_consumed: float,
) -> float:
    if total_rm_consumed == 0:
        return 0.0
    return total_rm_cost / total_rm_consumed


def derive_carrying_cost_rates(
    parts_carrying_cost: float,
    products_carrying_cost: float,
    avg_parts_inventory: float,
    avg_products_inventory: float,
) -> tuple[float, float]:
    parts_rate = (
        parts_carrying_cost / avg_parts_inventory if avg_parts_inventory > 0 else 0.0
    )
    products_rate = (
        products_carrying_cost / avg_products_inventory
        if avg_products_inventory > 0
        else 0.0
    )
    return parts_rate, products_rate


CALIBRATION_DATA = {
    "reject_rates_by_company": {12: 0.106, 13: 0.130, 14: 0.151},
    "verified_costs": {
        "labor_hourly": LABOR_RATES["regular_hourly"],
        "equipment_hourly": EQUIPMENT_COST_PER_HOUR,
        "repair_per_incident": MACHINE_REPAIR["cost_per_repair"],
        "hiring_per_worker": WORKFORCE_COSTS["hiring_cost"],
        "layoff_per_week": WORKFORCE_COSTS["layoff_cost_per_week"],
        "termination": WORKFORCE_COSTS["termination_cost"],
        "fixed_expense": FIXED_COSTS["fixed_expense_per_week"],
        "training_per_worker": WORKFORCE_COSTS["training_cost_per_worker"],
    },
    "production_rates": {
        "parts": PARTS_PRODUCTION_RATES,
        "assembly": ASSEMBLY_PRODUCTION_RATES,
    },
    "observed_efficiencies": {
        "week1_parts_department": [0.925, 0.8325, 0.925, 0.925],
        "week1_assembly_department": [1.0, 1.0, 1.0, 1.0, 0.90],
        "min_observed_week1": 0.8325,
        "max_observed_week1": 1.00,
        "min_observed_company14": 0.58,
        "notes": (
            "Share of scheduled hours worked: 83-100% in week 1, and as low as "
            "58% for company 14 in week 2."
        ),
    },
}


def analyze_operator_efficiency_from_report(
    report: WeeklyReport,
) -> dict[str, list[float]]:
    efficiencies: dict[str, list[float]] = {
        "parts": [],
        "assembly": [],
    }

    for mp in report.production.parts_department:
        if mp.scheduled_hours > 0:
            eff = mp.productive_hours / mp.scheduled_hours
            efficiencies["parts"].append(eff)

    for mp in report.production.assembly_department:
        if mp.scheduled_hours > 0:
            eff = mp.productive_hours / mp.scheduled_hours
            efficiencies["assembly"].append(eff)

    return efficiencies


def infer_training_status_from_efficiency(
    efficiency: float,
    trained_threshold: float = 0.95,
) -> str:
    if efficiency >= trained_threshold:
        return "trained"
    return "untrained"


def calculate_efficiency_statistics(
    efficiencies: list[float],
) -> dict[str, float]:
    if not efficiencies:
        return {
            "min": 0.0,
            "max": 0.0,
            "mean": 0.0,
            "trained_count": 0,
            "untrained_count": 0,
        }

    trained_count = sum(1 for e in efficiencies if e >= 0.95)
    untrained_count = len(efficiencies) - trained_count

    return {
        "min": min(efficiencies),
        "max": max(efficiencies),
        "mean": sum(efficiencies) / len(efficiencies),
        "trained_count": trained_count,
        "untrained_count": untrained_count,
    }


# ==============================================================================
# COST PARAMETER CALIBRATION
# ==============================================================================


def derive_labor_rate_from_report(
    report: WeeklyReport,
) -> float:
    total_labor = (
        report.weekly_costs.x_costs.labor
        + report.weekly_costs.y_costs.labor
        + report.weekly_costs.z_costs.labor
    )

    total_hours = 0.0
    for mp in report.production.parts_department:
        total_hours += mp.scheduled_hours
    for mp in report.production.assembly_department:
        total_hours += mp.scheduled_hours

    if total_hours == 0:
        return 0.0

    return total_labor / total_hours


def derive_cost_rates_from_report(
    report: WeeklyReport,
) -> dict[str, float]:
    wc = report.weekly_costs

    total_hours = 0.0
    for mp in report.production.parts_department:
        total_hours += mp.scheduled_hours
    for mp in report.production.assembly_department:
        total_hours += mp.scheduled_hours

    rm = report.inventory.raw_materials
    rm_cost = (
        wc.x_costs.raw_materials + wc.y_costs.raw_materials + wc.z_costs.raw_materials
    )
    rm_rate = rm_cost / rm.used_in_production if rm.used_in_production > 0 else 0.0

    return {
        "labor_hourly": (wc.x_costs.labor + wc.y_costs.labor + wc.z_costs.labor)
        / total_hours
        if total_hours > 0
        else 0.0,
        "equipment_hourly": (
            wc.x_costs.equipment_usage
            + wc.y_costs.equipment_usage
            + wc.z_costs.equipment_usage
        )
        / total_hours
        if total_hours > 0
        else 0.0,
        "raw_materials_per_unit": rm_rate,
        "fixed_expense": wc.overhead.fixed_expense,
        "quality_planning": wc.overhead.quality_planning,
        "plant_maintenance": wc.overhead.plant_maintenance,
    }


# ==============================================================================
# STOCHASTIC ELEMENT HANDLING
# ==============================================================================


def estimate_machine_repair_probability_from_reports(
    reports: list[WeeklyReport],
) -> float:
    total_repairs = 0.0
    total_machine_weeks = 0

    for report in reports:
        repair_cost = (
            report.weekly_costs.x_costs.machine_repair
            + report.weekly_costs.y_costs.machine_repair
            + report.weekly_costs.z_costs.machine_repair
        )
        repairs_this_week = repair_cost / 400.0 if repair_cost > 0 else 0.0
        total_repairs += repairs_this_week

        total_machine_weeks += len(_running_machines(report))

    if total_machine_weeks == 0:
        return 0.10

    return total_repairs / total_machine_weeks


def get_stochastic_config(
    repair_probability: float = 0.10,
    demand_variance_enabled: bool = True,
    random_seed: int | None = None,
) -> dict[str, Any]:
    return {
        "machine_repair_probability": repair_probability,
        "demand_variance_enabled": demand_variance_enabled,
        "random_seed": random_seed,
    }


# ==============================================================================
# PRODUCTION FORMULA VERIFICATION
# ==============================================================================


def verify_production_formula(
    scheduled_hours: float,
    setup_hours: float,
    efficiency: float,
    production_rate: float,
    reject_rate: float,
) -> dict[str, float]:
    productive_hours = max(0.0, scheduled_hours - setup_hours)
    gross_production = productive_hours * efficiency * production_rate
    rejects = gross_production * reject_rate
    net_production = gross_production - rejects

    return {
        "scheduled_hours": scheduled_hours,
        "setup_hours": setup_hours,
        "efficiency": efficiency,
        "productive_hours": productive_hours,
        "production_rate": production_rate,
        "gross_production": gross_production,
        "reject_rate": reject_rate,
        "rejects": rejects,
        "net_production": net_production,
    }
