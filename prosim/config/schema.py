"""
Configuration schema for PROSIM simulation.

Provides Pydantic models for configuration validation and type safety.
All configuration parameters are documented with their sources
(verified from original data vs estimated/needs calibration).
"""

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from prosim.config.defaults import (
    ASSEMBLY_PRODUCTION_RATES,
    BOM,
    CARRYING_COST_RATES,
    DEMAND,
    EQUIPMENT_COST_PER_HOUR,
    FIXED_COSTS,
    HIGHER_PRICED_ASSEMBLY_MACHINE,
    HIGHER_PRICED_ASSEMBLY_MACHINE_COST_PER_HOUR,
    LABOR_RATES,
    LATE_PRODUCT_PENALTIES,
    LEAD_TIMES,
    MACHINE_REPAIR,
    ORDERING_COSTS,
    PART_SHORTAGE_ORDER,
    PARTS_PRODUCTION_RATES,
    PURCHASED_PART_PRICES,
    RAW_MATERIALS_PER_PART,
    RAW_MATERIALS_WEIGHTED_AVG_UNIT_PRICE,
    RIVAL_STYLES,
    SETUP_COST_PER_HOUR,
    SETUP_HOURS,
    SHARE_OF_NEW_PARTS_USABLE,
    SIMULATION,
    STANDARD_COSTS,
    WEEKS_OFF_BEFORE_LEAVING,
    WORKFORCE_COSTS,
)


class ProductionRatesConfig(BaseModel):
    """Production rates configuration."""

    parts_rates: dict[str, int] = Field(
        default=PARTS_PRODUCTION_RATES,
        description="Parts per productive hour by part type (verified)",
    )
    assembly_rates: dict[str, int] = Field(
        default=ASSEMBLY_PRODUCTION_RATES,
        description="Products per productive hour by product type (verified)",
    )
    bom: dict[str, dict[str, int]] = Field(
        default=BOM,
        description="Parts used by each product (Discovery #20)",
    )
    raw_materials_per_part: dict[str, float] = Field(
        default=RAW_MATERIALS_PER_PART,
        description="Raw material units consumed per gross part by type (verified, Discovery #19)",
    )
    raw_materials_weighted_avg_unit_price: float = Field(
        default=RAW_MATERIALS_WEIGHTED_AVG_UNIT_PRICE,
        ge=0.0,
        description=(
            "Blended weighted-average RM unit price (verified vs REPT14, "
            "Discovery #19); per-type RM prices remain unresolved"
        ),
    )
    setup_hours: dict[str, float] = Field(
        default=SETUP_HOURS,
        description="Hours to change a machine over to each product or its part",
    )
    share_of_new_parts_usable: float = Field(
        default=SHARE_OF_NEW_PARTS_USABLE,
        ge=0.0,
        le=1.0,
        description="Share of a week's good parts assembly can use that same week",
    )
    part_shortage_order: list[str] = Field(
        default=PART_SHORTAGE_ORDER,
        description="Order in which short parts cut assembly hours",
    )


class LogisticsConfig(BaseModel):
    """Lead times and shipping configuration."""

    lead_times: dict[str, int] = Field(
        default=LEAD_TIMES,
        description="Lead times in weeks by order type (verified)",
    )
    raw_material_order_cost: float = Field(
        default=ORDERING_COSTS["raw_material_order"],
        ge=0.0,
        description="Cost of each raw material order, regular or rush",
    )
    parts_order_cost: float = Field(
        default=ORDERING_COSTS["parts_order"],
        ge=0.0,
        description="Cost of ordering each kind of part",
    )


class WorkforceCostsConfig(BaseModel):
    """Workforce-related costs."""

    hiring_cost: float = Field(
        default=WORKFORCE_COSTS["hiring_cost"],
        ge=0.0,
        description="Cost per new hire",
    )
    layoff_cost_per_week: float = Field(
        default=WORKFORCE_COSTS["layoff_cost_per_week"],
        ge=0.0,
        description="Cost per week an operator is unscheduled (verified: $200)",
    )
    termination_cost: float = Field(
        default=WORKFORCE_COSTS["termination_cost"],
        ge=0.0,
        description="Cost when operator is terminated after 2 weeks (verified: $400)",
    )
    training_cost_per_worker: float = Field(
        default=WORKFORCE_COSTS["training_cost_per_worker"],
        ge=0.0,
        description="Cost of a week of training",
    )


class WorkforceConfig(BaseModel):
    """Workforce configuration."""

    costs: WorkforceCostsConfig = Field(default_factory=WorkforceCostsConfig)
    weeks_off_before_leaving: int = Field(
        default=WEEKS_OFF_BEFORE_LEAVING,
        ge=1,
        description="Weeks in a row a worker can be left off before they leave",
    )


