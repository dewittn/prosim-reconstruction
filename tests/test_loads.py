import re
from pathlib import Path
from posixpath import join, normpath

import web
from tests.guided import bring_to
from tests.rounds import a_class, play_weeks
from tests.site import (
    every_route,
    new_class,
    new_solo,
    new_solo_with_offer,
    student_links,
    typed_plan,
)
from tests.visits import OLD_ADDRESSES
from web.app import app
from web.database.session import get_db_context
from web.games.models import View

STATIC = Path(web.__file__).parent / "static"
TEMPLATES = Path(web.__file__).parent / "templates"
OTHER_HOST = re.compile(r"""(?:https?:|["'(=]\s*)//[\w.-]+\.\w+""")
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
IN_TAGS = re.compile(r'<(?:link|script|img|iframe|source)[^>]*(?:href|src)="([^"]*)"')
IN_STYLES = re.compile(r"""url\(\s*["']?([^"')]+)|@import\s+["']([^"']+)""")
IN_SCRIPTS = re.compile(r"""(?:from|import)\s*\(?["']([^"']+)["']""")


def loads(client, address: str, seen: set[str]) -> set[str]:
    if address in seen or address.startswith("data:"):
        return seen
    seen.add(address)
    answer = client.get(address)
    assert answer.status_code == 200, address
    kind = answer.headers["content-type"]
    if "html" in kind:
        found = IN_TAGS.findall(answer.text)
    elif "css" in kind:
        found = [one or other for one, other in IN_STYLES.findall(answer.text)]
    elif "javascript" in kind:
        found = IN_SCRIPTS.findall(answer.text)
    else:
        found = []
    for each in found:
        if each.startswith("data:"):
            continue
        assert not re.match(r"[a-z]+:|//", each), (address, each)
        loads(client, normpath(join(address.rpartition("/")[0], each)), seen)
    return seen


def a_finished_class() -> tuple[str, str]:
    with get_db_context() as db:
        game = a_class(db, 2, View.FLOOR)
        game.weeks = 2
        db.commit()
        play_weeks(db, game, 1)
        return f"/s/{game.plants[0].key}", f"/t/{game.teacher_key}"


def test_no_page_loads_anything_from_another_host(client) -> None:
    solo = new_solo(client)
    teacher_link = new_class(client)
    ana, ben, cal = student_links(client, teacher_link)
    client.post(ana, data={"company_name": "Acme"})
    client.post(cal, data={"company_name": "Best"})
    client.post(f"{cal}/view", data={"view": "floor"})
    client.post(f"{cal}/plan", data=typed_plan(2))
    solo_floor = new_solo(client)
    client.post(f"{solo_floor}/view", data={"view": "floor"})
    client.post(f"{solo_floor}/plan", data=typed_plan(2))
    client.post(f"{solo_floor}/watched", data={"week": "2"})
    finished, finished_class = a_finished_class()
    offered, guided = new_solo_with_offer(client), new_solo_with_offer(client)
    client.post(f"{guided}/week-1", data={"do": "start"})
    bring_to(client, sent := new_solo_with_offer(client), "sent")
    pages = {
        "/": ["/"],
        "/class/new": ["/class/new"],
        "/solo/new": ["/solo/new"],
        "/rules": ["/rules"],
        "/health": [],
        "/languages/{code}.js": ["/languages/en.js"],
        "/t/{key}": [teacher_link],
        "/t/{key}/standings": [f"{teacher_link}/standings"],
        "/t/{key}/students": [f"{teacher_link}/students"],
        "/t/{key}/rules": [f"{teacher_link}/rules"],
        "/t/{key}/weeks/{week}": [f"{finished_class}/weeks/2"],
        "/t/{key}/results.csv": [f"{finished_class}/results.csv"],
        "/t/{key}/winners": [f"{finished_class}/winners"],
        "/s/{key}/game": [f"{finished}/game"],
        "/s/{key}": [solo, ana, ben, cal, solo_floor, offered],
        "/week-1": ["/week-1"],
        "/week-1/watch": ["/week-1/watch"],
        "/week-1/report": ["/week-1/report"],
        "/week-1/file": ["/week-1/file"],
        "/week-1/news": [],
        "/s/{key}/week-1": [f"{guided}/week-1"],
        "/s/{key}/week-1/watch": [],
        "/s/{key}/week-1/report": [f"{sent}/week-1/report"],
        "/s/{key}/week-1/file": [f"{sent}/week-1/file"],
        "/s/{key}/week-1/news": [],
        "/s/{key}/plan": [],
        "/s/{key}/language": [],
        "/s/{key}/standings": [
            f"{plant}/standings" for plant in [solo, ana, solo_floor]
        ],
        "/s/{key}/weeks/{week}/watch": [f"{solo_floor}/weeks/2/watch"],
        "/s/{key}/reports": [],
        "/s/{key}/news": [],
        "/s/{key}/floor": [],
        "/s/{key}/weeks/{week}": [],
        **dict.fromkeys(OLD_ADDRESSES, []),
        "/s/{key}/reports/{week}": [
            f"{plant}/reports/1" for plant in [solo, ana, solo_floor]
        ],
    }
    readable = {
        route.path
        for route in every_route(app)
        if "GET" in (getattr(route, "methods", None) or ())
    }
    assert set(pages) == readable

    loaded: set[str] = set()
    for address in sum(pages.values(), []):
        loads(client, address, loaded)

    ours = {each.removeprefix("/static/") for each in loaded if "/static/" in each}
    shipped = {
        path.relative_to(STATIC).as_posix()
        for path in STATIC.rglob("*")
        if path.suffix in {".css", ".js", ".woff2"}
    }
    assert ours == shipped


def test_no_file_of_the_site_names_another_host() -> None:
    files = [*STATIC.rglob("*"), *TEMPLATES.rglob("*.html")]
    for file in files:
        if file.suffix in {".css", ".js", ".html"}:
            source = file.read_text(encoding="utf-8").replace(SVG_NAMESPACE, "")
            assert not OTHER_HOST.search(source), file
