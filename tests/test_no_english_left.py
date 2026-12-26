import json
import re
from collections.abc import Callable
from pathlib import Path

import pytest
from jinja2 import Environment

import web
from prosim.engine.production import RAW_MATERIALS
from tests.guided import bring_to, note_place, send
from tests.languages import make_language
from tests.leftovers import (
    CLASS,
    COMPANY,
    LANGUAGE,
    STUDENTS,
    circled,
    left_in_english,
    left_in_facts,
    leftovers,
)
from tests.rounds import (
    SAME_LUCK,
    choose_for_missing,
    keep_file,
    play_weeks,
    send_all,
    set_clock,
)
from tests.site import SOLO_FORM, new_solo_with_offer, typed_plan
from web import translations
from web.database.session import get_db_context
from web.ending_view import view_ending
from web.games import problems, running
from web.games.classes import name_company, start_class
from web.games.models import FillIn, Game, NamesShown, View, WhenMissing, WhenRun
from web.games.results import Result, notes
from web.games.rules import choose_due_time, choose_when_missing, choose_when_run
from web.games.running import run_week, send_results
from web.games.sending import save_work, send_plan
from web.games.standings import Chart, Standing, StudentStandings
from web.games.weeks_played import Event, Shipment, Truck, What
from web.report_news import tell_week, truck_words
from web.saying import speaking
from web.translations import languages as all_languages

TEMPLATES = Path(web.__file__).parent / "templates"
NOT_FOR_READERS = re.compile(r"{% block (?:tab|script) %}.*?{% endblock %}", re.DOTALL)
FACTS = re.compile(
    r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', re.DOTALL
)
VISITOR = {"Accept-Language": LANGUAGE}
THURSDAY = "2027-01-14T12:00:00+00:00"
FRIDAY = "2027-01-15T18:00:00+00:00"


@pytest.fixture(autouse=True)
def in_circles(tmp_path, monkeypatch) -> None:
    folder = tmp_path / "languages"
    make_language(folder, LANGUAGE, circled)
    monkeypatch.setattr(translations, "FOLDER", folder)


@pytest.fixture
def db(client):
    client.headers.update(VISITOR)
    with get_db_context() as session:
        yield session


@pytest.fixture
def look(client) -> Callable[..., str]:
    client.headers.update(VISITOR)

    def check(address: str, status: int = 200, **sent) -> str:
        ask = client.post if sent else client.get
        answer = ask(address, **sent)
        assert answer.status_code == status, (address, answer.status_code)
        if answer.headers["content-type"].startswith("application/json"):
            _check_answer(address, answer.json())
        else:
            assert f'<html lang="{LANGUAGE}"' in answer.text, address
            assert leftovers(answer.text) == [], address
            for facts in FACTS.findall(answer.text):
                assert left_in_facts(json.loads(facts)) == [], address
        return answer.text

    return check


def _check_answer(address: str, answer: dict) -> None:
    told = [*answer.get("mistakes", {}).values()]
    told += [answer.get("plan", "")] if "saves" in answer else []
    told += [answer.get("problem", "")] if not told else []
    assert [each for each in told if left_in_english(each)] == [], address


def a_class(db, names: list[str] | None = None, view: View = View.FLOOR) -> Game:
    students = names or STUDENTS
    game = start_class(db, CLASS, "\n".join(students), 12, language=LANGUAGE)
    game.seed = SAME_LUCK
    for plant in game.plants[1:]:
        name_company(db, plant, f"{COMPANY} {plant.number}")
    name_company(db, game.plants[0], COMPANY)
    for plant in game.plants:
        plant.view = view
    db.commit()
    return game


def teacher(game: Game) -> str:
    return f"/t/{game.teacher_key}"


def student(game: Game, number: int = 1) -> str:
    return f"/s/{game.plants[number - 1].key}"


def in_both_views(look, address: str) -> None:
    for view in View:
        look(f"{address}{'&' if '?' in address else '?'}view={view}&stay=1")


def a_big_class() -> list[str]:
    return [f"{STUDENTS[0]} {number}" for number in range(1, 13)]


# ---------- Every branch of every template ----------


@pytest.mark.parametrize(
    "file", sorted(TEMPLATES.rglob("*.html")), ids=lambda file: file.stem
)
def test_no_template_holds_a_text_outside_the_calls(file) -> None:
    source = NOT_FOR_READERS.sub("", file.read_text(encoding="utf-8"))
    pieces = Environment().lex(source)
    page = "".join(words for _, kind, words in pieces if kind == "data")
    assert [text for text in leftovers(page) if '="' not in text] == []