class MachineRepairConfig(BaseModel):
    """Machine repair parameters (stochastic element)."""

    probability_per_machine_per_week: float = Field(
        default=MACHINE_REPAIR["probability_per_machine_per_week"],
        ge=0.0,
        le=1.0,
        description="Probability of machine breakdown per week (estimated: 10%)",
    )
    cost_per_repair: float = Field(
        default=MACHINE_REPAIR["cost_per_repair"],
        ge=0.0,
        description="Cost per machine repair (verified: $400)",
    )
    share_of_hours_lost: float = Field(
        default=MACHINE_REPAIR["share_of_hours_lost"],
        ge=0.0,
        le=1.0,
        description="Share of scheduled hours a breakdown loses (inferred from one case)",
    )


class EquipmentRatesConfig(BaseModel):
    per_scheduled_hour: float = Field(
        default=EQUIPMENT_COST_PER_HOUR,
        ge=0.0,
        description="Cost of a machine for each scheduled hour",
    )
    higher_priced_assembly_machine: int = Field(
        default=HIGHER_PRICED_ASSEMBLY_MACHINE,
        ge=1,
        description="Which assembly machine costs more, counting from 1",
    )
    higher_priced_assembly_machine_per_hour: float = Field(
        default=HIGHER_PRICED_ASSEMBLY_MACHINE_COST_PER_HOUR,
        ge=0.0,
        description="Cost of that assembly machine for each scheduled hour",
    )


class EquipmentConfig(BaseModel):
    """Equipment configuration."""

    repair: MachineRepairConfig = Field(default_factory=MachineRepairConfig)
    rates: EquipmentRatesConfig = Field(default_factory=EquipmentRatesConfig)


class FixedCostsConfig(BaseModel):
    """Fixed costs configuration."""

    fixed_expense_per_week: float = Field(
        default=FIXED_COSTS["fixed_expense_per_week"],
        ge=0.0,
        description="Fixed weekly expense (verified: $1,500)",
    )


class CarryingCostRatesConfig(BaseModel):
    """Inventory carrying cost rates.

    Parts and products carrying rates are VALUE-SCALED per type (verified vs
    REPT14, Discovery #19), not flat.
    """

    raw_materials: float = Field(
        default=CARRYING_COST_RATES["raw_materials"],
        ge=0.0,
        description="Carrying cost per raw material unit per week",
    )
    parts: dict[str, float] = Field(
        default=CARRYING_COST_RATES["parts"],
        description="Carrying cost per part per week by type (verified, Discovery #19)",
    )
    products: dict[str, float] = Field(
        default=CARRYING_COST_RATES["products"],
        description="Carrying cost per product per week by type (verified, Discovery #19)",
    )


class LaborRatesConfig(BaseModel):
    """Labor cost rates."""

    regular_hourly: float = Field(
        default=LABOR_RATES["regular_hourly"],
        ge=0.0,
        description="Regular hourly labor rate (verified from PPT: $10/hour)",
    )
    overtime_multiplier: float = Field(
        default=LABOR_RATES["overtime_multiplier"],
        ge=1.0,
        description="Overtime pay multiplier (estimated)",
    )


class CostsConfig(BaseModel):
    """All cost-related configuration."""

    fixed: FixedCostsConfig = Field(default_factory=FixedCostsConfig)
    carrying: CarryingCostRatesConfig = Field(default_factory=CarryingCostRatesConfig)
    labor: LaborRatesConfig = Field(default_factory=LaborRatesConfig)
    setup_per_hour: float = Field(
        default=SETUP_COST_PER_HOUR,
        ge=0.0,
        description="Cost of each hour spent changing a machine over",
    )
    purchased_parts: dict[str, float] = Field(
        default=PURCHASED_PART_PRICES,
        description="Price of a bought part, charged when it is used (inferred)",
    )
    late_products: dict[str, float] = Field(
        default=LATE_PRODUCT_PENALTIES,
        description="Cost of each product that ships late",
    )
    standard: dict[str, float] = Field(
        default=STANDARD_COSTS,
        description="Standard cost earned by each good finished product",
    )


class DemandConfig(BaseModel):
    """Demand forecasting configuration."""

    base_demand: dict[str, float] = Field(
        default=DEMAND["base_demand"],
        description="Demand for each product in a shipping period",
    )
    order_std_dev: float = Field(
        default=DEMAND["order_std_dev"],
        ge=0,
        description="Standard deviation of the real order around the base demand",
    )
    forecast_std_dev_weeks_out: dict[int, int] = Field(
        default=DEMAND["forecast_std_dev_weeks_out"],
        description="Standard deviation of demand forecast by weeks until shipping",
    )


