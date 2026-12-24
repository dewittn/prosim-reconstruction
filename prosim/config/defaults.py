"""
Default configuration values for PROSIM simulation.

These values were derived from reverse-engineering the original PROSIM
simulation using spreadsheet analysis of DECS/REPT file pairs from a
2004 college course.

Values marked with (verified) have high confidence from multiple data points.
Values marked with (estimated) are reasonable assumptions that should be
validated and may need calibration.
Values marked with (derived-2025) were discovered through forensic analysis
of multiple REPT files in December 2025.

IMPORTANT CALIBRATION NOTE:
The original spreadsheet was tuned for ~Week 20 of a 24-week simulation.
Early weeks (1-4) reflect "blind" decision-making with no understanding of
the game mechanics, so data from those weeks may show artifacts of poor
decisions rather than true simulation behavior.
"""

from dataclasses import dataclass
from typing import Any

# =============================================================================
# PRODUCTION RATES (verified)
# =============================================================================

# Parts Department: raw materials -> parts
PARTS_PRODUCTION_RATES: dict[str, int] = {
    "X'": 60,  # BASE parts per productive hour (modified by operator proficiency)
    "Y'": 50,
    "Z'": 40,
}

# Assembly Department: parts -> products
ASSEMBLY_PRODUCTION_RATES: dict[str, int] = {
    "X": 40,  # BASE units per productive hour (modified by operator proficiency)
    "Y": 30,
    "Z": 20,
}

# =============================================================================
# REJECT RATE - QUALITY BUDGET RELATIONSHIP (derived-2025, VERIFIED Dec 2025)
# =============================================================================

# The reject rate is NOT constant - it varies with quality budget!
#
# REJECT FRACTION IS OF GROSS OUTPUT (VERIFIED via Discovery #19, Jul 2026):
# The reject rate is the fraction of GROSS production rejected; the report's
# "Production" column is NET good units (gross = net + rejects). At the $750
# budget in DECS14, the true reject fraction is 15.14% of gross, which
# reproduces all 9 operators' REPT14 rejects/net exactly. The old 17.8%
# constant was a net-vs-gross artifact (0.1514/(1-0.1514) ~= 0.178) and is
# WRONG for the hot path.
#
# Empirical data from 2004 spreadsheet (Graph-Table 1) shows LOGARITHMIC relationship:
#   Quality Budget $750  -> Reject Rate 15.14%   (verified exact vs REPT14, Discovery #19)
#   Quality Budget $850  -> Reject Rate 13.02%
#   Quality Budget $900  -> Reject Rate 12.10%
#   Quality Budget $1000 -> Reject Rate 10.00%
#   Quality Budget $1200 -> Reject Rate 7.94%
#   Quality Budget $1300 -> Reject Rate 7.36%
#   Quality Budget $2000 -> Reject Rate 4.00%
#   Quality Budget $2500 -> Reject Rate ~1.6% (floor region)
#
# The relationship follows diminishing returns - each dollar buys less reduction.
REJECT_RATE_CONFIG: dict[str, float] = {
    "base_rate": 0.1514,  # Reject rate at $750 quality budget (verified exact, Discovery #19)
    "base_budget": 750.0,  # Reference quality budget (curve is anchored here)
    "log_coefficient": 0.114,  # Slope of the logarithmic curve (empirical fit)
    "reduction_per_dollar": 0.00029,  # Linear approximation (actual relationship is logarithmic)
    "minimum_rate": 0.015,  # Floor - can't reduce rejects below ~1.5% (verified from Week 16 data)
    "maximum_rate": 0.50,  # Engineering guard (UNVERIFIED): reject fraction for a
    # non-positive / near-zero quality budget, where the log curve diverges.
    # The empirical data does not cover budgets below ~$100, so this ceiling is
    # a stability guard, not a verified value.
}


