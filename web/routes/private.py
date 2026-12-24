from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from prosim.config.schema import get_default_config
from web.database.session import get_db
from web.dependencies import get_templates
from web.forms import Form, text, whole_number
from web.games.classes import add_students, is_open_to_new_students, name_company
from web.games.links import find_class, find_plant, record_visit, replace_link
from web.games.models import Game, Plant
from web.games.problems import (
    ClassHasStarted,
    CompanyAlreadyNamed,
    FieldProblem,
    StudentNotFound,
)

router = APIRouter()

Database = Annotated[Session, Depends(get_db)]


def _class_of(key: str, db: Database) -> Game:
    return find_class(db, key)


def _plant_of(key: str, db: Database) -> Plant:
    return find_plant(db, key)


OwnClass = Annotated[Game, Depends(_class_of)]
OwnPlant = Annotated[Plant, Depends(_plant_of)]


@router.api_route("/t/{key}", methods=["GET", "HEAD"])
def teacher_page(request: Request, game: OwnClass, replaced: str = "") -> Response:
    return _class_page(request, game, replaced=whole_number(replaced))


@router.post("/t/{key}")
def change_class(
    request: Request, game: OwnClass, db: Database, form: Form
) -> Response:
    page = f"/t/{game.teacher_key}"
    if "replace" in form:
        try:
            plant = replace_link(db, game, whole_number(text(form, "replace")))
        except StudentNotFound:
            return RedirectResponse(page, status_code=303)
        address = f"{page}?replaced={plant.number}#student-{plant.number}"
        return RedirectResponse(address, status_code=303)

    typed = text(form, "students")
    try:
        added = add_students(db, game, typed)
    except ClassHasStarted:
        return _class_page(request, game, status_code=409)
    except FieldProblem as problem:
        return _class_page(request, game, problem, typed, status_code=422)
    return RedirectResponse(f"{page}#student-{added[0].number}", status_code=303)


@router.api_route("/s/{key}", methods=["GET", "HEAD"])
def plant_page(request: Request, plant: OwnPlant, db: Database) -> Response:
    if request.method == "GET":
        record_visit(db, plant)
    if plant.company_name is None:
        return _naming_page(request, plant)
    return get_templates(request).TemplateResponse(
        request, "look/plant.html", {"plant": plant}
    )


@router.post("/s/{key}")
def choose_company_name(
    request: Request, plant: OwnPlant, db: Database, form: Form
) -> Response:
    typed = text(form, "company_name")
    try:
        name_company(db, plant, typed)
    except CompanyAlreadyNamed:
        pass
    except FieldProblem as problem:
        return _naming_page(request, plant, problem, typed)
    return RedirectResponse(f"/s/{plant.key}", status_code=303)


def _naming_page(
    request: Request,
    plant: Plant,
    problem: FieldProblem | None = None,
    typed: str = "",
) -> Response:
    return get_templates(request).TemplateResponse(
        request,
        "look/name_company.html",
        {"plant": plant, "problem": problem, "company_name": typed},
        status_code=422 if problem else 200,
    )


def _class_page(
    request: Request,
    game: Game,
    problem: FieldProblem | None = None,
    typed: str = "",
    replaced: int = 0,
    status_code: int = 200,
) -> Response:
    return get_templates(request).TemplateResponse(
        request,
        "look/class.html",
        {
            "game": game,
            "site": str(request.base_url).rstrip("/"),
            "when": _when(game),
            "calendar": _calendar(game),
            "can_add": is_open_to_new_students(game),
            "students": typed,
            "problem": problem,
            "replaced": replaced,
        },
        status_code=status_code,
    )


def _truck_week(week: int) -> int:
    return get_default_config().simulation.next_shipping_week(week)


def _when(game: Game) -> str:
    if game.is_over:
        return f"Finished after {game.weeks} weeks"
    weeks_left = _truck_week(game.week) - game.week
    truck = {0: "truck leaves this week", 1: "truck in 1 week"}.get(
        weeks_left, f"truck in {weeks_left} weeks"
    )
    return f"Week {game.week} of {game.weeks}, {truck}"


def _calendar(game: Game) -> list[dict[str, str | bool]]:
    return [
        {
            "look": "past"
            if week < game.week
            else "now"
            if week == game.week
            else "later",
            "has_truck": _truck_week(week) == week,
        }
        for week in range(1, game.weeks + 1)
    ]
