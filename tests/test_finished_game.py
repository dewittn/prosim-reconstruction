import re

import pytest
from sqlalchemy import inspect, select

from tests.rounds import a_class, plan_of, play_weeks, send_all
from tests.saved_games import a_plan, every_row
from tests.site import CLASS_FORM, new_class, words
from tests.test_at_once import at_once_for
from tests.test_ending import finished
from tests.test_teacher_pages import part
from tests.visits import tries
from web.database.session import get_db_context
from web.games.classes import CLASS_LENGTHS, start_class
from web.games.links import find_plant
from web.games.models import Game, Plan, Plant, View, WorkerFile
from web.games.running import run_week, undo_run
from web.games.sending import send_plan, take_back
from web.games.solo import SOLO_LENGTHS, play_again, play_week, start_solo

HOW_SOMEONE_LOOKS = {"last_visit", "view", "watched_week", "key"}
RIVALS = ["conservative", "aggressive"]


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def kept(game_id: int) -> list[dict[str, object]]:
    with get_db_context() as db:
        plants = select(Plant.id).where(Plant.game_id == game_id)
        rows = [
            *db.scalars(select(Game).where(Game.id == game_id)),
            *db.scalars(select(Plant).where(Plant.game_id == game_id)),
            *db.scalars(select(Plan).where(Plan.plant_id.in_(plants))),
            *db.scalars(select(WorkerFile).where(WorkerFile.plant_id.in_(plants))),
        ]
        return [
            {
                name: getattr(row, name)
                for name in inspect(type(row)).columns.keys()
                if name not in HOW_SOMEONE_LOOKS
            }
            for row in rows
        ]


@pytest.mark.parametrize("weeks", CLASS_LENGTHS)
def test_a_class_of_each_length_is_played_to_its_end(client, db, weeks) -> None:
    game = start_class(db, "Class", "Ana\nBen", weeks)
    ana = game.plants[0]
    ana.company_name = "Acme"
    db.commit()
    play_weeks(db, game, weeks - 2)
    assert (game.week, game.is_over) == (weeks, False)
    teacher, student = f"/t/{game.teacher_key}", f"/s/{ana.key}"
    send_all(db, game)
    run_week(db, game, weeks)
    assert "Send the last results" in client.get(teacher).text
    assert client.get(f"{student}/reports/{weeks}").status_code == 404
    undo_run(db, game, weeks)
    take_back(db, ana, weeks)
    send_plan(db, ana, weeks, plan_of(ana, weeks))
    run_week(db, game, weeks)
    sent = client.post(teacher, data={"do": "send", "week": str(weeks)})
    assert sent.headers["location"] == f"{teacher}/standings"
    db.expire_all()
    assert game.is_over
    ending = client.get(f"{student}/game").text
    assert re.findall(r"<li><span>Week (\d+)", ending) == [
        str(week) for week in range(4, weeks + 1, 4)
    ]
    keys = part(ending, '<nav class="weeks"', "</nav>")
    reports = re.findall(r'href="([^"]*)"', keys)
    assert reports == [f"{student}/reports/{week}" for week in range(1, weeks + 1)]
    for page in [*reports, f"{student}/standings"]:
        assert client.get(page).status_code == 200
    assert "Final standings" in client.get(f"{teacher}/standings").text


def test_every_report_stays_the_one_that_was_sent(client, db) -> None:
    game = a_class(db, 2)
    game.weeks = 6
    db.commit()
    address = f"/s/{game.plants[0].key}/reports"

    def printed(week: int) -> str:
        return part(client.get(f"{address}/{week}").text, "<pre", "</pre>")

    sent = {}
    for week in range(2, 7):
        play_weeks(db, game, 1)
        sent[week] = printed(week)
    assert game.is_over
    assert len(set(sent.values())) == 5
    assert {week: printed(week) for week in sent} == sent


@pytest.mark.parametrize("as_teacher", [True, False])
def test_nothing_changes_a_finished_class(client, db, as_teacher) -> None:
    game = finished(db, [70, 60, 50])
    before = kept(game.id)
    key = game.teacher_key if as_teacher else game.plants[0].key
    for week in (2, 3):
        answers = tries(client, key, week)
        assert {answer.status_code for answer in answers} <= {
            *(200, 303, 307, 403, 404, 405, 409, 422)
        }
    assert kept(game.id) == before


def test_nothing_changes_a_finished_solo_game(client, db) -> None:
    player = solo_finished(db)
    before = kept(player.game_id)
    tries(client, player.key, 9)
    assert kept(player.game_id) == before


def test_a_finished_class_says_why_a_rule_stays(client, db) -> None:
    game = finished(db, [70, 60])
    rules = f"/t/{game.teacher_key}/rules"
    page = client.get(rules).text
    assert "The game is over, so its rules can't be changed." in page
    assert page.count("<fieldset") == page.count("<fieldset disabled")
    assert "data-saves" not in page
    form = {"rule": "names_shown", "names_shown": "student"}
    assert client.post(rules, data=form).status_code == 409


def test_a_student_who_never_came_still_sees_how_it_went(client, db) -> None:
    game = start_class(db, "Class", "Ana\nBen")
    game.weeks = 2
    db.commit()
    play_weeks(db, game, 1)
    link = f"/s/{game.plants[1].key}"
    client.post(f"{link}/watched", data={"week": "2"})
    assert client.get(link).headers["location"] == f"{link}/game"
    assert '<h1 tabindex="-1" data-home>Ben</h1>' in client.get(f"{link}/game").text
    client.post(link, data={"company_name": "Late"})
    db.expire_all()
    assert game.plants[1].company_name is None


