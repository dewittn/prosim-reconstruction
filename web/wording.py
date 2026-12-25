from collections.abc import Sequence


def in_words(each: Sequence[str]) -> str:
    *others, last = each
    return f"{', '.join(others)} and {last}" if others else last


def nth(place: int) -> str:
    is_teen = place % 100 in (11, 12, 13)
    ending = "th" if is_teen else {1: "st", 2: "nd", 3: "rd"}.get(place % 10, "th")
    return f"{place}{ending}"
