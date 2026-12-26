import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache, cached_property
from gettext import c2py
from pathlib import Path

from babel import Locale
from babel.messages.catalog import Catalog, Message
from babel.messages.pofile import read_po

FOLDER = Path(__file__).parent / "languages"
ENGLISH = "en"
COUNT = "count"
NUMBERS_TRIED = range(201)
JOINS_CONTEXT = "\x04"
JOINS_FORMS = "\x00"
NUMBERS_OF_A_KIND = (*range(1, 201), 0)
KINDS = ("zero", "one", "two", "few", "many", "other")
KIND_FOR_PARTS = "few"
LARGE_NUMBERS = (1_000, 10_000, 100_000, 1_000_000, 1_000_000_000)
NEEDS_CHARSET = "utf-8"
NAMED_VALUE = re.compile(r"\{(\w+)\}")
MARKUP = re.compile(r"<[^<>]*>?|&#?\w+;")
WELL_FORMED = re.compile(r'(msg\w+(\[\d+\])?\s+)?"([^"\\]|\\.)*"|#.*|')
DIVIDES_BY_ANYTHING = re.compile(r"/|%(?!\s*[1-9])")
Key = tuple[str, tuple[str, ...]]


SCRIPT = """globalThis.translation = {
  texts: %(texts)s,
  kinds: new Intl.PluralRules(%(language)s),
  wholeNumbers: %(whole_numbers)s,
  whichForm(count) {
    const shown = Math.round(count * 10) / 10;
    const n = Number.isInteger(shown) ? shown : this.wholeNumbers[this.kinds.select(shown)];
    return Number(%(rule)s);
  },
};
"""


class UnreadableLanguage(RuntimeError):
    def __init__(self, file: Path, problem: Exception) -> None:
        super().__init__(f"The language file {file} can't be read. {problem}")


@dataclass(frozen=True, eq=False)
class Language:
    code: str
    name: str
    texts: Mapping[Key, tuple[str, ...]]
    plural_rule: str
    which_form: Callable[[int], int]

    @property
    def is_english(self) -> bool:
        return self.code == ENGLISH

    @cached_property
    def locale(self) -> Locale:
        return Locale.parse(self.code, sep="-")

    @cached_property
    def script(self) -> str:
        texts = {
            (f"{context}{JOINS_CONTEXT}" if context else "")
            + JOINS_FORMS.join(english): forms
            for (context, english), forms in self.texts.items()
        }
        return SCRIPT % {
            "texts": json.dumps(texts),
            "rule": self.plural_rule,
            "language": json.dumps(self.code),
            "whole_numbers": json.dumps(self._whole_numbers),
        }

    @cached_property
    def _whole_numbers(self) -> dict[str, int]:
        kind_of = self.locale.plural_form
        found = {kind_of(number): number for number in reversed(NUMBERS_OF_A_KIND)}
        return {kind: found.get(kind, found.get(KIND_FOR_PARTS, 0)) for kind in KINDS}

    def form_for(self, count: float) -> int:
        shown = round(count, 1)
        whole = int(shown)
        if whole != shown:
            whole = self._whole_numbers[self.locale.plural_form(shown)]
        return self.which_form(whole)

    @cached_property
    def mark(self) -> str:
        return hashlib.sha256(self.script.encode()).hexdigest()[:16]


def languages() -> dict[str, Language]:
    return _read_folder(FOLDER)


def language_files(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.po"))


def read_catalog(file: Path) -> Catalog:
    try:
        Locale.parse(file.stem)
        _check_lines(file)
        with file.open("rb") as text:
            catalog = read_po(text, locale=file.stem, abort_invalid=True)
        if catalog.charset.lower() != NEEDS_CHARSET:
            raise ValueError(f"It says it's in {catalog.charset}. Save it as utf-8.")
        _check_plural_rule(catalog)
    except Exception as problem:
        raise UnreadableLanguage(file, problem) from problem
    return catalog


def _check_lines(file: Path) -> None:
    lines = file.read_text(encoding="utf-8-sig").splitlines()
    for number, line in enumerate(lines, start=1):
        if not WELL_FORMED.fullmatch(line.strip()):
            raise ValueError(f"Line {number} isn't complete: {line}")


def _check_plural_rule(catalog: Catalog) -> None:
    rule = catalog.plural_expr
    which_form = c2py(rule)
    if DIVIDES_BY_ANYTHING.search(rule):
        raise ValueError(f"Its plural rule divides in a way that can fail: {rule}")
    if max(map(which_form, [*NUMBERS_TRIED, *LARGE_NUMBERS])) >= catalog.num_plurals:
        raise ValueError(f"Its plural rule asks for more forms than it has: {rule}")


def forms_of(words: str | Sequence[str] | None) -> tuple[str, ...]:
    return (words,) if isinstance(words, str) else tuple(words or ())


def is_translated(message: Message) -> bool:
    forms = forms_of(message.string)
    return bool(message.id and forms and all(forms)) and not message.fuzzy


def mistakes_in(message: Message, plural_rule: str) -> list[str]:
    english, forms = forms_of(message.id), forms_of(message.string)
    needed = set(NAMED_VALUE.findall(english[-1]))
    known = {name for text in english for name in NAMED_VALUE.findall(text)}
    markup = sorted(MARKUP.findall(english[-1]))
    mistakes = []
    for index, form in enumerate(forms):
        found = set(NAMED_VALUE.findall(form))
        is_for_one_number = len(forms) > 1 and _serves_one_number(index, plural_rule)
        spare = {COUNT} if is_for_one_number else set()
        mistakes += [f"has no {{{name}}}" for name in sorted(needed - found - spare)]
        mistakes += [
            f"has {{{name}}}, which isn't in the English"
            for name in sorted(found - known)
        ]
        if sorted(MARKUP.findall(form)) != markup:
            mistakes.append("has other markup than the English")
    return list(dict.fromkeys(mistakes))


def _serves_one_number(index: int, plural_rule: str) -> bool:
    which_form = c2py(plural_rule)
    return sum(which_form(number) == index for number in NUMBERS_TRIED) == 1


@cache
def _read_folder(folder: Path) -> dict[str, Language]:
    english = Language(ENGLISH, _own_name(ENGLISH), {}, "n != 1", c2py("n != 1"))
    others = [_read_language(file) for file in language_files(folder)]
    others.sort(key=lambda language: language.name)
    return {each.code: each for each in [english, *others]}


def _read_language(file: Path) -> Language:
    catalog = read_catalog(file)
    rule = catalog.plural_expr
    return Language(
        code=file.stem.replace("_", "-"),
        name=_own_name(file.stem),
        texts={
            (message.context or "", forms_of(message.id)): forms_of(message.string)
            for message in catalog
            if is_translated(message) and not mistakes_in(message, rule)
        },
        plural_rule=rule,
        which_form=c2py(rule),
    )


def _own_name(code: str) -> str:
    name = Locale.parse(code).get_display_name() or code
    return name[0].upper() + name[1:]