class SimulationConfig(BaseModel):
    """Core simulation parameters."""

    parts_machines: int = Field(
        default=SIMULATION["parts_machines"],
        ge=1,
        description="Number of machines in parts department (verified: 4)",
    )
    assembly_machines: int = Field(
        default=SIMULATION["assembly_machines"],
        ge=1,
        description="Number of machines in assembly department (verified: 5)",
    )
    min_scheduled_hours: float = Field(
        default=SIMULATION["min_scheduled_hours"],
        ge=0.0,
        description="Fewest hours a machine that runs can be scheduled for",
    )
    max_scheduled_hours: float = Field(
        default=SIMULATION["max_scheduled_hours"],
        ge=0.0,
        description="Most hours a machine can be scheduled for",
    )
    regular_hours: float = Field(
        default=SIMULATION["regular_hours"],
        ge=0.0,
        description="Regular working hours per week",
    )
    shipping_frequency: int = Field(
        default=SIMULATION["shipping_frequency"],
        ge=1,
        description="Weeks between shipping events (monthly = 4)",
    )
    random_seed: int | None = Field(
        default=None,
        description="Random seed for reproducible simulations (None = random)",
    )

    def next_shipping_week(self, week: int) -> int:
        return week + -week % self.shipping_frequency


class RivalStyle(BaseModel):
    quality_budget: float = Field(ge=0.0, description="Quality budget every week")
    maintenance_budget: float = Field(
        ge=0.0, description="Maintenance budget every week"
    )
    most_hours: float = Field(ge=0.0, description="Most hours planned on a machine")
    trainees_per_week: int = Field(ge=0, description="Workers trained each week")
    last_training_week: int = Field(ge=0, description="Last week anyone is trained")
    weeks_of_raw_material: float = Field(
        ge=1.0, description="Weeks of use a regular raw material order covers"
    )


class ProsimConfig(BaseModel):
    """Complete PROSIM configuration.

    This is the top-level configuration object that contains all
    simulation parameters.
    """

    production: ProductionRatesConfig = Field(default_factory=ProductionRatesConfig)
    logistics: LogisticsConfig = Field(default_factory=LogisticsConfig)
    workforce: WorkforceConfig = Field(default_factory=WorkforceConfig)
    equipment: EquipmentConfig = Field(default_factory=EquipmentConfig)
    costs: CostsConfig = Field(default_factory=CostsConfig)
    demand: DemandConfig = Field(default_factory=DemandConfig)
    simulation: SimulationConfig = Field(default_factory=SimulationConfig)
    rivals: dict[str, RivalStyle] = Field(
        default_factory=lambda: {
            name: RivalStyle.model_validate(style)
            for name, style in RIVAL_STYLES.items()
        },
        description="How each kind of computer rival plans",
    )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProsimConfig":
        """Create configuration from a dictionary.

        Args:
            data: Configuration dictionary (can be partial)

        Returns:
            ProsimConfig with defaults for any missing values
        """
        return cls.model_validate(data)

    @classmethod
    def from_file(cls, path: str | Path) -> "ProsimConfig":
        """Load configuration from a JSON or YAML file.

        Args:
            path: Path to configuration file (.json or .yaml/.yml)

        Returns:
            Parsed configuration

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is not supported
        """
        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(f"Configuration file not found: {path}")

        suffix = path.suffix.lower()

        if suffix == ".json":
            import json

            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        elif suffix in (".yaml", ".yml"):
            try:
                import yaml  # type: ignore[import-untyped]

                with open(path, encoding="utf-8") as f:
                    data = yaml.safe_load(f)
            except ImportError as e:
                raise ImportError(
                    "PyYAML is required for YAML config files. "
                    "Install with: pip install pyyaml"
                ) from e
        else:
            raise ValueError(
                f"Unsupported config file format: {suffix}. Use .json or .yaml/.yml"
            )

        return cls.from_dict(data)

    def to_dict(self) -> dict[str, Any]:
        """Convert configuration to a dictionary."""
        return self.model_dump()

    def to_file(self, path: str | Path) -> None:
        """Save configuration to a JSON or YAML file.

        Args:
            path: Path to save configuration to

        Raises:
            ValueError: If file format is not supported
        """
        path = Path(path)
        suffix = path.suffix.lower()
        data = self.to_dict()

        if suffix == ".json":
            import json

            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        elif suffix in (".yaml", ".yml"):
            try:
                import yaml  # type: ignore[import-untyped]

                with open(path, "w", encoding="utf-8") as f:
                    yaml.dump(data, f, default_flow_style=False, sort_keys=False)
            except ImportError as e:
                raise ImportError(
                    "PyYAML is required for YAML config files. "
                    "Install with: pip install pyyaml"
                ) from e
        else:
            raise ValueError(
                f"Unsupported config file format: {suffix}. Use .json or .yaml/.yml"
            )

    def merge(self, overrides: dict[str, Any]) -> "ProsimConfig":
        """Create a new config with overrides applied.

        Args:
            overrides: Dictionary of values to override

        Returns:
            New ProsimConfig with overrides merged in
        """
        base = self.to_dict()
        _deep_merge(base, overrides)
        return ProsimConfig.from_dict(base)


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> None:
    """Deep merge overrides into base dict (in place).

    Args:
        base: Base dictionary to merge into
        overrides: Values to merge in
    """
    for key, value in overrides.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value


def get_default_config() -> ProsimConfig:
    """Get the default PROSIM configuration.

    Returns:
        ProsimConfig with all default values
    """
    return ProsimConfig()
