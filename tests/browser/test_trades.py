import re

import pytest
from playwright.sync_api import Page, Route, expect

from tests.browser.floors import (
    change,
    gaps,
    let_time_pass,
    new_plant,
    open_floor,
    pick,
    saved_work,
    station,
    wait_until,
)
from tests.browser.hands import (
    Fingers,
    card,
    cell,
    drag,
    drag_from_the_gate,
    hold,
    middle_of,
    on,
    pick_up,
    sheet_of,
)
from tests.browser.pages import let_it_look, use_classic
from tests.rounds import keep_file, plan_of
from tests.site import typed_plan
from web.games.models import Plant
from web.games.sending import save_work, send_plan

WAYS = ["mouse", "touch", "keys"]
ON_A_PHONE = {"width": 375, "height": 812}


def tell(page: Page) -> str:
    return page.locator("[data-spoken]").inner_text()


def says_aloud(page: Page, words: str) -> None:
    expect(page.locator("[data-spoken]")).to_contain_text(words)


def nothing_is_held(page: Page) -> None:
    expect(page.locator(".held")).to_have_count(0)
    expect(page.locator("body.carrying")).to_have_count(0)


def in_the_plan(key: str, **wanted: str) -> None:
    def is_saved() -> bool:
        work = saved_work(key)
        return all(work.get(field) == value for field, value in wanted.items())

    wait_until(is_saved, f"Never saved: {wanted}")


def trade(page: Page, way: str, machine: int, place: int) -> None:
    if way == "mouse":
        drag(page, machine, place)
    elif way == "touch":
        Fingers(page).drag(on(page, machine), on(page, place))
    else:
        cell(page, machine).focus()
        page.keyboard.press("Enter")
        pick_up(page).focus()
        page.keyboard.press("Enter")
        expect(cell(page, machine)).to_be_focused()
        for key in ["ArrowDown", "ArrowRight", "Tab", "Shift+Tab"]:
            page.keyboard.press(key)
        expect(cell(page, place)).to_be_focused()
        page.keyboard.press("Enter")


@pytest.mark.parametrize("way", WAYS)
def test_two_workers_trade_places(open_browser, way) -> None:
    key = new_plant()
    typed = typed_plan(2, m3_training="1", m8_training="0", m3_hours="50")
    change(key, lambda db, plant: save_work(db, plant, 2, typed))
    page = open_floor(open_browser, key, has_touch=way == "touch")
    trade(page, way, 3, 8)
    nothing_is_held(page)
    expect(station(page, "assembly machine 4")).to_have_accessible_name(
        re.compile("^Rosa.*in training")
    )
    expect(station(page, "parts machine 3")).to_have_accessible_name(
        re.compile("^Earl.*for 50 hours")
    )
    expect(page.locator(".file h2")).to_have_text("Rosa")
    says_aloud(
        page, "Rosa is now on assembly machine 4. Earl is now on parts machine 3."
    )
    wanted = {
        **typed,
        "m3_operator": "8",
        "m8_operator": "3",
        "m3_training": "0",
        "m8_training": "1",
    }
    in_the_plan(key, **{field: wanted[field] for field in wanted if field[0] == "m"})
    use_classic(page)
    expect(page.get_by_label("Part machine 3 operator")).to_have_value("8")
    expect(page.get_by_label("Assembly machine 4 operator")).to_have_value("3")
    expect(page.get_by_label("Part machine 3 hours")).to_have_value("50")


