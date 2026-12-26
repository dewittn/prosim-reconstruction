import argparse
import io
import re
import sys
import tomllib
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from gettext import c2py
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.pofile import write_po
from collect_texts import Collected, collect_texts

from prosim.io.printed_report import ReportLabel
from web.saying import ON_THE_REPORT
from web.translations import (
    FORMS_IN_THE_TEMPLATE,
    NAMED_VALUE,
    NUMBERS_TRIED,
    TWO_FORMS,
    UPDATE,
    CountingNotSaid,
    UnreadableLanguage,
    forms_in,
    forms_of,
    is_translated,
    language_files,
    mistakes_in,
    parse_catalog,
    read_catalog,
    set_counting,
    ways_of_counting,
)

ROOT = Path(__file__).resolve().parent.parent
FOLDER = Path("web/languages")
TEMPLATE = "template.pot"
NOTES = "notes.toml"
COMMAND = "uv run scripts/languages.py"
CHANGES_BY_ITSELF = re.compile(
    rb'^"(POT-Creation-Date|PO-Revision-Date|Generated-By|Last-Translator|Language-Team):.*\n',
    re.MULTILINE,
)
ALL_FORMS = " (fill in every form of the count)"
WHERE_TO_ASK = "https://github.com/dewittn/prosim-reconstruction/issues"
HEADER = """\
# The texts of PROSIM. To add a language:
# 1. Copy this file. Name the copy after the language's code, such as fr.po.
# 2. Run: uv run scripts/languages.py update
#    It gives each count as many forms as your language has.
# 3. Translate the copy.
# Names in braces, such as {week}, stay as they are.
# Lines that start with "#." are notes that explain a text."""
A_LARGE_NUMBER = 100
EXAMPLES = 5


@dataclass(frozen=True)
class Notes:
    texts: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    values: dict[str, str] = field(default_factory=dict)

    def about(self, english: tuple[str, ...], context: str) -> list[str]:
        named = dict.fromkeys(NAMED_VALUE.findall(" ".join(english)))
        about_values = [self.values[name] for name in named if name in self.values]
        return [*self.texts.get((context, english[0]), []), *about_values]

    def not_used(self, collected: Collected) -> Iterator[str]:
        texts = {(text.context, text.english[0]) for text in collected.texts}
        words = " ".join(each for text in collected.texts for each in text.english)
        for _, english in sorted(self.texts.keys() - texts):
            yield f'{FOLDER / NOTES}: no text says "{english}" any more.'
        for name in sorted(self.values.keys() - set(NAMED_VALUE.findall(words))):
            yield f"{FOLDER / NOTES}: no text has {{{name}}} any more."


def read_notes(project: Path) -> Notes:
    file = project / FOLDER / NOTES
    if not file.exists():
        return Notes()
    written_down = tomllib.loads(file.read_text(encoding="utf-8"))
    texts: dict[tuple[str, str], list[str]] = defaultdict(list)
    for note in written_down.get("notes", []):
        for english in note["texts"]:
            texts[note.get("context", ""), english].append(note["says"])
    return Notes(dict(texts), written_down.get("values", {}))


def template_of(collected: Collected, notes: Notes) -> Catalog:
    catalog = Catalog(
        project="PROSIM",
        version="III",
        header_comment=HEADER,
        msgid_bugs_address=WHERE_TO_ASK,
    )
    widths = collected.widths()
    for text in collected.texts:
        width = widths[text.english[0]] if text.width else 0
        each_line = " on each line" if "\n" in text.english[0] else ""
        room = [f"Room for {width} letters and spaces{each_line}."] if width else []
        catalog.add(
            text.english[0] if len(text.english) == 1 else text.english,
            locations=[(text.file, 0)],
            auto_comments=[*notes.about(text.english, text.context), *room],
            context=text.context or None,
        )
    return catalog


def written(catalog: Catalog) -> bytes:
    for message in catalog:
        message.flags.discard("python-format")
    file = io.BytesIO()
    write_po(file, catalog, include_lineno=False)
    return file.getvalue()


def written_template(collected: Collected, notes: Notes) -> bytes:
    return CHANGES_BY_ITSELF.sub(b"", written(template_of(collected, notes)))


def update(project: Path) -> None:
    collected = collect_texts(project)
    notes = read_notes(project)
    if problems := [*collected.problems, *notes.not_used(collected)]:
        raise ValueError("\n".join(problems))
    folder = project / FOLDER
    template = template_of(collected, notes)
    (folder / TEMPLATE).write_bytes(written_template(collected, notes))
    for file in language_files(folder):
        catalog = _read_copy(file)
        _forget_reworded(catalog, template)
        catalog.update(template, no_fuzzy_matching=True, update_creation_date=False)
        file.write_bytes(written(catalog))


