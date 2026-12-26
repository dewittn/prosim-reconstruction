from collections.abc import Iterator
from dataclasses import dataclass

from web.games.languages import (
    SAME_AS_THE_CLASS,
    language_of_class,
    language_of_plant,
)
from web.games.models import Kind, Plant
from web.saying import language_now, say
from web.translations import languages


@dataclass(frozen=True)
class LanguageChoice:
    value: str
    words: str
    code: str
    is_chosen: bool


@dataclass(frozen=True)
class LanguageMenu:
    address: str
    now: str
    choices: list[LanguageChoice]
    here: str = ""


def has_languages() -> bool:
    return len(languages()) > 1


def names_of_languages() -> dict[str, str]:
    return {code: language.name for code, language in languages().items()}


def menu_for_visitor() -> LanguageMenu | None:
    if not has_languages():
        return None
    now = language_now()
    return LanguageMenu("/language", now.name, list(_each_language(now.code)))


def menu_for_plant(plant: Plant, here: str) -> LanguageMenu | None:
    if not has_languages():
        return None
    now = language_of_plant(plant)
    own = plant.language if plant.language in languages() else SAME_AS_THE_CLASS
    is_solo = plant.game.kind == Kind.SOLO
    choices = list(_each_language(now.code if is_solo else own))
    if not is_solo:
        name = language_of_class(plant.game).name
        words = say("Same as the class ({language})", language=name)
        follow = LanguageChoice(
            SAME_AS_THE_CLASS, words, now.code, own == SAME_AS_THE_CLASS
        )
        choices.insert(0, follow)
    return LanguageMenu(f"/s/{plant.key}/language", now.name, choices, here)


def _each_language(chosen: str) -> Iterator[LanguageChoice]:
    for code, language in languages().items():
        yield LanguageChoice(code, language.name, code, code == chosen)
