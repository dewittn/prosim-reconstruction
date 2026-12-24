import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from tests.saved_games import every_row, use_new_database
from tests.site import new_class, new_solo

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
