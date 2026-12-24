from fastapi import Request
from fastapi.responses import Response
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from web.dependencies import get_templates
from web.games.problems import LinkProblem

PRIVATE_AREAS = ("/s", "/t")
PRIVATE_HEADERS = {
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex",
}


class KeepPrivate:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not _is_private(scope["path"]):
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(PRIVATE_HEADERS)
            await send(message)

        await self.app(scope, receive, send_with_headers)


def _is_private(path: str) -> bool:
    return any(path == area or path.startswith(f"{area}/") for area in PRIVATE_AREAS)


async def refuse_link(scope: Scope, receive: Receive, send: Send) -> None:
    raise LinkProblem


def show_link_problem(request: Request, _problem: Exception) -> Response:
    return get_templates(request).TemplateResponse(
        request, "look/no_such_link.html", status_code=404
    )
