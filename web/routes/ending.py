from dataclasses import asdict

from fastapi import APIRouter, Request
from fastapi.responses import Response

from web.dependencies import Database
from web.ending_view import view_ending
from web.forms import Form, text
from web.games.models import NamesShown
from web.games.problems import GameNotOver
from web.games.snapshot import take_snapshot
from web.games.solo import play_again
from web.games.standings import student_standings
from web.podium_view import drawn, view_podium
from web.routes.plant import (
    OwnPlant,
    SettledPlant,
    back_to_plant,
    is_on_the_floor,
    next_game,
    show_plant_page,
    to_standings,
)
from web.student_week import view_student_week

router = APIRouter()


@router.api_route("/s/{key}/game", methods=["GET", "HEAD"])
def game_page(request: Request, plant: OwnPlant, db: Database) -> Response:
    if not plant.game.is_over:
        return back_to_plant(plant)
    if not is_on_the_floor(request, plant):
        return to_standings(request, plant)
    standings = student_standings(take_snapshot(db, plant.game), plant.number)
    is_open = plant.game.names_shown != NamesShown.OWN_PLACE
    steps = view_podium(plant.game, standings.rows) if is_open else []
    return show_plant_page(
        request,
        "look/plant/game.html",
        plant,
        view_student_week(db, plant),
        {
            "view": view_ending(plant, standings),
            "podium": drawn(steps),
            "standings": standings,
            "chart_data": {**asdict(standings.chart), "picked": plant.number},
            "weeks_played": standings.chart.weeks,
            "next_game": next_game(plant),
        },
        here="/game",
    )


@router.post("/s/{key}/again")
def start_again(plant: SettledPlant, db: Database, form: Form) -> Response:
    try:
        return back_to_plant(play_again(db, plant, text(form, "game")))
    except GameNotOver:
        return back_to_plant(plant)
