from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from prosim.config.schema import get_default_config
from web.config import get_settings
from web.database.session import init_db
from web.forms import TooMuchSent
from web.games.problems import LinkProblem, WalkthroughOver
from web.private_pages import (
    PRIVATE_AREAS,
    Site,
    refuse_link,
    show_link_problem,
    show_server_problem,
    show_too_much,
)
from web.routes import (
    ending,
    finished_class,
    floor,
    front,
    languages,
    old_addresses,
    plan,
    plant,
    rulebook,
    rules,
    teacher,
    week_one,
)
from web.saying import CALLS_FOR_TEMPLATES
from web.when import weekdays
from web.wording import capitalised, in_words, listed, one_after_another

FOLDER = Path(__file__).parent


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
    app.add_exception_handler(LinkProblem, show_link_problem)
    app.add_exception_handler(WalkthroughOver, week_one.leave_week_1)
    app.add_exception_handler(TooMuchSent, show_too_much)
    app.add_exception_handler(Exception, show_server_problem)
    app.mount("/static", StaticFiles(directory=FOLDER / "static"), name="static")

    templates = Jinja2Templates(directory=FOLDER / "templates")
    game_rules = get_default_config()
    templates.env.globals["rules"] = game_rules
    templates.env.globals["limits"] = game_rules.simulation
    templates.env.globals.update(CALLS_FOR_TEMPLATES)
    for call in (capitalised, in_words, listed, one_after_another):
        templates.env.globals[call.__name__] = call
    templates.env.globals["weekdays"] = weekdays
    app.state.templates = templates

    for routes in (
        front,
        rulebook,
        teacher,
        finished_class,
        rules,
        plant,
        plan,
        ending,
        floor,
        week_one,
        languages,
        old_addresses,
    ):
        app.include_router(routes.router)
    app.get("/health")(health_check)
    for area in PRIVATE_AREAS:
        app.mount(area, refuse_link)
    return app


app = create_app()
