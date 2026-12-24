from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from prosim.config.schema import get_default_config
from web.config import get_settings
from web.database.session import init_db
from web.forms import TooMuchSent
from web.games.problems import LinkProblem
from web.private_pages import (
    PRIVATE_AREAS,
    Site,
    refuse_link,
    show_link_problem,
    show_server_problem,
    show_too_much,
)
from web.routes import front, help, plan, plant, rules, teacher, theme
from web.theme import DEFAULT_THEME, THEME_COOKIE_NAME, VALID_THEMES

FOLDER = Path(__file__).parent


class ThemeMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        chosen = request.cookies.get(THEME_COOKIE_NAME, DEFAULT_THEME)
        request.state.theme = chosen if chosen in VALID_THEMES else DEFAULT_THEME
        return await call_next(request)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


def health_check() -> dict[str, str]:
    return {"status": "healthy", "app": "prosim"}


def create_app() -> FastAPI:
    config = get_settings()
    app = Site(
        title=config.app_name,
        version=config.app_version,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.add_middleware(ThemeMiddleware)
    app.add_exception_handler(LinkProblem, show_link_problem)
    app.add_exception_handler(TooMuchSent, show_too_much)
    app.add_exception_handler(Exception, show_server_problem)
    app.mount("/static", StaticFiles(directory=FOLDER / "static"), name="static")

    templates = Jinja2Templates(directory=FOLDER / "templates")
    game_rules = get_default_config()
    templates.env.globals["rules"] = game_rules
    templates.env.globals["limits"] = game_rules.simulation
    app.state.templates = templates

    for routes in (front, teacher, rules, plant, plan, help, theme):
        app.include_router(routes.router)
    app.get("/health")(health_check)
    for area in PRIVATE_AREAS:
        app.mount(area, refuse_link)
    return app


app = create_app()
