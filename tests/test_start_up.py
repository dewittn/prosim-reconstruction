import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tests.saved_games import every_row, forget_database, use_new_database
from tests.site import new_class, new_solo
from web import links
from web.database.session import TABLES_VERSION, WrongTables, init_db
from web.games.models import Base

PROJECT = Path(__file__).parent.parent
START_AND_STOP = """
from fastapi.testclient import TestClient
from web.app import app
with TestClient(app) as client:
    assert client.get("/").status_code == 200
"""


def start_and_stop(folder: Path) -> None:
    settings = {**os.environ, "PYTHONPATH": str(PROJECT)}
    settings.pop("PROSIM_DATABASE_URL", None)
    subprocess.run(
        [sys.executable, "-c", START_AND_STOP], cwd=folder, env=settings, check=True
    )


def test_starting_the_site_leaves_the_old_games_alone(tmp_path) -> None:
    old_games = tmp_path / "data" / "prosim.db"
    old_games.parent.mkdir()
    with sqlite3.connect(old_games) as old:
        old.execute("create table games (id text, name text)")
        old.execute("insert into games values ('1', 'An old game')")
    old.close()
    before, saved_at = old_games.read_bytes(), old_games.stat().st_mtime_ns

    start_and_stop(tmp_path)

    assert old_games.read_bytes() == before
    assert old_games.stat().st_mtime_ns == saved_at
    names = sorted(file.name for file in old_games.parent.iterdir())
    assert names == ["classes.db", "prosim.db"]


def test_starting_the_site_again_keeps_every_class(
    client, tmp_path, monkeypatch
) -> None:
    folder = tmp_path / "data"
    folder.mkdir()
    use_new_database(folder, monkeypatch)
    new_class(client)
    new_solo(client)
    before = every_row()
    assert len(before["games"]) == 2

    start_and_stop(tmp_path)

    assert every_row() == before


def test_a_file_from_another_version_stops_the_site(
    tmp_path, monkeypatch, capsys
) -> None:
    file = tmp_path / "classes.db"
    with sqlite3.connect(file) as old:
        old.execute("create table games (id integer, name text)")
        old.execute("insert into games values (1, 'An older class')")
    old.close()
    before, saved_at = file.read_bytes(), file.stat().st_mtime_ns
    monkeypatch.setenv("PROSIM_DATABASE_URL", f"sqlite:///{file}")
    forget_database(monkeypatch)

    with pytest.raises(WrongTables) as problem:
        init_db()

    assert str(file) in str(problem.value)
    assert "different version" in str(problem.value)
    assert links.main([]) == 1
    assert str(file) in capsys.readouterr().err
    started = subprocess.run(
        [sys.executable, "-m", "uvicorn", "web.app:app", "--port", "0"],
        cwd=PROJECT,
        env={**os.environ, "PROSIM_DATABASE_URL": f"sqlite:///{file}"},
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert started.returncode != 0
    assert str(problem.value) in started.stderr
    assert "Traceback" not in started.stderr
    assert file.read_bytes() == before
    assert file.stat().st_mtime_ns == saved_at


START_WITH_LANGUAGES = """
import sys
from pathlib import Path
import uvicorn
from web import translations
translations.FOLDER = Path(sys.argv[1])
uvicorn.run("web.app:app", port=0)
"""


@pytest.mark.parametrize(
    ("charset", "rule"), [("utf-8", "n % 0"), ("nonsense", "n != 1")]
)
def test_a_broken_language_file_stops_the_site(tmp_path, charset, rule) -> None:
    file = tmp_path / "eo.po"
    file.write_text(
        'msgid ""\nmsgstr ""\n'
        f'"Content-Type: text/plain; charset={charset}\\n"\n'
        f'"Plural-Forms: nplurals=2; plural=({rule});\\n"\n'
        '\nmsgid "Send"\nmsgstr "Sendu ĝin"\n',
        encoding="utf-8",
    )
    database = f"sqlite:///{tmp_path / 'classes.db'}"
    started = subprocess.run(
        [sys.executable, "-c", START_WITH_LANGUAGES, str(tmp_path)],
        cwd=PROJECT,
        env={**os.environ, "PROSIM_DATABASE_URL": database},
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert started.returncode != 0
    assert str(file) in started.stderr
    assert "Traceback" not in started.stderr


def test_the_version_goes_up_when_the_tables_change() -> None:
    columns = {
        name: " ".join(column.name for column in table.columns)
        for name, table in Base.metadata.tables.items()
    }
    assert (TABLES_VERSION, columns) == (
        8,
        {
            "games": "id kind name weeks week seed teacher_key created_at opened_at"
            " run_at ran_by_itself due_at waiting due_weekday due_time time_zone names_shown"
            " when_missing when_run planning_help worker_pace plant_view language",
            "plants": "id game_id number student_name company_name key rival_style"
            " company_json next_company_json last_visit view watched_week"
            " walkthrough_json language",
            "plans": "id plant_id week work_json saves decisions_json sent_at filled_in"
            " estimates_json",
            "worker_files": "id plant_id worker estimate note saves",
        },
    )