def calculate_reject_rate(quality_budget: float, use_logarithmic: bool = True) -> float:
    """
    Calculate reject rate (fraction of GROSS output) based on quality budget.

    The relationship is LOGARITHMIC (diminishing returns) based on empirical
    data from 2004 spreadsheet analysis. A linear approximation is available
    for simpler calculations.

    The logarithmic curve is anchored on the verified empirical point
    ($750 -> 15.14%), so it returns exactly the base_rate at the base_budget:

        reject_rate = base_rate - log_coefficient * ln(quality_budget / base_budget)

    This is equivalent to the older intercept form (~ 0.906 - 0.114*ln(budget))
    but pinned to the Discovery #19 anchor so replays match REPT14 exactly.

    Linear approximation:
        reject_rate = 0.1514 - ((quality_budget - 750) * 0.00029)

    Examples:
        $750 budget  -> 15.14% rejects (verified exact vs REPT14)
        $1000 budget -> ~11.9% rejects
        $2000 budget -> ~3.96% rejects
        $2500 budget -> ~1.5% rejects (floor)

    Args:
        quality_budget: The quality planning budget in dollars
        use_logarithmic: If True, use logarithmic formula (default). If False, use linear.

    Returns:
        Reject rate as a decimal fraction of gross (e.g., 0.10 for 10%)
    """
    import math

    base_rate = REJECT_RATE_CONFIG["base_rate"]
    base_budget = REJECT_RATE_CONFIG["base_budget"]
    minimum_rate = REJECT_RATE_CONFIG["minimum_rate"]
    maximum_rate = REJECT_RATE_CONFIG["maximum_rate"]

    # The logarithmic curve diverges as budget -> 0; a non-positive budget has
    # no verified reject rate, so fall back to the (unverified) ceiling guard.
    if quality_budget <= 0:
        return maximum_rate

    if use_logarithmic:
        # Logarithmic fit anchored on the verified ($750 -> 15.14%) empirical point.
        rate = base_rate - REJECT_RATE_CONFIG["log_coefficient"] * math.log(
            quality_budget / base_budget
        )
    else:
        # Linear approximation
        rate = base_rate - (
            (quality_budget - base_budget) * REJECT_RATE_CONFIG["reduction_per_dollar"]
        )

    return max(minimum_rate, min(maximum_rate, rate))


REJECT_RATE: float = REJECT_RATE_CONFIG["base_rate"]

# =============================================================================
# BILL OF MATERIALS (verified)
# =============================================================================

BOM: dict[str, dict[str, int]] = {
    "X": {"X'": 1},
    "Y": {"X'": 1, "Y'": 1},
    "Z": {"X'": 1, "Y'": 1, "Z'": 1},
}

SHARE_OF_NEW_PARTS_USABLE: float = 0.80
PART_SHORTAGE_ORDER: list[str] = ["Z'", "Y'", "X'"]

# Raw materials consumed per GROSS part, by type (VERIFIED via Discovery #19).
# RM units used = gross parts * per-type factor. In REPT14, gross X' (7625) * 1
# + gross Y' (1312) * 2 = 10249 ~= reported RM used 10247 (rounding).
RAW_MATERIALS_PER_PART: dict[str, float] = {
    "X'": 1.0,  # RM units per gross X' part
    "Y'": 2.0,  # RM units per gross Y' part
    "Z'": 3.0,  # RM units per gross Z' part
}

# Weighted-average raw-material unit price (VERIFIED via Discovery #19).
# REPT14 RM cost 11700 / ~10249 units ~= $1.1416/unit. This is a blended
# average over the full purchase-price history; the per-type RM prices remain
# UNRESOLVED, so only the weighted-average figure is used.
RAW_MATERIALS_WEIGHTED_AVG_UNIT_PRICE: float = 1.1416

# =============================================================================
# LEAD TIMES (verified from presentations)
# =============================================================================

ROUNDING_DUST: float = 1e-6

LEAD_TIMES: dict[str, int] = {
    "raw_materials_regular": 3,  # weeks
    "raw_materials_expedited": 1,  # weeks
    "purchased_parts": 1,  # weeks
}

ORDERING_COSTS: dict[str, float] = {
    "raw_material_order": 1200.0,
    "parts_order": 400.0,
}

PURCHASED_PART_PRICES: dict[str, float] = {"X'": 2.55, "Y'": 4.43, "Z'": 6.45}

