"""
Simulation service for PROSIM web interface.

Wraps the prosim.engine.Simulation class for web use,
providing a clean interface for processing weeks.
"""

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.simulation import Simulation, SimulationWeekResult
from prosim.engine.validation import ValidationResult, validate_decisions
from prosim.models.company import Company
from prosim.models.decisions import Decisions


class SimulationService:
    """Service for running PROSIM simulation.

    Wraps the core Simulation class with web-friendly interfaces.
    """

    def __init__(self, config: ProsimConfig | None = None):
        """Initialize the simulation service.

        Args:
            config: Optional configuration. Uses defaults if not provided.
        """
        self.config = config or get_default_config()

    def validate_decisions(
        self,
        decisions: Decisions,
        company: Company,
    ) -> ValidationResult:
        """Validate decisions against current company state.

        Args:
            decisions: The decisions to validate.
            company: Current company state.

        Returns:
            ValidationResult with any errors/warnings.
        """
        return validate_decisions(decisions, company, config=self.config)

    def weeks_until_shipping(self, week: int) -> int:
        return self.config.simulation.next_shipping_week(week) - week

    def process_week(
        self,
        company: Company,
        decisions: Decisions,
        random_seed: int,
    ) -> SimulationWeekResult:
        simulation = Simulation(config=self.config, random_seed=random_seed)
        return simulation.process_week(company, decisions)


# Global service instance (singleton pattern)
_simulation_service: SimulationService | None = None


def get_simulation_service() -> SimulationService:
    """Get or create the global SimulationService instance."""
    global _simulation_service
    if _simulation_service is None:
        _simulation_service = SimulationService()
    return _simulation_service
