import unicodedata
from collections.abc import Iterable

from web.games.problems import FieldProblem
from web.saying import say, say_count

JOINERS = "\u200c\u200d"
LOOKS_BLANK = "\u115f\u1160\u2800\u3164\uffa0"
NEVER_SHOWN = "\u034f"
MOST_TYPED_FOR_A_NAME = 1_000
MOST_TYPED_FOR_A_LIST = 10_000
LONGEST_CLASS_NAME = 80
LONGEST_COMPANY_NAME = 40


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


def read_name_of_class(text: str) -> str:
    name, length = _read_name(text)
    if not name:
        raise FieldProblem("name", say("Enter a name for the class."))
    if length > LONGEST_CLASS_NAME:
        message = say_count(
            "The name of the class can be at most {count} character long. This one has"
            " {length}.",
            "The name of the class can be at most {count} characters long. This one has"
            " {length}.",
            LONGEST_CLASS_NAME,
            length=length,
        )
        raise FieldProblem("name", message)
    return name


def read_name_of_company(text: str) -> str:
    name, length = _read_name(text)
    if not name:
        raise FieldProblem("company_name", say("Enter a name for the company."))
    if length > LONGEST_COMPANY_NAME:
        message = say_count(
            "The name of the company can be at most {count} character long. This one"
            " has {length}.",
            "The name of the company can be at most {count} characters long. This one"
            " has {length}.",
            LONGEST_COMPANY_NAME,
            length=length,
        )
        raise FieldProblem("company_name", message)
    return name


def _read_name(text: str) -> tuple[str, int]:
    if len(text) > MOST_TYPED_FOR_A_NAME:
        return text, len(text)
    name = tidy(text)
    return (name if is_visible(name) else ""), len(name)


def read_name_list(text: str, field: str) -> list[str]:
    if len(text) > MOST_TYPED_FOR_A_LIST:
        message = say_count(
            "This list is too long. It can have at most {count} character, and this one"
            " has {length}.",
            "This list is too long. It can have at most {count} characters, and this"
            " one has {length}.",
            MOST_TYPED_FOR_A_LIST,
            count=f"{MOST_TYPED_FOR_A_LIST:,}",
            length=f"{len(text):,}",
        )
        raise FieldProblem(field, message)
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