# ---------- Pages for everyone ----------


def test_the_public_pages(look) -> None:
    for address in ("/", "/rules", "/class/new", "/solo/new"):
        look(address)
    look("/s/nobody", 404)
    look("/class/new", 413, data={"name": "n" * 200_000})


def test_a_page_that_failed(client, monkeypatch) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError

    monkeypatch.setattr("web.routes.front.menu_for_visitor", fail)
    transport = client._transport
    monkeypatch.setattr(transport, "raise_server_exceptions", False)
    answer = client.get("/", headers=VISITOR)
    assert answer.status_code == 500
    assert leftovers(answer.text) == []


@pytest.mark.parametrize(
    "wrong",
    [
        {"name": ""},
        {"name": "n" * 81},
        {"weeks": "13"},
        {"students": ""},
        {"students": "\n".join(f"Zoltan {number}" for number in range(41))},
        {"students": f"{STUDENTS[0]} " * 9},
        {"students": "Zoltan\nzoltan"},
        {"students": "Zoltan\n" * 1500},
    ],
)
def test_mistakes_in_a_new_class(look, wrong) -> None:
    form = {"name": CLASS, "weeks": "12", "students": "\n".join(STUDENTS), **wrong}
    look("/class/new", 422, data=form)


@pytest.mark.parametrize(
    "wrong",
    [
        {"company_name": " "},
        {"company_name": "n" * 41},
        {"company_name": "Midway Mfg."},
        {"weeks": "9"},
        {"rivals": []},
        {"rivals": ["balanced", "balanced"]},
    ],
)
def test_mistakes_in_a_new_solo_game(look, wrong) -> None:
    typed = wrong.get("company_name", "")
    page = look("/solo/new", 422, data={**SOLO_FORM, "company_name": COMPANY, **wrong})
    assert typed.strip() in page


# ---------- A class ----------


def test_a_class_from_the_first_visit_to_the_results(look, db, monkeypatch) -> None:
    set_clock(monkeypatch, THURSDAY)
    game = start_class(db, CLASS, "\n".join(STUDENTS), 12, language=LANGUAGE)
    game.seed = SAME_LUCK
    db.commit()
    first, home = student(game), teacher(game)
    look(first)
    look(first, 422, data={"company_name": STUDENTS[1]})
    for page in ("", "/standings", "/students", "/rules"):
        look(home + page)
    for plant in game.plants:
        name_company(db, plant, f"{COMPANY} {plant.number}")
    in_both_views(look, first)
    look(f"{first}/reports/1?view=classic")
    look(f"{first}/reports/1")
    look(f"{first}/reports/9", 404)
    look(f"{first}/reports/9?view=classic", 404)
    in_both_views(look, f"{first}/standings")
    save_work(db, game.plants[0], 2, typed_plan(2))
    in_both_views(look, first)
    send_plan(db, game.plants[0], 2, typed_plan(2))
    in_both_views(look, first)
    look(f"{first}?view=floor&sent=1")
    look(home)
    look(home, data={"do": "run", "week": "2"})
    send_plan(db, game.plants[1], 2, typed_plan(2, raw_materials_regular="0"))
    look(home, data={"do": "run", "week": "2"})
    send_plan(db, game.plants[2], 2, typed_plan(2))
    look(home)
    in_both_views(look, first)
    run_week(db, game, 2)
    look(home + "?just=ran")
    in_both_views(look, first)
    look(home + "/students")
    look(home, 409, data={"do": "run", "week": "2"})
    send_results(db, game, 2)
    look(home + "?sent=2")
    look(home, 409, data={"do": "undo", "week": "2"})
    look(home, 409, data={"do": "undo", "week": "3"})
    look(home, 409, data={"do": "run", "week": "5"})
    look(home + "/students")
    look(home + "/standings")
    in_both_views(look, f"{first}/reports/2")
    look(f"{first}/weeks/2/watch")
    in_both_views(look, f"{first}/standings")
    look(home + "/students", 409, data={"students": "Late"})


