from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response

from prosim.config.schema import get_default_config
from web.dependencies import Database, get_templates
from web.forms import Form, text, texts, whole_number
from web.games import clock
from web.games.classes import add_students, why_closed_to_new_students
from web.games.links import find_class, replace_link
from web.games.models import FillIn, Game
from web.games.problems import (
    ClassHasStarted,
    FieldProblem,
    PlansMissing,
    Problem,
    RunFailed,
    StudentNotFound,
    UndoToAddStudents,
)
from web.games.running import Choice, run_week, send_results, settle, undo_run
from web.games.snapshot import take_snapshot
from web.results_view import view_results
from web.standings_view import view_standings
from web.week_view import view_week, zone_of
from web.when import visit_day

router = APIRouter()

JUST_REPLACED = "just_replaced"
SECONDS_TO_SHOW_IT = 60


def class_of(key: str, db: Database) -> Game:
    game = find_class(db, key)
    settle(db, game)
    return game


OwnClass = Annotated[Game, Depends(class_of)]


@router.api_route("/t/{key}", methods=["GET", "HEAD"])
def week_page(request: Request, game: OwnClass, db: Database) -> Response:
    if game.is_over:
        return RedirectResponse(f"{address(game)}/standings", status_code=303)
    return _show_week(request, game, db)


@router.post("/t/{key}")
def change_week(request: Request, game: OwnClass, db: Database, form: Form) -> Response:
    week, what = whole_number(text(form, "week")), text(form, "do")
    asked_about = [whole_number(number) for number in texts(form, "missing")]
    try:
        if what == "run":
            run_week(db, game, week, _choice(text(form, "choice"), asked_about))
            return _go_to(game, "?just=ran")
        if what == "undo":
            undo_run(db, game, week)
        if what == "send":
            send_results(db, game, week)
            return _go_to(game, "/standings" if game.is_over else f"?sent={week}")
    except PlansMissing:
        return _show_week(request, game, db, asked_about=asked_about)
    except RunFailed as problem:
        return _show_week(request, game, db, problem, status_code=500)
    except Problem as problem:
        if game.is_over:
            return _go_to(game, "/standings")
        return _show_week(request, game, db, problem, status_code=409)
    return _go_to(game)


@router.api_route("/t/{key}/standings", methods=["GET", "HEAD"])
def standings_page(request: Request, game: OwnClass, db: Database) -> Response:
    snapshot = take_snapshot(db, game)
    picked = whole_number(request.query_params.get("company", ""))
    return show(request, game, "standings", view=view_standings(snapshot, picked))


@router.api_route("/t/{key}/students", methods=["GET", "HEAD"])
def students_page(request: Request, game: OwnClass) -> Response:
    replaced = whole_number(request.cookies.get(JUST_REPLACED, ""))
    page = _show_students(request, game, replaced=replaced)
    if replaced and request.method == "GET":
        page.delete_cookie(JUST_REPLACED, path=f"{address(game)}/students")
    return page


@router.post("/t/{key}/students")
def change_students(
    request: Request, game: OwnClass, db: Database, form: Form
) -> Response:
    if "replace" in form:
        return _replace_link(game, db, whole_number(text(form, "replace")))

    typed = text(form, "students")
    try:
        added = add_students(db, game, typed)
    except (ClassHasStarted, UndoToAddStudents):
        return _show_students(request, game, status_code=409)
    except FieldProblem as problem:
        return _show_students(request, game, problem, typed, status_code=422)
    return _back_to_student(game, added[0].number)


def address(game: Game) -> str:
    return f"/t/{game.teacher_key}"


def show(
    request: Request,
    game: Game,
    tab: str,
    status_code: int = 200,
    template: str = "",
    **page: Any,
) -> Response:
    return get_templates(request).TemplateResponse(
        request,
        f"look/teacher/{template or tab}.html",
        {
            "game": game,
            "address": address(game),
            "tab": tab,
            "when": _when(game),
            "calendar": _calendar(game),
            **page,
        },
        status_code=status_code,
    )


def _choice(how: str, asked_about: list[int]) -> Choice | None:
    if how not in list(FillIn):
        return None
    return Choice(FillIn(how), frozenset(asked_about))


def _go_to(game: Game, page: str = "") -> Response:
    return RedirectResponse(f"{address(game)}{page}", status_code=303)


def _show_week(
    request: Request,
    game: Game,
    db: Database,
    problem: Problem | None = None,
    asked_about: list[int] | None = None,
    status_code: int = 200,
) -> Response:
    snapshot = take_snapshot(db, game)
    asked = request.query_params
    if game.is_run:
        return show(
            request,
            game,
            "week",
            status_code,
            template="results",
            view=view_results(snapshot, asked.get("sort", "")),
            just_ran=asked.get("just") == "ran",
            problem=problem,
        )
    view = view_week(
        snapshot,
        clock.now(),
        card=whole_number(asked.get("card", "")),
        every_plan=asked.get("plans") == "all",
        asked_about=asked_about,
    )
    return show(
        request,
        game,
        "week",
        status_code,
        view=view,
        just_sent=whole_number(asked.get("sent", "")) == game.week - 1,
        problem=problem,
    )


def _show_students(
    request: Request,
    game: Game,
    problem: FieldProblem | None = None,
    typed: str = "",
    replaced: int = 0,
    status_code: int = 200,
) -> Response:
    now, zone = clock.now(), zone_of(game)
    return show(
        request,
        game,
        "students",
        status_code,
        site=str(request.base_url).rstrip("/"),
        visits={
            plant.number: visit_day(plant.last_visit, now, zone)
            for plant in game.plants
            if plant.last_visit
        },
        closed=why_closed_to_new_students(game),
        students=typed,
        problem=problem,
        replaced=replaced,
    )


def _replace_link(game: Game, db: Database, number: int) -> Response:
    try:
        plant = replace_link(db, game, number)
    except StudentNotFound:
        return _go_to(game, "/students")
    answer = _back_to_student(game, plant.number)
    answer.set_cookie(
        JUST_REPLACED,
        str(plant.number),
        max_age=SECONDS_TO_SHOW_IT,
        path=f"{address(game)}/students",
        httponly=True,
        samesite="lax",
    )
    return answer


def _back_to_student(game: Game, number: int) -> Response:
    return _go_to(game, f"/students#student-{number}")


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
