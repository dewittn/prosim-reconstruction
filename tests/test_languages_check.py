import re
import shutil
from pathlib import Path

import pytest
from babel.messages.pofile import read_po

from scripts import collect_texts, languages
from tests.languages import make_language
from tests.leftovers import circled

PROJECT = Path(__file__).parent.parent
LABEL = "Costs for Week:"
HEADING = r"Total\n Cost"

PYTHON = """
import web.saying as saying
def words(count, name):
    first = f"{say('inside an f-string')} {name}"
    second = [say("in a list") for _ in range(2)]
    third = saying.say_in("truck", "Send", name=name)
    return say_count("1 plan", "{count} plans", count), say(
        "joined "
        "over two lines"
    ), to_say("marked"), ReportLabel("Total", 20)
"""
TEMPLATE = """{% import "a.html" as a %}
<p title="{{ say("in an attribute") }}">{{ a.box(say("in an argument")) }}
{% if say_count("1 box", "{count} boxes", n) %}{% set x = say("in a set") %}{% endif %}
{{ say("with a value {name}", name=say_in("truck", "Send")) }}</p>
"""
SCRIPT = r"""
const page = html`<p>${say("one deep")}</p>${rows.map(
  (row) => html`<li>${say('two deep')} ${row.map(() => html`${say(`three deep`)}`)}</li>`,
)}`;
const table = { a: toSay("It\u2019s \"marked\"\n"), b: toSayIn("truck", "Send") };
const counted = sayCount("1 box", "{count} boxes", n, { n });
"""


def english(calls) -> list[tuple]:
    return [(call.name, *call.arguments) for call in calls]


def test_every_call_in_python_is_found() -> None:
    assert english(collect_texts.calls_in_python(PYTHON)) == [
        ("say", "inside an f-string"),
        ("say", "in a list"),
        ("say_in", "truck", "Send"),
        ("say_count", "1 plan", "{count} plans", None),
        ("say", "joined over two lines"),
        ("to_say", "marked"),
        ("ReportLabel", "Total", 20),
    ]


def test_every_call_in_a_template_is_found() -> None:
    found = english(collect_texts.calls_in_template(TEMPLATE))
    assert sorted(found, key=str) == sorted(
        [
            ("say", "in an attribute"),
            ("say", "in an argument"),
            ("say_count", "1 box", "{count} boxes", None),
            ("say", "in a set"),
            ("say", "with a value {name}"),
            ("say_in", "truck", "Send"),
        ],
        key=str,
    )


def test_every_call_in_a_script_is_found_however_deep() -> None:
    assert english(collect_texts.calls_in_script(SCRIPT)) == [
        ("say", "one deep"),
        ("say", "two deep"),
        ("say", "three deep"),
        ("to_say", 'It\u2019s "marked"\n'),
        ("to_say_in", "truck", "Send"),
        ("say_count", "1 box", "{count} boxes", None, None),
    ]


@pytest.fixture
def project(tmp_path) -> Path:
    for folder in ("web/templates", "web/static/js", "web/languages", "prosim"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "web/page.py").write_text('say("Week {week}", week=2)\n')
    (tmp_path / "prosim/report.py").write_text(
        f'ReportLabel("{LABEL}", 20)\nReportLabel("{HEADING}", 6)\n'
    )
    (tmp_path / "web/static/js/a.js").write_text(
        'sayCount("1 box", "{count} boxes", n);'
    )
    (tmp_path / "web/templates/a.html").write_text('{{ say("<b>Bold</b> words") }}')
    languages.update(tmp_path)
    return tmp_path


def write_language(project: Path, entries: str) -> None:
    header = 'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=utf-8\\n"\n\n'
    file = project / "web/languages/eo.po"
    file.write_text(header + entries, encoding="utf-8")


def test_an_up_to_date_project_passes(project) -> None:
    assert languages.check_languages(project) == (True, "")


@pytest.mark.parametrize("change", ["a new text", "a text gone", "no template"])
def test_an_old_template_fails_and_names_the_command(project, change) -> None:
    if change == "a new text":
        (project / "web/more.py").write_text('say("Something new")\n')
    elif change == "a text gone":
        (project / "web/page.py").write_text("")
    else:
        (project / "web/languages/template.pot").unlink()
    passed, output = languages.check_languages(project)
    assert not passed
    assert "uv run scripts/languages.py update" in output
    languages.update(project)
    assert languages.check_languages(project) == (True, "")