def test_plans_never_sent(look, db) -> None:
    game = a_class(db)
    first, home = student(game), teacher(game)
    save_work(db, game.plants[0], 2, typed_plan(2))
    send_all(db, game, but=(1, 2))
    run_week(db, game, 2, choose_for_missing(game, FillIn.REPEAT))
    look(home)
    for number in (1, 2):
        in_both_views(look, student(game, number))
    send_results(db, game, 2)
    for number in (1, 2):
        in_both_views(look, student(game, number))
    look(f"{first}?start=unsent&view=classic")
    in_both_views(look, f"{first}/reports/2")
    look(f"{first}/weeks/2/watch")
    send_all(db, game, but=(1,))
    look(home, data={"do": "run", "week": "3"})
    run_week(db, game, 3, choose_for_missing(game, FillIn.IDLE))
    look(home)
    send_results(db, game, 3)
    in_both_views(look, f"{first}/reports/3")


@pytest.mark.parametrize("missing", list(WhenMissing))
@pytest.mark.parametrize("when_run", list(WhenRun))
def test_plans_that_are_due(look, db, monkeypatch, missing, when_run) -> None:
    set_clock(monkeypatch, THURSDAY)
    game = a_class(db)
    first, home = student(game), teacher(game)
    choose_when_missing(db, game, missing)
    choose_due_time(db, game, 4, "17:00")
    choose_when_run(db, game, when_run)
    send_all(db, game, but=(1, 2))
    pages = (home, f"{home}?card=1", f"{home}?card=3", f"{home}/rules?saved=due")
    for page in pages:
        look(page)
    in_both_views(look, first)
    in_both_views(look, student(game, 3))
    set_clock(monkeypatch, FRIDAY)
    for page in pages:
        look(page)
    in_both_views(look, first)


def test_a_week_that_ran_or_failed_by_itself(look, db, monkeypatch) -> None:
    set_clock(monkeypatch, THURSDAY)
    game = a_class(db)
    choose_due_time(db, game, 4, "17:00")
    choose_when_run(db, game, WhenRun.BY_ITSELF)
    send_all(db, game)
    look(teacher(game))

    def fail(*_: object) -> None:
        raise RuntimeError

    set_clock(monkeypatch, FRIDAY)
    with monkeypatch.context() as patched:
        patched.setattr(running, "_run_every_plant", fail)
        look(teacher(game))
        look(teacher(game), 500, data={"do": "run", "week": "2"})
    db.refresh(game)
    game.waiting = None
    db.commit()
    look(teacher(game))
    db.refresh(game)
    assert game.ran_by_itself


def test_a_big_class(look, db, monkeypatch) -> None:
    set_clock(monkeypatch, THURSDAY)
    game = a_class(db, a_big_class())
    home = teacher(game)
    send_all(db, game, but=(1, 2, 3))
    keep_file(db, game.plants[3], 1, estimate="90", note="")
    for query in ("", "?card=1", "?card=5", "?card=5&plans=all", "?plans=all"):
        look(home + query)
    look(home, data={"do": "run", "week": "2"})
    run_week(db, game, 2, choose_for_missing(game))
    for sort in ("", "spent", "company"):
        look(f"{home}?sort={sort}")
    send_results(db, game, 2)
    play_weeks(db, game, 2)
    look(home + "/standings?company=9")
    in_both_views(look, f"{student(game, 12)}/standings")
    in_both_views(look, f"{student(game, 12)}/standings?show=all")
    in_both_views(look, f"{student(game, 12)}/reports/4")


@pytest.mark.parametrize("names", list(NamesShown))
def test_the_end_of_a_class(look, client, db, monkeypatch, names) -> None:
    set_clock(monkeypatch, THURSDAY)
    game = a_class(db)
    play_weeks(db, game, 2)
    game.weeks, game.names_shown = 4, names
    db.commit()
    send_all(db, game, but=(1,))
    run_week(db, game, 4, choose_for_missing(game))
    home = teacher(game)
    look(home)
    send_results(db, game, 4)
    for page in ("/standings", "/students", "/rules", "/winners", "/weeks/4"):
        look(home + page)
    if names == NamesShown.OWN_PLACE:
        client.post(f"{home}/winners", data={"do": "show"})
        assert COMPANY in look(f"{home}/winners")
    for number in (1, 2):
        first = student(game, number)
        look(f"{first}/weeks/4/watch")
        client.post(f"{first}/watched", data={"week": "4"})
        look(f"{first}/game")
        in_both_views(look, f"{first}/standings")
        in_both_views(look, f"{first}/reports/4")
    look(f"{first}/plan", 409, data=typed_plan(4))
    look(f"{home}/rules", 409, data={"rule": "names_shown", "names_shown": "own"})
    heading = client.get(f"{home}/results.csv").text.splitlines()[0]
    assert not left_in_english(heading.removeprefix("\ufeff"))


