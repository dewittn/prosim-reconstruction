import re
import time
from collections.abc import Callable

from playwright.sync_api import Page, Request, Route, expect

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
    let_it_look,
    use_classic,
    wait_for_script,
)
from tests.rounds import choose_for_missing, plan_of
from tests.site import typed_plan
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import PlanningHelp, Plant
from web.games.plans import PLAN_FIELDS
from web.games.rules import choose_planning_help
from web.games.running import run_week, send_results
from web.games.sending import save_work, send_plan
from web.games.worker_files import save_file

SEND = "Send week 2 plan"


def saved_work(key: str) -> dict[str, str]:
    with get_db_context() as db:
        return next((dict(plan.work) for plan in find_plant(db, key).plans), {})


def file_on(key: str, worker: int) -> tuple[int | None, str]:
    with get_db_context() as db:
        files = find_plant(db, key).worker_files
        return next(
            ((each.estimate, each.note) for each in files if each.worker == worker),
            (None, ""),
        )


def wait_until(is_so: Callable[[], bool], what: str) -> None:
    give_up = time.monotonic() + 5
    while not is_so():
        assert time.monotonic() < give_up, what
        time.sleep(0.02)


def says(page: Page, text: str) -> None:
    expect(page.locator("[data-save-state]")).to_contain_text(text)


def forecast_says(page: Page, text: str) -> None:
    expect(page.locator("[data-forecast]")).to_contain_text(text)


def type_in(page: Page, label: str, text: str) -> None:
    box = page.get_by_label(label, exact=True)
    box.fill(text)
    box.blur()


