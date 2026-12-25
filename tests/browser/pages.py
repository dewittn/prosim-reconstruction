import time
from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import patch

from playwright.sync_api import Page, Request, Route, expect
from sqlalchemy.orm import Session

from tests.rounds import a_class, play_weeks, send_all
from web.database.session import get_db_context
from web.games.links import find_class

A_LOOK = 4100
SECONDS_TO_LOOK = 5
HIDE = (
    "Object.defineProperty(document, 'visibilityState',"
    " {{value: '{}', configurable: true}})"
)
OUT_OF_SIGHT = """() => [...document.querySelectorAll('.hud *, .win, .win *')]
  .filter(each => !each.closest('.scroll, .vh, svg, .finish > canvas'))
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


def open_page(
    open_browser, address: str, has_touch: bool = False, **sizes: int
) -> Page:
    page = open_browser(has_touch=has_touch).new_page()
    if sizes:
        page.set_viewport_size(sizes)
    page.clock.install()
    page.goto(address)
    return page


def wait_for_script(page: Page) -> None:
    expect(page.locator("html.listening")).to_be_attached()


def use_classic(page: Page) -> None:
    page.get_by_role("button", name="Classic").click()
    expect(page.get_by_label("Quality Planning")).to_be_visible()


def only_presses(route: Route) -> None:
    if route.request.method == "POST":
        route.continue_()
    else:
        route.abort()


def is_a_look(request: Request) -> bool:
    is_asked_for = request.redirected_from is None and request.method == "GET"
    return request.resource_type == "fetch" and is_asked_for


def let_it_look(page: Page) -> None:
    begun: list[Request] = []

    def note(request: Request) -> None:
        if is_a_look(request):
            begun.append(request)

    page.on("request", note)
    give_up = time.monotonic() + SECONDS_TO_LOOK
    for look in range(2):
        while len(begun) <= look:
            assert time.monotonic() < give_up, "The page never looked"
            page.clock.run_for(A_LOOK)
            for _ in range(25):
                if len(begun) <= look:
                    page.wait_for_timeout(10)
        begun[look].response()
    page.remove_listener("request", note)
