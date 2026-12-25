from playwright.sync_api import Locator, Page, expect

from tests.browser.floors import pick

ON_THE_WORKER = (0.27, 0.72)
Point = tuple[float, float]


def sheet_of(page: Page) -> dict[str, str]:
    boxes = page.evaluate("Object.fromEntries(new FormData(document.forms.plan))")
    return {field: boxes[field] for field in boxes if field != "based_on"}


def cell(page: Page, place: int | str) -> Locator:
    if place == "gate":
        return page.locator('.cell[data-room="gate"]')
    return page.locator(f'.station[data-machine="{place}"]')


def middle_of(where: Locator, share: Point = (0.5, 0.5)) -> Point:
    where.scroll_into_view_if_needed()
    box = where.bounding_box()
    assert box
    return box["x"] + box["width"] * share[0], box["y"] + box["height"] * share[1]


def on(page: Page, place: int | str) -> Point:
    return middle_of(cell(page, place), ON_THE_WORKER)


def card(page: Page, worker: int) -> Locator:
    return page.locator(f'.file li [data-number="{worker}"]')


def hold(page: Page, start: Point) -> None:
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(start[0] + 9, start[1], steps=2)
    expect(page.locator(".held")).to_be_attached()


def drag(page: Page, machine: int, place: int | str) -> None:
    hold(page, on(page, machine))
    page.mouse.move(*on(page, place))
    page.mouse.up()


def drag_from_the_gate(page: Page, worker: int, machine: int) -> None:
    pick(page, "Gate")
    hold(page, middle_of(card(page, worker)))
    page.mouse.move(*on(page, machine))
    page.mouse.up()


def pick_up(page: Page) -> Locator:
    return page.locator('[data-act="lift"]')


class Fingers:
    def __init__(self, page: Page) -> None:
        self._client = page.context.new_cdp_session(page)

    def _send(self, kind: str, *points: Point) -> None:
        touches = [
            {"x": x, "y": y, "id": number} for number, (x, y) in enumerate(points)
        ]
        self._client.send(
            "Input.dispatchTouchEvent", {"type": kind, "touchPoints": touches}
        )

    def down(self, *points: Point) -> None:
        self._send("touchStart", *points)

    def slide(self, start: Point, end: Point, steps: int = 6) -> None:
        for step in range(1, steps + 1):
            share = step / steps
            x, y = (a + (b - a) * share for a, b in zip(start, end, strict=True))
            self._send("touchMove", (x, y))

    def up(self) -> None:
        self._send("touchEnd")

    def cancel(self) -> None:
        self._send("touchCancel")

    def drag(self, start: Point, end: Point) -> None:
        self.down(start)
        self.slide(start, end)
        self.up()
