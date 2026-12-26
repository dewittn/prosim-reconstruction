import re

import pytest
from playwright.sync_api import Page, expect

import web.routes.plan
from tests.browser.floors import (
    change,
    let_time_pass,
    new_plant,
    open_floor,
    pick,
    says,
    type_in,
)
from tests.browser.pages import OUT_OF_SIGHT, let_it_look, open_page, wait_for_script
from tests.rounds import plan_of
from tests.site import words
from web.games.models import NamesShown
from web.games.rules import choose_names_shown
from web.games.sending import send_plan

SIZES = [(1440, 900), (768, 1024), (375, 812)]
TABS = {"reports/2": "report", "standings": "standings"}


def open_tab(open_browser, key: str, tab: str, **sizes: int) -> Page:
    page = open_page(open_browser, f"/s/{key}/{tab}", **sizes)
    wait_for_script(page)
    return page


def test_costs_flip_between_the_week_and_since_week_1(open_browser) -> None:
    key = new_plant(2, weeks=2)
    page = open_tab(open_browser, key, "reports/3")
    week, so_far = (page.locator(f'[data-costs="{key}"]') for key in ["week", "so-far"])
    expect(week).to_be_visible()
    expect(so_far).to_be_hidden()
    page.get_by_role("button", name="Since week 1").click()
    expect(so_far).to_be_visible()
    expect(week).to_be_hidden()
    change(key, lambda db, plant: send_plan(db, plant, 4, plan_of(plant, 4)))
    let_it_look(page)
    expect(page.locator(".due-sign")).to_contain_text("Your plan is in")
    expect(so_far).to_be_visible()
    expect(week).to_be_hidden()


def test_the_report_looks_back_and_opens_a_workers_file(open_browser) -> None:
    page = open_tab(open_browser, new_plant(1, weeks=2), "reports/3")
    page.get_by_label("Look back at week").select_option("2")
    expect(page.locator("#measures")).to_contain_text("Week 2")
    page.get_by_role("link", name="3 Rosa").click()
    expect(page.locator(".file h2")).to_have_text("Rosa")
    wait_for_script(page)
    assert "worker" not in page.url


@pytest.mark.parametrize("worker", ["0", "99", "lots", "-1"])
def test_an_unknown_worker_in_the_address_is_left_alone(open_browser, worker) -> None:
    key = new_plant()
    page = open_page(open_browser, f"/s/{key}?worker={worker}")
    wait_for_script(page)
    expect(page.locator(".file h2")).to_contain_text("Truck")


def test_the_switch_goes_both_ways_on_every_tab(open_browser) -> None:
    key = new_plant(1, weeks=1)
    page = open_floor(open_browser, key)
    page.get_by_role("button", name="Classic").click()
    expect(page.locator(".sheet")).to_be_visible()
    page.get_by_role("button", name="Floor").click()
    expect(page.locator(".plant")).to_be_visible()
    for tab, name in TABS.items():
        page.goto(f"/s/{key}/{tab}")
        for view, there in [("Classic", ".s-head"), ("Floor", ".hud")]:
            wait_for_script(page)
            page.get_by_role("button", name=view).click()
            expect(page.locator(there)).to_be_visible()
            assert page.url.endswith(tab), name


PLAYS_AGAIN = """card => [card, card.querySelector('b')].flatMap(each => {
  each.style.animation = 'none';
  each.getAnimations();
  each.style.animation = '';
  return each.getAnimations().map(({ animationName }) => animationName);
})"""


TOO_WIDE = """[...document.querySelectorAll('.book .scroll')]
  .filter(each => each.checkVisibility() && each.scrollWidth > each.clientWidth)
  .map(each => [each.ariaLabel, each.scrollWidth - each.clientWidth])"""


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("tab", ["reports/1", "reports/4", "standings"])
def test_the_pages_fit_the_screen(open_browser, size, tab) -> None:
    key = new_plant(3, weeks=3)
    page = open_tab(open_browser, key, tab, width=size[0], height=size[1])
    for language in ["en", "es"]:
        change(key, lambda _, plant, to=language: setattr(plant, "language", to))
        page.reload()
        expect(page.locator(f"html[lang={language}]")).to_be_attached()
        assert page.evaluate(OUT_OF_SIGHT) == []
        assert page.evaluate("document.documentElement.scrollWidth") <= size[0]
        assert page.evaluate(TOO_WIDE) == [], language


