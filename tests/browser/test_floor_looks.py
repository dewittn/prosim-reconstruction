import pytest
from playwright.sync_api import Browser, expect

from tests.browser.floors import (
    change,
    gaps,
    let_time_pass,
    new_plant,
    open_floor,
    pick,
    station,
)
from tests.browser.pages import (
    wait_for_script,
)
from tests.rounds import keep_file, plan_of
from tests.site import typed_plan
from web.games.models import Plant
from web.games.sending import save_work, send_plan

SEND = "Send week 2 plan"
OUT_OF_PLACE = """() => {
  const seen = each => each.getClientRects().length && !each.closest('.vh');
  const all = query => [...document.querySelectorAll(query)].filter(seen);
  const wide = each => each.scrollWidth > each.clientWidth + 1;
  const past = each => {
    const { left, right } = each.getBoundingClientRect();
    return left < -0.5 || right > innerWidth + 0.5;
  };
  const cutOff = [
    ...all('html, .hud *, .notices *, .file *, .dock *, .roof *')
      .filter(each => !each.matches('.win, input, select, option, optgroup'))
      .filter(each => getComputedStyle(each).display !== 'inline')
      .filter(wide),
    ...all('.hud *, .notices *, .file *, .dock *, .roof *').filter(past),
  ];
  const overlong = all('.cell').filter(cell =>
    cell.querySelector('.sign').getBoundingClientRect().right >
      cell.getBoundingClientRect().right + 2);
  const { width } = document.querySelector('[data-scene]').getBoundingClientRect();
  const blurred = Number.isInteger(width / 384) ? [] : ['scale ' + width / 384];
  return [...cutOff, ...overlong].map(each => each.outerHTML.slice(0, 400))
    .concat(blurred);
}"""


def name_it_long(db, plant: Plant) -> None:
    plant.company_name = "W" * 40
    plant.student_name = "Maximiliana " * 5
    for worker in range(1, 10):
        keep_file(db, plant, worker, estimate="200", note="W" * 60)


def make_mistakes(db, plant: Plant) -> None:
    wrong = {f"m{machine}_hours": "bad" for machine in range(1, 10)}
    week = plant.game.week
    typed = typed_plan(week, quality_budget="lots", raw_materials_regular="1e12")
    save_work(db, plant, week, {**typed, "part_orders_x": "?", **wrong})


def send_it(db, plant: Plant) -> None:
    send_plan(db, plant, 8, plan_of(plant, 8))


@pytest.mark.parametrize("width", [375, 768, 1200, 1440])
def test_nothing_on_the_floor_is_cut_off(open_browser, trouble, width) -> None:
    key = new_plant(students=5, weeks=6)
    change(key, name_it_long)
    page = open_floor(open_browser, key, width=width, height=900)
    page.emulate_media(reduced_motion="reduce")
    for make in [None, gaps, make_mistakes, send_it]:
        if make:
            change(key, make)
            page.goto(f"/s/{key}?check=1")
            wait_for_script(page)
        for button in page.locator(".scene button").all():
            button.dispatch_event("click")
            assert page.evaluate(OUT_OF_PLACE) == [], button.inner_text()
        pick(page, "Gate")
        page.get_by_role("button", name="Your crew").click()
        assert page.evaluate(OUT_OF_PLACE) == []
        page.get_by_role("button", name="At the gate").click()
        page.locator(".pool button").first.click()
        assert page.evaluate(OUT_OF_PLACE) == []
    trouble.clear()


def speak_spanish(db, plant: Plant) -> None:
    plant.language = "es"


@pytest.mark.parametrize("weeks", [4, 6])
@pytest.mark.parametrize("width", [375, 1440])
def test_the_spanish_signs_and_buttons_fit(open_browser, trouble, width, weeks) -> None:
    key = new_plant(weeks=weeks)
    change(key, speak_spanish)
    page = open_floor(open_browser, key, width=width, height=900)
    to_make = "faltan" if weeks == 6 else "por hacer"
    expect(page.locator("[data-loads]")).to_contain_text(to_make)
    expect(page.locator('.cell[data-room="store"]')).to_contain_text("Almacén")
    assert page.evaluate(OUT_OF_PLACE) == []
    change(key, gaps)
    page.goto(f"/s/{key}?check=1")
    wait_for_script(page)
    assert page.evaluate(OUT_OF_PLACE) == []
    change(key, make_mistakes)
    with (
        page.expect_response(lambda answer: answer.status == 422),
        page.expect_console_message(lambda told: "422" in told.text),
    ):
        page.goto(f"/s/{key}?check=1")
    wait_for_script(page)
    assert page.evaluate(OUT_OF_PLACE) == []
    assert len(trouble) == 2 and all("422" in each for each in trouble)
    trouble.clear()


def test_the_floor_works_from_the_keyboard(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    station(page, "parts machine 3").focus()
    page.keyboard.press("Enter")
    expect(page.locator(".file h2")).to_have_text("Rosa")
    expect(station(page, "parts machine 3")).to_be_focused()
    expect(station(page, "parts machine 3")).to_have_attribute("aria-pressed", "true")
    second = page.get_by_role("group", name="Makes").get_by_role("button").nth(1)
    second.focus()
    page.keyboard.press("Enter")
    expect(second).to_have_attribute("aria-pressed", "true")
    expect(second).to_be_focused()
    page.get_by_role("button", name="Gate").focus()
    page.keyboard.press("Space")
    page.get_by_role("button", name="Your crew").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("button", name="Your crew")).to_be_focused()
    page.get_by_role("button", name="At the gate").click()
    page.get_by_role("button", name="10 Otis").focus()
    page.keyboard.press("Enter")
    expect(page.locator(".file")).to_be_focused()


def test_nothing_moves_when_motion_is_reduced(open_browser) -> None:
    page = open_floor(open_browser, new_plant())
    picture = "document.querySelector('[data-world]').toDataURL()"
    page.evaluate("document.fonts.ready")
    first = page.evaluate(picture)
    let_time_pass(page, 2000)
    assert page.evaluate(picture) != first
    page.emulate_media(reduced_motion="reduce")
    still = page.evaluate(picture)
    let_time_pass(page, 2000)
    assert page.evaluate(picture) == still
    moving = "[...document.getAnimations()].map(each => each.animationName)"
    assert page.evaluate(moving) == []


def test_without_scripts_the_plant_opens_as_classic(chromium: Browser, site) -> None:
    key = new_plant()
    context = chromium.new_context(base_url=site, java_script_enabled=False)
    page = context.new_page()
    page.goto(f"/s/{key}")
    page.wait_for_url("**?view=classic")
    line = page.locator("noscript p")
    expect(line).to_be_visible()
    assert "The factory view needs JavaScript" in line.inner_text()
    expect(page.get_by_role("button", name="Floor")).to_have_count(0)
    page.get_by_label("Quality Planning").fill("7x")
    page.get_by_role("button", name=SEND).click()
    page.wait_for_url("**?check=1&view=classic")
    expect(page.locator("#mistakes")).to_be_visible()
    page.get_by_label("Quality Planning").fill("700")
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_text("Your week 2 plan is in.")).to_be_visible()
    context.close()
