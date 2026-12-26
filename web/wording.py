import re
from collections.abc import Iterable, Sequence
from functools import reduce
from typing import Literal

from babel.lists import format_list

from web.saying import language_now, say, say_in

FIRST_LETTER = re.compile(r"^[\W_]*[^\W\d_]")


def in_words(each: Sequence[str]) -> str:
    return _listed(each, "and", "standard")


def either(each: Sequence[str]) -> str:
    return _listed(each, "or", "or")


def _listed(
    each: Sequence[str], joined_by: str, style: Literal["standard", "or"]
) -> str:
    language = language_now()
    if not language.is_english:
        return format_list(each, style, language.locale)
    *others, last = each
    return f"{', '.join(others)} {joined_by} {last}" if others else last


def nth(place: int) -> str:
    if place == 1:
        return say_in("place", "1st")
    ending = 0 if place % 100 in (11, 12, 13) else place % 10
    if ending == 1:
        return say_in("place", "{number}st", number=place)
    if ending == 2:
        return say_in("place", "{number}nd", number=place)
    if ending == 3:
        return say_in("place", "{number}rd", number=place)
    return say_in("place", "{number}th", number=place)


def listed(each: Iterable[str]) -> str:
    return reduce(
        lambda items, more: say("{items}, {next}", items=items, next=more), each
    )


def one_after_another(sentences: Iterable[str]) -> str:
    return reduce(
        lambda first, more: say("{first}. {next}", first=first, next=more), sentences
    )


def capitalised(words: str) -> str:
    return FIRST_LETTER.sub(lambda start: start[0].title(), words, count=1)
