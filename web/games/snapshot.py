from dataclasses import dataclass, fields
from datetime import datetime
from functools import cached_property

from sqlalchemy import RowMapping, and_, select
from sqlalchemy.orm import Session

from prosim.models.company import Company
from prosim.models.decisions import Decisions
from web.games.models import Game, Plan, Plant


@dataclass(frozen=True)
class Seat:
    number: int
    student_name: str | None
    company_name: str | None
    key: str | None
    last_visit: datetime | None
    company_json: str
    next_company_json: str | None
    has_work: bool
    decisions_json: str | None
    sent_at: datetime | None
    filled_in: str | None
    language: str | None

    @property
    def shown_name(self) -> str:
        return self.company_name or self.student_name or ""

    @property
    def is_in(self) -> bool:
        return self.sent_at is not None

    @cached_property
    def company(self) -> Company:
        return Company.model_validate_json(self.company_json)

    @cached_property
    def next_company(self) -> Company | None:
        text = self.next_company_json
        return Company.model_validate_json(text) if text else None

    @cached_property
    def decisions(self) -> Decisions | None:
        text = self.decisions_json
        return Decisions.model_validate_json(text) if text else None


@dataclass(frozen=True)
class Snapshot:
    game: Game
    seats: list[Seat]

    @property
    def missing(self) -> list[Seat]:
        return [seat for seat in self.seats if not seat.is_in]

    def seat(self, number: int) -> Seat:
        return next(seat for seat in self.seats if seat.number == number)


def take_snapshot(db: Session, game: Game, week: int | None = None) -> Snapshot:
    plan_week = Game.week if week is None else week
    rows = (
        db.execute(
            select(
                Game,
                Plant.number,
                Plant.student_name,
                Plant.company_name,
                Plant.key,
                Plant.last_visit,
                Plant.company_json,
                Plant.next_company_json,
                Plan.work_json.is_not(None).label("has_work"),
                Plan.decisions_json,
                Plan.sent_at,
                Plan.filled_in,
                Plant.language,
            )
            .join(Plant, Plant.game_id == Game.id)
            .outerjoin(Plan, and_(Plan.plant_id == Plant.id, Plan.week == plan_week))
            .where(Game.id == game.id)
            .order_by(Plant.number)
            .execution_options(populate_existing=True)
        )
        .mappings()
        .all()
    )
    return Snapshot(game, [_seat(row) for row in rows])


def _seat(row: RowMapping) -> Seat:
    return Seat(**{field.name: row[field.name] for field in fields(Seat)})
