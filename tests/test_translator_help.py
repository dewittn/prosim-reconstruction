import re
from pathlib import Path

import pytest
from babel.messages.catalog import Catalog
from babel.messages.pofile import read_po

from scripts import languages
from web.translations import UnreadableLanguage, forms_of, read_catalog

COUNTS = {"1 box": "{count} boxes", "Up {count} place": "Up {count} places"}


@pytest.fixture
def project(tmp_path) -> Path:
    for folder in ("web/templates", "web/static/js", "web/languages", "prosim"):
        (tmp_path / folder).mkdir(parents=True)
    calls = [f'say_count("{one}", "{many}", 2)' for one, many in COUNTS.items()]
    calls += ['say("In {time}", time=2)', 'say("{percent}% full", percent=2)']
    calls.append('say_in("plans", "In")')
    (tmp_path / "web/page.py").write_text("\n".join(calls) + "\n")
    languages.update(tmp_path)
    return tmp_path


def copy_template(project: Path, code: str) -> Path:
    folder = project / "web/languages"
    copy = folder / f"{code}.po"
    copy.write_bytes((folder / "template.pot").read_bytes())
    return copy


def _kept(english: str) -> str:
    return english.replace("\\", "\\\\")


def fill_in(file: Path) -> None:
    text = file.read_text(encoding="utf-8")
    filled = []
    for entry in text.split("\n\n"):
        said = dict(
            re.findall(r'^(msgid\w*) ((?:".*"\n)+)', f"{entry}\n", re.MULTILINE)
        )
        english = said.get("msgid_plural", said.get("msgid", '""\n')).rstrip()
        empty = r'^(msgstr\S*) ""$(?!\n")'
        filled.append(re.sub(empty, rf"\1 {_kept(english)}", entry, flags=re.M))
    file.write_text("\n\n".join(filled), encoding="utf-8")


def counts_in(catalog: Catalog) -> dict[str, tuple[str, ...]]:
    found = {forms_of(each.id)[0]: forms_of(each.string) for each in catalog}
    return {one: found[one] for one in COUNTS}


@pytest.mark.parametrize("code", ["es", "fr", "pt_BR", "it", "de", "pl", "ar", "ja"])
def test_a_translator_who_follows_the_steps_succeeds(project, code) -> None:
    file = copy_template(project, code)
    languages.update(project)
    assert "Plural-Forms: " in file.read_text()
    fill_in(file)
    assert languages.check_languages(project) == (True, "")


@pytest.mark.parametrize("code", ["es", "fr", "pt_BR", "it", "de"])
def test_a_filled_copy_works_when_the_language_has_two_forms(project, code) -> None:
    file = copy_template(project, code)
    fill_in(file)
    assert languages.check_languages(project) == (True, "")
    languages.update(project)
    assert languages.check_languages(project) == (True, "")
    assert counts_in(read_catalog(file)) == {
        one: (many, many) for one, many in COUNTS.items()
    }


@pytest.mark.parametrize(
    ("code", "forms"),
    [
        ("pl", ("one", "", "{count} many")),
        ("ar", ("", "one", "", "", "", "{count} many")),
        ("ja", ("{count} many",)),
    ],
)
def test_a_filled_copy_is_told_what_to_do_and_keeps_its_work(
    project, code, forms, capsys
) -> None:
    file = copy_template(project, code)
    text = file.read_text().replace('msgstr[0] ""', 'msgstr[0] "one"')
    file.write_text(text.replace('msgstr[1] ""', 'msgstr[1] "{count} many"'))

    passed, output = languages.check_languages(project)
    assert not passed
    assert "Run uv run scripts/languages.py update" in output

    languages.update(project)
    assert f"{code}.po now has room for {len(forms)} form" in capsys.readouterr().out
    assert set(counts_in(read_catalog(file)).values()) == {forms}
    languages.tell_missing(project)
    is_missing = "1 box (fill in every form of the count)" in capsys.readouterr().out
    assert is_missing == ("" in forms)


def test_an_update_says_which_numbers_each_form_is_for(project, capsys) -> None:
    copy_template(project, "pl")
    languages.update(project)
    told = capsys.readouterr().out
    assert "msgstr[0] is for 1\n" in told
    assert "msgstr[1] is for 2, 3, 4, 22, 23 and so on" in told


@pytest.mark.parametrize(
    ("name", "better"),
    [
        ("pt-BR", "pt_BR.po"),
        ("pt-br", "pt_BR.po"),
        ("Portuguese", "the language's code, such as fr.po or pt_BR.po"),
        ("fr copy", "the language's code, such as fr.po or pt_BR.po"),
    ],
)
def test_a_file_with_the_wrong_name_is_told_a_better_one(project, name, better) -> None:
    copy_template(project, name)
    passed, output = languages.check_languages(project)
    assert not passed
    assert f"Rename the file to {better}" in output
    with pytest.raises(UnreadableLanguage, match="Rename the file"):
        languages.update(project)


def test_a_file_that_is_broken_is_not_taken_for_a_copy(project) -> None:
    file = copy_template(project, "pl")
    file.write_text(file.read_text() + 'msgid "Week\n')
    with pytest.raises(UnreadableLanguage, match="isn't complete"):
        languages.update(project)


NOTES = """
[values]
time = "A day and a time."

[[notes]]
texts = ["In {time}", "1 box"]
says = "Said of a plan."

[[notes]]
context = "plans"
texts = ["In"]
says = "A heading."
"""


def test_notes_are_shown_in_the_template_and_in_every_language(project) -> None:
    copy_template(project, "de")
    (project / "web/languages/notes.toml").write_text(NOTES)
    assert "isn't up to date" in languages.check_languages(project)[1]
    languages.update(project)
    for name in ("template.pot", "de.po"):
        with (project / "web/languages" / name).open("rb") as file:
            catalog = read_po(file)
        notes = {
            (each.context, forms_of(each.id)[0]): each.auto_comments
            for each in catalog
            if each.auto_comments
        }
        assert notes == {
            (None, "In {time}"): ["Said of a plan.", "A day and a time."],
            (None, "1 box"): ["Said of a plan."],
            ("plans", "In"): ["A heading."],
        }


@pytest.mark.parametrize(
    ("old", "new", "says"),
    [
        ('"1 box"', '"1 crate"', 'no text says "1 crate" any more'),
        ('context = "plans"\n', "", 'no text says "In" any more'),
        ("time =", "hour =", "no text has {hour} any more"),
    ],
)
def test_a_note_for_a_text_that_is_gone_fails(project, old, new, says) -> None:
    (project / "web/languages/notes.toml").write_text(NOTES.replace(old, new))
    passed, output = languages.check_languages(project)
    assert not passed
    assert says in output
    with pytest.raises(ValueError, match="any more"):
        languages.update(project)


def test_a_percent_sign_is_no_python_format(project) -> None:
    file = copy_template(project, "de")
    file.write_text(
        file.read_text().replace("#, python-brace-format", "#, python-format")
    )
    languages.update(project)
    for name in ("template.pot", "de.po"):
        text = (project / "web/languages" / name).read_text()
        assert "{percent}% full" in text
        assert "python-format" not in text


def test_a_spanish_count_has_two_forms(project) -> None:
    file = copy_template(project, "es")
    languages.update(project)
    assert '"Plural-Forms: nplurals=2; plural=(n != 1);' in file.read_text()
    assert read_catalog(file).num_plurals == 2
