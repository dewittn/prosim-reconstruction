import csv
import io
import re

import pytest

from tests.rounds import a_class, play_weeks
from tests.site import words
from tests.test_ending import finished
from tests.test_teacher_pages import part
from web.database.session import get_db_context
from web.games.classes import name_company, start_class
from web.games.models import Game
from web.results_file import as_text, offered_as


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def download(client, game: Game) -> list[dict[str, str]]:
    answer = client.get(f"/t/{game.teacher_key}/results.csv")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "text/csv; charset=utf-8"
    assert answer.content.startswith(b"\xef\xbb\xbf")
    sheet = csv.DictReader(io.StringIO(answer.content.decode("utf-8-sig"), newline=""))
    return list(sheet)


def standings_of(client, game: Game) -> list[tuple[str, str, str, list[str]]]:
    page = client.get(f"/t/{game.teacher_key}/standings").text
    shown = []
    for row in re.findall(r'<tr data-key="row-(\d+)".*?</tr>', page, re.DOTALL):
        cells = part(page, f'<tr data-key="row-{row}"', "</tr>")
        by_week = part(page, f'<tr data-key="numbers-{row}"', "</tr>")
        shown.append(
            (
                part(cells, '<b class="place">', "</b>"),
                words(part(cells, 'data-swap href="', "</a>").split(">", 1)[1]),
                re.findall(r"<td>([\d.]+)%</td>", cells)[0],
                re.findall(r"<td>([\d.]+)%</td>", by_week),
            )
        )
    return shown


def in_file(sheet: list[dict[str, str]]) -> list[tuple[str, str, str, list[str]]]:
    return [
        (
            row["Place"],
            row["Company"],
            row["Final efficiency (%)"],
            [row[name] for name in row if name.startswith("Efficiency after")],
        )
        for row in sheet
    ]


def test_a_class_of_20_is_in_the_file_as_in_the_standings(client, db) -> None:
    game = a_class(db, 20)
    game.weeks = 4
    db.commit()
    play_weeks(db, game, 3)
    sheet = download(client, game)
    assert len(sheet) == 20
    assert in_file(sheet) == standings_of(client, game)
    assert {len(each[3]) for each in in_file(sheet)} == {4}
    spent = {
        plant.student_name: plant.company.reports[-1].cumulative_costs.total_costs
        for plant in game.plants
    }
    assert {row["Name"]: row["Total spent ($)"] for row in sheet} == {
        name: f"{total:.0f}" for name, total in spent.items()
    }


def test_level_students_share_a_place_in_the_file(client, db) -> None:
    game = finished(db, [60, 70, 60, 70, 50])
    sheet = download(client, game)
    assert [row["Place"] for row in sheet] == ["1", "1", "3", "3", "5"]
    assert in_file(sheet) == standings_of(client, game)


def test_names_arrive_as_they_were_typed_and_never_as_a_formula(client, db) -> None:
    game = start_class(db, "Règles: 1/2", 'Zoé, "Z" Müller\n=1+1\n@home\n李雷')
    for plant, name in zip(game.plants, ["+Plus", "-Minus", "Co, Ltd"], strict=False):
        name_company(db, plant, name)
    game.weeks = 2
    db.commit()
    play_weeks(db, game, 1)
    sheet = download(client, game)
    assert {(row["Name"], row["Company"]) for row in sheet} == {
        ('Zoé, "Z" Müller', "'+Plus"),
        ("'=1+1", "'-Minus"),
        ("'@home", "Co, Ltd"),
        ("李雷", ""),
    }
    offered = client.get(f"/t/{game.teacher_key}/results.csv")
    assert offered.headers["content-disposition"].endswith(
        "filename*=UTF-8''R%C3%A8gles%201%202%20results.csv"
    )


@pytest.mark.parametrize("start", ["=", "+", "-", "@", "\t", "\r", "\uff1d"])
def test_a_formula_becomes_text(start) -> None:
    assert as_text(f"{start}SUM(A1)") == f"'{start}SUM(A1)"
    assert as_text(f"Ana {start}") == f"Ana {start}"
    assert as_text("") == ""


@pytest.mark.parametrize(
    "unseen",
    ["\u200b", "\u200d", "\u2060", "\ufeff", "\u202e", "\u0301", "\ufe0f"]
    + ["\u00a0", "\x00", "\u3164", "\u2800", "\u115f", "\u200b\u0301 "],
)
def test_nothing_unseen_hides_a_formula(unseen) -> None:
    assert as_text(f"{unseen}=1+1") == f"'{unseen}=1+1"
    assert as_text(f"{unseen}Ana=") == f"{unseen}Ana="
    assert as_text(unseen) == unseen


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("a;=1+1;", "a;'=1+1;"),
        ('a; "=1+1', "a;' \"=1+1"),
        ("a;\u200b@x;+2", "a;'\u200b@x;'+2"),
        ("Bolts; Nuts", "Bolts; Nuts"),
    ],
)
def test_no_formula_starts_after_a_semicolon(typed, kept) -> None:
    assert as_text(typed) == kept


def test_every_text_is_quoted_and_every_figure_is_a_number(client, db) -> None:
    game = finished(db, [70, 60])
    game.plants[0].company_name = "a;=1+1;"
    db.commit()
    answer = client.get(f"/t/{game.teacher_key}/results.csv")
    heading, first, _ = answer.content.decode("utf-8-sig").splitlines()
    assert all(re.fullmatch('"[^"]+"', each) for each in heading.split(","))
    assert re.fullmatch(r'"Student 1","a;\'=1\+1;",1,70\.0,\d+,\d+\.\d,70\.0', first)


def test_a_name_can_not_break_out_of_the_header() -> None:
    offered = offered_as('../a"b;\u2028\u202e.. c')
    assert offered.isascii()
    assert offered.count('"') == 2
    assert "/" not in offered and "\n" not in offered


def test_there_is_no_file_before_the_end(client, db) -> None:
    game = a_class(db, 2)
    play_weeks(db, game, 1)
    answer = client.get(f"/t/{game.teacher_key}/results.csv")
    assert answer.status_code == 303
    assert answer.headers["location"] == f"/t/{game.teacher_key}"