# =============================================================================
# OPERATOR TRAINING SYSTEM (VERIFIED Dec 2025)
# =============================================================================
#
# Training system discovered through forensic analysis of ProsimTable.xls and
# verified against XTC game state files with 0.2% average error.
#
# Each operator has:
# 1. Quality Tier (0-9): Fixed innate ability assigned at hire
# 2. Training Level (0-10): Advances with weeks of continuous work
#
# Efficiency = TRAINING_MATRIX[quality_tier][training_level]
#
# OPERATOR CEILING (Dec 2025):
# Each operator has a maximum efficiency ceiling determined by Quality Tier.
# Training improves efficiency but CANNOT exceed the tier's maximum (rightmost
# column in the matrix).

# Training level names for reference
TRAINING_LEVELS: list[str] = [
    "Untrained",
    "A",
    "B",
    "C",
    "D",
    "E",
    "F",
    "G",
    "H",
    "I",
    "J",
]
MAX_TRAINING_LEVEL: int = len(TRAINING_LEVELS) - 1

# Exact training matrix from reverse-engineered spreadsheet (2004)
# Verified against XTC game state files (Dec 2025)
# Row = Quality Tier (0-9), Column = Training Level (0-10)
# Values are efficiency percentages
TRAINING_MATRIX: dict[int, list[int]] = {
    #        Untr,  A,   B,   C,   D,   E,   F,   G,   H,   I,   J
    0: [20, 61, 79, 89, 96, 100, 103, 106, 108, 109, 109],
    1: [21, 63, 81, 91, 98, 103, 106, 109, 111, 112, 112],
    2: [21, 64, 82, 93, 100, 104, 108, 110, 112, 114, 114],
    3: [21, 64, 83, 94, 101, 106, 109, 112, 114, 116, 116],
    4: [21, 65, 84, 95, 102, 107, 110, 113, 115, 117, 117],
    5: [22, 66, 85, 96, 103, 108, 111, 114, 116, 118, 118],
    6: [22, 66, 85, 96, 104, 108, 112, 115, 117, 118, 118],
    7: [22, 66, 86, 97, 104, 109, 112, 115, 117, 119, 119],
    8: [22, 67, 86, 97, 104, 109, 113, 116, 118, 120, 120],
    9: [22, 67, 87, 98, 105, 110, 113, 116, 118, 120, 120],
}
MAX_QUALITY_TIER: int = max(TRAINING_MATRIX)


def get_operator_efficiency(quality_tier: int, training_level: int) -> float:
    """
    Get operator efficiency based on quality tier and training level.

    Args:
        quality_tier: 0-9, operator's innate ability (fixed at hire)
        training_level: 0-10, weeks of continuous work (0=untrained, 10=J=max)

    Returns:
        Efficiency as decimal (e.g., 1.03 for 103%)

    Example:
        >>> get_operator_efficiency(5, 4)  # Tier 5, Level D
        1.03

    Verified against XTC game state files (Dec 2025) with 0.2% avg error.
    """
    tier = max(0, min(MAX_QUALITY_TIER, quality_tier))
    level = max(0, min(MAX_TRAINING_LEVEL, training_level))
    return TRAINING_MATRIX[tier][level] / 100.0


@dataclass(frozen=True)
class WorkerProfile:
    quality_tier: int
    starting_level: int
    proficiency: float
    is_estimate: bool = True


WORKERS: dict[int, WorkerProfile] = {
    1: WorkerProfile(6, 2, 0.972),
    2: WorkerProfile(5, 1, 1.070),
    3: WorkerProfile(9, 5, 1.111),
    4: WorkerProfile(5, 1, 1.016),
    5: WorkerProfile(5, 1, 0.987),
    6: WorkerProfile(9, 5, 0.827),
    7: WorkerProfile(9, 5, 0.942),
    8: WorkerProfile(2, 1, 0.947),
    9: WorkerProfile(2, 1, 1.007),
    10: WorkerProfile(5, 1, 0.965),
    11: WorkerProfile(5, 1, 1.015),
    12: WorkerProfile(6, 0, 1.150),
    13: WorkerProfile(3, 0, 1.186),
    14: WorkerProfile(2, 1, 0.950),
    15: WorkerProfile(8, 1, 0.800),
    16: WorkerProfile(1, 1, 1.100),
    17: WorkerProfile(7, 0, 1.180),
    18: WorkerProfile(5, 1, 1.025),
    19: WorkerProfile(7, 1, 1.058),
    20: WorkerProfile(3, 1, 0.900),
    21: WorkerProfile(9, 0, 1.200),
    22: WorkerProfile(0, 1, 1.050),
    23: WorkerProfile(5, 1, 0.880),
    24: WorkerProfile(8, 1, 1.020),
    25: WorkerProfile(4, 0, 1.220),
    26: WorkerProfile(5, 1, 1.094),
    27: WorkerProfile(6, 1, 0.780),
    28: WorkerProfile(9, 1, 1.050),
}

