import re

import pytest

from tests.rounds import a_class, play_weeks, set_clock
from tests.site import checked
from tests.test_teacher_pages import MONDAY, NEW_YORK, link, part
from web.database.session import get_db_context
from web.games.links import find_class


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


@pytest.mark.parametrize(
    ("rule", "usual", "other"),
    [
        ("names_shown", "company", "own"),
        ("when_missing", "ask", "repeat"),
    ],
)
def test_a_rule_is_saved(client, db, rule, usual, other) -> None:
    game = a_class(db, 1)
    address = f"{link(game)}/rules"
    assert checked(client.get(address).text, rule) == []
    assert f'value="{usual}" id="{rule}-{usual}" checked' in client.get(address).text
    saved = client.post(address, data={"rule": rule, rule: other})
    assert saved.headers["location"] == f"{address}?saved={rule}#{rule}"
    page = client.get(saved.headers["location"]).text
    assert f'value="{other}" id="{rule}-{other}" checked' in page
    assert page.count("Saved.") == 1


def test_the_due_time_is_set_changed_and_removed(client, db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    address = f"{link(game)}/rules"
    unset = client.get(address).text
    assert "data-browser-zone" in unset
    assert re.findall(r"<option [^>]*>([^<]+)</option>", unset)[7] == "UTC"

    alone = client.post(address, data={"rule": "when_run", "when_run": "auto"})
    assert alone.status_code == 422
    assert "First set when plans are due" in part(
        alone.text, 'id="when_run-problem"', "</p>"
    )

    due = {"rule": "due", "due": "weekly", "weekday": "4", "time": "17:00"}
    client.post(address, data={**due, "time_zone": NEW_YORK})
    page = client.get(address).text
    assert "Next: Friday, January 15 at 5:00 pm." in page
    assert "data-browser-zone" not in page
    assert "Plans due Fri 5:00 pm" in client.get(link(game)).text

    client.post(address, data={"rule": "when_run", "when_run": "auto"})
    stuck = client.post(address, data={"rule": "due", "due": "none"})
    assert stuck.status_code == 422
    assert "first choose to run them yourself" in stuck.text
    client.post(address, data={"rule": "when_run", "when_run": "press"})
    client.post(address, data={"rule": "due", "due": "none"})
    db.expire_all()
    assert game.due_at is None


@pytest.mark.parametrize(
    "form",
    [
        {"rule": "due", "due": "weekly", "weekday": "9", "time": "17:00"},
        {"rule": "due", "due": "weekly", "weekday": "1", "time": "late"},
        {"rule": "names_shown", "names_shown": "nobody"},
    ],
)
def test_a_rule_that_makes_no_sense_is_refused_beside_it(client, db, form) -> None:
    game = a_class(db, 1)
    answer = client.post(f"{link(game)}/rules", data=form)
    assert answer.status_code == 422
    assert f'id="{form["rule"]}-problem"' in answer.text


def test_a_new_class_takes_the_zone_of_the_browser(client) -> None:
    form = {"name": "Class", "students": "Ana", "weeks": "16"}
    for sent, kept in [(NEW_YORK, NEW_YORK), ("Mars/Base", "UTC"), ("", "UTC")]:
        answer = client.post("/class/new", data={**form, "time_zone": sent})
        with get_db_context() as db:
            key = answer.headers["location"].split("/")[2]
            assert find_class(db, key).time_zone == kept


def test_a_student_sees_only_what_the_rule_allows(client, db) -> None:
    game = a_class(db, 3)
    play_weeks(db, game, 1)
    page = f"/s/{game.plants[0].key}/standings"
    assert "Company 2" in client.get(page).text
    client.post(
        f"{link(game)}/rules", data={"rule": "names_shown", "names_shown": "own"}
    )
    alone = client.get(page).text
    assert "Company 1" in alone
    assert not re.search("Company [23]", alone)


def test_the_browser_never_fills_in_a_form_that_saves_itself(client, db) -> None:
    game = a_class(db, 1)
    kinds = ["data-saves", "data-plan", 'action="/theme"']
    found = dict.fromkeys(kinds, 0)
    plan = f"/s/{game.plants[0].key}"
    for address in [f"{link(game)}/rules", plan, "/help"]:
        for form in re.findall(r"<form [^>]*>", client.get(address).text):
            for kind in kinds:
                if kind in form:
                    assert 'autocomplete="off"' in form, form
                    found[kind] += 1
    assert found == {"data-saves": 4, "data-plan": 1, 'action="/theme"': 1}
