import re
import time
from collections.abc import Callable

from playwright.sync_api import Locator, Page, expect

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


def new_plant(students: int = 2, weeks: int = 0, is_watched: bool = True) -> str:
    with get_db_context() as db:
        game = a_class(db, students, View.FLOOR)
        play_weeks(db, game, weeks)
        for plant in game.plants if is_watched else []:
            plant.watched_week = game.week - 1
        db.commit()
        return game.plants[0].key


def change(key: str, act: Callable) -> None:
    with get_db_context() as db, in_one_step(db):
        act(db, find_plant(db, key))


def open_floor(open_browser, key: str, has_touch: bool = False, **sizes: int) -> Page:
    page = open_page(open_browser, f"/s/{key}", has_touch, **sizes)
    wait_for_script(page)
    return page


def station(page: Page, place: str) -> Locator:
    return page.get_by_role("button", name=re.compile(rf", {place},"))


def pick(page: Page, what: str) -> None:
    page.locator(".scene").get_by_role("button", name=what).click()


def saved_work(key: str) -> dict[str, str]:
    with get_db_context() as db:
        return next((dict(plan.work) for plan in find_plant(db, key).plans), {})


def wait_until(is_so: Callable[[], bool], what: str) -> None:
    give_up = time.monotonic() + 5
    while not is_so():
        assert time.monotonic() < give_up, what
        time.sleep(0.02)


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


def file_on(key: str, worker: int) -> tuple[int | None, str]:
    with get_db_context() as db:
        files = find_plant(db, key).worker_files
        return next(
            ((each.estimate, each.note) for each in files if each.worker == worker),
            (None, ""),
        )


def says(page: Page, text: str) -> None:
    expect(page.locator("[data-save-state]")).to_contain_text(text)


def forecast_says(page: Page, text: str) -> None:
    expect(page.locator("[data-forecast]")).to_contain_text(text)


def type_in(page: Page, label: str, text: str) -> None:
    box = page.get_by_label(label, exact=True)
    box.fill(text)
    box.blur()
