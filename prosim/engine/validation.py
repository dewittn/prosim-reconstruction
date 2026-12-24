"""
Decision validation for PROSIM.

Validates weekly decisions before they are processed by the simulation.
Provides helpful error messages for invalid inputs.
"""

from dataclasses import dataclass, field

from prosim.config.schema import ProsimConfig, SimulationConfig, get_default_config
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision


@dataclass
class ValidationError:
    """A single validation error."""

    field: str
    message: str
    value: str | None = None
    suggestion: str | None = None

    def __str__(self) -> str:
        msg = f"{self.field}: {self.message}"
        if self.value:
            msg += f" (got: {self.value})"
        if self.suggestion:
            msg += f" - {self.suggestion}"
        return msg


@dataclass
class ValidationResult:
    """Result of validating decisions."""

    valid: bool
    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationError] = field(default_factory=list)

    @classmethod
    def success(cls) -> "ValidationResult":
        """Create a successful validation result."""
        return cls(valid=True)

    @classmethod
    def failure(cls, errors: list[ValidationError]) -> "ValidationResult":
        """Create a failed validation result."""
        return cls(valid=False, errors=errors)

    def add_error(self, error: ValidationError) -> None:
        """Add an error and mark as invalid."""
        self.errors.append(error)
        self.valid = False

    def add_warning(self, warning: ValidationError) -> None:
        """Add a warning (doesn't affect validity)."""
        self.warnings.append(warning)

    def merge(self, other: "ValidationResult") -> None:
        """Merge another result into this one."""
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)
        if not other.valid:
            self.valid = False


def validate_decisions(
    decisions: Decisions,
    company: Company,
    strict: bool = False,
    config: ProsimConfig | None = None,
) -> ValidationResult:
    limits = (config or get_default_config()).simulation
    result = ValidationResult(valid=True)
    result.merge(_validate_week(decisions, company))
    result.merge(_validate_budgets(decisions))
    result.merge(_validate_orders(decisions, company))
    result.merge(_validate_machine_assignments(decisions, limits))

    if strict:
        for warning in result.warnings:
            result.add_error(warning)
        result.warnings = []

    return result


def _validate_week(decisions: Decisions, company: Company) -> ValidationResult:
    """Validate decision week matches company week."""
    result = ValidationResult(valid=True)

    if decisions.week != company.current_week:
        result.add_error(
            ValidationError(
                field="week",
                message="Decision week doesn't match company's current week",
                value=f"decision={decisions.week}, company={company.current_week}",
                suggestion="Ensure you're submitting decisions for the current week",
            )
        )

    if decisions.company_id != company.company_id:
        result.add_error(
            ValidationError(
                field="company_id",
                message="Decision company ID doesn't match",
                value=f"decision={decisions.company_id}, company={company.company_id}",
            )
        )

    return result


def _validate_budgets(decisions: Decisions) -> ValidationResult:
    """Validate budget values."""
    result = ValidationResult(valid=True)

    # Quality budget validation
    if decisions.quality_budget < 0:
        result.add_error(
            ValidationError(
                field="quality_budget",
                message="Quality budget cannot be negative",
                value=str(decisions.quality_budget),
            )
        )
    elif decisions.quality_budget > 10000:
        result.add_warning(
            ValidationError(
                field="quality_budget",
                message="Quality budget seems unusually high",
                value=str(decisions.quality_budget),
                suggestion="Typical budgets are $0-$5,000",
            )
        )

    # Maintenance budget validation
    if decisions.maintenance_budget < 0:
        result.add_error(
            ValidationError(
                field="maintenance_budget",
                message="Maintenance budget cannot be negative",
                value=str(decisions.maintenance_budget),
            )
        )
    elif decisions.maintenance_budget > 10000:
        result.add_warning(
            ValidationError(
                field="maintenance_budget",
                message="Maintenance budget seems unusually high",
                value=str(decisions.maintenance_budget),
                suggestion="Typical budgets are $0-$5,000",
            )
        )

    return result


