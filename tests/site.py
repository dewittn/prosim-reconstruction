import re
from collections.abc import Iterator
from html import unescape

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
    return _start(client, "/solo/new", {**SOLO_FORM, **changes})


def _start(client: TestClient, address: str, form: dict) -> str:
    response = client.post(address, data=form)
    assert response.status_code == 303
    return response.headers["location"]


def student_links(client: TestClient, teacher_link: str) -> list[str]:
    page = client.get(f"{teacher_link}/students").text
    return re.findall(r'data-link="(/s/[^"]+)"', page)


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
