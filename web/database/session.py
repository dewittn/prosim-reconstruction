"""
Database session management for PROSIM web interface.

Provides SQLAlchemy session factory and dependency injection
helpers for FastAPI.
"""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from sqlite3 import Connection

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from web.config import get_settings
from web.games.models import Base

# Engine and session factory (initialized lazily)
_engine = None
_SessionLocal = None

SECONDS_TO_WAIT = 30
TABLES_VERSION = 5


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


def get_engine():
    """Get or create the SQLAlchemy engine."""
    global _engine
    if _engine is None:
        config = get_settings()

        # Ensure data directory exists for SQLite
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


def get_session_factory() -> sessionmaker:
    """Get or create the session factory."""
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
        with engine.begin() as connection:
            connection.execute(text(f"PRAGMA user_version = {TABLES_VERSION}"))
    Base.metadata.create_all(bind=engine)


def check_tables(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return
    has_tables = bool(inspect(engine).get_table_names())
    with engine.connect() as connection:
        version = connection.execute(text("PRAGMA user_version")).scalar()
    if has_tables and version != TABLES_VERSION:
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
