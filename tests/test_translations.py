import json
import subprocess
from threading import Barrier, Thread

import pytest
from markupsafe import Markup

from prosim.io.printed_report import printed_report
from tests.languages import make_language
from tests.leftovers import CIRCLED, circled, left_in_english
from tests.rounds import a_class, play_weeks
from web import translations
from web.database.session import get_db_context
from web.saying import (
    say,
    say_count,
    say_in,
    say_on_the_report,
    speaking,
    to_say,
    to_say_in,
)
from web.translations import Language, UnreadableLanguage

POLISH = r"""msgid ""
msgstr ""
"Content-Type: text/plain; charset=utf-8\n"
"Plural-Forms: nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);\n"

msgid "1 plan"
msgid_plural "{count} plans"
msgstr[0] "jeden plan"
msgstr[1] "{count} plany"
msgstr[2] "{count} planów"

msgid "Send"
msgstr "Wyślij"

msgctxt "truck"
msgid "Send"
msgstr "Odpraw"

msgid "Week {week}"
msgstr "Tydzień {tydzien}"

#, fuzzy
msgid "Guessed"
msgstr "Zgadnięte"

msgid "Not yet"
msgstr ""
"""


@pytest.fixture
def polish(tmp_path, monkeypatch) -> Language:
    (tmp_path / "pl.po").write_text(POLISH, encoding="utf-8")
    monkeypatch.setattr(translations, "FOLDER", tmp_path)
    return translations.languages()["pl"]


def test_a_file_offers_a_language_under_its_own_name(polish) -> None:
    offered = translations.languages()
    assert {code: each.name for code, each in offered.items()} == {
        "en": "English",
        "pl": "Polski",
    }


def test_texts_are_said_in_the_language_of_the_page(polish) -> None:
    marks = to_say("Send"), to_say_in("truck", "Send")
    assert say("Send") == "Send"
    with speaking(polish):
        assert say("Send") == marks[0].said() == "Wyślij"
        assert say_in("truck", "Send") == marks[1].said() == "Odpraw"
        counted = [say_count("1 plan", "{count} plans", n) for n in (1, 3, 5, 22)]
        assert counted == ["jeden plan", "3 plany", "5 planów", "22 plany"]
    assert say("Send") == "Send"
    assert say_count("1 plan", "{count} plans", 0) == "0 plans"


def test_a_counted_text_is_known_by_both_its_forms(polish) -> None:
    with speaking(polish):
        assert say_count("1 plan", "{count} plans in all", 3) == "3 plans in all"
        assert say_count("1 plan", "{count} plans", 3) == "3 plany"
        assert say("1 plan") == "1 plan"


def test_a_missing_or_doubtful_translation_shows_the_english(polish) -> None:
    with speaking(polish):
        assert say("Not yet") == "Not yet"
        assert say("Guessed") == "Guessed"
        assert say("Week {week}", week=3) == "Week 3"
        assert say("Unknown") == "Unknown"


def test_a_value_is_never_read_as_markup() -> None:
    bold = Markup("<b>2</b>")
    said = say("{place} of {name}", place=bold, name="<i>")
    assert said == Markup("<b>2</b> of &lt;i&gt;")
    plain = say("{name} is {week}", name="{week}", week=2)
    assert plain == "{week} is 2"
    assert not isinstance(plain, Markup)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("xx-nonsense", POLISH),
        ("pl", POLISH.replace("? 1 : 2", "? 1 : 7")),
        ("pl", POLISH.replace("n%10>=2", "n/10>=2")),
        ("pl", POLISH.replace("n%10>=2", "n % 0")),
        ("pl", POLISH.replace("n%10>=2", "n%(n-250)")),
        ("pl", POLISH.replace("n==1 ? 0", "n > 500 ? 5")),
        ("pl", POLISH.replace("utf-8", "nonsense")),
        ("pl", POLISH.replace("utf-8", "latin-1")),
        ("pl", POLISH.replace('"Wyślij"', '"Wyślij')),
        ("pl", POLISH.replace('"Wyślij"', '"Wy"ślij"')),
    ],
)
def test_a_file_that_cannot_be_read_is_named(tmp_path, name, text) -> None:
    file = tmp_path / f"{name}.po"
    file.write_text(text, encoding="utf-8")
    with pytest.raises(UnreadableLanguage, match=name):
        translations.read_catalog(file)


