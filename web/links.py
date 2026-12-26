import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import inspect, make_url, select

from web.config import get_settings
from web.database.session import (
    WrongTables,
    check_tables,
    get_db_context,
    get_engine,
)
from web.games.models import Game, Kind
from web.games.names import same_name_key


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m web.links",
        description="List each class with the date it was made and its teacher link.",
    )
    parser.add_argument("name", nargs="?", default="", help="part of a class name")
    wanted = same_name_key(parser.parse_args(arguments).name)

    url = make_url(get_settings().database_url)
    is_file = url.get_backend_name() == "sqlite" and bool(url.database)
    file = Path(url.database or "").resolve()
    try:
        lines = [] if is_file and not file.exists() else _class_lines(wanted)
    except WrongTables as problem:
        print(problem, file=sys.stderr)
        return 1
    if not lines:
        place = file if is_file else url
        print(f"No classes found. Looked in {place}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


def _class_lines(wanted: str) -> list[str]:
    check_tables(get_engine())
    if not inspect(get_engine()).has_table(Game.__tablename__):
        return []
    with get_db_context() as db:
        classes = db.execute(
            select(Game.created_at, Game.teacher_key, Game.name)
            .where(Game.kind == Kind.CLASS)
            .order_by(Game.id.desc())
        )
        return [
            f"{created_at:%Y-%m-%d}  /t/{teacher_key}  {name}"
            for created_at, teacher_key, name in classes
            if wanted in same_name_key(name)
        ]


if __name__ == "__main__":
    sys.exit(main())
