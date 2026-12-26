from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from markupsafe import Markup, escape

from web.translations import COUNT, ENGLISH, NAMED_VALUE, Language, languages

ON_THE_REPORT = "printed report"


class Page:
    def __init__(self, settled: Language, asked_for: Language | None = None) -> None:
        self._settled = settled
        self._asked_for = asked_for
        self._is_read = False
        self._is_the_visitors = True

    @property
    def settled(self) -> Language:
        self._is_read = True
        return self._settled

    @property
    def language(self) -> Language:
        settled = self.settled
        return self._asked_for or settled

    @property
    def depends_on_the_visitor(self) -> bool:
        return self._is_read and self._is_the_visitors

    def settle(self, language: Language) -> None:
        self._settled = language
        self._is_the_visitors = False


@dataclass(frozen=True)
class ToSay:
    text: str
    context: str = ""

    def said(self, **values: object) -> str:
        return _fill(_translated(self.text, self.context), values)


_page: ContextVar[Page | None] = ContextVar("page", default=None)


@contextmanager
def speaking(language: Language, asked_for: Language | None = None) -> Iterator[Page]:
    page = Page(language, asked_for)
    before = _page.set(page)
    try:
        yield page
    finally:
        _page.reset(before)


def speak(language: Language) -> None:
    if page := _page.get():
        page.settle(language)


def language_now() -> Language:
    page = _page.get()
    return page.language if page else languages()[ENGLISH]


def settled_language() -> Language:
    page = _page.get()
    return page.settled if page else languages()[ENGLISH]


def say(text: str, /, **values: object) -> str:
    return _fill(_translated(text), values)


def say_in(context: str, text: str, /, **values: object) -> str:
    return _fill(_translated(text, context), values)


def say_count(one: str, many: str, count: float, /, **values: object) -> str:
    language = language_now()
    forms = language.texts.get(("", (one, many)))
    shown = _number_shown(count, str(values.get(COUNT, count)))
    if forms:
        text = forms[language.form_for(shown)]
    else:
        text = one if shown == 1 else many
    return _fill(text, {COUNT: count, **values})


def to_say(text: str) -> ToSay:
    return ToSay(text)


def to_say_in(context: str, text: str) -> ToSay:
    return ToSay(text, context)


def say_on_the_report(label: str) -> str:
    return _translated(label, ON_THE_REPORT)


CALLS_FOR_TEMPLATES = {
    "say": say,
    "say_count": say_count,
    "say_in": say_in,
    "language_now": language_now,
    "settled_language": settled_language,
}


def _number_shown(count: float, words: str) -> float:
    try:
        return float(words.replace(",", ""))
    except ValueError:
        return count


def _translated(text: str, context: str = "") -> str:
    return language_now().texts.get((context, (text,)), (text,))[0]


def _fill(text: str, values: Mapping[str, object]) -> str:
    if not any(hasattr(value, "__html__") for value in values.values()):
        return NAMED_VALUE.sub(lambda name: str(values[name[1]]), text)
    safe = NAMED_VALUE.sub(lambda name: str(escape(values[name[1]])), escape(text))
    return Markup(safe)