@pytest.mark.parametrize("charset", ["iso-8859-1", "latin-1", "windows-1252"])
def test_a_file_that_names_another_charset_is_refused(tmp_path, charset) -> None:
    file = tmp_path / "es.po"
    header = f'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset={charset}\\n"\n'
    file.write_text(f'{header}\nmsgid "Year"\nmsgstr "Año"\n', encoding="utf-8")
    with pytest.raises(UnreadableLanguage, match=rf"es\.po.*{charset}"):
        translations.read_catalog(file)


def test_two_pages_at_once_never_mix(polish) -> None:
    english = translations.languages()["en"]
    together = Barrier(2)
    heard: dict[str, set[str]] = {"pl": set(), "en": set()}

    def talk(language: Language) -> None:
        with speaking(language):
            for _ in range(50):
                together.wait(5)
                heard[language.code].add(say("Send"))

    talking = [Thread(target=talk, args=[each]) for each in (polish, english)]
    for each in talking:
        each.start()
    for each in talking:
        each.join()
    assert heard == {"pl": {"Wyślij"}, "en": {"Send"}}


@pytest.fixture
def report(client):
    with get_db_context() as db:
        game = a_class(db, 1)
        play_weeks(db, game, 2)
        yield game.plants[0].company.reports[-1]


def test_a_translated_report_keeps_its_columns(report, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(translations, "FOLDER", tmp_path)
    make_language(tmp_path, write=circled)
    english = printed_report(report)
    assert printed_report(report, translate=say_on_the_report) == english
    with speaking(translations.languages()["eo"]):
        translated = printed_report(report, translate=say_on_the_report)
    assert circled("Total Costs") in translated
    assert translated.translate({new: old for old, new in CIRCLED.items()}) == english
    assert [line for line in translated.splitlines() if left_in_english(line)] == []


def test_a_label_without_room_stays_english_on_the_report(report) -> None:
    too_long = printed_report(report, translate=lambda label: label * 9)
    assert too_long == printed_report(report)


HOURS = [0, 0.5, 1, 1.04, 1.5, 2, 2.5, 5, 11, 21, 41.1, 45.6, 100, 1.96]
SLAVIC = (
    "n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<12 || n%100>14) ? 1 : 2"
)


@pytest.mark.parametrize(
    ("code", "rule", "forms"),
    [
        ("ru", SLAVIC, [2, 1, 0, 1, 1, 1, 1, 2, 2, 0, 1, 1, 2, 1]),
        ("fr", "n > 1", [0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0]),
        ("es", "n != 1", [1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]),
        (
            "cs",
            "n==1 ? 0 : n>=2 && n<=4 ? 1 : 2",
            [2, 1, 0, 1, 1, 1, 1, 2, 2, 2, 1, 1, 2, 1],
        ),
    ],
)
def test_part_of_an_hour_takes_its_own_form_here_and_in_scripts(
    code, rule, forms, tmp_path, monkeypatch
) -> None:
    file = tmp_path / f"{code}.po"
    header = 'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=utf-8\\n"\n'
    number = max(forms) + 1
    plurals = f'"Plural-Forms: nplurals={number}; plural=({rule});\\n"\n'
    file.write_text(header + plurals, encoding="utf-8")
    monkeypatch.setattr(translations, "FOLDER", tmp_path)
    language = translations.languages()[code]
    assert [language.form_for(hours) for hours in HOURS] == forms

    ask = f"{HOURS}.map((hours) => globalThis.translation.whichForm(hours))"
    script = f"{language.script}console.log(JSON.stringify({ask}))"
    ran = subprocess.run(["bun", "-e", script], capture_output=True, check=True)
    assert json.loads(ran.stdout) == forms
