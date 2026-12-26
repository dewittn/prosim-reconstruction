import json
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from prosim.models.company import Company
from prosim.models.decisions import Decisions
from web.games import clock


def _now() -> datetime:
    return clock.now()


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


class NamesShown(StrEnum):
    COMPANY = "company"
    STUDENT = "student"
    OWN_PLACE = "own"


class FillIn(StrEnum):
    REPEAT = "repeat"
    IDLE = "idle"


class WhenMissing(StrEnum):
    ASK = "ask"
    REPEAT = "repeat"
    IDLE = "idle"


class WhenRun(StrEnum):
    PRESS = "press"
    BY_ITSELF = "auto"


class PlanningHelp(StrEnum):
    SHOW = "show"
    HIDE = "hide"


class WorkerPace(StrEnum):
    SECRET = "secret"
    SHOWN = "shown"


class View(StrEnum):
    FLOOR = "floor"
    CLASSIC = "classic"


class PlantView(StrEnum):
    ANY = "any"
    FLOOR = "floor"
    CLASSIC = "classic"


class Waiting(StrEnum):
    FOR_THE_PRESS = "press"
    PLANS_MISSING = "missing"
    FAILED = "failed"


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
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)
    opened_at: Mapped[datetime] = mapped_column(UtcDateTime, default=_now)
    run_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    ran_by_itself: Mapped[bool] = mapped_column(default=False)
    due_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    waiting: Mapped[str | None] = mapped_column(String(8))
    due_weekday: Mapped[int | None]
    due_time: Mapped[str | None] = mapped_column(String(5))
    time_zone: Mapped[str | None] = mapped_column(String(64))
    names_shown: Mapped[str] = mapped_column(String(8), default=NamesShown.COMPANY)
    when_missing: Mapped[str] = mapped_column(String(8), default=WhenMissing.ASK)
    when_run: Mapped[str] = mapped_column(String(8), default=WhenRun.PRESS)
    planning_help: Mapped[str] = mapped_column(String(8), default=PlanningHelp.SHOW)
    worker_pace: Mapped[str] = mapped_column(String(8), default=WorkerPace.SECRET)
    plant_view: Mapped[str] = mapped_column(String(8), default=PlantView.ANY)
    language: Mapped[str | None] = mapped_column(String(16))

    plants: Mapped[list["Plant"]] = relationship(
        back_populates="game", order_by="Plant.number"
    )

    @property
    def is_over(self) -> bool:
        return self.week > self.weeks

    @property
    def is_run(self) -> bool:
        return self.run_at is not None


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
    next_company_json: Mapped[str | None] = mapped_column(Text, deferred=True)
    last_visit: Mapped[datetime | None] = mapped_column(UtcDateTime)
    view: Mapped[str] = mapped_column(String(8), default=View.FLOOR)
    watched_week: Mapped[int] = mapped_column(default=0)
    walkthrough_json: Mapped[str | None] = mapped_column(Text, deferred=True)
    language: Mapped[str | None] = mapped_column(String(16))

    game: Mapped[Game] = relationship(back_populates="plants")
    plans: Mapped[list["Plan"]] = relationship(
        back_populates="plant", order_by="Plan.week", cascade="all, delete-orphan"
    )
    worker_files: Mapped[list["WorkerFile"]] = relationship(
        back_populates="plant",
        order_by="WorkerFile.worker",
        cascade="all, delete-orphan",
    )

    @property
    def shown_name(self) -> str:
        return self.company_name or self.student_name or ""

    @property
    def needs_name(self) -> bool:
        return self.company_name is None and not self.game.is_over

    @property
    def company(self) -> Company:
        return Company.model_validate_json(self.company_json)

    @company.setter
    def company(self, company: Company) -> None:
        self.company_json = company.model_dump_json()

    @property
    def next_company(self) -> Company | None:
        text = self.next_company_json
        return Company.model_validate_json(text) if text else None

    @next_company.setter
    def next_company(self, company: Company | None) -> None:
        self.next_company_json = company.model_dump_json() if company else None

    def plan_for(self, week: int) -> "Plan | None":
        return next((plan for plan in self.plans if plan.week == week), None)


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("plant_id", "week"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    plant_id: Mapped[int] = mapped_column(ForeignKey("plants.id"))
    week: Mapped[int]
    work_json: Mapped[str | None] = mapped_column(Text)
    saves: Mapped[int] = mapped_column(default=0)
    decisions_json: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    filled_in: Mapped[str | None] = mapped_column(String(8))
    estimates_json: Mapped[str | None] = mapped_column(Text)

    plant: Mapped[Plant] = relationship(back_populates="plans")

    @property
    def decisions(self) -> Decisions | None:
        text = self.decisions_json
        return Decisions.model_validate_json(text) if text else None

    @decisions.setter
    def decisions(self, decisions: Decisions | None) -> None:
        self.decisions_json = decisions.model_dump_json() if decisions else None

    @property
    def work(self) -> dict[str, str] | None:
        text = self.work_json
        return json.loads(text) if text else None

    @work.setter
    def work(self, typed: dict[str, str] | None) -> None:
        self.work_json = json.dumps(typed) if typed is not None else None

    @property
    def estimates(self) -> dict[int, int] | None:
        text = self.estimates_json
        if text is None:
            return None
        return {int(worker): pace for worker, pace in json.loads(text).items()}

    @estimates.setter
    def estimates(self, estimates: dict[int, int] | None) -> None:
        self.estimates_json = json.dumps(estimates) if estimates is not None else None


class WorkerFile(Base):
    __tablename__ = "worker_files"
    __table_args__ = (UniqueConstraint("plant_id", "worker"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    plant_id: Mapped[int] = mapped_column(ForeignKey("plants.id"))
    worker: Mapped[int]
    estimate: Mapped[int | None]
    note: Mapped[str] = mapped_column(Text, default="")
    saves: Mapped[int] = mapped_column(default=0)

    plant: Mapped[Plant] = relationship(back_populates="worker_files")
