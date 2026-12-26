import re
from collections.abc import Iterator
from html.parser import HTMLParser

from babel.dates import get_day_names, get_month_names

from web.games.crew import CREW
from web.games.due import time_zones
from web.games.solo import RIVAL_COMPANIES
from web.translations import NAMED_VALUE
from web.wording import capitalised

LANGUAGE = "eo"
ASCII = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
CIRCLED = str.maketrans(
    ASCII,
    "".join(chr(code) for code in [*range(0x24B6, 0x24D0), *range(0x24D0, 0x24EA)]),
)
CLASS, STUDENTS = "Qa7", ["Zoltan", "Brunhilde", "Xaviera"]
COMPANY = "Vexmark"
DAYS_AND_MONTHS = [
    *get_day_names("wide", locale=LANGUAGE).values(),
    *get_day_names("abbreviated", locale=LANGUAGE).values(),
    *get_month_names("wide", locale=LANGUAGE).values(),
    *get_month_names("abbreviated", locale=LANGUAGE).values(),
]
NAMES = {
    "PROSIM",
    *("X", "Y", "Z"),
    *(CLASS, COMPANY, *STUDENTS, STUDENTS[0].lower(), STUDENTS[0][:4]),
    *CREW.values(),
    *RIVAL_COMPANIES.values(),
    *("English", "Esperanto", "kaj", "aŭ"),
    *time_zones(),
    *DAYS_AND_MONTHS,
    *map(capitalised, DAYS_AND_MONTHS),
} - {"me"}
LONGEST_FIRST = sorted(map(re.escape, NAMES), key=len, reverse=True)
NAMED = re.compile(
    rf"(?<!\w)(?:{'|'.join(LONGEST_FIRST)})(?!\w)|(?:http://testserver)?/[st]/\S*"
)
SAID_IN = {
    *("alt", "aria-description", "aria-label", "aria-roledescription"),
    "aria-valuetext",
    *("placeholder", "title", "label", "content"),
    *("data-done", "data-file-words", "data-label", "data-said"),
    *("data-saved-words", "data-text"),
}
KEYS_FOR_SCRIPTS = {
    *("being run", "open", "sent", "floor", "made", "goodbye"),
    *("on the payroll", "to hire", "left for good"),
    *("broke down", "changed over", "missed the truck", "ran out", "raw materials"),
    *("Bought X'", "Bought Y'", "Bought Z'", "Raw material", "Raw material, rush"),
    *("Finished Part X'", "Finished Part Y'", "Finished Part Z'"),
    *("Raw Materials (Reg)", "Raw Materials (Exp)"),
}
NEVER_CLOSED = {"br", "hr", "input", "link", "meta", "wbr", "img"}
NOT_SHOWN = {"script", "style"}


def circled(text: str) -> str:
    values = [found.span() for found in NAMED_VALUE.finditer(text)]
    return "".join(
        letter
        if any(start <= at < end for start, end in values)
        else letter.translate(CIRCLED)
        for at, letter in enumerate(text)
    )


class _Shown(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.open: list[str] = []
        self.texts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in NEVER_CLOSED:
            self.open.append(tag)
        about = {name: value or "" for name, value in attrs}
        if tag == "meta":
            return
        self.texts += [about[name] for name in SAID_IN if name in about]
        if tag == "input" and about.get("type") in ("submit", "button", "reset"):
            self.texts.append(about.get("value", ""))

    def handle_endtag(self, tag: str) -> None:
        while tag in self.open and self.open.pop() != tag:
            pass

    def handle_data(self, data: str) -> None:
        if not NOT_SHOWN & set(self.open):
            self.texts.append(data)


def shown_in(page: str) -> Iterator[str]:
    shown = _Shown()
    shown.feed(page)
    yield from (" ".join(text.split()) for text in shown.texts if text.strip())


def left_in_english(text: str) -> bool:
    return bool(re.search(r"[A-Za-z]", NAMED.sub(" ", text)))


def left_in_facts(facts: object) -> list[str]:
    if isinstance(facts, dict):
        return [text for value in facts.values() for text in left_in_facts(value)]
    if isinstance(facts, list):
        return [text for value in facts for text in left_in_facts(value)]
    is_known = facts in KEYS_FOR_SCRIPTS or str(facts).startswith("/")
    is_shown = isinstance(facts, str) and not is_known
    return [facts] if is_shown and left_in_english(facts) else []


def leftovers(page: str) -> list[str]:
    return [text for text in shown_in(page) if left_in_english(text)]
