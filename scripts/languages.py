import argparse
import io
import re
import sys
from collections.abc import Iterator
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.pofile import write_po
from collect_texts import Collected, collect_texts

from prosim.io.printed_report import ReportLabel
from web.saying import ON_THE_REPORT
from web.translations import (
    UnreadableLanguage,
    forms_of,
    is_translated,
    language_files,
    mistakes_in,
    read_catalog,
)

ROOT = Path(__file__).resolve().parent.parent
FOLDER = Path("web/languages")
TEMPLATE = "template.pot"
COMMAND = "uv run scripts/languages.py"
CHANGES_BY_ITSELF = re.compile(
    rb'^"(POT-Creation-Date|PO-Revision-Date|Generated-By|Last-Translator|Language-Team):.*\n',
    re.MULTILINE,
)
WHERE_TO_ASK = "https://github.com/dewittn/prosim-reconstruction/issues"
HEADER = """\
# The texts of PROSIM.
# To add a language, copy this file and translate the copy.
# Name the copy after the language's code, such as fr.po.
# Names in braces, such as {week}, stay as they are."""


def template_of(collected: Collected) -> Catalog:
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
            auto_comments=room,
            context=text.context or None,
        )
    return catalog


def written(catalog: Catalog) -> bytes:
    file = io.BytesIO()
    write_po(file, catalog, include_lineno=False)
    return file.getvalue()


def written_template(collected: Collected) -> bytes:
    return CHANGES_BY_ITSELF.sub(b"", written(template_of(collected)))


def update(project: Path) -> None:
    collected = collect_texts(project)
    if collected.problems:
        raise ValueError("\n".join(collected.problems))
    folder = project / FOLDER
    template = template_of(collected)
    (folder / TEMPLATE).write_bytes(written_template(collected))
    for file in language_files(folder):
        catalog = read_catalog(file)
        _forget_reworded(catalog, template)
        catalog.update(template, no_fuzzy_matching=True, update_creation_date=False)
        file.write_bytes(written(catalog))


def _forget_reworded(catalog: Catalog, template: Catalog) -> None:
    for wanted in template:
        found = catalog.get(forms_of(wanted.id)[0], wanted.context)
        if found and forms_of(found.id) != forms_of(wanted.id):
            catalog.delete(forms_of(found.id)[0], found.context)


def check_languages(project: Path = ROOT) -> tuple[bool, str]:
    collected = collect_texts(project)
    problems = list(collected.problems)
    folder = project / FOLDER
    template = folder / TEMPLATE
    is_there = template.exists()
    if not problems and not (
        is_there and template.read_bytes() == written_template(collected)
    ):
        problems.append(f"{FOLDER / TEMPLATE} isn't up to date. Run {COMMAND} update")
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
    for wanted in template_of(collected):
        english = forms_of(wanted.id)[0]
        if not english:
            continue
        found = catalog.get(english, wanted.context)
        same = found is not None and forms_of(found.id) == forms_of(wanted.id)
        if found is None or not same or not is_translated(found):
            files = ", ".join(sorted({file for file, _ in wanted.locations}))
            yield f"{files}: {english}"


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
    if what == "update":
        try:
            update(ROOT)
        except (ValueError, UnreadableLanguage) as problem:
            print(problem, file=sys.stderr)
            return 1
    elif what == "missing":
        tell_missing(ROOT)
    else:
        passed, output = check_languages()
        print(output or "Every language is up to date.")
        return 0 if passed else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
