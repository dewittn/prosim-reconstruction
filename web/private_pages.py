from fastapi import FastAPI, Request
from fastapi.responses import Response
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from web.database.session import WrongTables, check_tables, get_engine
from web.dependencies import get_templates
from web.games.problems import LinkProblem

PRIVATE_AREAS = ("/s", "/t")
PRIVATE_HEADERS = {
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex",
}


class Site(FastAPI):
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan" and (problem := _problem_with_file()):
            await receive()
            await send({"type": "lifespan.startup.failed", "message": problem})
            return
        await super().__call__(scope, receive, send)

    def build_middleware_stack(self) -> ASGIApp:
        return keep_private(super().build_middleware_stack())


def _problem_with_file() -> str | None:
    try:
        check_tables(get_engine())
    except WrongTables as problem:
        return str(problem)
    return None


def keep_private(app: ASGIApp) -> ASGIApp:
    async def answer(scope: Scope, receive: Receive, send: Send) -> None:
        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(PRIVATE_HEADERS)
            await send(message)

        is_private = scope["type"] == "http" and _is_private(scope["path"])
        await app(scope, receive, send_with_headers if is_private else send)

    return answer


def _is_private(path: str) -> bool:
    return any(path == area or path.startswith(f"{area}/") for area in PRIVATE_AREAS)


async def refuse_link(scope: Scope, receive: Receive, send: Send) -> None:
    raise LinkProblem


def show_link_problem(request: Request, _problem: Exception) -> Response:
    return get_templates(request).TemplateResponse(
        request, "look/no_such_link.html", status_code=404
    )


def show_too_much(request: Request, _problem: Exception) -> Response:
    return get_templates(request).TemplateResponse(
        request, "look/too_much.html", status_code=413
    )


def show_server_problem(request: Request, _problem: Exception) -> Response:
    return get_templates(request).TemplateResponse(
        request, "look/server_problem.html", status_code=500
    )
