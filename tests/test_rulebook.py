import re
from collections.abc import Iterator

import pytest

from prosim.config.defaults import FIRST_HIREABLE_WORKER, WORKERS
from prosim.config.schema import ProsimConfig, get_default_config
from tests.site import new_solo, words
from web.app import FOLDER, app

NOT_ON_THE_PAGE = {
    ("demand",): "how orders are drawn is for players to find out",
    ("rivals",): "how the computer rivals plan is on the page for a new solo game",
    ("equipment", "repair", "probability_per_machine_per_week"): "an estimate",
    ("production", "part_shortage_order"): "not a figure",
    ("simulation", "random_seed"): "never shown",
}
Path = tuple[str, ...]


def settings_in(part: object, path: Path = ()) -> Iterator[tuple[Path, object]]:
    if path in NOT_ON_THE_PAGE:
        return
    if isinstance(part, dict):
        for name, value in part.items():
            yield from settings_in(value, (*path, name))
    else:
        yield path, part


SETTINGS = dict(settings_in(get_default_config().model_dump()))


def with_setting(path: Path, value: float) -> ProsimConfig:
    change: object = value
    for name in reversed(path):
        change = {name: change}
    assert isinstance(change, dict)
    return get_default_config().merge(change)


def odd_value(path: Path, usual: object) -> tuple[float, str]:
    if path[-1].startswith("share_"):
        return 0.77, "77%"
    if isinstance(usual, int):
        return 77, "77"
    return 7.77, "7.77"


@pytest.mark.parametrize("path", SETTINGS, ids=".".join)
def test_every_figure_comes_from_the_settings(client, monkeypatch, path) -> None:
    before = words(client.get("/rules").text)
    value, shown = odd_value(path, SETTINGS[path])
    assert shown not in before

    monkeypatch.setitem(
        app.state.templates.env.globals, "rules", with_setting(path, value)
    )

    after = words(client.get("/rules").text)
    assert shown in after, path


def test_no_figure_is_typed_into_the_page() -> None:
    page = (FOLDER / "templates" / "look" / "rulebook.html").read_text()
    assert not re.search(r"\$\d", page)
    outside = re.sub(r"{%.*?%}|{{.*?}}|<[^>]*>", " # ", page, flags=re.DOTALL)
    assert not re.search(r"\d", outside)
    said = re.findall(r'say\w*\(\s*((?:"(?:[^"\\]|\\.)*",?\s*)+)', page)
    typed = re.sub(r"{\w+}|<[^>]*>", " # ", " ".join(said))
    assert re.findall(r"(?:\S+ +)?[^\s\w]*\d[\d.,]*", typed) == [
        "week 1",
        "Week 1",
        "week 2.",
        "or 0",
        "Workers 1",
        "has 0",
        "week 5",
        "week 1.",
        "week 1",
        "worker 50",
    ]


def test_what_is_left_off_the_page_still_exists() -> None:
    settings = get_default_config().model_dump()
    for path in NOT_ON_THE_PAGE:
        part = settings
        for name in path:
            part = part[name]


def test_the_rules_say_what_the_original_did(client) -> None:
    page = words(client.get("/rules").text)
    for fact in [
        "Z 1 X', 1 Y' and 1 Z' 20 an hour",
        "Z' 3 units 40 an hour",
        "2 hours for X or X', 3 for Y or Y' and 4 for Z or Z'",
        "4 machines for parts and 5 for assembly",
        "20 to 60, or 0 to leave it off",
        "Workers 1 to 9 are with you from the start",
        "Put a number from 10 to 28 on a machine",
        "Raw material, regular 3 weeks",
        "Raw material, expedited 1 week",
        "placed in week 5 can be used in week 8",
        "every 4 weeks, at the end of weeks 4, 8, 12",
        "$2.55 $4.43 $6.45",
        "$0.65 $1.50 $2.80",
        "$15, or 1.5 times as much",
        "Assembly machine 5, each hour $40",
        "each unit $1.1416",
        "Hiring a worker $300",
        "$3.22 for X, $7.56 for Y and $13.93 for Z",
    ]:
        assert fact in page, fact


def test_the_worked_example_adds_up(client, monkeypatch) -> None:
    page = words(client.get("/rules").text)
    assert "The worker and the report are made up." in page
    for step in ["1,370 + 250 = 1,620", "1,620 ÷ 36 = 45 ", "45 ÷ 50 = 90%"]:
        assert step in page, step
    slower = with_setting(("production", "parts_rates", "Y'"), 60)
    monkeypatch.setitem(app.state.templates.env.globals, "rules", slower)
    assert "45 ÷ 60 = 75%" in words(client.get("/rules").text)


def test_the_worker_in_the_example_does_not_exist(client) -> None:
    [number] = re.findall(r"shows worker (\d+)", client.get("/rules").text)
    assert int(number) not in WORKERS
    assert min(WORKERS) == 1 and FIRST_HIREABLE_WORKER in WORKERS


def test_every_section_is_one_press_away(client) -> None:
    page = client.get("/rules").text
    links = re.findall(r'href="#([^"]+)"', page)
    assert links == re.findall(r'<section class="win" id="([^"]+)"', page)
    assert len(links) == 9


def test_the_rules_are_linked_from_the_front_page_and_every_plant_page(client) -> None:
    assert 'href="/rules"' in client.get("/").text
    link = new_solo(client)
    for page in ["", "/reports/1", "/reports/9", "/standings"]:
        found = re.findall(r'<a href="/rules"[^>]*>', client.get(link + page).text)
        assert found == ['<a href="/rules" target="_blank">'], page
