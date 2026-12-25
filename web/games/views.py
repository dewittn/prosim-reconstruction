from sqlalchemy.orm import Session

from web.games.classes import FIRST_WEEK
from web.games.models import PlanningHelp, Plant, PlantView, View
from web.games.problems import FieldProblem, NoResults, ViewIsFixed
from web.games.saving import all_or_nothing, wait_for_turn


def can_switch(plant: Plant) -> bool:
    return plant.game.plant_view == PlantView.ANY


def view_of(plant: Plant) -> View:
    return View(plant.view if can_switch(plant) else plant.game.plant_view)


def has_forecasts(plant: Plant) -> bool:
    game = plant.game
    return (
        game.planning_help == PlanningHelp.SHOW and game.plant_view != PlantView.CLASSIC
    )


def choose_view(db: Session, plant: Plant, choice: str) -> None:
    if choice not in list(View):
        raise FieldProblem("view", "Pick one of the choices.")
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        if not can_switch(plant):
            raise ViewIsFixed
        plant.view = View(choice)


def has_playback(plant: Plant, week: int) -> bool:
    return FIRST_WEEK <= week < plant.game.week


def mark_watched(db: Session, plant: Plant, week: int) -> None:
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        if not has_playback(plant, week):
            raise NoResults(week)
        plant.watched_week = max(plant.watched_week, week)
