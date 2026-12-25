from fastapi import APIRouter
from fastapi.responses import RedirectResponse, Response

router = APIRouter()

ANY_METHOD = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"]


@router.api_route("/new", methods=ANY_METHOD)
@router.api_route("/help", methods=ANY_METHOD)
@router.api_route("/theme", methods=ANY_METHOD)
@router.api_route("/game", methods=ANY_METHOD)
@router.api_route("/game/{rest:path}", methods=ANY_METHOD)
@router.api_route("/teacher", methods=ANY_METHOD)
@router.api_route("/teacher/{rest:path}", methods=ANY_METHOD)
def go_to_the_front_page() -> Response:
    return RedirectResponse("/", status_code=303)
