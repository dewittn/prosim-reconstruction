from sqlalchemy.orm import Session

from web.games.classes import FIRST_WEEK
from web.games.models import PlanningHelp, Plant, PlantView, View
from web.games.problems import FieldProblem, NoResults, ViewIsFixed
from web.games.saving import all_or_nothing, wait_for_turn
from web.saying import say


def can_switch(plant: Plant) -> bool:
    return plant.game.plant_view == PlantView.ANY


def view_of(plant: Plant) -> View:
    return View(plant.view if can_switch(plant) else plant.game.plant_view)


def shown_view(plant: Plant, asked: str | None) -> View:
    if asked == View.CLASSIC or (asked == View.FLOOR and can_switch(plant)):
        return View(asked)
    return view_of(plant)


def has_forecasts(plant: Plant) -> bool:
    game = plant.game
    return (
        game.planning_help == PlanningHelp.SHOW and game.plant_view != PlantView.CLASSIC
    )


def choose_view(db: Session, plant: Plant, choice: str) -> None:
    if choice not in list(View):
        raise FieldProblem("view", say("Pick one of the choices."))
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        if not can_switch(plant):
            raise ViewIsFixed
        has_read_the_results = plant.view == View.CLASSIC and choice == View.FLOOR
        plant.view = View(choice)
        if has_read_the_results:
            plant.watched_week = max(plant.watched_week, plant.game.week - 1)


def has_playback(plant: Plant, week: int) -> bool:
    return FIRST_WEEK <= week < plant.game.week


def is_unseen(plant: Plant) -> bool:
    last_week = plant.game.week - 1
    return has_playback(plant, last_week) and plant.watched_week < last_week


def mark_watched(db: Session, plant: Plant, week: int) -> None:
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        if not has_playback(plant, week):
            raise NoResults(week)
        plant.watched_week = max(plant.watched_week, week)
