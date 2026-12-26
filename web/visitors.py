from collections.abc import Iterator

from starlette.requests import HTTPConnection

from web.translations import ENGLISH, Language, languages

LANGUAGE_COOKIE = "language"
SECONDS_TO_KEEP_IT = 365 * 24 * 60 * 60
PAGE_LANGUAGE = "X-Page-Language"
DECIDES_THE_LANGUAGE = f"Cookie, Accept-Language, {PAGE_LANGUAGE}"


def language_of_visitor(visit: HTTPConnection) -> Language:
    offered = languages()
    chosen = offered.get(visit.cookies.get(LANGUAGE_COOKIE, ""))
    if chosen:
        return chosen
    for wanted in _wanted(visit.headers.get("accept-language", "")):
        if match := _closest(wanted, offered):
            return offered[match]
    return offered[ENGLISH]


def language_of_open_page(visit: HTTPConnection) -> Language | None:
    return languages().get(visit.headers.get(PAGE_LANGUAGE, ""))


def _wanted(header: str) -> Iterator[str]:
    ranked = []
    for each in header.split(","):
        code, _, about = each.partition(";")
        if (weight := _weight(about)) > 0:
            ranked.append((weight, code.strip().lower()))
    ranked.sort(key=lambda each: each[0], reverse=True)
    return (code for _, code in ranked)


def _weight(about: str) -> float:
    name, _, value = about.partition("=")
    if name.strip().lower() != "q":
        return 1.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def _closest(wanted: str, offered: dict[str, Language]) -> str | None:
    base = wanted.split("-")[0]
    bases = [code for code in offered if code.lower().split("-")[0] == base]
    exact = [code for code in bases if code.lower() == wanted]
    return next(iter(exact + bases), None)