@pytest.mark.parametrize(
    ("entry", "says"),
    [
        ('msgid "Week {week}"\nmsgstr "Semajno"', 'eo: .*"Week {week}" has no {week}'),
        (
            'msgid "Week {week}"\nmsgstr "{week} {semajno}"',
            "has {semajno}, which isn't",
        ),
        ('msgid "<b>Bold</b> words"\nmsgstr "<b>Dikaj vortoj"', "has other markup"),
        ('msgid "<b>Bold</b> words"\nmsgstr "<i>Dikaj</i> vortoj"', "has other markup"),
        (
            'msgid "1 box"\nmsgid_plural "{count} boxes"\n'
            'msgstr[0] "unu"\nmsgstr[1] "multaj"',
            "has no {count}",
        ),
        (
            f'msgctxt "printed report"\nmsgid "{LABEL}"\nmsgstr "Kostoj de la semajno:"',
            "has 21 letters and spaces on the report, with room for 20",
        ),
        (
            f'msgctxt "printed report"\nmsgid "{HEADING}"\nmsgstr "Suma\\nkosto entute"',
            "has 12 letters and spaces on the report, with room for 6",
        ),
        (
            f'msgctxt "printed report"\nmsgid "{HEADING}"\nmsgstr "Suma\\nkos\\nto"',
            "has 3 lines on the report, with room for 2",
        ),
    ],
)
def test_a_wrong_translation_fails_and_is_named(project, entry, says) -> None:
    write_language(project, entry + "\n")
    passed, output = languages.check_languages(project)
    assert not passed
    assert re.search(says, output), output


def test_a_file_that_cannot_be_read_fails(project) -> None:
    write_language(project, 'msgid "Week\n')
    passed, output = languages.check_languages(project)
    assert not passed
    assert "eo.po can't be read" in output


def test_missing_translations_are_counted_and_listed(project, capsys) -> None:
    write_language(
        project,
        'msgid "1 box"\nmsgid_plural "{count} boxes"\n'
        'msgstr[0] "unu skatolo"\nmsgstr[1] "{count} skatoloj"\n',
    )
    passed, output = languages.check_languages(project)
    assert passed
    assert "eo still needs 4 texts" in output
    languages.tell_missing(project)
    told = capsys.readouterr().out
    assert "web/page.py: Week {week}" in told
    assert "1 box" not in told


@pytest.mark.parametrize(
    ("file", "source"),
    [
        ("web/bad.py", "say(words)"),
        ("web/bad.py", 'say(f"Week {week}")'),
        ("web/bad.py", 'say("a" + b)'),
        ("web/bad.py", "talk = say"),
        ("web/bad.py", "from web.saying import say as talk"),
        ("web/bad.py", 'ToSay("Send")'),
        ("web/bad.py", "from web.saying import ToSay as Marked"),
        ("web/bad.py", "Label = ReportLabel"),
        ("web/bad.py", "from prosim.io.printed_report import ReportLabel as Label"),
        ("web/bad.py", 'say("Week {week}")'),
        ("web/bad.py", 'say("Week {week}", weeks=2)'),
        ("web/bad.py", 'to_say("Week {week}").said()'),
        ("web/bad.py", 'say_on_the_report("Total")'),
        ("web/bad.py", "def broken(:"),
        ("web/templates/bad.html", "{% if %}"),
        ("web/static/js/bad.js", "const = ;"),
        ("web/static/js/bad.js", 'toSay("Week {week}").said();'),
        ("web/bad.py", 'say("Send", week=2)'),
        ("web/bad.py", 'say_in("truck", "Week {week}")'),
        ("web/bad.py", 'say_count("1 of {all}", "{count} of {all}", 2)'),
        ("web/templates/bad.html", '{{ say("Week {week}") }}'),
        ("web/templates/bad.html", '{{ say("Week {week}", weeks=2) }}'),
        ("web/static/js/bad.js", 'say("Week {week}");'),
        ("web/static/js/bad.js", 'say("Week {week}", { weeks });'),
        ("web/static/js/bad.js", 'sayIn("truck", "Week {week}", { "weeks": 2 });'),
        ("web/static/js/bad.js", 'sayCount("1 of {all}", "{count} of {all}", n);'),
        ("web/bad.py", 'ReportLabel("Far too long", 5)'),
        ("web/bad.py", 'say_count("1 box", "{count} crates", 2)'),
        ("web/templates/bad.html", "{{ say(words) }}"),
        ("web/templates/bad.html", '{{ words | map("upper") | map(say) }}'),
        ("web/static/js/bad.js", "say(words);"),
        ("web/static/js/bad.js", "say(`Week ${week}`);"),
        ("web/static/js/bad.js", "words.map(say);"),
        ("web/static/js/bad.js", 'import { say as talk } from "./language.js";'),
    ],
)
def test_a_text_that_cannot_be_collected_fails(project, file, source) -> None:
    (project / file).write_text(source + "\n")
    passed, output = languages.check_languages(project)
    assert not passed
    assert file in output


