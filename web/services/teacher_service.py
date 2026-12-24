"""
Teacher mode service for PROSIM web interface.

Manages:
- Auto-advance (process weeks with default/AI decisions)
- AI competitor creation and management
- Competitor week processing
"""

from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy.orm import Session

from prosim.engine.ai_player import create_ai_player
from prosim.engine.scoring import efficiency_since_week_1, rank_companies
from prosim.engine.simulation import SimulationWeekResult
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.report import WeeklyReport
from web.database.models import AICompetitor, GameSession
from web.services.game_service import get_game_service
from web.services.simulation_service import get_simulation_service

# Difficulty -> AI strategy mapping
DIFFICULTY_STRATEGIES = {
    "easy": "conservative",
    "medium": "balanced",
    "hard": "aggressive",
}


@dataclass
class Standing:
    company_name: str
    strategy: str
    current_week: int
    efficiency: float
    total_costs: float
    is_active: bool
    competitor_id: str | None = None


@dataclass
class AutoAdvanceResult:
    """Result from auto-advancing weeks."""

    weeks_processed: int
    reports: list[WeeklyReport]
    final_week: int
    total_costs: float


class TeacherService:
    """Service for teacher mode features.

    Manages auto-advance and AI competitor lifecycle.
    """

    def auto_advance(
        self,
        db: Session,
        db_game: GameSession,
        num_weeks: int = 1,
        strategy: str = "balanced",
    ) -> AutoAdvanceResult:
        game_service = get_game_service()
        game_state = game_service.get_game_state(db_game)
        company = game_state.companies[1]
        reports: list[WeeklyReport] = []

        while (
            len(reports) < num_weeks
            and game_state.is_active
            and company.current_week <= db_game.max_weeks
        ):
            decisions, result = _play_week(
                company, strategy, game_state.random_seed, db_game.max_weeks
            )
            game_service.record_decision(db, db_game, decisions, result.weekly_report)
            company = result.updated_company
            game_state = game_state.finish_week(company)
            reports.append(result.weekly_report)

        game_service.update_game(db_game, game_state)
        self.advance_competitors(db, db_game)
        db.commit()

        return AutoAdvanceResult(
            weeks_processed=len(reports),
            reports=reports,
            final_week=company.current_week,
            total_costs=company.total_costs,
        )

    def create_ai_competitor(
        self,
        db: Session,
        db_game: GameSession,
        strategy: str,
        company_name: str,
    ) -> str:
        """Create an AI competitor linked to the player's game.

        Args:
            db: Database session.
            db_game: Parent game session.
            strategy: AI strategy name.
            company_name: Display name for the competitor.

        Returns:
            competitor_id for the new competitor.
        """
        competitor_id = str(uuid4())[:12]

        numbers_taken = [
            Company.model_validate_json(rival.company_state_json).company_id
            for rival in self._competitors(db, db_game)
        ]
        company = Company.at_opening_week(
            company_id=max(numbers_taken, default=99) + 1,
            name=company_name,
            config=get_simulation_service().config,
        )

        db_competitor = AICompetitor(
            competitor_id=competitor_id,
            game_session_id=db_game.id,
            company_name=company_name,
            strategy=strategy,
            company_state_json=company.model_dump_json(),
            current_week=company.current_week,
            total_costs=company.total_costs,
        )
        self._advance_competitor(db_game, db_competitor)
        db.add(db_competitor)
        db.commit()

        return competitor_id

    def get_standings(self, db: Session, db_game: GameSession) -> list[Standing]:
        companies = [get_game_service().get_game_state(db_game).companies[1]]
        competitors: dict[int, AICompetitor] = {}
        for competitor in self._competitors(db, db_game):
            rival = Company.model_validate_json(competitor.company_state_json)
            companies.append(rival)
            competitors[rival.company_id] = competitor
        return [
            _standing(company, competitors.get(company.company_id), db_game.max_weeks)
            for company in rank_companies(companies)
        ]

    def _competitors(self, db: Session, db_game: GameSession) -> list[AICompetitor]:
        return (
            db.query(AICompetitor)
            .filter(AICompetitor.game_session_id == db_game.id)
            .all()
        )

    def delete_competitor(
        self,
        db: Session,
        db_game: GameSession,
        competitor_id: str,
    ) -> bool:
        """Delete an AI competitor.

        Returns True if deleted, False if not found.
        """
        competitor = (
            db.query(AICompetitor)
            .filter(
                AICompetitor.game_session_id == db_game.id,
                AICompetitor.competitor_id == competitor_id,
            )
            .first()
        )
        if not competitor:
            return False

        db.delete(competitor)
        db.commit()
        return True

    def advance_competitors(self, db: Session, db_game: GameSession) -> None:
        competitors = (
            db.query(AICompetitor)
            .filter(
                AICompetitor.game_session_id == db_game.id,
                AICompetitor.is_active.is_(True),
            )
            .all()
        )
        for competitor in competitors:
            self._advance_competitor(db_game, competitor)

    def _advance_competitor(
        self, db_game: GameSession, db_competitor: AICompetitor
    ) -> None:
        company = Company.model_validate_json(db_competitor.company_state_json)
        seed = get_game_service().get_game_state(db_game).random_seed

        while company.current_week < db_game.current_week:
            _, result = _play_week(
                company, db_competitor.strategy, seed, db_game.max_weeks
            )
            company = result.updated_company

        db_competitor.company_state_json = company.model_dump_json()
        db_competitor.current_week = company.current_week
        db_competitor.total_costs = company.total_costs
        db_competitor.is_active = company.current_week <= db_game.max_weeks


def _standing(
    company: Company, competitor: AICompetitor | None, last_week: int
) -> Standing:
    return Standing(
        company_name=company.name or "You",
        strategy=competitor.strategy if competitor else "player",
        current_week=company.current_week,
        efficiency=efficiency_since_week_1(company),
        total_costs=company.total_costs,
        is_active=company.current_week <= last_week,
        competitor_id=competitor.competitor_id if competitor else None,
    )


def _play_week(
    company: Company, strategy: str, random_seed: int, last_week: int
) -> tuple[Decisions, SimulationWeekResult]:
    simulation = get_simulation_service()
    decisions = create_ai_player(
        strategy, company, last_week, simulation.config
    ).generate_decisions(company.current_week)
    validation = simulation.validate_decisions(decisions, company)
    if not validation.valid:
        problems = "; ".join(str(error) for error in validation.errors)
        raise ValueError(f"The {strategy} plan was refused: {problems}")
    return decisions, simulation.process_week(company, decisions, random_seed)


# Global service instance
_teacher_service: TeacherService | None = None


def get_teacher_service() -> TeacherService:
    """Get or create the global TeacherService instance."""
    global _teacher_service
    if _teacher_service is None:
        _teacher_service = TeacherService()
    return _teacher_service
