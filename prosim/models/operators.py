from enum import Enum

from pydantic import BaseModel, Field

from prosim.config.defaults import (
    FIRST_HIREABLE_WORKER,
    MAX_QUALITY_TIER,
    MAX_TRAINING_LEVEL,
    SIMULATION,
    WORKERS,
    get_operator_efficiency,
)


class TrainingStatus(str, Enum):  # noqa: UP042
    UNTRAINED = "untrained"
    TRAINED = "trained"


class Department(str, Enum):  # noqa: UP042
    """Department assignment for operators."""

    PARTS = "parts"
    ASSEMBLY = "assembly"
    UNASSIGNED = "unassigned"


class Operator(BaseModel):
    operator_id: int = Field(ge=1, description="Unique operator identifier")
    name: str | None = Field(
        default=None,
        description="Custom name for the operator (None uses default 'Operator N')",
    )
    quality_tier: int = Field(
        default=5,
        ge=0,
        le=MAX_QUALITY_TIER,
        description="Quality tier (0-9): Determines training matrix row",
    )
    training_level: int = Field(
        default=0,
        ge=0,
        le=MAX_TRAINING_LEVEL,
        description="Training level (0-10): Determines training matrix column",
    )
    proficiency: float = Field(
        default=1.0,
        ge=0.5,
        le=1.5,
        description="Proficiency multiplier (fixed at hire): 0.8-1.2 typical range",
    )
    consecutive_weeks_unscheduled: int = Field(
        default=0,
        ge=0,
        description="Consecutive weeks not scheduled (for layoff costs)",
    )
    department: Department = Field(
        default=Department.UNASSIGNED, description="Current department assignment"
    )

    @property
    def display_name(self) -> str:
        """Get display name (custom name or default 'Operator N')."""
        return self.name if self.name else f"Operator {self.operator_id}"

    def rename(self, new_name: str | None) -> "Operator":
        """Rename the operator.

        Args:
            new_name: New name, or None to reset to default

        Returns:
            Updated Operator with new name
        """
        return self.model_copy(update={"name": new_name if new_name else None})

    @property
    def training_status(self) -> TrainingStatus:
        return TrainingStatus.TRAINED if self.is_trained else TrainingStatus.UNTRAINED

    @property
    def is_trained(self) -> bool:
        """Check if operator has any training (level >= 1)."""
        return self.training_level >= 1

    @property
    def is_fully_trained(self) -> bool:
        """Check if operator is at maximum training level."""
        return self.training_level >= MAX_TRAINING_LEVEL

    @property
    def time_efficiency(self) -> float:
        """Get time efficiency component from training matrix.

        This is the first component of the two-component model.
        Returns decimal (e.g., 1.18 for 118% at tier 9, level I).
        """
        return get_operator_efficiency(self.quality_tier, self.training_level)

    @property
    def efficiency(self) -> float:
        return self.time_efficiency * self.proficiency

    @property
    def max_efficiency(self) -> float:
        """Get maximum possible efficiency for this operator (at full training).

        Returns the combined efficiency at max training level.
        """
        max_time_eff = get_operator_efficiency(self.quality_tier, MAX_TRAINING_LEVEL)
        return max_time_eff * self.proficiency

    @property
    def training_level_name(self) -> str:
        """Get human-readable training level name."""
        from prosim.config.defaults import TRAINING_LEVELS

        return TRAINING_LEVELS[min(self.training_level, len(TRAINING_LEVELS) - 1)]

    def train(self) -> "Operator":
        new_level = min(self.training_level + 1, MAX_TRAINING_LEVEL)
        return self.model_copy(update={"training_level": new_level})

    def schedule(self, department: Department) -> "Operator":
        return self.model_copy(
            update={
                "consecutive_weeks_unscheduled": 0,
                "department": department,
            }
        )

    def unschedule(self) -> "Operator":
        """Mark operator as not scheduled this week."""
        return self.model_copy(
            update={
                "consecutive_weeks_unscheduled": self.consecutive_weeks_unscheduled + 1,
                "department": Department.UNASSIGNED,
            }
        )


class Workforce(BaseModel):
    operators: dict[int, Operator] = Field(
        default_factory=dict, description="Map of operator_id to Operator"
    )
    let_go: list[int] = Field(
        default_factory=list, description="Workers who have left and can't come back"
    )

    def get_operator(self, operator_id: int) -> Operator | None:
        """Get operator by ID."""
        return self.operators.get(operator_id)

    def will_show_up(self, operator_id: int) -> bool:
        nobody_has_started = not self.operators
        return operator_id in self.operators or (
            operator_id in WORKERS
            and (nobody_has_started or operator_id >= FIRST_HIREABLE_WORKER)
            and operator_id not in self.let_go
        )

    @property
    def hireable(self) -> list[int]:
        return [
            number
            for number in WORKERS
            if number not in self.operators and self.will_show_up(number)
        ]

    def with_operator(self, operator: Operator) -> "Workforce":
        operators = {**self.operators, operator.operator_id: operator}
        return self.model_copy(update={"operators": operators})

    def hire_operator(self, operator_id: int) -> "Workforce":
        return self.with_operator(_new_worker(operator_id))

    def terminate_operator(self, operator_id: int) -> "Workforce":
        operators = {k: v for k, v in self.operators.items() if k != operator_id}
        return self.model_copy(
            update={"operators": operators, "let_go": [*self.let_go, operator_id]}
        )

    def rename_operator(self, operator_id: int, new_name: str | None) -> "Workforce":
        """Rename an operator.

        Args:
            operator_id: ID of the operator to rename
            new_name: New name, or None to reset to default

        Returns:
            Updated Workforce with renamed operator
        """
        if operator_id not in self.operators:
            return self
        operator = self.operators[operator_id]
        renamed_operator = operator.rename(new_name)
        new_operators = {**self.operators, operator_id: renamed_operator}
        return self.model_copy(update={"operators": new_operators})

    @classmethod
    def create_initial(
        cls, num_operators: int = SIMULATION["starting_operators"]
    ) -> "Workforce":
        workers = [_new_worker(number) for number in range(1, num_operators + 1)]
        return cls(operators={worker.operator_id: worker for worker in workers})


def _new_worker(operator_id: int) -> Operator:
    profile = WORKERS[operator_id]
    return Operator(
        operator_id=operator_id,
        quality_tier=profile.quality_tier,
        training_level=profile.starting_level,
        proficiency=profile.proficiency,
    )
