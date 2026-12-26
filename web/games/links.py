import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from web.games import clock
from web.games.languages import language_of_class, language_of_plant
from web.games.models import Game, Plant
from web.games.problems import LinkProblem, StudentNotFound
from web.games.saving import all_or_nothing
from web.saying import speak


def new_key() -> str:
    return secrets.token_urlsafe(16)


def find_class(db: Session, teacher_key: str) -> Game:
    game = db.scalar(select(Game).where(Game.teacher_key == teacher_key))
    if game is None:
        raise LinkProblem
    speak(language_of_class(game))
    return game


def find_plant(db: Session, key: str) -> Plant:
    plant = db.scalar(select(Plant).where(Plant.key == key))
    if plant is None:
        raise LinkProblem
    speak(language_of_plant(plant))
    return plant


def record_visit(db: Session, plant: Plant) -> None:
    with all_or_nothing(db):
        plant.last_visit = clock.now()


def replace_link(db: Session, game: Game, number: int) -> Plant:
    with all_or_nothing(db):
        for plant in game.plants:
            if plant.number == number and plant.key:
                plant.key = new_key()
                return plant
        raise StudentNotFound