@pytest.mark.parametrize(
    ("file", "source"),
    [
        ("web/good.py", 'say("Week {week}", week=2)'),
        ("web/good.py", 'say("Week {week}", **values)'),
        ("web/good.py", 'to_say("Week {week}").said(week=2)'),
        ("web/good.py", "printed_report(report, translate=say_on_the_report)"),
        ("web/static/js/good.js", 'toSay("Week {week}").said({ week });'),
        ("web/static/js/good.js", 'const table = [toSay("Week {week}")];'),
        ("web/good.py", "def name(label: ReportLabel) -> list[ToSay]: ..."),
        ("web/good.py", 'say_count("1 of {all}", "{count} of {all}", 2, all=3)'),
        ("web/templates/good.html", '{{ say("Week {week}", week=2) }}'),
        ("web/templates/good.html", '{{ say("Week {week}", **values) }}'),
        ("web/static/js/good.js", 'say("Week {week}", { week });'),
        ("web/static/js/good.js", 'say("Week {week}", { "week": 2 });'),
        ("web/static/js/good.js", 'say("Week {week}", values);'),
        ("web/static/js/good.js", 'say("Week {week}", { ...values });'),
        ("web/static/js/good.js", 'sayCount("1 of {a}", "{count} of {a}", n, { a });'),
    ],
)
def test_a_text_with_its_values_passes(project, file, source) -> None:
    (project / file).write_text(source + "\n")
    assert languages.collect_texts(project).problems == []


@pytest.mark.parametrize("context", ["", 'msgctxt "truck"\n'])
def test_a_reworded_plural_is_translated_again(project, context) -> None:
    script = project / "web/static/js/a.js"
    page = project / "web/page.py"
    if context:
        script.write_text("")
        page.write_text('say_in("truck", "Week {week}", week=2)\n')
        old = 'msgid "Week {week}"\nmsgid_plural "Weeks {week}"\n'
        old += 'msgstr[0] "Sem {week}"\nmsgstr[1] "Semoj {week}"\n'
    else:
        script.write_text('sayCount("1 box", "{count} big boxes", n);')
        old = 'msgid "1 box"\nmsgid_plural "{count} boxes"\n'
        old += 'msgstr[0] "unu skatolo"\nmsgstr[1] "{count} skatoloj"\n'
    write_language(project, context + old)
    needed = languages.collect_texts(project).texts

    languages.update(project)

    passed, output = languages.check_languages(project)
    assert passed, output
    assert f"eo still needs {len(needed)} texts" in output
    assert "skatol" not in (project / "web/languages/eo.po").read_text()


def test_an_update_keeps_every_translation_whose_english_stayed(tmp_path) -> None:
    for folder in ("web", "prosim"):
        shutil.copytree(
            PROJECT / folder, tmp_path / folder, ignore=shutil.ignore_patterns("*.pyc")
        )
    file = make_language(tmp_path / "web/languages", write=circled)
    page = tmp_path / "web/templates/look/name_company.html"
    page.write_text(page.read_text().replace("Use this name", "Use this company name"))
    before = len(languages.collect_texts(tmp_path).widths())

    languages.update(tmp_path)

    with file.open("rb") as text:
        catalog = read_po(text)
    assert catalog.get("Name your company").string == circled("Name your company")
    assert not catalog.get("Use this company name").string
    assert before > 50
    passed, output = languages.check_languages(tmp_path)
    assert passed, output
    assert "eo still needs 1 text." in output


def test_the_projects_own_languages_pass() -> None:
    passed, output = languages.check_languages(PROJECT)
    assert passed, output
