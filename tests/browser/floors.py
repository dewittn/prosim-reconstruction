import re
from collections.abc import Callable

from playwright.sync_api import Locator, Page

from tests.browser.pages import (
    in_one_step,
    open_page,
    wait_for_script,
)
from tests.rounds import a_class, play_weeks
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import Plant, View
from web.games.sending import save_work


def new_plant(students: int = 2, weeks: int = 0) -> str:
    with get_db_context() as db:
        game = a_class(db, students, View.FLOOR)
        play_weeks(db, game, weeks)
        return game.plants[0].key


def change(key: str, act: Callable) -> None:
    with get_db_context() as db, in_one_step(db):
        act(db, find_plant(db, key))


def open_floor(open_browser, key: str, **sizes: int) -> Page:
    page = open_page(open_browser, f"/s/{key}", **sizes)
    wait_for_script(page)
    return page


def station(page: Page, place: str) -> Locator:
    return page.get_by_role("button", name=re.compile(rf", {place},"))


def pick(page: Page, what: str) -> None:
    page.locator(".scene").get_by_role("button", name=what).click()


def let_time_pass(page: Page, milliseconds: int = 300) -> None:
    page.clock.run_for(milliseconds)


def gaps(db, plant: Plant) -> None:
    typed = typed_plan(
        plant.game.week,
        m2_operator="12",
        m3_operator="40",
        m4_hours="0",
        m5_operator="6",
        m7_training="1",
        m8_operator="0",
    )
    save_work(db, plant, plant.game.week, typed)
