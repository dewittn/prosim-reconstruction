from playwright.sync_api import Page, Response

from tests.rounds import a_class, play_weeks, send_all
from web.database.session import get_db_context
from web.games.links import find_class

A_LOOK = 4100
OUT_OF_SIGHT = """() => [...document.querySelectorAll('.hud *, .win, .win *')]
  .filter(each => !each.closest('.scroll, .vh, svg'))
  .filter(each => each.getBoundingClientRect().right > innerWidth)
  .map(each => each.outerHTML.slice(0, 80))"""


def new_game(students: int, weeks: int = 0) -> str:
    with get_db_context() as db:
        game = a_class(db, students)
        play_weeks(db, game, weeks)
        return game.teacher_key


def send(key: str, but: tuple[int, ...] = ()) -> None:
    with get_db_context() as db:
        send_all(db, find_class(db, key), but)


def open_page(open_browser, address: str, **sizes: int) -> Page:
    page = open_browser().new_page()
    if sizes:
        page.set_viewport_size(sizes)
    page.clock.install()
    page.goto(address)
    return page


def is_a_look(answer: Response) -> bool:
    return answer.request.resource_type == "fetch" and answer.request.method == "GET"


def let_it_look(page: Page) -> None:
    with page.expect_response(is_a_look):
        page.clock.run_for(A_LOOK)
