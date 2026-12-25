from pathlib import Path

import pytest
from sqlalchemy import text

import web.config
import web.database.session as database
from prosim.models.decisions import Decisions, MachineDecision, PartOrders


def use_new_database(folder: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    file = folder / "classes.db"
    monkeypatch.setenv("PROSIM_DATABASE_URL", f"sqlite:///{file}")
    forget_database(monkeypatch)
    database.init_db()
    return file


def forget_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web.config, "_config", None)
    monkeypatch.setattr(database, "_engine", None)
    monkeypatch.setattr(database, "_SessionLocal", None)


def every_row() -> dict[str, list[tuple]]:
    with database.get_engine().connect() as connection:
        return {
            table: [
                tuple(row) for row in connection.execute(text(f"select * from {table}"))
            ]
            for table in ("games", "plants", "plans", "worker_files")
        }


def a_plan(week: int, **changes: object) -> Decisions:
    plan = {
        "week": week,
        "company_id": 1,
        "quality_budget": 750,
        "maintenance_budget": 500,
        "raw_materials_regular": 10000,
        "part_orders": PartOrders(y_prime=600),
        "machine_decisions": [
            MachineDecision(
                operator_id=machine,
                part_type=(machine - 1) % 3 + 1,
                scheduled_hours=40,
            )
            for machine in range(1, 10)
        ],
    }
    return Decisions.model_validate({**plan, **changes})