@pytest.mark.parametrize("way", WAYS)
def test_a_new_face_takes_a_machine(open_browser, way) -> None:
    key = new_plant()
    sizes = ON_A_PHONE if way == "touch" else {}
    page = open_floor(open_browser, key, has_touch=way == "touch", **sizes)
    if way == "mouse":
        drag_from_the_gate(page, 26, 9)
    elif way == "touch":
        cell(page, "gate").tap()
        card(page, 26).tap()
        pick_up(page).tap()
        expect(page.locator(".held")).to_be_in_viewport()
        cell(page, 9).tap()
    else:
        cell(page, "gate").focus()
        page.keyboard.press("Enter")
        card(page, 26).focus()
        page.keyboard.press("Enter")
        pick_up(page).focus()
        page.keyboard.press("Enter")
        says_aloud(page, "June picked up from the gate. Choose a machine")
        says_aloud(page, "Hire June for $300. Walt is left off, $200.")
        for _ in range(8):
            page.keyboard.press("Tab")
        says_aloud(page, "Hire June for $300. Pim is left off, $200.")
        says_aloud(page, "Assembly machine 5 makes")
        page.keyboard.press("Enter")
        expect(cell(page, 9)).to_be_focused()
    nothing_is_held(page)
    says_aloud(page, "June is now on assembly machine 5. Pim is at the gate.")
    expect(page.locator(".fresh")).to_contain_text("Hired this week, $300")
    pick(page, "Gate")
    expect(card(page, 9)).to_contain_text("Left off this week, $200")
    in_the_plan(key, m9_operator="26")
    with_the_hands = saved_work(key)
    use_classic(page)
    box = page.get_by_label("Assembly machine 5 operator")
    expect(box).to_have_value("26")
    for number in ["9", "26"]:
        box.fill(number)
        box.blur()
        in_the_plan(key, m9_operator=number)
    assert saved_work(key) == with_the_hands


def test_a_trade_shows_what_it_changes_before_the_drop(open_browser) -> None:
    key = new_plant()
    change(key, lambda db, plant: keep_file(db, plant, 3, estimate="50"))
    page = open_floor(open_browser, key)
    held: list[Route] = []
    page.route("**/forecast", held.append)
    tag = page.locator(".tag")
    hold(page, on(page, 3))
    expect(tag).to_be_hidden()
    expect(page.locator("[data-hand]")).to_contain_text("Rosa is in your hand.")
    with page.expect_request("**/forecast"):
        page.mouse.move(*on(page, 8))
    expect(tag).to_contain_text("Trade with Earl")
    expect(tag.locator("span")).to_have_text([re.compile(r"\?$")] * 2)
    expect(cell(page, 8)).to_have_class(re.compile("over"))
    cost = page.locator("[data-cost]").inner_text()
    with page.expect_request("**/forecast"):
        page.mouse.move(*on(page, 1))
    expect(tag).to_contain_text("Trade with Walt")
    wait_until(lambda: len(held) == 2, "Never asked twice")
    late, wanted = held
    facts = "JSON.parse(document.querySelector('[data-facts]').textContent)"
    old = page.evaluate(f"{facts}.forecast")
    machines = [{**machine, "good": 7} for machine in old["machines"]]
    late.fulfill(json={**old, "machines": machines, "cost": 700})
    page.wait_for_timeout(50)
    expect(tag.locator("span")).to_have_text([re.compile(r"\?$")] * 2)
    assert page.locator("[data-cost]").inner_text() == cost
    wanted.continue_()
    expect(tag.locator("span").first).to_have_text(re.compile(r"X'[\d,]+ [+−][\d,]+$"))
    good = re.findall(r"[\d,]+", tag.locator("span").first.inner_text())[0]
    expect(page.locator(".out b").first).to_have_text(good)
    page.unroute("**/forecast")
    page.mouse.up()
    let_time_pass(page)
    expect(page.locator(".out b").first).to_have_text(good)
    pick(page, "Walt, parts machine 3")
    assert saved_work(key)["m1_operator"] == "3"


