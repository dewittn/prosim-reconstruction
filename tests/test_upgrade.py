import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

import web.database.session as database
from tests.languages import make_language
from tests.saved_games import forget_database
from tests.site import new_solo
from web import links, translations
from web.app import app
from web.database.session import TABLES_VERSION, get_db_context, init_db
from web.games.models import Base, Game

VERSION_7 = Path(__file__).parent / "saved" / "version-7.sql"
Rows = dict[str, list[dict[str, object]]]


@pytest.fixture
def old_file(tmp_path, monkeypatch) -> Path:
    file = tmp_path / "classes.db"
    with sqlite3.connect(file) as old:
        old.executescript(VERSION_7.read_text(encoding="utf-8"))
    old.close()
    monkeypatch.setenv("PROSIM_DATABASE_URL", f"sqlite:///{file}")
    forget_database(monkeypatch)
    return file


def rows_of(file: Path) -> tuple[int, Rows]:
    with sqlite3.connect(file) as saved:
        saved.row_factory = sqlite3.Row
        version = saved.execute("PRAGMA user_version").fetchone()[0]
        rows = {
            table: [dict(row) for row in saved.execute(f"SELECT * FROM {table}")]
            for table in ("games", "plants", "plans", "worker_files")
        }
    saved.close()
    return version, rows


def with_a_language(rows: Rows) -> Rows:
    new = {"games": {"language": None}, "plants": {"language": None}}
    return {
        table: [{**row, **new.get(table, {})} for row in kept]
        for table, kept in rows.items()
    }


def test_every_row_is_kept_and_a_second_start_changes_nothing(
    old_file, monkeypatch
) -> None:
    version, before = rows_of(old_file)
    assert version == 7
    assert all(before.values())
    assert "language" not in before["games"][0]

    init_db()
    upgraded = rows_of(old_file)
    assert upgraded == (TABLES_VERSION, with_a_language(before))

    forget_database(monkeypatch)
    init_db()
    assert rows_of(old_file) == upgraded


def test_an_upgraded_file_has_the_tables_of_a_new_one(old_file, tmp_path) -> None:
    def shape(file: Path) -> dict[str, list[tuple]]:
        with sqlite3.connect(file) as saved:
            tables = ("games", "plants", "plans", "worker_files")
            found = {
                table: [row[1:] for row in saved.execute(f"PRAGMA table_info({table})")]
                for table in tables
            }
        saved.close()
        return found

    init_db()
    new = tmp_path / "new.db"
    Base.metadata.create_all(create_engine(f"sqlite:///{new}"))
    assert shape(old_file) == shape(new)


def test_an_upgrade_that_stops_halfway_leaves_the_old_file(
    old_file, monkeypatch
) -> None:
    before = rows_of(old_file)
    broken = {**database.NEW_COLUMNS, "plants": "id INTEGER"}
    with monkeypatch.context() as patch:
        patch.setattr(database, "NEW_COLUMNS", broken)
        with pytest.raises(OperationalError):
            init_db()
    assert rows_of(old_file) == before

    forget_database(monkeypatch)
    init_db()
    assert rows_of(old_file) == (TABLES_VERSION, with_a_language(before[1]))


@pytest.mark.parametrize("made", [0, 1, 3])
def test_a_first_start_that_was_interrupted_opens_as_empty(
    tmp_path, monkeypatch, made
) -> None:
    file = tmp_path / "started.db"
    script = VERSION_7.read_text(encoding="utf-8")
    tables = [
        found[0]
        for name in ("games", "plants", "plans")
        if (found := re.search(rf"CREATE TABLE {name} \(.*?\n\);", script, re.DOTALL))
    ]
    assert len(tables) == 3
    with sqlite3.connect(file) as started:
        started.executescript("PRAGMA user_version = 7;" + "".join(tables[:made]))
    started.close()
    monkeypatch.setenv("PROSIM_DATABASE_URL", f"sqlite:///{file}")
    forget_database(monkeypatch)
    init_db()
    empty = {"games": [], "plants": [], "plans": [], "worker_files": []}
    assert rows_of(file) == (TABLES_VERSION, empty)
    assert new_solo(TestClient(app, follow_redirects=False))


def test_old_games_play_on_in_english(old_file, client_of_old, monkeypatch) -> None:
    make_language(old_file.parent / "languages")
    monkeypatch.setattr(translations, "FOLDER", old_file.parent / "languages")
    _, rows = rows_of(old_file)
    [game, solo, offered] = rows["games"]
    pages = [f"/t/{game['teacher_key']}", f"/t/{game['teacher_key']}/rules"]
    pages += [f"/s/{plant['key']}" for plant in rows["plants"] if plant["key"]]
    assert len(pages) == 6
    assert solo["kind"] == offered["kind"] == "solo"
    for page in pages:
        answer = client_of_old.get(page, headers={"Accept-Language": "eo"})
        assert answer.status_code == 200
        assert '<html lang="en"' in answer.text


@pytest.fixture
def client_of_old(old_file):
    init_db()
    return TestClient(app)


@pytest.mark.parametrize("version", [6, 9])
def test_any_other_version_is_refused_and_left_alone(old_file, version) -> None:
    with sqlite3.connect(old_file) as saved:
        saved.execute(f"PRAGMA user_version = {version}")
    saved.close()
    before = old_file.read_bytes()
    with pytest.raises(database.WrongTables):
        init_db()
    assert old_file.read_bytes() == before


def test_links_are_listed_without_changing_an_old_file(old_file, capsys) -> None:
    before = old_file.read_bytes()
    assert links.main([]) == 0
    assert "Monday class" in capsys.readouterr().out
    assert old_file.read_bytes() == before


def test_an_upgraded_class_takes_a_language(old_file) -> None:
    init_db()
    with get_db_context() as db:
        game = db.get(Game, 1)
        game.language = "en"
        db.commit()
    assert rows_of(old_file)[1]["games"][0]["language"] == "en"
