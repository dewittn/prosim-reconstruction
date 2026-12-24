from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response

from prosim.config.schema import get_default_config
from web.dependencies import Database, get_templates
from web.forms import Form, text, whole_number
from web.games.classes import add_students, is_open_to_new_students
from web.games.links import find_class, replace_link
from web.games.models import Game
from web.games.problems import ClassHasStarted, FieldProblem, StudentNotFound
from web.games.running import settle

router = APIRouter()

JUST_REPLACED = "just_replaced"
SECONDS_TO_SHOW_IT = 60


def _class_of(key: str, db: Database) -> Game:
    game = find_class(db, key)
    settle(db, game)
    return game


OwnClass = Annotated[Game, Depends(_class_of)]


@router.api_route("/t/{key}", methods=["GET", "HEAD"])
def teacher_page(request: Request, game: OwnClass) -> Response:
    replaced = whole_number(request.cookies.get(JUST_REPLACED, ""))
    page = _class_page(request, game, replaced=replaced)
    if replaced and request.method == "GET":
        page.delete_cookie(JUST_REPLACED, path=_address(game))
    return page


@router.post("/t/{key}")
def change_class(
    request: Request, game: OwnClass, db: Database, form: Form
) -> Response:
    if "replace" in form:
        return _replace_link(game, db, whole_number(text(form, "replace")))

    typed = text(form, "students")
    try:
        added = add_students(db, game, typed)
    except ClassHasStarted:
        return _class_page(request, game, status_code=409)
    except FieldProblem as problem:
        return _class_page(request, game, problem, typed, status_code=422)
    return _back_to_student(game, added[0].number)


def _replace_link(game: Game, db: Database, number: int) -> Response:
    try:
        plant = replace_link(db, game, number)
    except StudentNotFound:
        return RedirectResponse(_address(game), status_code=303)
    answer = _back_to_student(game, plant.number)
    answer.set_cookie(
        JUST_REPLACED,
        str(plant.number),
        max_age=SECONDS_TO_SHOW_IT,
        path=_address(game),
        httponly=True,
        samesite="lax",
    )
    return answer


def _address(game: Game) -> str:
    return f"/t/{game.teacher_key}"


def _back_to_student(game: Game, number: int) -> Response:
    return RedirectResponse(f"{_address(game)}#student-{number}", status_code=303)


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
