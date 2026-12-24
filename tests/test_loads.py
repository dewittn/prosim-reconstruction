import re
from pathlib import Path
from posixpath import join, normpath

import web
from tests.site import every_route, new_class, new_solo, student_links
from web.app import app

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


def test_no_page_loads_anything_from_another_host(client) -> None:
    solo = new_solo(client)
    teacher_link = new_class(client)
    ana, ben, _ = student_links(client, teacher_link)
    client.post(ana, data={"company_name": "Acme"})
    pages = {
        "/": ["/"],
        "/class/new": ["/class/new"],
        "/solo/new": ["/solo/new"],
        "/help": ["/help"],
        "/health": [],
        "/t/{key}": [teacher_link],
        "/t/{key}/standings": [f"{teacher_link}/standings"],
        "/t/{key}/students": [f"{teacher_link}/students"],
        "/t/{key}/rules": [f"{teacher_link}/rules"],
        "/s/{key}": [solo, ana, ben],
        "/s/{key}/plan": [],
        "/s/{key}/standings": [f"{solo}/standings", f"{ana}/standings"],
        "/s/{key}/reports": [],
        "/s/{key}/news": [],
        "/s/{key}/reports/{week}": [f"{solo}/reports/1", f"{ana}/reports/1"],
    }
    readable = {
        route.path
        for route in every_route(app)
        if "GET" in (getattr(route, "methods", None) or ())
    }
    assert set(pages) == readable

    loaded: set[str] = set()
    for theme in ["win95", "industrial", "academic"]:
        client.cookies.set("prosim_theme", theme)
        seen: set[str] = set()
        for address in sum(pages.values(), []):
            loads(client, address, seen)
        loaded |= seen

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


def test_files_copied_from_others_come_with_their_licence() -> None:
    copied = {path.name for path in (STATIC / "vendor").iterdir()}
    assert copied == {"simple.min.css", "simple.LICENSE.txt"}
    assert "MIT License" in (STATIC / "vendor/simple.LICENSE.txt").read_text()