def test_every_field_of_the_sheet_can_be_set_without_dragging(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Office")
    type_in(page, "Quality checks", "812.5")
    page.get_by_label("Machine upkeep, slider").press("ArrowRight")
    pick(page, "Storeroom")
    type_in(page, "Regular order, arrives week 5", "10000")
    type_in(page, "Rush order, arrives week 3", "250")
    pick(page, "Parts shelf")
    for part, amount in zip("XYZ", ["100", "200", "300"], strict=True):
        type_in(page, f"Buy {part}'", amount)

    workers = {1: 4, 2: 3, 5: 9, 6: 12, 7: 0}
    for machine in range(1, 10):
        page.locator(f".station[data-machine='{machine}']").click()
        if machine in workers:
            page.get_by_label("Worker", exact=True).select_option(str(workers[machine]))
            page.get_by_role("button", name="Change").click()
        makes = page.get_by_role("group", name="Makes").get_by_role("button")
        makes.nth(machine % 3).click()
        type_in(page, "Hours", str(20.5 + machine))
        if page.get_by_label("Train while working").is_checked() != (machine == 8):
            page.get_by_label("Train while working").click()
    says(page, "Saved.")

    operators = [4, 3, 2, 1, 9, 12, 0, 8, 5]
    wanted = {
        "quality_budget": "812.5",
        "maintenance_budget": "550",
        "raw_materials_regular": "10000",
        "raw_materials_expedited": "250",
        "part_orders_x": "100",
        "part_orders_y": "200",
        "part_orders_z": "300",
    }
    for machine, operator in enumerate(operators, start=1):
        wanted |= {
            f"m{machine}_operator": str(operator),
            f"m{machine}_part_type": str(machine % 3 + 1),
            f"m{machine}_hours": str(20.5 + machine),
            f"m{machine}_training": "1" if machine == 8 else "0",
        }
    assert set(wanted) == set(PLAN_FIELDS)
    wait_until(lambda: saved_work(key) == wanted, "The plan never got there")

    use_classic(page)
    boxes = page.evaluate(
        "Object.fromEntries(new FormData(document.querySelector('.sheet')))"
    )
    assert {name: boxes[name] for name in wanted} == wanted


def test_the_factory_shows_this_plants_real_state(open_browser) -> None:
    key = new_plant(weeks=1)
    change(key, gaps)
    with get_db_context() as db:
        plant = find_plant(db, key)
        stock = plant.company.inventory
        ready = f"{round(stock.products.y.beginning):,}"
        raw = f"{round(stock.raw_materials.beginning):,}"
    page = open_floor(open_browser, key)
    empty = "standing empty, because nobody will come"
    labels = {
        "parts machine 1": "Walt, parts machine 1, making X' for 40 hours",
        "parts machine 2": "Hank, parts machine 2, making Y' for 40 hours",
        "parts machine 3": f"Nobody, parts machine 3, {empty}",
        "parts machine 4": "Gus, parts machine 4, not working",
        "assembly machine 1": f"Nobody, assembly machine 1, {empty}",
        "assembly machine 2": f"Nobody, assembly machine 2, {empty}",
        "assembly machine 3": "Nadia, assembly machine 3, making X for 40 hours, in",
        "assembly machine 4": f"Nobody, assembly machine 4, {empty}",
        "assembly machine 5": "Pim, assembly machine 5, making Z for 40 hours",
    }
    for place, label in labels.items():
        expect(station(page, place)).to_have_accessible_name(
            re.compile(rf"^{re.escape(label)}")
        )
    expect(page.locator("[data-key=pallet-Y]")).to_contain_text(ready)
    expect(page.get_by_role("button", name="Storeroom")).to_have_accessible_name(
        f"Storeroom, {raw} units of raw material on hand"
    )
    pick(page, "Gate")
    off = page.locator(".wait")
    for name in ["Ines", "Rosa", "Gus", "Mabel", "Theo", "Earl"]:
        expect(off.get_by_role("button", name=name)).to_be_visible()
    expect(off.get_by_role("button")).to_have_count(6)
    expect(page.get_by_role("button", name="12 Hank")).to_have_count(0)
    page.get_by_role("button", name="Your crew").click()
    expect(page.locator(".crew li")).to_have_count(9)
    expect(page.locator(".crew")).to_contain_text("Hank")
    page.locator(".station[data-machine='5']").click()
    expect(page.locator(".file")).to_contain_text("on two machines")


def test_someone_at_the_gate_is_put_on_a_machine(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Gate")
    page.get_by_role("button", name="11 Fern").click()
    expect(page.locator(".file")).to_contain_text("Nobody has seen Fern work yet.")
    page.get_by_label("Machine", exact=True).select_option("3")
    page.get_by_role("button", name="Hire").click()
    expect(station(page, "parts machine 3")).to_have_accessible_name(
        re.compile("^Fern")
    )
    expect(page.locator(".file")).to_contain_text("Hired this week, $300")
    expect(page.locator("[data-spoken]")).to_have_text(
        "Fern is now on parts machine 3."
    )
    page.get_by_role("button", name="Change").click()
    expect(page.locator(".toast")).to_have_text("Fern is already there.")
    pick(page, "Gate")
    page.get_by_role("button", name="3 Rosa").click()
    page.get_by_label("Machine", exact=True).select_option("3")
    page.get_by_role("button", name="Put to work").click()
    wait_until(lambda: saved_work(key).get("m3_operator") == "3", "Never saved")


def test_the_forecast_follows_the_plan_and_the_estimates(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    made = page.locator(".out b").first
    pick(page, "Rosa, parts machine 3")
    before = made.inner_text()
    page.get_by_label("Hours, slider").press("ArrowRight")
    let_time_pass(page)
    expect(made).not_to_have_text(before)
    longer = made.inner_text()
    page.get_by_label("Your estimate").fill("150")
    page.get_by_label("Notes").fill("Quick")
    page.get_by_label("Notes").blur()
    wait_until(lambda: file_on(key, 3) == (150, "Quick"), "The file never saved")
    expect(page.locator(".file-news")).to_have_text("Saved.")
    let_time_pass(page)
    expect(made).not_to_have_text(longer)
    page.reload()
    pick(page, "Rosa, parts machine 3")
    expect(page.get_by_label("Your estimate")).to_have_value("150")
    expect(page.get_by_label("Hours", exact=True)).to_have_value("45")


def test_hours_skip_what_a_machine_cannot_run(open_browser) -> None:
    page = open_floor(open_browser, new_plant())
    pick(page, "Rosa, parts machine 3")
    slider, box = (
        page.get_by_label("Hours, slider"),
        page.get_by_label("Hours", exact=True),
    )
    slider.focus()
    for _ in range(5):
        page.keyboard.press("ArrowLeft")
    expect(box).to_have_value("0")
    expect(station(page, "parts machine 3")).to_have_accessible_name(
        "Rosa, parts machine 3, not working"
    )
    page.keyboard.press("ArrowRight")
    expect(box).to_have_value("20")
    expect(slider).to_be_focused()


def test_the_plan_can_be_changed_while_the_site_is_out_of_reach(
    open_browser, trouble
) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    page.route("**/s/**", lambda route: route.abort())
    pick(page, "Rosa, parts machine 3")
    type_in(page, "Hours", "50")
    let_time_pass(page)
    forecast_says(page, "this forecast is waiting")
    says(page, "Not saved yet. The site can't be reached")
    page.get_by_label("Your estimate").fill("140")
    page.get_by_label("Your estimate").blur()
    expect(page.locator(".file-news")).to_contain_text("Not saved yet.")
    page.get_by_role("button", name="Classic").click()
    expect(page.locator(".toast")).to_contain_text("the view wasn't changed")
    expect(station(page, "parts machine 3")).to_contain_text("50h")
    page.unroute("**/s/**")
    let_time_pass(page, 4100)
    says(page, "Saved.")
    wait_until(lambda: file_on(key, 3)[0] == 140, "The file never saved")
    expect(page.locator("[data-forecast]")).not_to_contain_text("waiting")
    assert saved_work(key)["m3_hours"] == "50"
    trouble.clear()


def test_two_windows_never_lose_a_worker_file(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Rosa, parts machine 3")
    estimate = page.get_by_label("Your estimate")
    change(key, lambda db, plant: save_file(db, plant, 3, estimate="130", note="Hm"))
    estimate.fill("90")
    estimate.blur()
    news = page.locator(".file-news")
    expect(news).to_contain_text('The other window has 130%, "Hm".')
    assert file_on(key, 3) == (130, "Hm")
    page.get_by_role("button", name="Keep mine").click()
    wait_until(lambda: file_on(key, 3) == (90, "Hm"), "Mine was not kept")

    change(key, lambda db, plant: save_file(db, plant, 3, estimate="131"))
    estimate.fill("91")
    estimate.blur()
    page.get_by_role("button", name="Use the other").click()
    expect(estimate).to_have_value("131")
    estimate.fill("999")
    estimate.blur()
    expect(news).to_contain_text("Enter a whole number from 5 to 200")
    assert file_on(key, 3) == (131, "Hm")
    trouble.clear()


def test_an_older_floor_never_covers_newer_work(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    newer = typed_plan(2, quality_budget="900")
    change(key, lambda db, plant: save_work(db, plant, 2, newer))
    pick(page, "Office")
    type_in(page, "Quality checks", "100")
    says(page, "changed in another window")
    let_it_look(page)
    for _ in range(2):
        page.get_by_role("button", name="Classic").click()
        expect(page.locator(".toast")).to_contain_text("Your last change isn't saved")
        let_time_pass(page, 6500)
        expect(page.locator(".toast")).to_have_text("")
    assert saved_work(key)["quality_budget"] == "900"
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_role("button", name="Take it back")).to_be_visible()
    assert saved_work(key)["quality_budget"] == "100"
    trouble.clear()


def test_a_sent_plan_is_locked_until_it_is_taken_back(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    page.get_by_role("button", name=SEND).click()
    expect(page.locator(".timecard")).to_contain_text("Week 2 plan")
    wait_for_script(page)
    expect(page.get_by_text("1 of 2 companies are in.")).to_be_visible()
    pick(page, "Rosa, parts machine 3")
    controls = page.locator(".file :is(input, select, .pick-product button)")
    assert controls.count() == 9
    for control in controls.all():
        expect(control).to_be_disabled()
    expect(page.get_by_role("button", name="Change")).to_have_count(0)

    with get_db_context() as db:
        other = find_plant(db, key).game.plants[1]
        send_plan(db, other, 2, plan_of(other, 2))
    let_it_look(page)
    expect(page.get_by_text("All 2 companies are in.")).to_be_visible()
    expect(page.locator(".file h2")).to_have_text("Rosa")
    page.get_by_role("button", name="Take it back").click()
    expect(page.get_by_role("button", name=SEND)).to_be_visible()


def test_the_floor_catches_up_with_the_class_by_itself(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Gate")

    def run(db, plant: Plant) -> None:
        send_plan(db, plant, 2, plan_of(plant, 2))
        run_week(db, plant.game, 2, choose_for_missing(plant.game))

    change(key, run)
    let_it_look(page)
    expect(page.locator(".due-sign")).to_contain_text("Being run")
    expect(page.locator("main")).to_have_attribute("data-stage", "being run")
    expect(page.get_by_role("button", name="Take it back")).to_have_count(0)
    wait_for_script(page)
    change(key, lambda db, plant: send_results(db, plant.game, 2))
    let_it_look(page)
    expect(page.get_by_role("button", name="Send week 3 plan")).to_be_visible()
    page.get_by_role("link", name="Report").click()
    expect(page.locator("pre")).to_have_accessible_name("Week 2 report")
    page.get_by_role("link", name="Week 3 plan").click()
    expect(page.get_by_role("button", name="Send week 3 plan")).to_be_visible()


def test_a_plan_closed_under_a_change_says_so(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Office")
    page.get_by_label("Quality checks", exact=True).fill("640")
    change(key, lambda db, plant: send_plan(db, plant, 2, plan_of(plant, 2)))
    let_it_look(page)
    says(page, "has been sent")
    expect(page.get_by_label("Quality checks", exact=True)).to_have_value("640")
    assert saved_work(key)["quality_budget"] != "640"
    trouble.clear()


def test_hidden_forecasts_show_only_what_is_on_hand(open_browser) -> None:
    key = new_plant()

    def hide(db, plant: Plant) -> None:
        choose_planning_help(db, plant.game, PlanningHelp.HIDE)
        gaps(db, plant)

    change(key, hide)
    page = open_floor(open_browser, key)
    asked: list[Request] = []
    page.on(
        "request",
        lambda request: asked.append(request) if "/forecast" in request.url else None,
    )
    told = [page.locator(".dock").inner_text()]
    for room in ["Truck", "Storeroom", "Parts shelf", "Office", "Gate"]:
        pick(page, room)
        told.append(page.locator(".file").inner_text())
    page.get_by_role("button", name="Your crew").click()
    told.append(page.locator(".file").inner_text())
    for machine in range(1, 10):
        page.locator(f".station[data-machine='{machine}']").click()
        type_in(page, "Hours", "45")
        let_time_pass(page)
        told.append(page.locator(".file").inner_text())
    names = [
        each.get_attribute("aria-label") for each in page.locator(".scene button").all()
    ]
    everything = " ".join([*told, *map(str, names)])
    assert everything.count(" on hand") >= 3
    hints = ["to go", "short", "spare", "plan adds", "plan uses", "Left at", "Needed"]
    hints += ["At your estimate", "run out", "Runs out", "gets rejected", "forecast"]
    hints += ["Plan costs", "changing over", "week, $", "Hired this week, $"]
    assert [hint for hint in hints if hint.lower() in everything.lower()] == []
    assert asked == []


def test_a_mistake_is_marked_where_it_is(open_browser, trouble) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Storeroom")
    order = page.get_by_label("Regular order, arrives week 5")
    order.press_sequentially("lots")
    let_time_pass(page)
    expect(order).not_to_have_attribute("aria-invalid", "true")
    order.blur()
    pick(page, "Rosa, parts machine 3")
    type_in(page, "Hours", "7")
    let_time_pass(page)
    forecast_says(page, "2 boxes need a change.")
    page.get_by_role("button", name=SEND).click()
    mistakes = page.locator("#mistakes")
    expect(mistakes).to_contain_text("plan wasn't sent. 2 boxes need a change.")
    expect(mistakes).to_be_focused()
    wait_for_script(page)
    hours = page.get_by_label("Hours", exact=True)
    expect(hours).to_have_accessible_description("Enter 0, or 20 to 60.")
    expect(page.locator(".wrong", has_text="fix")).to_have_count(2)
    expect(page.get_by_role("button", name="Storeroom")).to_have_accessible_name(
        re.compile("needs a change$")
    )
    type_in(page, "Hours", "40")
    let_time_pass(page)
    expect(page.locator(".wrong", has_text="fix")).to_have_count(1)
    pick(page, "Storeroom")
    type_in(page, "Regular order, arrives week 5", "5000")
    page.get_by_role("button", name=SEND).click()
    expect(page.get_by_role("button", name="Take it back")).to_be_visible()
    trouble.clear()


def test_switching_views_saves_what_was_just_typed(open_browser) -> None:
    key = new_plant()
    page = open_floor(open_browser, key)
    pick(page, "Rosa, parts machine 3")
    held: list[Route] = []
    page.route("**/plan", held.append, times=1)
    left: list[Request] = []
    page.on(
        "request",
        lambda request: left.append(request) if "/view" in request.url else None,
    )
    page.get_by_label("Notes").fill("Quick")
    with page.expect_request(lambda request: request.url.endswith("/plan")):
        page.get_by_label("Hours", exact=True).fill("55")
        page.get_by_role("button", name="Classic").click()
    page.wait_for_timeout(50)
    assert left == []
    held.pop().continue_()
    expect(page.get_by_label("Part machine 3 hours")).to_have_value("55")
    assert file_on(key, 3) == (None, "Quick")
    page.get_by_label("Quality Planning").fill("777")
    page.get_by_role("button", name="Floor").click()
    pick(page, "Office")
    expect(page.get_by_label("Quality checks", exact=True)).to_have_value("777")