# ---------- A game alone ----------


def test_a_game_alone(look, client, db) -> None:
    form = {"company_name": COMPANY, "rivals": ["balanced", "conservative"]}
    key = new_solo_with_offer(client, **form)
    look(key)
    client.post(f"{key}/week-1", data={"do": "leave"})
    in_both_views(look, key)
    for week in range(2, 9):
        plan = typed_plan(week, m1_hours="50" if week % 2 else "20")
        assert client.post(f"{key}/plan", data=plan).status_code == 303
        in_both_views(look, f"{key}/reports/{week}")
        look(f"{key}/weeks/{week}/watch")
        if week in (2, 3):
            in_both_views(look, key)
            in_both_views(look, f"{key}/standings")
    client.post(f"{key}/watched", data={"week": "8"})
    look(f"{key}/game")
    in_both_views(look, f"{key}/standings")


def test_facts_for_scripts_are_the_same_in_every_language(client, db) -> None:
    game = a_class(db)
    play_weeks(db, game, 1)
    first = student(game)

    def facts_in(language: str, address: str) -> list[object]:
        game.plants[0].language = language
        db.commit()
        page = client.get(address, headers={"Accept-Language": language}).text
        assert f'<html lang="{language}"' in page
        return [json.loads(facts) for facts in FACTS.findall(page)]

    for address in (
        f"{first}?stay=1",
        f"{first}/weeks/2/watch",
        "/week-1/watch",
        "/week-1/report",
    ):
        in_english = facts_in("en", address)
        assert in_english, address
        assert facts_in(LANGUAGE, address) == in_english, address


def test_week_1_with_lou(look, client) -> None:
    for page in ("", "/watch", "/report", "/file", "/news"):
        look(f"/week-1{page}")
    look("/week-1/plan", data=typed_plan(1))
    look("/week-1/plan", data={**typed_plan(1), "m1_hours": "h" * 101})
    look("/week-1/workers", 422, data={"worker": "3", "estimate": "x"})
    for stage in ("planning", "partway", "sent", "watched", "filed"):
        plant = new_solo_with_offer(client, company_name=COMPANY)
        look(f"{plant}?offer=1")
        bring_to(client, plant, stage)
        home = f"{plant}/week-1"
        if stage in ("planning", "partway"):
            look(home)
        else:
            for page in ("/watch", "/report", "/file", "/news"):
                look(home + page)
            look(f"{home}/plan", data=typed_plan(1))
    assert note_place(client, home, "nowhere") == 422
    look(f"{home}/reading", 422, data={"place": "nowhere"})
    client.post(home, data={"do": "leave"})
    look(f"{home}/news")
    look(f"{home}/forecast", 409, data={"week": "1"})
    plant = new_solo_with_offer(client, company_name=COMPANY)
    bring_to(client, plant, "planning")
    assert send(client, f"{plant}/week-1", m9_operator="3").status_code == 200
    look(f"{plant}/week-1/plan", data={**typed_plan(1), "based_on": "7"})


# ---------- Each kind of mistake ----------


def test_mistakes_on_a_plan(look, client, db) -> None:
    game = a_class(db)
    first = student(game)
    wrong = typed_plan(
        2,
        quality_budget="x",
        maintenance_budget="9999999999",
        m1_operator="x",
        m2_hours="1",
        m3_part_type="7",
    )
    client.post(f"{first}/plan", data={**wrong, "do": "save"})
    in_both_views(look, f"{first}?check=1")
    look(f"{first}/plan", 422, data={**wrong, "m4_hours": "4" * 101})
    look(f"{first}/plan", 409, data={**typed_plan(2), "based_on": "9"})
    look(f"{first}/plan", 409, data=typed_plan(1))
    look(f"{first}/plan", 409, data=typed_plan(5))
    look(f"{first}/plan", 409, data={"do": "take back", "week": "2"})
    look(f"{first}/forecast", 422, data=wrong)
    look(f"{first}/forecast", 422, data={"week": "x"})
    look(f"{first}/forecast", 409, data={"week": "1"})
    look(f"{first}/weeks/9", 404)
    look(f"{first}/view", 422, data={"view": "x"})
    look(f"{first}/watched", 404, data={"week": "9"})
    for typed in (
        {"worker": "3"},
        {"worker": "99", "based_on": "0"},
        {"worker": "3", "estimate": "x", "based_on": "0"},
        {"worker": "3", "note": "n" * 61, "based_on": "0"},
    ):
        look(f"{first}/workers", 422, data=typed)
    look(f"{first}/workers", 409, data={"worker": "3", "note": "n", "based_on": "9"})
    send_plan(db, game.plants[0], 2, typed_plan(2))
    look(f"{first}/plan", 409, data=typed_plan(2))
    for week in (1, 2):
        look(f"{first}/news?week={week}")


