import re
from datetime import UTC, datetime

import pytest

from tests.saved_games import every_row, forget_database, use_new_database
from web.config import WebConfig
from web.database.session import get_db_context
from web.games.classes import name_company, start_class
from web.games.links import find_class, find_plant, record_visit, replace_link
from web.games.problems import LinkProblem, StudentNotFound
from web.games.solo import start_solo
from web.links import main


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def test_every_link_is_long_and_different(db) -> None:
    game = start_class(db, "Class", "\n".join(f"Student {n}" for n in range(25)))
    keys = [game.teacher_key, *(plant.key for plant in game.plants)]
    assert len(set(keys)) == 26
    assert all(re.fullmatch(r"[\w-]{22}", key) for key in keys)


def test_a_link_opens_one_place(db) -> None:
    game = start_class(db, "Class", "Ana\nBen")
    ana, ben = game.plants

    assert find_class(db, game.teacher_key) is game
    assert find_plant(db, ana.key) is ana
    assert find_plant(db, ben.key) is ben
    for find, key in [
        (find_class, ana.key),
        (find_plant, game.teacher_key),
        (find_class, ""),
        (find_plant, ""),
        (find_plant, "made-up"),
        (find_plant, ana.key.swapcase()),
    ]:
        with pytest.raises(LinkProblem, match="Ask your teacher for a new one"):
            find(db, key)


def test_replacing_a_link_changes_nothing_else(db) -> None:
    game = start_class(db, "Class", "Ana\nBen")
    ana, ben = game.plants
    name_company(db, ana, "Acme")
    record_visit(db, ana)
    old_key, before = ana.key, every_row()

    replaced = replace_link(db, game, ana.number)

    with pytest.raises(LinkProblem):
        find_plant(db, old_key)
    assert find_plant(db, replaced.key).id == ana.id
    after = every_row()
    assert after["games"] == before["games"]
    assert after["plants"][1] == before["plants"][1]
    changed = [
        (old, new)
        for old, new in zip(before["plants"][0], after["plants"][0], strict=True)
        if old != new
    ]
    assert changed == [(old_key, replaced.key)]


def test_only_students_in_the_class_get_a_new_link(db) -> None:
    game = start_class(db, "Class", "Ana")
    start_class(db, "Other", "Ben\nChi")
    before = every_row()

    for number in [0, 2, 10**30]:
        with pytest.raises(StudentNotFound):
            replace_link(db, game, number)

    assert every_row() == before


def test_a_visit_is_remembered(db) -> None:
    ana, ben = start_class(db, "Class", "Ana\nBen").plants
    assert ana.last_visit is None

    record_visit(db, ana)

    assert abs((datetime.now(UTC) - ana.last_visit).total_seconds()) < 60
    assert ben.last_visit is None


def test_whoever_runs_the_server_can_look_up_a_teacher_link(db, capsys) -> None:
    monday = start_class(db, "Monday class", "Ana")
    tuesday = start_class(db, "Tuesday class", "Ben")
    start_solo(db, "Solo Works", 8, ["balanced"])
    lines = [
        f"{game.created_at:%Y-%m-%d}  /t/{game.teacher_key}  {game.name}"
        for game in [tuesday, monday]
    ]

    assert main([]) == 0
    assert capsys.readouterr().out.splitlines() == lines
    assert main(["MONDAY"]) == 0
    assert capsys.readouterr().out.splitlines() == lines[1:]
    assert main(["friday"]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "No classes found" in printed.err


def test_looking_up_links_creates_nothing(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PROSIM_DATABASE_URL", raising=False)
    forget_database(monkeypatch)

    assert main([]) == 1

    assert str(tmp_path.resolve() / "data" / "classes.db") in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_looking_in_another_file_leaves_it_alone(tmp_path, monkeypatch, capsys) -> None:
    file = tmp_path / "empty.db"
    file.touch()
    monkeypatch.setenv("PROSIM_DATABASE_URL", f"sqlite:///{file}")
    forget_database(monkeypatch)

    assert main([]) == 1

    assert str(file.resolve()) in capsys.readouterr().err
    assert file.stat().st_size == 0


def test_games_are_kept_in_a_new_file(monkeypatch) -> None:
    monkeypatch.delenv("PROSIM_DATABASE_URL", raising=False)
    assert WebConfig().database_url == "sqlite:///./data/classes.db"
    assert WebConfig.from_env().database_url == "sqlite:///./data/classes.db"
