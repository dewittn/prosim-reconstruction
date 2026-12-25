from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response

from web.dependencies import Database, get_templates
from web.forms import Form, text, whole_number
from web.games.models import Game, NamesShown
from web.games.snapshot import take_snapshot
from web.games.standings import class_standings
from web.podium_view import drawn, view_podium
from web.results_file import offered_as, results_file
from web.results_view import view_results
from web.routes.teacher import OwnClass, address, show

router = APIRouter()

HAS_ANSWERED = "show_winners"
KEEPS_COOKIES = "keeps_cookies"
SECONDS_TO_SHOW_THEM = 60


@router.api_route("/t/{key}/weeks/{week}", methods=["GET", "HEAD"])
def past_week(request: Request, game: OwnClass, db: Database, week: str) -> Response:
    number = whole_number(week)
    if not game.is_over or not 1 <= number <= game.weeks:
        return RedirectResponse(address(game), status_code=303)
    snapshot = take_snapshot(db, game, number)
    sort = request.query_params.get("sort", "")
    return show(
        request,
        game,
        "standings",
        template="results",
        view=view_results(snapshot, sort, past_week=number),
        here=f"{address(game)}/weeks/{number}",
    )


@router.api_route("/t/{key}/results.csv", methods=["GET", "HEAD"])
def results(game: OwnClass, db: Database) -> Response:
    if not game.is_over:
        return RedirectResponse(address(game), status_code=303)
    return Response(
        results_file(take_snapshot(db, game)),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": offered_as(game.name)},
    )


@router.api_route("/t/{key}/winners", methods=["GET", "HEAD"])
def winners(request: Request, game: OwnClass, db: Database) -> Response:
    if not game.is_over:
        return RedirectResponse(address(game), status_code=303)
    if game.names_shown != NamesShown.OWN_PLACE:
        return _show_winners(request, game, db)
    if request.method != "GET" or HAS_ANSWERED not in request.cookies:
        return _ask_first(request, game)
    page = _show_winners(request, game, db)
    page.delete_cookie(HAS_ANSWERED, path=f"{address(game)}/winners")
    return page


@router.post("/t/{key}/winners")
def winners_after_asking(
    request: Request, game: OwnClass, db: Database, form: Form
) -> Response:
    page = f"{address(game)}/winners"
    answer = RedirectResponse(page, status_code=303)
    if not game.is_over or text(form, "do") != "show":
        return answer
    if KEEPS_COOKIES not in request.cookies:
        return _show_winners(request, game, db)
    answer.set_cookie(
        HAS_ANSWERED,
        "yes",
        max_age=SECONDS_TO_SHOW_THEM,
        path=page,
        httponly=True,
        samesite="lax",
    )
    return answer


def _ask_first(request: Request, game: Game) -> Response:
    page = get_templates(request).TemplateResponse(
        request, "look/teacher/before_winners.html"
    )
    page.set_cookie(
        KEEPS_COOKIES,
        "yes",
        path=f"{address(game)}/winners",
        httponly=True,
        samesite="lax",
    )
    return page


def _show_winners(request: Request, game: Game, db: Database) -> Response:
    steps = view_podium(game, class_standings(take_snapshot(db, game)).rows)
    return get_templates(request).TemplateResponse(
        request,
        "look/teacher/winners.html",
        {"game": game, "steps": steps, "podium": drawn(steps)},
    )
