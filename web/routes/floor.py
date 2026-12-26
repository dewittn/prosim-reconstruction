from collections.abc import Callable
from dataclasses import asdict
from functools import wraps
from typing import Any, ParamSpec

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from starlette.datastructures import FormData

from web.dependencies import Database
from web.forms import Form, text, whole_number
from web.games.models import Plant
from web.games.plan_form import read_plan
from web.games.plans import why_not_open
from web.games.problems import (
    FieldProblem,
    FileChangedElsewhere,
    ForecastsHidden,
    NoResults,
    PlanProblem,
    Problem,
)
from web.games.student_forecasts import forecast_plan
from web.games.views import choose_view, has_forecasts, mark_watched, view_of
from web.games.weeks_played import view_week_played
from web.games.worker_files import estimates_of, file_of, mark_of_file, save_file
from web.routes.plant import SettledPlant
from web.saying import say
from web.student_floor import view_floor

router = APIRouter()
Asked = ParamSpec("Asked")


def _answers(ask: Callable[Asked, Response]) -> Callable[Asked, Response]:
    @wraps(ask)
    def answer(*args: Asked.args, **kwargs: Asked.kwargs) -> Response:
        try:
            return ask(*args, **kwargs)
        except Problem as problem:
            return JSONResponse(_what_is_wrong(problem), _status_of(problem))

    return answer


def _what_is_wrong(problem: Problem) -> dict[str, Any]:
    if isinstance(problem, PlanProblem):
        return {"problem": problem.message, "mistakes": problem.mistakes}
    if isinstance(problem, FieldProblem):
        return {
            "problem": problem.message,
            "mistakes": {problem.field: problem.message},
        }
    return {"problem": problem.message}


def _status_of(problem: Problem) -> int:
    if isinstance(problem, PlanProblem | FieldProblem):
        return 422
    if isinstance(problem, ForecastsHidden):
        return 403
    return 404 if isinstance(problem, NoResults) else 409


def _if_sent(form: FormData, name: str) -> str | None:
    return text(form, name) if name in form else None


def _file(plant: Plant, worker: int) -> dict[str, Any]:
    file = file_of(plant, worker)
    return {
        "worker": worker,
        "estimate": file.estimate if file else None,
        "note": file.note if file else "",
        "mark": mark_of_file(file),
    }


@router.api_route("/s/{key}/floor", methods=["GET", "HEAD"])
def floor(plant: SettledPlant) -> Response:
    return JSONResponse(asdict(view_floor(plant)))


@router.api_route("/s/{key}/weeks/{week}", methods=["GET", "HEAD"])
@_answers
def week_played(plant: SettledPlant, week: str) -> Response:
    number = whole_number(week)
    played = view_week_played(plant, number)
    if played is None:
        raise NoResults(number)
    return JSONResponse(asdict(played))


@router.post("/s/{key}/forecast")
@_answers
def forecast(plant: SettledPlant, form: Form) -> Response:
    game = plant.game
    if not has_forecasts(plant):
        raise ForecastsHidden
    typed = {field: text(form, field) for field in form}
    week = whole_number(typed.get("week", ""))
    if week < 1:
        raise FieldProblem("week", say("Say which week this plan is for."))
    if week != game.week or game.is_over:
        raise why_not_open(game, week)
    company = plant.company
    plan = read_plan(typed, week, company)
    return JSONResponse(asdict(forecast_plan(company, plan, estimates_of(plant))))


@router.post("/s/{key}/workers")
@_answers
def change_worker_file(plant: SettledPlant, db: Database, form: Form) -> Response:
    worker = whole_number(text(form, "worker"))
    based_on = _if_sent(form, "based_on")
    if based_on is None:
        raise FieldProblem(
            "based_on",
            say("Nothing was saved. Open this page again, then try once more."),
        )
    try:
        save_file(
            db,
            plant,
            worker,
            estimate=_if_sent(form, "estimate"),
            note=_if_sent(form, "note"),
            based_on=based_on,
        )
    except FileChangedElsewhere as problem:
        newer = {"problem": problem.message, "file": _file(plant, worker)}
        return JSONResponse(newer, 409)
    return JSONResponse({"file": _file(plant, worker)})


@router.post("/s/{key}/view")
@_answers
def change_view(plant: SettledPlant, db: Database, form: Form) -> Response:
    choose_view(db, plant, text(form, "view"))
    return JSONResponse({"view": view_of(plant)})


@router.post("/s/{key}/watched")
@_answers
def watched(plant: SettledPlant, db: Database, form: Form) -> Response:
    mark_watched(db, plant, whole_number(text(form, "week")))
    return JSONResponse({"watched_week": plant.watched_week})