FIRST_HIREABLE_WORKER: int = 10

SETUP_HOURS: dict[str, float] = {"X": 2.0, "Y": 3.0, "Z": 4.0}
SETUP_COST_PER_HOUR: float = 20.0

WORKFORCE_COSTS: dict[str, float] = {
    "hiring_cost": 300.0,
    "layoff_cost_per_week": 200.0,
    "termination_cost": 400.0,
    "training_cost_per_worker": 200.0,
}

WEEKS_OFF_BEFORE_LEAVING: int = 2

# =============================================================================
# LABOR RATES (derived-2025)
# =============================================================================

# From ProSim_intro.ppt: "9 operators needed: $10/hour"
# LABOR BASIS (VERIFIED via Discovery #19): labor is charged on SCHEDULED hours
# (not productive/efficiency-adjusted hours), plus an overtime premium of 0.5x
# the regular rate on hours above 40. This reproduces REPT14's labor exactly:
# per-operator scheduled*10 + max(0, sched-40)*5 sums to X=2300, Y=1700, total 4000.
LABOR_RATES: dict[str, float] = {
    "regular_hourly": 10.0,  # $ per hour (verified from PPT)
    "overtime_multiplier": 1.5,  # Time and a half above 40 hours (verified: matches REPT14)
}

# =============================================================================
# FIXED COSTS (verified from week1.txt)
# =============================================================================

FIXED_COSTS: dict[str, float] = {
    "fixed_expense_per_week": 1500.0,
}

# =============================================================================
# MACHINE REPAIR - MAINTENANCE BUDGET RELATIONSHIP (derived-2025)
# =============================================================================

# Machine repair is stochastic but influenced by maintenance budget
# Evidence:
#   Maint Budget $500, Repair occurred ($400)
#   Maint Budget $500, No repair
#   Maint Budget $550, No repair
MACHINE_REPAIR_CONFIG: dict[str, Any] = {
    "base_probability": 0.15,  # Base probability per machine per week (~10-15%)
    "base_maintenance_budget": 500.0,
    "probability_reduction_per_dollar": 0.0001,  # Higher budget = lower probability
}


def calculate_repair_probability(maintenance_budget: float) -> float:
    """
    Calculate machine repair probability based on maintenance budget.

    Hypothesis: Higher maintenance budget reduces repair probability.

    Examples:
        $500 budget  -> ~10% repair probability
        $1000 budget -> ~5% repair probability
        $1500 budget -> ~0% repair probability
    """
    base_prob = float(MACHINE_REPAIR_CONFIG["base_probability"])
    base_budget = float(MACHINE_REPAIR_CONFIG["base_maintenance_budget"])
    reduction_rate = float(MACHINE_REPAIR_CONFIG["probability_reduction_per_dollar"])

    prob = base_prob - ((maintenance_budget - base_budget) * reduction_rate)
    return max(0.0, min(1.0, prob))


MACHINE_REPAIR: dict[str, float] = {
    "probability_per_machine_per_week": 0.10,
    "cost_per_repair": 400.0,
    "share_of_hours_lost": 0.10,
}

# =============================================================================
# CARRYING COSTS (VERIFIED per-type via Discovery #19)
# =============================================================================

# Carrying cost is VALUE-SCALED per type, not flat. Verified against REPT14
# ending inventories (each rate * ending inventory reproduces the reported
# per-type carrying cost exactly):
#   parts:    X' 3348*0.05=167, Y' 223*0.09=20, Z' 1917*0.13=249
#   products: X 3999*0.10=400,  Y 2630*0.23=605, Z 1317*0.42=553
PARTS_CARRYING_RATES: dict[str, float] = {
    "X'": 0.05,  # per X' part per week
    "Y'": 0.09,  # per Y' part per week
    "Z'": 0.13,  # per Z' part per week
}

