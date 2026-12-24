from datetime import UTC, datetime
from enum import StrEnum
from functools import partial

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from prosim.models.company import Company
from prosim.models.decisions import Decisions

now = partial(datetime.now, UTC)


class UtcDateTime(TypeDecorator[datetime]):
    impl = DateTime
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        return value.astimezone(UTC).replace(tzinfo=None) if value else None

    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        return value.replace(tzinfo=UTC) if value else None


class Kind(StrEnum):
    CLASS = "class"
    SOLO = "solo"


class Base(DeclarativeBase):
    pass


class Game(Base):
    __tablename__ = "games"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(8))
    name: Mapped[str] = mapped_column(String(80))
    weeks: Mapped[int]
    week: Mapped[int]
    seed: Mapped[int] = mapped_column(BigInteger)
    teacher_key: Mapped[str | None] = mapped_column(String(32), unique=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=now)

    plants: Mapped[list["Plant"]] = relationship(
        back_populates="game", order_by="Plant.number"
    )

    @property
    def is_over(self) -> bool:
        return self.week > self.weeks


class Plant(Base):
    __tablename__ = "plants"
    __table_args__ = (UniqueConstraint("game_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    number: Mapped[int]
    student_name: Mapped[str | None] = mapped_column(String(60))
    company_name: Mapped[str | None] = mapped_column(String(40))
    key: Mapped[str | None] = mapped_column(String(32), unique=True)
    rival_style: Mapped[str | None] = mapped_column(String(32))
    company_json: Mapped[str] = mapped_column(Text, deferred=True)
    last_visit: Mapped[datetime | None] = mapped_column(UtcDateTime)

    game: Mapped[Game] = relationship(back_populates="plants")
    plans: Mapped[list["Plan"]] = relationship(
        back_populates="plant", order_by="Plan.week"
    )

    @property
    def shown_name(self) -> str:
        return self.company_name or self.student_name or ""

    @property
    def company(self) -> Company:
        return Company.model_validate_json(self.company_json)

    @company.setter
    def company(self, company: Company) -> None:
        self.company_json = company.model_dump_json()


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("plant_id", "week"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    plant_id: Mapped[int] = mapped_column(ForeignKey("plants.id"))
    week: Mapped[int]
    decisions_json: Mapped[str] = mapped_column(Text)

    plant: Mapped[Plant] = relationship(back_populates="plans")

    @property
    def decisions(self) -> Decisions:
        return Decisions.model_validate_json(self.decisions_json)