def test_a_drop_never_waits_for_a_forecast(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    held: list[Route] = []
    page.route("**/forecast", held.append)
    drag(page, 3, 8)
    expect(station(page, "assembly machine 4")).to_have_accessible_name(
        re.compile("^Rosa")
    )
    in_the_plan(key, m8_operator="3")
    page.unroute("**/forecast")
    page.route("**/forecast", lambda route: route.abort())
    hold(page, on(page, 1))
    page.mouse.move(*on(page, 2))
    let_time_pass(page)
    expect(page.locator(".tag")).to_contain_text("Trade with Ines")
    page.mouse.up()
    in_the_plan(key, m2_operator="1")
    trouble.clear()


def test_whoever_is_not_dropped_on_a_machine_goes_back(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key, has_touch=True)
    before = sheet_of(page)
    store = middle_of(page.get_by_role("button", name="Storeroom"))
    send = middle_of(page.get_by_role("button", name="Send week 2 plan"))
    fingers = Fingers(page)

    def let_go_at(x: float, y: float) -> None:
        page.mouse.move(x, y)
        page.mouse.up()

    def second_finger() -> None:
        page.keyboard.press("Escape")
        page.mouse.up()
        fingers.down(on(page, 3))
        fingers.slide(on(page, 3), on(page, 8))
        expect(page.locator(".held")).to_be_attached()
        fingers.down(on(page, 8), on(page, 1))

    def cancelled_touch() -> None:
        page.keyboard.press("Escape")
        page.mouse.up()
        fingers.down(on(page, 3))
        fingers.slide(on(page, 3), on(page, 8))
        expect(page.locator(".held")).to_be_attached()
        fingers.cancel()

    ways = [
        cancelled_touch,
        lambda: page.keyboard.press("Escape"),
        lambda: let_go_at(*store),
        lambda: let_go_at(*send),
        lambda: let_go_at(*on(page, 3)),
        lambda: page.mouse.move(-5, 300),
        lambda: page.evaluate("dispatchEvent(new Event('blur'))"),
        lambda: page.evaluate("document.dispatchEvent(new Event('visibilitychange'))"),
        second_finger,
    ]
    for go_back in ways:
        hold(page, on(page, 3))
        page.mouse.move(*on(page, 8))
        expect(cell(page, 8)).to_have_accessible_name(re.compile("^Rosa"))
        go_back()
        nothing_is_held(page)
        says_aloud(page, "Rosa is back where they were.")
        expect(cell(page, 8)).to_have_accessible_name(re.compile("^Earl"))
        page.mouse.up()
        assert sheet_of(page) == before
    fingers.up()
    expect(page.get_by_role("button", name="Send week 2 plan")).to_be_visible()
    assert saved_work(key) == {}


def test_a_worker_picked_up_with_the_button_can_be_put_back(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    before = sheet_of(page)
    cell(page, 3).click()
    pick_up(page).click()
    expect(pick_up(page)).to_have_text("Put Rosa back")
    pick_up(page).click()
    nothing_is_held(page)
    pick_up(page).focus()
    page.keyboard.press("Enter")
    says_aloud(page, "Rosa picked up from parts machine 3. Choose another machine")
    page.keyboard.press("ArrowRight")
    says_aloud(page, "Trade with Gus.")
    page.keyboard.press("Escape")
    nothing_is_held(page)
    says_aloud(page, "Rosa is back where they were.")
    expect(pick_up(page)).to_be_focused()
    expect(pick_up(page)).to_have_text("Pick up Rosa")
    pick_up(page).click()
    page.get_by_role("button", name="Office").click()
    nothing_is_held(page)
    expect(page.locator(".file h2")).to_have_text("Office")
    assert sheet_of(page) == before
    cell(page, 3).click()
    pick_up(page).click()
    page.get_by_label("Hours", exact=True).fill("45")
    nothing_is_held(page)
    expect(page.get_by_label("Hours", exact=True)).to_have_value("45")
    assert sheet_of(page) == {**before, "m3_hours": "45"}


@pytest.mark.parametrize("steps", [0, 3])
def test_the_keyboard_can_put_a_worker_back(open_browser, steps) -> None:
    page = open_floor(open_browser, new_plant())
    pick(page, "Gate")
    card(page, 26).click()
    pick_up(page).focus()
    page.keyboard.press("Enter")
    for _ in range(steps):
        page.keyboard.press("ArrowRight")
    pick_up(page).focus()
    page.keyboard.press("Enter")
    nothing_is_held(page)
    expect(page.locator(".file h2")).to_have_text("June")
    expect(pick_up(page)).to_be_focused()
    expect(pick_up(page)).to_have_text("Pick up June")


def test_put_back_is_reached_by_tab_past_the_gate(open_browser) -> None:
    page = open_floor(open_browser, new_plant())
    cell(page, 9).click()
    pick_up(page).focus()
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowRight")
    expect(cell(page, "gate")).to_be_focused()
    expect(page.locator(".file h2")).to_have_text("Gate")
    for _ in range(12):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement.dataset.act") == "lift":
            break
    expect(pick_up(page)).to_be_focused()
    expect(pick_up(page)).to_have_text("Put Pim back")
    page.keyboard.press("Enter")
    nothing_is_held(page)
    expect(page.locator(".file h2")).to_have_text("Pim")
    expect(pick_up(page)).to_be_focused()


def test_keys_do_nothing_while_the_mouse_drags(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    before = sheet_of(page)
    hold(page, on(page, 3))
    for name in ["Send week 2 plan", "Classic", re.compile("^Gus")]:
        page.get_by_role("button", name=name).focus()
        page.keyboard.press("Enter")
        expect(page.locator(".held")).to_be_attached()
    assert sheet_of(page) == before
    page.mouse.move(*on(page, 8))
    page.mouse.up()
    in_the_plan(key, m8_operator="3")
    expect(page.get_by_role("button", name="Send week 2 plan")).to_be_visible()


def test_a_saved_estimate_asks_about_the_trade_again(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    cell(page, 3).click()
    held: list[Route] = []
    page.route("**/workers", held.append)
    with page.expect_request("**/workers"):
        page.get_by_label("Your estimate").fill("150")
        page.get_by_label("Your estimate").blur()
    made = page.locator(".tag span").first

    def told_over(machine: int, product: str) -> str:
        page.mouse.move(*on(page, machine))
        expect(made).to_have_text(re.compile(rf"^{product}'[\d,]+"))
        return re.findall(r"[\d,]+", made.inner_text())[0]

    hold(page, on(page, 3))
    old = [told_over(2, "Y"), told_over(1, "X")]
    held.pop().continue_()
    expect(made).not_to_contain_text(old[1])
    new = [told_over(2, "Y"), told_over(1, "X")]
    assert new[0] != old[0] and new[1] != old[1]
    page.mouse.up()
    let_time_pass(page)
    page.reload()
    cell(page, 1).click()
    expect(page.locator(".out b").first).to_have_text(new[1])


def test_a_lost_answer_to_our_own_save_is_no_change(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)

    def lose_the_answer(route: Route) -> None:
        route.fetch()
        route.abort()

    page.route("**/plan", lose_the_answer, times=1)
    drag(page, 3, 8)
    expect(page.locator("[data-save-state]")).to_contain_text("Not saved yet")
    hold(page, on(page, 1))
    page.mouse.move(*on(page, 2))
    let_it_look(page)
    expect(page.locator("[data-save-state]")).to_have_text("Saved.")
    expect(page.locator(".held")).to_be_attached()
    page.mouse.up()
    in_the_plan(key, m8_operator="3", m2_operator="1")
    trouble.clear()


def test_a_plan_changed_under_the_hand_puts_the_worker_back(
    open_browser, trouble
) -> None:
    key = new_plant()

    def newer(db, plant: Plant) -> None:
        save_work(db, plant, 2, typed_plan(2, quality_budget="900"))

    def sent(db, plant: Plant) -> None:
        send_plan(db, plant, 2, plan_of(plant, 2))

    page = open_floor(open_browser, key)
    hold(page, on(page, 3))
    page.mouse.move(*on(page, 8))
    change(key, newer)
    let_it_look(page)
    nothing_is_held(page)
    expect(page.locator(".toast")).to_contain_text("nobody was moved")
    page.mouse.up()
    expect(cell(page, 8)).to_have_accessible_name(re.compile("^Earl"))
    page.reload()
    hold(page, on(page, 3))
    change(key, sent)
    let_it_look(page)
    expect(page.get_by_role("button", name="Take it back")).to_be_visible()
    nothing_is_held(page)
    page.mouse.up()
    cell(page, 3).click()
    expect(pick_up(page)).to_have_count(0)
    page.mouse.move(*on(page, 3))
    page.mouse.down()
    page.mouse.move(*on(page, 8))
    nothing_is_held(page)
    page.mouse.up()
    assert saved_work(key)["m3_operator"] == "3"
    trouble.clear()


def test_a_finger_scrolls_the_factory_or_opens_a_file(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key, has_touch=True, **ON_A_PHONE)
    page.emulate_media(reduced_motion="reduce")
    fingers = Fingers(page)
    scrolled = "document.querySelector('[data-scroller]').scrollLeft"
    above = middle_of(cell(page, 2), (0.7, 0.4))
    before = page.evaluate(scrolled)
    fingers.drag(above, (above[0] - 150, above[1]))
    nothing_is_held(page)
    page.wait_for_function(f"{scrolled} > {before} + 60")
    assert tell(page) == ""
    cell(page, 3).tap()
    expect(page.locator(".file h2")).to_have_text("Rosa")
    assert saved_work(key) == {}
    page.get_by_role("button", name="Storeroom").tap()
    start = on(page, 1)
    fingers.down(start)
    edge = (365.0, start[1])
    fingers.slide(start, edge)
    let_time_pass(page, 1500)
    page.wait_for_function(f"{scrolled} > 200")
    fingers.slide(edge, (150, start[1]))
    expect(page.locator(".station.over")).to_have_count(1)
    fingers.up()
    nothing_is_held(page)
    wait_until(lambda: saved_work(key).get("m1_operator") != "1", "Never saved")


def test_any_odd_plan_is_put_right_by_hand(open_browser) -> None:
    key = new_plant()

    def odd(db, plant: Plant) -> None:
        gaps(db, plant)

    change(key, odd)
    page = open_floor(open_browser, key)
    drag_from_the_gate(page, 5, 5)
    says_aloud(page, "Mabel is now on assembly machine 1.")
    says_aloud(page, "Theo is now on assembly machine 2.")
    drag_from_the_gate(page, 3, 3)
    drag_from_the_gate(page, 8, 8)
    drag_from_the_gate(page, 4, 4)
    drag_from_the_gate(page, 2, 2)
    says_aloud(page, "Ines is now on parts machine 2. Hank isn't hired after all.")
    page.get_by_role("button", name="Send week 2 plan").click()
    expect(page.get_by_role("button", name="Take it back")).to_be_visible()
    work = saved_work(key)
    assert [work[f"m{machine}_operator"] for machine in range(1, 10)] == [
        str(machine) for machine in range(1, 10)
    ]
    assert work["m4_hours"] == "40"


def test_the_hop_is_left_out_when_motion_is_reduced(open_browser) -> None:
    page = open_floor(open_browser, new_plant())
    picture = "document.querySelector('[data-scene]').toDataURL()"
    page.evaluate("document.fonts.ready")
    drag(page, 3, 8)
    during = page.evaluate(picture)
    let_time_pass(page, 1100)
    assert page.evaluate(picture) != during
    page.emulate_media(reduced_motion="reduce")
    drag(page, 3, 8)
    landed = page.evaluate(picture)
    let_time_pass(page, 1100)
    assert page.evaluate(picture) == landed
