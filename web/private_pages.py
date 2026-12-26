from fastapi import FastAPI, Request
from fastapi.responses import Response
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from web.database.session import WrongTables, check_tables, get_engine
from web.dependencies import get_templates
from web.games.problems import LinkProblem
from web.saying import Page, speaking
from web.translations import UnreadableLanguage, languages
from web.visitors import (
    DECIDES_THE_LANGUAGE,
    language_of_open_page,
    language_of_visitor,
)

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
        if scope["type"] != "http":
            await super().__call__(scope, receive, send)
            return
        visit = HTTPConnection(scope)
        settled, asked_for = language_of_visitor(visit), language_of_open_page(visit)
        with speaking(settled, asked_for) as page:
            await super().__call__(scope, receive, tell_caches(send, page))

    def build_middleware_stack(self) -> ASGIApp:
        return keep_private(super().build_middleware_stack())


def tell_caches(send: Send, page: Page) -> Send:
    async def send_with_vary(message: Message) -> None:
        is_start = message["type"] == "http.response.start"
        if is_start and page.depends_on_the_visitor:
            MutableHeaders(scope=message).add_vary_header(DECIDES_THE_LANGUAGE)
        await send(message)

    return send_with_vary


def _problem_with_file() -> str | None:
    try:
        languages()
        check_tables(get_engine())
    except (UnreadableLanguage, WrongTables) as problem:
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
