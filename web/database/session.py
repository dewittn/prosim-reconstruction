from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from sqlite3 import Connection

from sqlalchemy import Connection as DatabaseConnection
from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from web.config import get_settings
from web.games.models import Base

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None

SECONDS_TO_WAIT = 30
TABLES_VERSION = 8
VERSION_BEFORE = 7
NEW_COLUMNS = {"games": "language VARCHAR(16)", "plants": "language VARCHAR(16)"}


class WrongTables(RuntimeError):
    def __init__(self, file: Path) -> None:
        super().__init__(
            f"The classes in {file} were saved by a different version of PROSIM, so"
            " this version can't open them. The file wasn't changed. Move it"
            " somewhere else to start with no classes, or go back to the version"
            " that made it."
        )


def _enforce_foreign_keys(connection: Connection, _record: object) -> None:
    connection.execute("PRAGMA foreign_keys = ON")


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        config = get_settings()

        if config.database_url.startswith("sqlite"):
            db_path = config.database_url.replace("sqlite:///", "")
            if db_path.startswith("./"):
                db_path = db_path[2:]
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        _engine = create_engine(
            config.database_url,
            connect_args={"check_same_thread": False, "timeout": SECONDS_TO_WAIT}
            if config.database_url.startswith("sqlite")
            else {},
            echo=config.debug,
        )
        if _engine.dialect.name == "sqlite":
            event.listen(_engine, "connect", _enforce_foreign_keys)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine(),
        )
    return _SessionLocal


def init_db() -> None:
    engine = get_engine()
    check_tables(engine)
    if engine.dialect.name == "sqlite":
        _bring_up_to_date(engine)
    Base.metadata.create_all(bind=engine)


def _bring_up_to_date(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(text("BEGIN IMMEDIATE"))
        if _version_of(connection) == VERSION_BEFORE:
            kept = inspect(connection).get_table_names()
            for table, column in NEW_COLUMNS.items():
                if table in kept:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column}"))
        connection.execute(text(f"PRAGMA user_version = {TABLES_VERSION}"))
        connection.commit()


def _version_of(connection: DatabaseConnection) -> int:
    return int(connection.execute(text("PRAGMA user_version")).scalar_one())


def check_tables(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return
    has_tables = bool(inspect(engine).get_table_names())
    with engine.connect() as connection:
        version = _version_of(connection)
    if has_tables and version not in (VERSION_BEFORE, TABLES_VERSION):
        raise WrongTables(Path(engine.url.database or "").resolve())


def get_db() -> Generator[Session, None, None]:
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
