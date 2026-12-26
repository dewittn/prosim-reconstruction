from datetime import UTC, datetime, timedelta

import pytest

from tests.languages import make_language
from web import translations
from web.saying import speaking
from web.translations import languages
from web.when import full_date, full_time, short_time, visit_day, wall_clock, weekdays
from web.wording import either, in_words, listed, nth, one_after_another

MOMENT = datetime(2027, 1, 12, 3, 5, tzinfo=UTC)
NEW_YORK = "America/New_York"
IN_SPANISH = {
    "{weekday}, {month} {day} at {time}": "{weekday}, {day} de {month} a las {time}",
    "{weekday} at {time}": "{weekday} a las {time}",
    "{month} {day}, {year}": "{day} {month} {year}",
    "{number}th": "{number}.º",
}


@pytest.fixture
def spanish(tmp_path, monkeypatch):
    folder = tmp_path / "languages"
    make_language(folder, "es", lambda text: IN_SPANISH.get(text, text))
    monkeypatch.setattr(translations, "FOLDER", folder)
    with speaking(languages()["es"]):
        yield


@pytest.mark.usefixtures("spanish")
def test_another_language_puts_a_date_in_its_own_order() -> None:
    assert full_date(MOMENT, NEW_YORK) == "lunes, 11 de enero a las 22:05"
    assert full_time(MOMENT, NEW_YORK) == "lunes a las 22:05"
    assert short_time(MOMENT, "UTC") == "mar 3:05 UTC"
    assert wall_clock(MOMENT, NEW_YORK).words == "Lunes, 22:05"
    now = datetime(2027, 3, 1, tzinfo=UTC)
    assert visit_day(MOMENT, now, NEW_YORK) == "11 ene 2027"
    assert visit_day(MOMENT, MOMENT + timedelta(days=3), NEW_YORK) == "Lunes"
    assert weekdays()[::6] == ["Lunes", "Domingo"]


@pytest.mark.usefixtures("spanish")
def test_another_language_has_its_own_lists_and_places() -> None:
    assert in_words(["Ana"]) == "Ana"
    assert in_words(["Ana", "Ben", "Chi"]) == "Ana, Ben y Chi"
    assert either(["12", "16", "20"]) == "12, 16 o 20"
    assert nth(4) == "4.º"


def test_english_lists_and_places_read_as_they_did() -> None:
    assert in_words(["Ana", "Ben", "Chi"]) == "Ana, Ben and Chi"
    assert either(["12", "16", "20"]) == "12, 16 or 20"
    places = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 11: "11th", 12: "12th"}
    places |= {13: "13th", 21: "21st", 22: "22nd", 23: "23rd", 40: "40th"}
    assert {place: nth(place) for place in places} == places


def test_a_language_has_its_own_marks_between_things(tmp_path, monkeypatch) -> None:
    own = {"{items}, {next}": "{items}、{next}", "{first}. {next}": "{first}。{next}"}
    make_language(tmp_path, "ja", lambda text: own.get(text, text))
    monkeypatch.setattr(translations, "FOLDER", tmp_path)
    three = ["A", "B", "C"]
    assert (listed(three), one_after_another(three)) == ("A, B, C", "A. B. C")
    with speaking(languages()["ja"]):
        assert (listed(three), one_after_another(three)) == ("A、B、C", "A。B。C")
