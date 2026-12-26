import re
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from prosim.io.printed_report import printed_report
from prosim.io.rept_parser import parse_rept
from prosim.models.company import Company
from web.saying import say_on_the_report, speaking
from web.translations import languages
from web.when import full_date, full_time
from web.wording import either, in_words

PROJECT = Path(__file__).parent.parent
ORIGINALS = PROJECT / "archive" / "data"
FIGURE = re.compile(r"-?\d+\.\d?")


@pytest.fixture
def in_spanish() -> Iterator[None]:
    with speaking(languages()["es"]):
        yield


def figures(report: str) -> list[tuple[int, int, str]]:
    return [
        (row, figure.start(), figure[0])
        for row, line in enumerate(report.splitlines())
        for figure in FIGURE.finditer(line)
    ]


@pytest.mark.usefixtures("in_spanish")
@pytest.mark.parametrize("week", ["opening", "REPT12.DAT", "REPT14.DAT"])
def test_the_spanish_report_has_the_english_figures_in_the_same_places(week) -> None:
    report = (
        Company.at_opening_week(company_id=7).reports[0]
        if week == "opening"
        else parse_rept(ORIGINALS / week)
    )
    spanish = printed_report(report, translate=say_on_the_report)
    assert "Costos de la semana:" in spanish
    assert figures(spanish) == figures(printed_report(report))


@pytest.mark.usefixtures("in_spanish")
def test_a_time_needs_no_article() -> None:
    for hour in (1, 13):
        due = datetime(2027, 1, 14, hour, tzinfo=UTC)
        assert full_time(due, "UTC") == f"el jueves, {hour}:00 UTC"
        assert full_date(due, "UTC") == f"el jueves 14 de enero, {hour}:00 UTC"


@pytest.mark.usefixtures("in_spanish")
def test_and_and_or_change_before_the_same_sound() -> None:
    assert in_words(["Rosa", "Ines"]) == "Rosa e Ines"
    assert in_words(["Iris", "Íngrid", "Hilda"]) == "Iris, Íngrid e Hilda"
    assert in_words(["Ana y Luz", "Rosa"]) == "Ana y Luz y Rosa"
    assert in_words(["Agua", "Hielo"]) == "Agua y Hielo"
    assert either(["7", "8"]) == "7 u 8"
    assert either(["10", "11"]) == "10 u 11"
    assert either(["8", "12", "16"]) == "8, 12 o 16"