def _validate_orders(decisions: Decisions, company: Company) -> ValidationResult:
    """Validate order quantities."""
    result = ValidationResult(valid=True)

    # Raw materials validation
    if decisions.raw_materials_regular < 0:
        result.add_error(
            ValidationError(
                field="raw_materials_regular",
                message="Regular raw materials order cannot be negative",
                value=str(decisions.raw_materials_regular),
            )
        )

    if decisions.raw_materials_expedited < 0:
        result.add_error(
            ValidationError(
                field="raw_materials_expedited",
                message="Expedited raw materials order cannot be negative",
                value=str(decisions.raw_materials_expedited),
            )
        )

    # Warning for expedited without regular
    if decisions.raw_materials_expedited > 0 and decisions.raw_materials_regular == 0:
        result.add_warning(
            ValidationError(
                field="raw_materials_expedited",
                message="Using expedited orders is expensive (+$1,200)",
                suggestion="Consider regular orders (3-week lead) for non-urgent needs",
            )
        )

    # Parts orders validation
    parts = decisions.part_orders
    for part_type, value in [
        ("x_prime", parts.x_prime),
        ("y_prime", parts.y_prime),
        ("z_prime", parts.z_prime),
    ]:
        if value < 0:
            result.add_error(
                ValidationError(
                    field=f"part_orders.{part_type}",
                    message="Parts order cannot be negative",
                    value=str(value),
                )
            )

    # Warning for buying parts vs manufacturing
    total_parts_ordered = decisions.total_parts_ordered
    if total_parts_ordered > 1000:
        result.add_warning(
            ValidationError(
                field="part_orders",
                message="Buying large quantities of parts may be expensive",
                value=str(total_parts_ordered),
                suggestion="Consider manufacturing parts in-house when possible",
            )
        )

    return result


def _validate_machine_assignments(
    decisions: Decisions,
    limits: SimulationConfig,
) -> ValidationResult:
    result = ValidationResult(valid=True)

    if len(decisions.machine_decisions) != 9:
        result.add_error(
            ValidationError(
                field="machine_decisions",
                message="Must have exactly 9 machine decisions",
                value=str(len(decisions.machine_decisions)),
            )
        )
        return result

    for machine_id, md in enumerate(decisions.machine_decisions, start=1):
        result.merge(_validate_machine_decision(machine_id, md, limits))

    makes_parts = any(md.is_scheduled for md in decisions.parts_department_decisions)
    assembles = any(md.is_scheduled for md in decisions.assembly_department_decisions)
    if makes_parts and not assembles:
        result.add_warning(
            ValidationError(
                field="machine_decisions",
                message="Parts are being produced but no assembly is scheduled",
                suggestion="Schedule assembly machines to produce finished products",
            )
        )

    return result


def _validate_machine_decision(
    machine_id: int,
    md: MachineDecision,
    limits: SimulationConfig,
) -> ValidationResult:
    result = ValidationResult(valid=True)

    hours_problem = describe_hours_problem(md.scheduled_hours, limits)
    if hours_problem:
        result.add_error(
            ValidationError(
                field=f"machine_{machine_id}.scheduled_hours",
                message=hours_problem,
                value=str(md.scheduled_hours),
            )
        )

    if md.part_type < 1 or md.part_type > 3:
        result.add_error(
            ValidationError(
                field=f"machine_{machine_id}.part_type",
                message="Part type must be 1, 2, or 3 (X, Y, Z)",
                value=str(md.part_type),
            )
        )

    return result


def describe_hours_problem(hours: float, limits: SimulationConfig) -> str | None:
    least, most = limits.min_scheduled_hours, limits.max_scheduled_hours
    if hours == 0 or least <= hours <= most:
        return None
    if hours > most:
        return f"{most:g} is the most hours for one machine"
    return f"{least:g} is the least hours for a machine that runs"


def validate_decisions_with_messages(
    decisions: Decisions,
    company: Company,
) -> tuple[bool, list[str]]:
    """Validate decisions and return simple message list.

    Convenience function for CLI usage.

    Args:
        decisions: Decisions to validate
        company: Current company state

    Returns:
        Tuple of (valid, list of error/warning messages)
    """
    result = validate_decisions(decisions, company)

    messages = []
    for error in result.errors:
        messages.append(f"[ERROR] {error}")
    for warning in result.warnings:
        messages.append(f"[WARNING] {warning}")

    return result.valid, messages
