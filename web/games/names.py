import unicodedata
from collections.abc import Iterable

from web.games.problems import FieldProblem

JOINERS = "\u200c\u200d"
LOOKS_BLANK = "\u115f\u1160\u2800\u3164\uffa0"
NEVER_SHOWN = "\u034f"
MOST_TYPED_FOR_A_NAME = 1_000
MOST_TYPED_FOR_A_LIST = 10_000


def tidy(text: str) -> str:
    cleaned = "".join(_clean(character) for character in text)
    name = " ".join(unicodedata.normalize("NFC", cleaned).split())
    return name.strip(JOINERS + " ")


def _clean(character: str) -> str:
    category = unicodedata.category(character)
    if category == "Cc" or character in LOOKS_BLANK:
        return " "
    if character in NEVER_SHOWN or (category == "Cf" and character not in JOINERS):
        return ""
    return character


def is_visible(name: str) -> bool:
    return any(unicodedata.category(character)[0] in "LNPS" for character in name)


def same_name_key(name: str) -> str:
    joined = tidy(name).translate(dict.fromkeys(map(ord, JOINERS)))
    return " ".join(unicodedata.normalize("NFKC", joined).casefold().split())


def read_name(text: str, field: str, what: str, longest: int) -> str:
    if len(text) > MOST_TYPED_FOR_A_NAME:
        raise FieldProblem(field, _too_long(what, longest, len(text)))
    name = tidy(text)
    if not is_visible(name):
        raise FieldProblem(field, f"Enter a name for the {what}.")
    if len(name) > longest:
        raise FieldProblem(field, _too_long(what, longest, len(name)))
    return name


def _too_long(what: str, longest: int, length: int) -> str:
    return (
        f"The name of the {what} can be at most {longest} characters long."
        f" This one has {length}."
    )


def read_name_list(text: str, field: str) -> list[str]:
    if len(text) > MOST_TYPED_FOR_A_LIST:
        raise FieldProblem(
            field,
            f"This list is too long. It can have at most {MOST_TYPED_FOR_A_LIST:,}"
            f" characters, and this one has {len(text):,}.",
        )
    return [name for line in text.splitlines() if is_visible(name := tidy(line))]


def repeated(names: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    again: dict[str, str] = {}
    for name in names:
        key = same_name_key(name)
        if key in seen:
            again.setdefault(key, name)
        seen.add(key)
    return list(again.values())


def already_used(names: Iterable[str], used: Iterable[str | None]) -> list[str]:
    taken = {same_name_key(name) for name in used if name}
    return [name for name in names if same_name_key(name) in taken]
