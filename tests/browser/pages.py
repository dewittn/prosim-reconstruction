from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import patch

from playwright.sync_api import Page, Response, Route
from sqlalchemy.orm import Session

from tests.rounds import a_class, play_weeks, send_all
from web.database.session import get_db_context
from web.games.links import find_class

A_LOOK = 4100
HIDE = (
    "Object.defineProperty(document, 'visibilityState',"
    " {{value: '{}', configurable: true}})"
)
OUT_OF_SIGHT = """() => [...document.querySelectorAll('.hud *, .win, .win *')]
  .filter(each => !each.closest('.scroll, .vh, svg'))
  .filter(each => each.getBoundingClientRect().right > innerWidth)
  .map(each => each.outerHTML.slice(0, 80))"""


@contextmanager
def in_one_step(db: Session) -> Iterator[None]:
    with patch.object(db, "commit", db.flush):
        yield
    db.commit()


def new_game(students: int, weeks: int = 0) -> str:
    with get_db_context() as db:
        game = a_class(db, students)
        play_weeks(db, game, weeks)
        return game.teacher_key


def send(key: str, but: tuple[int, ...] = ()) -> None:
    with get_db_context() as db, in_one_step(db):
        send_all(db, find_class(db, key), but)


def open_page(open_browser, address: str, **sizes: int) -> Page:
    page = open_browser().new_page()
    if sizes:
        page.set_viewport_size(sizes)
    page.clock.install()
    page.goto(address)
    return page


def only_presses(route: Route) -> None:
    if route.request.method == "POST":
        route.continue_()
    else:
        route.abort()


def is_a_look(answer: Response) -> bool:
    return answer.request.resource_type == "fetch" and answer.request.method == "GET"


def let_it_look(page: Page) -> None:
    with page.expect_response(is_a_look):
        page.clock.run_for(A_LOOK)
