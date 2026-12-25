from playwright.sync_api import Page, expect

from tests.browser.pages import OUT_OF_SIGHT, open_page, wait_for_script

RINGED = """() => [...document.querySelectorAll('main *')]
  .filter(each => getComputedStyle(each).animationName === 'beckon'
    || getComputedStyle(each).outlineColor === 'rgb(255, 193, 59)')
  .filter(each => getComputedStyle(each).outlineStyle === 'solid')
  .map(each => each.id || each.dataset.room || each.dataset.machine
    || each.dataset.check || each.className)"""


def new_game(open_browser, **options) -> Page:
    page = open_page(open_browser, "/solo/new", **options)
    page.get_by_label("Company name").fill("Harbor Works")
    page.get_by_role("button", name="Start the game").click()
    page.get_by_role("button", name="Show me around").click()
    wait_for_script(page)
    return page


def lou_says(page: Page, text: str) -> None:
    expect(page.locator("[data-says]")).to_contain_text(text)


def press(page: Page, name: str) -> None:
    page.locator(".lou").get_by_role("button", name=name).click()


def fits(page: Page) -> None:
    assert page.evaluate(OUT_OF_SIGHT) == []


def scrolled(page: Page) -> None:
    before = None
    while (now := page.evaluate("scrollY")) != before:
        before = now
        page.wait_for_timeout(100)
