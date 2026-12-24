from fastapi import APIRouter, Request
from fastapi.responses import Response

from prosim.config.defaults import FIRST_HIREABLE_WORKER, WORKERS
from web.dependencies import get_templates

router = APIRouter()


@router.api_route("/rules", methods=["GET", "HEAD"])
def rules_of_the_game(request: Request) -> Response:
    return get_templates(request).TemplateResponse(
        request,
        "look/rulebook.html",
        {"first_new_worker": FIRST_HIREABLE_WORKER, "last_worker": max(WORKERS)},
    )
