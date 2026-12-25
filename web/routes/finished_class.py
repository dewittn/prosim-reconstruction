from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response

from web.dependencies import Database
from web.forms import whole_number
from web.games.snapshot import take_snapshot
from web.results_file import offered_as, results_file
from web.results_view import view_results
from web.routes.teacher import OwnClass, address, show

router = APIRouter()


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