def test_mistakes_of_a_teacher(look, db) -> None:
    home = teacher(a_class(db))
    for form in (
        {"rule": "names_shown", "names_shown": "x"},
        {"rule": "language", "language": "x"},
        {"rule": "when_run", "when_run": WhenRun.BY_ITSELF},
        {"rule": "due", "due": "weekly", "weekday": "9", "time": "17:00"},
        {"rule": "due", "due": "weekly", "weekday": "2", "time": "x"},
        {"rule": "due", "due": "weekly", "weekday": "2", "time_zone": "x"},
    ):
        look(f"{home}/rules", 422, data=form)
    look(f"{home}/students", 422, data={"students": STUDENTS[0]})


def test_every_kind_of_problem_is_said() -> None:
    values: dict[str, object] = {
        "week": 2,
        "open_week": 3,
        "last_week": 8,
        "name": COMPANY,
        "key": "key",
        "numbers": [1, 2],
        "suggested": "repeat",
    }
    kinds = set(problems.Problem.__subclasses__())
    kinds -= {problems.FieldProblem, problems.PlanProblem}
    assert len(kinds) > 20
    with speaking(all_languages()[LANGUAGE]):
        for kind in kinds:
            made = kind.__init__.__annotations__
            problem = kind(**{name: values[name] for name in made if name != "return"})
            assert not left_in_english(problem.message), kind


# ---------- What chance decides ----------


def test_what_happens_in_a_week() -> None:
    material = (RAW_MATERIALS, "X'")
    late = Event(What.MISSED_THE_TRUCK, "X", units=1200, cost=900)
    events = [
        *(
            Event(What.BROKE_DOWN, "X", 1, 1, 2.5, units, 400)
            for units in (None, 1, 1200)
        ),
        *(Event(What.CHANGED_OVER, "X", at, 1, 1.0, 1200, 40) for at in (1, 7)),
        *(
            Event(What.RAN_OUT, "X", 5, worker, 1.5, material=each)
            for each in material
            for worker in (1, 0)
        ),
        late,
    ]
    alone = [Event(What.RAN_OUT, "X", 5, 99, 1.0, material=each) for each in material]
    with speaking(all_languages()[LANGUAGE]):
        told = [*tell_week(events, True), *tell_week([*alone, late], False)]
        words = [each.text for each in told]
        for shipped in (0, 5):
            load = Shipment(ordered=9, shipped=shipped, short=9 - shipped, fine=1)
            words += [truck_words(Truck(full, {"X": load})) for full in (50, 100)]
    assert len(words) == 15
    assert [each for each in words if left_in_english(each)] == []


def rows(*places: int) -> list[Standing]:
    return [
        Standing(place, number, f"{COMPANY} {number}", 50.0, movement=number - 2)
        for number, place in enumerate(places, start=1)
    ]


@pytest.mark.parametrize(
    "places",
    [
        (1,),
        (1, 2),
        (2, 1),
        (1, 1),
        (1, 2, 2),
        (3, 1, 1),
        (1, 1, 1, 1, 1),
        (1, 2, 2, 2, 2),
        (5, 1, 1, 1, 1),
    ],
)
def test_every_ending(client, db, places) -> None:
    plant = a_class(db).plants[0]
    table = rows(*places)
    standings = StudentStandings(table[0], len(places), table, table, Chart([1], []))
    fill = {"fines": 5.0, "spent": 1.0, "nobody_trained": True}
    results = [Result(row, 50.0, **fill) for row in table]
    with speaking(all_languages()[LANGUAGE]):
        ending = view_ending(plant, standings)
        told = [ending.title, ending.words, *(each.text for each in notes(results))]
    assert [each for each in told if left_in_english(each)] == []
