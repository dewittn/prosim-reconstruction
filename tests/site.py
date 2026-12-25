import re
from collections.abc import Iterator
from html import unescape
from html.parser import HTMLParser

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.routing import BaseRoute

CLASS_FORM = {"name": "Monday class", "weeks": "16", "students": "Ana\nBen\nChi"}
SOLO_FORM = {"company_name": "Harbor Works", "weeks": "8", "rivals": ["balanced"]}


def new_class(client: TestClient, **changes: str) -> str:
    students_page = _start(client, "/class/new", {**CLASS_FORM, **changes})
    assert students_page.endswith("/students")
    return students_page.removesuffix("/students")


def new_solo(client: TestClient, **changes: object) -> str:
    plant = new_solo_with_offer(client, **changes)
    assert client.post(f"{plant}/week-1", data={"do": "leave"}).status_code == 303
    return in_classic(client, plant)


def new_solo_with_offer(client: TestClient, **changes: object) -> str:
    return _start(client, "/solo/new", {**SOLO_FORM, **changes})


def in_classic(client: TestClient, plant: str) -> str:
    assert client.post(f"{plant}/view", data={"view": "classic"}).status_code == 200
    return plant


def _start(client: TestClient, address: str, form: dict) -> str:
    response = client.post(address, data=form)
    assert response.status_code == 303
    return response.headers["location"]


def student_links(client: TestClient, teacher_link: str) -> list[str]:
    page = client.get(f"{teacher_link}/students").text
    links = re.findall(r'data-link="(/s/[^"]+)"', page)
    return [in_classic(client, link) for link in links]


def words(page: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", page)).split())


def checked(page: str, name: str) -> list[str]:
    return re.findall(rf'name="{name}" value="([^"]*)" checked', page)


def rows(page: str, heading: str) -> list[list[str]]:
    table = page.split(f"<h2>{heading}</h2>")[1].split("<tbody>")[1]
    return [
        [words(cell) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)]
        for row in table.split("</tbody>")[0].split("</tr>")[:-1]
    ]


class _Sheet(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.boxes: dict[str, str] = {}
        self.wrong: dict[str, str] = {}
        self.menu = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        about = {name: value or "" for name, value in attrs}
        name = about.get("name", "")
        if tag == "input":
            self.boxes[name] = about["value"]
        elif tag == "select":
            self.menu = name
        elif tag == "option" and "selected" in about:
            self.boxes[self.menu] = about["value"]
        if "aria-invalid" in about:
            self.wrong[name] = about["aria-describedby"]


def _read_sheet(page: str) -> _Sheet:
    sheet = _Sheet()
    sheet.feed(page.split('class="sheet"')[1].split("</form>")[0])
    return sheet


def sheet_values(page: str) -> dict[str, str]:
    boxes = _read_sheet(page).boxes
    return {name: boxes[name] for name in boxes if name != "based_on"}


def sheet_mistakes(page: str) -> dict[str, str]:
    found = {}
    for name, described_by in _read_sheet(page).wrong.items():
        [told] = re.findall(rf'<p id="{described_by}">(.*?)</p>', page)
        found[name] = words(told)
    assert page.count('-problem">') == len(found)
    return found


def typed_plan(week: int, **changes: str) -> dict[str, str]:
    plan = {
        "week": str(week),
        "quality_budget": "750",
        "maintenance_budget": "500",
        "raw_materials_regular": "10000",
        "raw_materials_expedited": "0",
        "part_orders_x": "0",
        "part_orders_y": "600",
        "part_orders_z": "0",
    }
    for machine in range(1, 10):
        plan |= {
            f"m{machine}_operator": str(machine),
            f"m{machine}_part_type": str((machine - 1) % 3 + 1),
            f"m{machine}_hours": "40",
        }
    return {**plan, **changes}


def every_route(site: FastAPI) -> Iterator[BaseRoute]:
    yield from _flat(site.routes)


def _flat(routes: list[BaseRoute]) -> Iterator[BaseRoute]:
    for route in routes:
        included = getattr(route, "original_router", None)
        if included:
            yield from _flat(included.routes)
        else:
            yield route