PRODUCTS_CARRYING_RATES: dict[str, float] = {
    "X": 0.10,  # per X product per week
    "Y": 0.23,  # per Y product per week
    "Z": 0.42,  # per Z product per week
}

CARRYING_COST_RATES: dict[str, Any] = {
    "raw_materials": 0.03,
    "parts": PARTS_CARRYING_RATES,  # per-type, verified
    "products": PRODUCTS_CARRYING_RATES,  # per-type, verified
}

STANDARD_COSTS: dict[str, float] = {"X": 3.22, "Y": 7.56, "Z": 13.93}

LATE_PRODUCT_PENALTIES: dict[str, float] = {"X": 0.65, "Y": 1.50, "Z": 2.80}

EQUIPMENT_COST_PER_HOUR: float = 20.0
HIGHER_PRICED_ASSEMBLY_MACHINE: int = 5
HIGHER_PRICED_ASSEMBLY_MACHINE_COST_PER_HOUR: float = 40.0

# =============================================================================
# DEMAND PARAMETERS (from presentations)
# =============================================================================

DEMAND: dict[str, Any] = {
    "base_demand": {"X": 8467.0, "Y": 6973.0, "Z": 5475.0},
    "forecast_std_dev_weeks_out": {
        4: 300,  # 4+ weeks out
        3: 300,
        2: 200,
        1: 100,  # 1 week out
        0: 0,  # shipping week (known)
    },
    # Trend values for EWMA forecasting (from prosim_forecasting.htm)
    "trend_values": {
        "X": 328,
        "Y": 220,
        "Z": 169,
    },
}

# =============================================================================
# SIMULATION STRUCTURE (verified)
# =============================================================================

SIMULATION: dict[str, Any] = {
    "parts_machines": 4,
    "assembly_machines": 5,
    "starting_operators": 9,  # From PPT: "9 operators needed"
    "min_scheduled_hours": 20.0,
    "max_scheduled_hours": 60.0,
    "regular_hours": 40,
    "shipping_frequency": 4,  # every 4 weeks (monthly)
}

# =============================================================================
# AGGREGATE CONFIG
# =============================================================================

DEFAULT_CONFIG: dict[str, Any] = {
    "production": {
        "parts_rates": PARTS_PRODUCTION_RATES,
        "assembly_rates": ASSEMBLY_PRODUCTION_RATES,
        "reject_rate": REJECT_RATE,
        "reject_rate_config": REJECT_RATE_CONFIG,
        "bom": BOM,
        "raw_materials_per_part": RAW_MATERIALS_PER_PART,
        "setup_hours": SETUP_HOURS,
    },
    "logistics": {
        "lead_times": LEAD_TIMES,
        "ordering": ORDERING_COSTS,
    },
    "workforce": {
        "training_matrix": TRAINING_MATRIX,  # VERIFIED: 11 levels × 10 tiers
        "training_levels": TRAINING_LEVELS,
        "workers": WORKERS,
        "costs": WORKFORCE_COSTS,
        "weeks_off_before_leaving": WEEKS_OFF_BEFORE_LEAVING,
    },
    "equipment": {
        "repair": MACHINE_REPAIR,
        "repair_config": MACHINE_REPAIR_CONFIG,
        "cost_per_hour": EQUIPMENT_COST_PER_HOUR,
        "higher_priced_assembly_machine": HIGHER_PRICED_ASSEMBLY_MACHINE,
        "higher_priced_assembly_machine_cost_per_hour": (
            HIGHER_PRICED_ASSEMBLY_MACHINE_COST_PER_HOUR
        ),
    },
    "costs": {
        "fixed": FIXED_COSTS,
        "carrying": CARRYING_COST_RATES,
        "labor": LABOR_RATES,
        "setup_per_hour": SETUP_COST_PER_HOUR,
        "purchased_parts": PURCHASED_PART_PRICES,
        "late_products": LATE_PRODUCT_PENALTIES,
        "standard": STANDARD_COSTS,
    },
    "demand": DEMAND,
    "simulation": SIMULATION,
}
