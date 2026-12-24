import re
from io import BytesIO

import pytest
from playwright.sync_api import expect
from pypdf import PdfReader

from tests.browser.pages import open_page
from tests.browser.test_plan import new_plant, replace_budget, wait_for_budget
from tests.site import words

PAST_THE_EDGE = """() => [...document.querySelectorAll('html, main *')]
  .filter(each => !each.closest('.logo'))
  .filter(each => each.getBoundingClientRect().right > innerWidth + 0.5
    || each.matches('html, .in, p, th, td') && each.scrollWidth > each.clientWidth + 1)
  .map(each => each.outerHTML.slice(0, 90))"""

LINES = """cell => {
  const text = document.createRange();
  text.selectNodeContents(cell);
  return new Set([...text.getClientRects()].map(each => each.top)).size;
}"""


@pytest.mark.parametrize("width", [375, 768, 1440])
def test_the_rules_fit_and_every_section_can_be_reached(open_browser, width) -> None:
    page = open_page(open_browser, "/", width=width, height=900)
    page.evaluate("() => document.fonts.ready")
    assert page.evaluate(PAST_THE_EDGE) == []
    page.get_by_role("link", name="Read the rules").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Rules of the game")
    page.evaluate("() => document.fonts.ready")
    assert page.evaluate(PAST_THE_EDGE) == []
    for price in page.locator("#costs tr td:nth-child(n + 3)").all():
        assert price.evaluate(LINES) == 1
    links = page.get_by_role("navigation", name="On this page").get_by_role("link")
    for link in links.all():
        link.click()
        section = page.get_by_role("heading", level=2, name=link.inner_text())
        expect(section).to_be_in_viewport()


def test_the_rules_print_whole_and_black_on_white(open_browser) -> None:
    page = open_page(open_browser, "/rules", width=375, height=900)
    pdf = PdfReader(BytesIO(page.pdf(format="Letter")))
    printed = "".join(sheet.extract_text() for sheet in pdf.pages)
    page.locator("nav").evaluate("nav => nav.remove()")
    shown = words(page.locator(".rulebook").inner_html())
    without_numbers = re.sub(r"(?<=[.])\s*[123][.]\s*(?=[A-Z])", "", printed)
    assert "".join(without_numbers.split()) == "".join(shown.split())

    page.emulate_media(media="print")
    for part in page.locator(".win, .bar, .rulebook p, .table th").all():
        expect(part).to_have_css("color", "rgb(0, 0, 0)")
        expect(part).to_have_css("background-color", "rgba(0, 0, 0, 0)")
        expect(part).to_have_css("background-image", "none")


def test_reading_the_rules_loses_nothing_that_was_typed(open_browser) -> None:
    key = new_plant()
    page = open_page(open_browser, f"/s/{key}")
    replace_budget(page, "733")
    with page.context.expect_page() as opened:
        page.get_by_role("link", name="Rules of the game").click()
    rules = opened.value
    expect(rules.get_by_role("heading", level=1)).to_have_text("Rules of the game")
    expect(page.get_by_label("Quality Planning")).to_have_value("733")
    assert page.url.endswith(f"/s/{key}")
    page.reload()
    wait_for_budget(key, "733")
    expect(page.get_by_label("Quality Planning")).to_have_value("733")