def test_a_class_of_25_fits_and_shows_everyone_when_asked(open_browser) -> None:
    key = new_plant(25, weeks=1)
    page = open_tab(open_browser, key, "standings", width=375, height=812)
    rows = page.locator("#standings tbody tr[data-key^=place]")
    few = rows.count()
    assert few < 12
    expect(page.locator(".skip").first).to_contain_text("more compan")
    page.get_by_role("link", name="Show all 25 companies").click()
    expect(rows).to_have_count(25)
    expect(page.locator(".skip")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth") <= 375


def facts(page: Page, ours: str) -> list[list[str]]:
    rows = page.locator(f"{ours} tbody tr[data-key^=place]")
    return [
        [
            words(cell)
            for cell in row.locator("td, th").evaluate_all(
                "each => each.filter(e => !e.matches('.lane')).map(e => e.innerHTML)"
            )
        ]
        for row in rows.all()
    ]


@pytest.mark.parametrize("students", [3, 25])
@pytest.mark.parametrize("names", list(NamesShown))
def test_both_standings_tell_the_same(open_browser, students, names) -> None:
    key = new_plant(students, weeks=2)
    change(key, lambda db, plant: choose_names_shown(db, plant.game, names))
    page = open_tab(open_browser, key, "standings?show=all")
    game = facts(page, "#standings")
    numbers = page.locator("#numbers table").inner_text()
    chart = page.locator("#chart").get_attribute("data-chart")
    page.goto(f"/s/{key}/standings?show=all&view=classic")
    assert game == facts(page, "#standings") and len(game) > 0
    assert page.locator("#chart").get_attribute("data-chart") == chart
    assert words(page.locator("#numbers table").inner_text()) == words(numbers)


def test_the_printed_page_is_dark_on_white_and_whole(open_browser) -> None:
    page = open_tab(open_browser, new_plant(1, weeks=3), "reports/4")
    page.emulate_media(media="print")
    expect(page.locator(".hud")).to_be_hidden()
    expect(page.locator(".world")).to_be_hidden()
    colours = page.evaluate(
        """() => [...document.querySelectorAll('.book :is(td, th, h2, h3, p)')]
          .filter(each => each.checkVisibility())
          .map(each => getComputedStyle(each).color)"""
    )
    assert len(colours) > 200
    dark = [max(map(int, re.findall(r"\d+", each)[:3])) for each in colours]
    assert max(dark) < 100, set(colours)
    filled = page.evaluate(
        """() => [...document.querySelectorAll('.book, .book *, body')]
          .filter(each => each.checkVisibility() && !each.matches('.chip'))
          .map(each => getComputedStyle(each).backgroundColor)
          .filter(each => each !== 'rgba(0, 0, 0, 0)' && each !== 'rgb(255, 255, 255)')"""
    )
    assert filled == []
    expect(page.get_by_text("Company 1, week 4")).to_be_visible()
    news = page.locator("#happened li")
    assert news.count() > 3
    for each in news.all():
        box = each.locator("p").bounding_box()
        assert box and box["width"] > 400
    printed = page.pdf(format="Letter")
    assert len(re.findall(rb"/Type /Page\b", printed)) <= 3


def test_sending_shows_the_card_only_once_it_is_sent(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    page.get_by_role("button", name="Send week 2 plan").click()
    card = page.locator(".timecard.just-sent")
    expect(card).to_contain_text("Week 2 plan")
    expect(card).to_be_in_viewport()
    assert card.evaluate(PLAYS_AGAIN) == ["punch", "stamp"]
    wait_for_script(page)
    assert "sent" not in page.url
    page.reload()
    expect(page.locator(".timecard")).to_be_visible()
    expect(card).to_have_count(0)


@pytest.mark.parametrize("how", ["no answer", "refused", "site trouble"])
def test_a_plan_that_did_not_arrive_is_never_shown_as_sent(
    open_browser, monkeypatch, trouble, how
) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Rosa")
    type_in(page, "Hours", "7" if how == "refused" else "45")
    if how != "refused":
        let_time_pass(page)
        says(page, "Saved.")
    if how == "no answer":
        page.route("**/plan", lambda route: route.abort())
    if how == "site trouble":
        monkeypatch.setattr(web.routes.plan, "send_plan", None)
    page.get_by_role("button", name="Send week 2 plan").click()
    if how == "refused":
        expect(page.locator(".notices")).to_contain_text("needs a change")
    else:
        told = {"no answer": "Not saved yet.", "site trouble": "may not be sent yet"}
        says(page, told[how])
    expect(page.locator(".timecard, .just-sent")).to_have_count(0)
    expect(page.get_by_role("button", name="Send week 2 plan")).to_be_visible()
    page.close()
    trouble.clear()


def test_an_old_sent_address_never_claims_a_plan_was_sent(open_browser) -> None:
    key = new_plant()
    page = open_page(open_browser, f"/s/{key}?sent=1")
    wait_for_script(page)
    expect(page.locator(".timecard")).to_have_count(0)


def test_nothing_is_animated_when_motion_is_reduced(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    page.emulate_media(reduced_motion="reduce")
    page.get_by_role("button", name="Send week 2 plan").click()
    expect(page.locator(".just-sent")).to_be_visible()
    moving = "[...document.getAnimations()].map(each => each.animationName)"
    assert page.evaluate(moving) == []