def _read_copy(file: Path) -> Catalog:
    try:
        return read_catalog(file)
    except UnreadableLanguage as problem:
        is_as_copied = forms_in(file) == FORMS_IN_THE_TEMPLATE
        if not isinstance(problem.__cause__, CountingNotSaid) or not is_as_copied:
            raise
    counting, *_ = ways_of_counting(file.stem)
    catalog = parse_catalog(file, TWO_FORMS[0])
    form_for = c2py(counting[1])
    for message in catalog:
        if len(forms_of(message.id)) > 1:
            one, many = forms_of(message.string)
            forms = [""] * counting[0]
            forms[form_for(1)] = one
            forms[form_for(A_LARGE_NUMBER)] = many
            message.string = tuple(forms)
    set_counting(catalog, counting)
    _tell_forms(file, counting)
    return catalog


def _tell_forms(file: Path, counting: tuple[int, str]) -> None:
    forms, rule = counting
    how_many = "1 form" if forms == 1 else f"{forms} forms"
    print(f"{file.name} now has room for {how_many} of each count:")
    for form in range(forms):
        numbers = [each for each in NUMBERS_TRIED if c2py(rule)(each) == form]
        examples = ", ".join(map(str, numbers[:EXAMPLES]))
        more = " and so on" if len(numbers) > EXAMPLES else ""
        print(f"  msgstr[{form}] is for {examples}{more}")


def _forget_reworded(catalog: Catalog, template: Catalog) -> None:
    for wanted in template:
        found = catalog.get(forms_of(wanted.id)[0], wanted.context)
        if found and forms_of(found.id) != forms_of(wanted.id):
            catalog.delete(forms_of(found.id)[0], found.context)


def check_languages(project: Path = ROOT) -> tuple[bool, str]:
    collected = collect_texts(project)
    notes = read_notes(project)
    problems = [*collected.problems, *notes.not_used(collected)]
    folder = project / FOLDER
    template = folder / TEMPLATE
    is_there = template.exists()
    if not problems and not (
        is_there and template.read_bytes() == written_template(collected, notes)
    ):
        problems.append(f"{FOLDER / TEMPLATE} isn't up to date. Run {UPDATE}")
    lines = []
    for file in language_files(folder):
        try:
            catalog = read_catalog(file)
        except UnreadableLanguage as problem:
            problems.append(str(problem))
            continue
        problems += problems_in(catalog, file.stem, collected.widths())
        needed = len(list(missing_from(catalog, collected)))
        if needed:
            texts = "1 text" if needed == 1 else f"{needed} texts"
            lines.append(f"{file.stem} still needs {texts}. See {COMMAND} missing")
    return not problems, "\n".join([*problems, *lines])


def problems_in(catalog: Catalog, code: str, widths: dict[str, int]) -> Iterator[str]:
    for message in catalog:
        if not is_translated(message):
            continue
        english = forms_of(message.id)[0]
        mistakes = mistakes_in(message, catalog.plural_expr)
        room = widths.get(english) if message.context == ON_THE_REPORT else None
        [first, *_] = forms_of(message.string)
        if room and not ReportLabel(english, room).has_room_for(first):
            mistakes.append(_too_large(first, ReportLabel(english, room)))
        for mistake in mistakes:
            yield f'{code}: the translation of "{english}" {mistake}.'


def _too_large(words: str, label: ReportLabel) -> str:
    lines, most = len(words.split("\n")), len(label.text.split("\n"))
    if lines > most:
        return f"has {lines} lines on the report, with room for {most}"
    longest = max(map(len, words.split("\n")))
    return (
        f"has {longest} letters and spaces on the report, with room for {label.width}"
    )


def missing_from(catalog: Catalog, collected: Collected) -> Iterator[str]:
    for wanted in template_of(collected, Notes()):
        english = forms_of(wanted.id)[0]
        if not english:
            continue
        found = catalog.get(english, wanted.context)
        same = found is not None and forms_of(found.id) == forms_of(wanted.id)
        if found is None or not same or not is_translated(found):
            files = ", ".join(sorted({file for file, _ in wanted.locations}))
            forms = forms_of(found.string) if found and same else ()
            is_partly_done = any(forms) and not all(forms)
            yield f"{files}: {english}{ALL_FORMS if is_partly_done else ''}"


def tell_missing(project: Path) -> None:
    collected = collect_texts(project)
    for file in language_files(project / FOLDER):
        lines = list(missing_from(read_catalog(file), collected))
        print(f"{file.stem} still needs {len(lines)}")
        for line in lines:
            print(f"  {line}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Look after the game's languages.")
    parser.add_argument(
        "do",
        choices=["check", "update", "missing"],
        help="check the files, bring them up to date, or list what isn't translated",
    )
    what = parser.parse_args().do
    if what == "check":
        passed, output = check_languages()
        print(output or "Every language is up to date.")
        return 0 if passed else 1
    try:
        update(ROOT) if what == "update" else tell_missing(ROOT)
    except (ValueError, UnreadableLanguage) as problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
