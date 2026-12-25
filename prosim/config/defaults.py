from dataclasses import dataclass
from typing import Any

# =============================================================================
# PRODUCTION RATES (verified)
# =============================================================================

PARTS_PRODUCTION_RATES: dict[str, int] = {
    "X'": 60,
    "Y'": 50,
    "Z'": 40,
}

ASSEMBLY_PRODUCTION_RATES: dict[str, int] = {
    "X": 40,
    "Y": 30,
    "Z": 20,
}

# =============================================================================
# REJECT RATE - QUALITY BUDGET RELATIONSHIP (derived-2025, VERIFIED Dec 2025)
# =============================================================================

REJECT_RATE_CONFIG: dict[str, float] = {
    "base_rate": 0.1514,
    "base_budget": 750.0,
    "log_coefficient": 0.114,
    "reduction_per_dollar": 0.00029,
    "minimum_rate": 0.015,
    "maximum_rate": 0.50,
}


def calculate_reject_rate(quality_budget: float, use_logarithmic: bool = True) -> float:
    import math

    base_rate = REJECT_RATE_CONFIG["base_rate"]
    base_budget = REJECT_RATE_CONFIG["base_budget"]
    minimum_rate = REJECT_RATE_CONFIG["minimum_rate"]
    maximum_rate = REJECT_RATE_CONFIG["maximum_rate"]

    if quality_budget <= 0:
        return maximum_rate

    if use_logarithmic:
        rate = base_rate - REJECT_RATE_CONFIG["log_coefficient"] * math.log(
            quality_budget / base_budget
        )
    else:
        rate = base_rate - (
            (quality_budget - base_budget) * REJECT_RATE_CONFIG["reduction_per_dollar"]
        )

    return max(minimum_rate, min(maximum_rate, rate))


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

RAW_MATERIALS_PER_PART: dict[str, float] = {
    "X'": 1.0,
    "Y'": 2.0,
    "Z'": 3.0,
}

RAW_MATERIALS_WEIGHTED_AVG_UNIT_PRICE: float = 1.1416

# =============================================================================
# LEAD TIMES (verified from presentations)
# =============================================================================

ROUNDING_DUST: float = 1e-6

LEAD_TIMES: dict[str, int] = {
    "raw_materials_regular": 3,
    "raw_materials_expedited": 1,
    "purchased_parts": 1,
}

ORDERING_COSTS: dict[str, float] = {
    "raw_material_order": 1200.0,
    "parts_order": 400.0,
}

PURCHASED_PART_PRICES: dict[str, float] = {"X'": 2.55, "Y'": 4.43, "Z'": 6.45}

# =============================================================================
# OPERATOR TRAINING SYSTEM (VERIFIED Dec 2025)
# =============================================================================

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

TRAINING_MATRIX: dict[int, list[int]] = {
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

LABOR_RATES: dict[str, float] = {
    "regular_hourly": 10.0,
    "overtime_multiplier": 1.5,
}

# =============================================================================
# FIXED COSTS (verified from week1.txt)
# =============================================================================

FIXED_COSTS: dict[str, float] = {
    "fixed_expense_per_week": 1500.0,
}

MACHINE_REPAIR: dict[str, float] = {
    "probability_per_machine_per_week": 0.10,
    "cost_per_repair": 400.0,
    "share_of_hours_lost": 0.10,
}

# =============================================================================
# CARRYING COSTS (VERIFIED per-type via Discovery #19)
# =============================================================================

PARTS_CARRYING_RATES: dict[str, float] = {
    "X'": 0.05,
    "Y'": 0.09,
    "Z'": 0.13,
}

PRODUCTS_CARRYING_RATES: dict[str, float] = {
    "X": 0.10,
    "Y": 0.23,
    "Z": 0.42,
}

CARRYING_COST_RATES: dict[str, Any] = {
    "raw_materials": 0.03,
    "parts": PARTS_CARRYING_RATES,
    "products": PRODUCTS_CARRYING_RATES,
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
    "order_std_dev": 300,
    "forecast_std_dev_weeks_out": {
        4: 300,
        3: 300,
        2: 200,
        1: 100,
        0: 0,
    },
}

# =============================================================================
# SIMULATION STRUCTURE (verified)
# =============================================================================

SIMULATION: dict[str, Any] = {
    "parts_machines": 4,
    "assembly_machines": 5,
    "starting_operators": 9,
    "min_scheduled_hours": 20.0,
    "max_scheduled_hours": 60.0,
    "regular_hours": 40,
    "shipping_frequency": 4,
}

RIVAL_STYLES: dict[str, dict[str, float]] = {
    "conservative": {
        "quality_budget": 875.0,
        "maintenance_budget": 650.0,
        "most_hours": 40.0,
        "trainees_per_week": 1,
        "last_training_week": 12,
        "weeks_of_raw_material": 2,
    },
    "balanced": {
        "quality_budget": 1000.0,
        "maintenance_budget": 700.0,
        "most_hours": 48.0,
        "trainees_per_week": 2,
        "last_training_week": 12,
        "weeks_of_raw_material": 2,
    },
    "aggressive": {
        "quality_budget": 1200.0,
        "maintenance_budget": 800.0,
        "most_hours": 60.0,
        "trainees_per_week": 9,
        "last_training_week": 10,
        "weeks_of_raw_material": 3,
    },
}

# =============================================================================
# AGGREGATE CONFIG
# =============================================================================

DEFAULT_CONFIG: dict[str, Any] = {
    "production": {
        "parts_rates": PARTS_PRODUCTION_RATES,
        "assembly_rates": ASSEMBLY_PRODUCTION_RATES,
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
        "training_matrix": TRAINING_MATRIX,
        "training_levels": TRAINING_LEVELS,
        "workers": WORKERS,
        "costs": WORKFORCE_COSTS,
        "weeks_off_before_leaving": WEEKS_OFF_BEFORE_LEAVING,
    },
    "equipment": {
        "repair": MACHINE_REPAIR,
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
    "rivals": RIVAL_STYLES,
}
