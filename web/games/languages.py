from sqlalchemy.orm import Session

from web.games.models import Game, Kind, Plant
from web.games.problems import FieldProblem
from web.games.saving import all_or_nothing, wait_for_turn
from web.saying import say, speak
from web.translations import ENGLISH, Language, languages

SAME_AS_THE_CLASS = ""


def language_of_class(game: Game) -> Language:
    offered = languages()
    return offered.get(game.language or "", offered[ENGLISH])


def language_of_plant(plant: Plant) -> Language:
    own = languages().get(plant.language or "")
    return own or language_of_class(plant.game)


def read_language(field: str, choice: str) -> str:
    if choice not in languages():
        raise FieldProblem(field, say("Pick one of the choices."))
    return choice


def choose_own_language(db: Session, plant: Plant, choice: str) -> None:
    follows = choice == SAME_AS_THE_CLASS and plant.game.kind == Kind.CLASS
    language = None if follows else read_language("language", choice)
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        plant.language = language
    speak(language_of_plant(plant))