def test_a_new_class_leaves_the_finished_one_alone(client, db) -> None:
    game = finished(db, [70, 60])
    before = kept(game.id)
    page = client.get(f"/t/{game.teacher_key}/standings").text
    assert 'href="/class/new">Start a new class' in page
    assert f'href="/t/{game.teacher_key}/results.csv" download' in page
    started = new_class(client, students=CLASS_FORM["students"])
    assert started != f"/t/{game.teacher_key}"
    assert kept(game.id) == before
    for plant in game.plants:
        assert client.get(f"/s/{plant.key}/game").status_code == 200


@pytest.mark.parametrize("students", [2, 9])
def test_a_teacher_looks_back_at_any_week(client, db, students) -> None:
    game = a_class(db, students)
    game.weeks = 5
    db.commit()
    teacher = f"/t/{game.teacher_key}"
    shown = {}
    for week in range(2, 6):
        send_all(db, game, but=(2,) if week == 3 else ())
        client.post(
            teacher,
            data={"do": "run", "week": str(week), "choice": "idle", "missing": "2"},
        )
        shown[week] = tables(client.get(teacher).text)
        assert client.get(f"{teacher}/weeks/2").headers["location"] == teacher
        client.post(teacher, data={"do": "send", "week": str(week)})
    keys = part(client.get(f"{teacher}/standings").text, '<nav class="weeks"', "</nav>")
    addresses = re.findall(r'href="([^"]*)"', keys)
    assert addresses == [f"{teacher}/weeks/{week}" for week in range(1, 6)]
    for week, page in enumerate(map(client.get, addresses), start=1):
        assert page.status_code == 200
        assert "<form" not in page.text and "<button" not in page.text
        assert f"<h2>Week {week} results</h2>" in page.text
        assert ("no plan, stood idle" in page.text) == (week == 3)
        if week > 1:
            assert tables(page.text) == shown[week]
    first = client.get(addresses[0]).text
    assert "Nobody has been trained" not in first and "Level in" not in first
    for wrong in ("0", "6", "x"):
        assert client.get(f"{teacher}/weeks/{wrong}").status_code == 303


def tables(page: str) -> list[str]:
    found = re.findall(r"<tbody>(.*?)</tbody>", page, re.DOTALL)
    return [words(table) for table in found]


def test_a_look_back_at_a_full_class_can_be_sorted(client, db) -> None:
    game = finished(db, [50 + number for number in range(9)])
    address = f"/t/{game.teacher_key}/weeks/2"
    page = client.get(address).text
    assert f'href="{address}?sort=efficiency"' in page
    by_place = tables(page)
    by_company = tables(client.get(f"{address}?sort=company").text)
    assert by_place[0].split()[1:3] == ["Company", "9"]
    assert by_company[0].split()[1:3] == ["Company", "1"]


def solo_finished(db, weeks: int = 8, view: View = View.FLOOR) -> Plant:
    player = start_solo(db, "Harbor Works", weeks, RIVALS, view=view)
    for week in range(2, weeks + 1):
        play_week(db, player, a_plan(week))
    return player


def press_of(page: str) -> str:
    [press] = re.findall(r'name="game" value="([^"]+)"', page)
    return press


@pytest.mark.parametrize("weeks", SOLO_LENGTHS)
@pytest.mark.parametrize("view", list(View))
def test_a_solo_game_can_be_played_again(client, db, weeks, view) -> None:
    player = solo_finished(db, weeks, view)
    link = f"/s/{player.key}"
    player.watched_week = weeks
    db.commit()
    home = client.get(link).headers["location"]
    assert home == f"{link}/{'game' if view == View.FLOOR else 'standings'}"
    page = client.get(home).text
    assert "Play again" in page
    before = {name: set(rows) for name, rows in every_row().items()}

    started = client.post(f"{link}/again", data={"game": press_of(page)})
    assert started.status_code == 303
    new_link = started.headers["location"]
    assert new_link != link
    for name, rows in every_row().items():
        assert before[name] <= set(rows)
    db.expire_all()
    new = find_plant(db, new_link.removeprefix("/s/"))
    old, game = player.game, new.game
    assert (game.week, game.weeks, game.name) == (2, weeks, old.name)
    assert game.seed != old.seed
    assert [(each.shown_name, each.rival_style) for each in game.plants] == [
        (each.shown_name, each.rival_style) for each in old.plants
    ]
    assert (new.view, new.plans) == (view, [])
    assert client.get(new_link).status_code == 200
    assert client.get(home).status_code == 200


def test_a_second_press_opens_the_same_new_game(client, db) -> None:
    player = solo_finished(db)
    link = f"/s/{player.key}"
    first, later = (press_of(client.get(f"{link}/game").text) for _ in range(2))
    assert first != later

    def press(game: str) -> str:
        answer = client.post(f"{link}/again", data={"game": game})
        return answer.headers["location"]

    assert press(first) == press(first)
    assert press(first) != press(later)
    assert len(every_row()["games"]) == 3


def test_two_presses_at_once_start_one_game(client, db) -> None:
    key = solo_finished(db).key

    def press(own_db) -> str:
        return play_again(own_db, find_plant(own_db, key), "one press").key or ""

    first, second = at_once_for(press, press)
    assert first == second
    assert len(every_row()["games"]) == 2


def test_only_a_finished_solo_game_is_played_again(client, db) -> None:
    unfinished = start_solo(db, "Harbor Works", 8, RIVALS)
    student = finished(db, [70, 60]).plants[0]
    before = every_row()
    for plant in (unfinished, student):
        answer = client.post(f"/s/{plant.key}/again", data={"game": "x"})
        assert answer.headers["location"] == f"/s/{plant.key}"
    assert every_row() == before
    assert "Play again" not in client.get(f"/s/{student.key}/game").text
