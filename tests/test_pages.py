import re
from html import unescape

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from prosim.config.schema import get_default_config
from tests.saved_games import every_row, use_new_database
from tests.site import (
    CLASS_FORM,
    SOLO_FORM,
    checked,
    new_class,
    new_solo,
    student_links,
    words,
)
from web.app import app
from web.database.session import get_db_context
from web.games.classes import FIRST_WEEK
from web.games.links import find_class, find_plant
from web.games.models import Game
from web.games.solo import RIVAL_COMPANIES
from web.routes import front
from web.routes.front import class_choices, rival_habits, solo_choices


def test_the_front_page_offers_two_choices_and_no_games(client) -> None:
    teacher_link = new_class(client)
    client.post("/solo/new", data=SOLO_FORM)
    page = client.get("/").text

    assert re.findall(r'<a [^>]*href="([^"]*)"', page) == [
        *["/class/new", "/solo/new", "/rules"]
    ]
    for private in ["Monday class", "Ana", "Harbor Works", teacher_link, "/s/", "/t/"]:
        assert private not in page
    assert "Use the link from your teacher" in page


def test_starting_a_class_opens_the_teachers_page(client) -> None:
    form = client.get("/class/new").text
    assert checked(form, "weeks") == ["16"]
    assert "One name on each line, names only." in form

    teacher_link = new_class(client)
    page = client.get(f"{teacher_link}/students")

    assert page.status_code == 200
    text = words(page.text)
    for shown in [
        "Monday class",
        "Week 2 of 16, truck in 2 weeks",
        "3 in the class",
        "They pick a name on first visit",
        "Not yet",
        f"http://testserver{teacher_link}",
        "It's the only way back to this page",
        "whoever runs this site can look it up",
    ]:
        assert shown in text
    links = student_links(client, teacher_link)
    assert len(set(links)) == 3
    assert all(f"http://testserver{link}" in text for link in links)


def test_a_class_without_a_length_runs_for_16_weeks(client) -> None:
    form = {name: CLASS_FORM[name] for name in ["name", "students"]}
    link = client.post("/class/new", data=form).headers["location"]
    assert "Week 2 of 16" in client.get(link).text


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        ({"name": ""}, "name", "Enter a name for the class"),
        ({"weeks": "13"}, "weeks", "Pick 12, 16, 20 or 24 weeks"),
        ({"weeks": "many"}, "weeks", "Pick 12, 16, 20 or 24 weeks"),
        ({"students": "Ana\n<b>\nana"}, "students", "this name: ana"),
        ({"students": ""}, "students", "at least one student"),
    ],
)
def test_a_mistake_in_a_new_class_keeps_what_was_typed(
    client, changes, field, message
) -> None:
    typed = {"name": 'The "A" team', "weeks": "20", "students": "Ana\nBen", **changes}
    response = client.post("/class/new", data=typed)
    page = response.text

    assert response.status_code == 422
    problem = re.search(rf'id="{field}-problem">(.*?)</p>', page)
    assert message in unescape(problem[1])
    assert f'aria-describedby="{field}-problem' in page
    assert re.search(r'name="name" value="([^"]*)"', page)[1] == typed["name"].replace(
        '"', "&#34;"
    )
    assert (
        unescape(re.search(r"<textarea[^>]*>\n(.*?)</textarea>", page, re.S)[1])
        == (typed["students"])
    )
    assert "<b>" not in page
    if field != "weeks":
        assert checked(page, "weeks") == ["20"]
    assert not any(every_row().values())


def test_students_can_be_added_from_the_teachers_page(client) -> None:
    teacher_link = new_class(client)

    refused = client.post(f"{teacher_link}/students", data={"students": "Dee\nana"})
    assert refused.status_code == 422
    assert "Already used in this class: ana" in refused.text
    assert "Dee\nana</textarea>" in refused.text
    assert len(student_links(client, teacher_link)) == 3

    added = client.post(f"{teacher_link}/students", data={"students": "Dee"})
    assert added.headers["location"] == f"{teacher_link}/students#student-4"
    assert len(student_links(client, teacher_link)) == 4


def test_the_page_says_when_students_can_no_longer_be_added(client) -> None:
    teacher_link = new_class(client)
    with get_db_context() as db:
        db.scalars(select(Game)).one().week = FIRST_WEEK + 1

    late = client.post(f"{teacher_link}/students", data={"students": "Dee"})
    page = client.get(f"{teacher_link}/students")

    assert (late.status_code, page.status_code) == (409, 200)
    for each in [late, page]:
        assert "no more students can be added" in each.text
        assert 'name="students"' not in each.text
    assert len(student_links(client, teacher_link)) == 3


def test_a_replaced_link_stops_working_at_once(client) -> None:
    teacher_link = new_class(client)
    ana, ben, chi = student_links(client, teacher_link)

    replaced = client.post(f"{teacher_link}/students", data={"replace": "2"})
    assert replaced.headers["location"] == f"{teacher_link}/students#student-2"
    page = client.get(f"{teacher_link}/students").text
    row = page.split('id="student-2"')[1].split("</tr>")[0]
    assert "This link is new" in row
    assert page.count("This link is new") == 1
    assert "This link is new" not in client.get(f"{teacher_link}/students").text

    now = student_links(client, teacher_link)
    assert [now[0], now[2]] == [ana, chi]
    assert client.get(ben).status_code == 404
    assert "Welcome, Ben" in client.get(now[1]).text


@pytest.mark.parametrize("number", ["9", "0", "", "two", "9" * 5000])
def test_replacing_a_link_nobody_has_changes_nothing(client, number) -> None:
    teacher_link = new_class(client)
    before = every_row()
    response = client.post(f"{teacher_link}/students", data={"replace": number})
    assert response.headers["location"] == f"{teacher_link}/students"
    assert every_row() == before


def test_a_students_first_visit_names_their_company(client) -> None:
    teacher_link = new_class(client)
    ana, ben, _ = student_links(client, teacher_link)

    first = client.get(ana).text
    assert "Welcome, Ana" in first
    assert "Until you pick one, your class sees your own name." in first
    refused = client.post(ana, data={"company_name": "  "})
    assert refused.status_code == 422
    assert "Enter a name for the company" in refused.text

    named = client.post(ana, data={"company_name": "Acme <Works>"})
    assert named.headers["location"] == ana
    plant = client.get(ana).text
    assert "Acme &lt;Works&gt;" in plant
    assert "Ana, week 2 of 16, the truck leaves in 2 weeks" in plant

    again = client.post(ana, data={"company_name": "Other"})
    assert again.status_code == 303
    page = words(client.get(f"{teacher_link}/students").text)
    assert "Acme <Works>" in page
    assert "Other" not in page
    assert page.count("Not yet") == 2
    taken = client.post(ben, data={"company_name": "acme <works>"})
    assert "already used" in taken.text
    assert 'value="acme &lt;works&gt;"' in taken.text


def test_playing_alone_starts_with_every_rival_ticked(client) -> None:
    form = client.get("/solo/new").text
    assert checked(form, "rivals") == list(RIVAL_COMPANIES)
    assert checked(form, "weeks") == ["8"]
    for company in RIVAL_COMPANIES.values():
        assert company in unescape(form)

    page = client.get(new_solo(client), params={"view": "floor"}).text
    assert "Harbor Works" in page
    assert "Single player" in page
    assert "Week 2 of 8, truck in 2 weeks" in page


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"company_name": ""}, "company_name"),
        ({"weeks": ""}, "weeks"),
        ({"rivals": []}, "rivals"),
        ({"rivals": ["balanced", "unknown"]}, "rivals"),
    ],
)
def test_a_mistake_in_a_solo_game_keeps_what_was_typed(client, changes, field) -> None:
    typed = {"company_name": "Acme", "weeks": "16", "rivals": ["aggressive"], **changes}
    response = client.post("/solo/new", data=typed)

    assert response.status_code == 422
    assert f'id="{field}-problem"' in response.text
    assert f'name="company_name" value="{typed["company_name"]}"' in response.text
    kept = [style for style in typed["rivals"] if style in RIVAL_COMPANIES]
    assert checked(response.text, "rivals") == kept
    if field != "weeks":
        assert checked(response.text, "weeks") == ["16"]


def test_what_is_said_about_a_rival_comes_from_its_settings() -> None:
    styles = get_default_config().rivals
    assert set(RIVAL_COMPANIES) == set(styles)
    assert [rival_habits(style) for style in RIVAL_COMPANIES] == [
        "Runs a machine 40 hours a week at most. Trains one worker at a time.",
        "Runs a machine 48 hours a week at most. Trains two workers at a time.",
        "Runs a machine 60 hours a week at most. Trains the whole crew at a time.",
    ]
    assert styles["aggressive"].trainees_per_week == 9


METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD", "BREW"]


@pytest.mark.parametrize(
    ("every", "class_words", "solo_words"),
    [
        (4, "12 weeks, three trucks", "8 weeks, two trucks"),
        (2, "12 weeks, six trucks", "8 weeks, four trucks"),
        (1, "12 weeks, 12 trucks", "8 weeks, 8 trucks"),
    ],
)
def test_the_lengths_count_trucks_by_the_rules(
    monkeypatch, every, class_words, solo_words
) -> None:
    rules = get_default_config().merge({"simulation": {"shipping_frequency": every}})
    monkeypatch.setattr(front, "get_default_config", lambda: rules)
    assert class_choices()[12] == class_words
    assert solo_choices() == {8: solo_words, 16: "16 weeks, a full course"}


def test_every_link_that_does_not_work_looks_the_same(client) -> None:
    teacher_link = new_class(client)
    ana, *_ = student_links(client, teacher_link)
    client.post(f"{teacher_link}/students", data={"replace": "1"})
    new_ana = student_links(client, teacher_link)[0]
    addresses = [
        ana,
        f"/s/{teacher_link.removeprefix('/t/')}",
        f"/t/{new_ana.removeprefix('/s/')}",
        "/s/made-up",
        "/t/made-up",
        "/s/made-up/",
        "/s/made-up/reports/1",
        "/s/made-up/plan",
        "/s/made-up/plan/",
        f"{new_ana}/other",
        f"{teacher_link}/plan",
        f"{teacher_link}/students/",
        "/t/made-up/rules",
        "/t/a%2Fb",
        "/s/%00%F0%9F",
        "/s/",
        "/t/",
    ]
    model = client.get("/s/none")
    assert model.status_code == 404
    text = words(model.text)
    assert "This link doesn't work" in text
    assert "ask your teacher for a new one" in text
    for private in ["Ana", "Monday"]:
        assert private not in text

    for address in addresses:
        for method in METHODS:
            answer = client.request(method, address)
            assert answer.status_code == 404, (method, address)
            assert answer.headers == model.headers, (method, address)
            assert answer.content == (b"" if method == "HEAD" else model.content)
        broken_form = client.post(
            address,
            content=b"not a form",
            headers={"content-type": "multipart/form-data; boundary=x"},
        )
        assert broken_form.status_code == 404
        assert broken_form.content == model.content


def test_private_pages_are_not_kept_or_passed_on(client) -> None:
    teacher_link = new_class(client)
    ana = student_links(client, teacher_link)[0]
    solo = new_solo(client)
    answers = [
        client.get(teacher_link),
        client.get(solo),
        client.get(f"{solo}/plan"),
        client.post(f"{solo}/plan", data={}),
        client.get(f"{solo}/reports/1"),
        client.get(f"{solo}/reports/9"),
        client.get(ana),
        client.head(ana),
        client.post(ana, data={"company_name": ""}),
        client.post(ana, data={"company_name": "Acme"}),
        client.post(f"{teacher_link}/students", data={"replace": "9"}),
        client.get("/s/made-up"),
    ]
    for answer in answers:
        assert answer.headers["referrer-policy"] == "no-referrer"
        assert answer.headers["cache-control"] == "no-store"
        assert answer.headers["x-robots-tag"] == "noindex"
    assert "cache-control" not in client.get("/static/css/game.css").headers


def test_a_preview_of_a_link_is_not_a_visit(client) -> None:
    ana = student_links(client, new_class(client))[0]
    assert client.head(ana).status_code == 200
    with get_db_context() as db:
        plant = find_plant(db, ana.removeprefix("/s/"))
        assert plant.last_visit is None
    client.get(ana)
    with get_db_context() as db:
        assert find_plant(db, ana.removeprefix("/s/")).last_visit is not None


def test_a_teachers_page_holds_only_that_class(client) -> None:
    monday = new_class(client)
    tuesday = new_class(client, name="Tuesday class", students="Zoe")
    for page in ["", "/standings", "/students", "/rules"]:
        assert "Zoe" not in client.get(monday + page).text
    with get_db_context() as db:
        zoe = find_class(db, tuesday.removeprefix("/t/")).plants[0].key
    assert zoe not in client.get(f"{monday}/students").text


def test_names_are_shown_as_typed_and_never_run(client) -> None:
    sneaky = "<script>alert(1)</script>"
    quoted = 'O\'Neil "Ace" & <b>Co</b>'
    teacher_link = new_class(client, name=sneaky, students=f"{sneaky}\n{quoted}")
    first, second = student_links(client, teacher_link)
    client.post(first, data={"company_name": "<img src=x onerror=alert(1)>"})

    for address in [teacher_link, first, second, f"{first}/reports/1"]:
        page = client.get(address).text
        for raw in [sneaky, "<img src=x", "<b>Co", 'data-student="O\'Neil "']:
            assert raw not in page, (address, raw)
    names = re.findall(
        r'data-student="([^"]*)"', client.get(f"{teacher_link}/students").text
    )
    assert [unescape(name) for name in names] == [sneaky, quoted]


def fails(*_: object) -> None:
    raise RuntimeError("planted")


@pytest.mark.parametrize("area", ["s", "t"])
def test_a_server_error_keeps_its_headers_and_the_look(
    tmp_path, monkeypatch, area
) -> None:
    use_new_database(tmp_path, monkeypatch)
    monkeypatch.setattr("web.routes.plant.find_plant", fails)
    monkeypatch.setattr("web.routes.teacher.find_class", fails)
    with TestClient(app, raise_server_exceptions=False) as client:
        for method in ["GET", "POST"]:
            answer = client.request(method, f"/{area}/any-key")
            assert answer.status_code == 500
            assert answer.headers["referrer-policy"] == "no-referrer"
            assert answer.headers["cache-control"] == "no-store"
            assert answer.headers["x-robots-tag"] == "noindex"
            assert "Something went wrong" in words(answer.text)
            assert "/static/css/game.css" in answer.text
            assert "planted" not in answer.text
            assert "any-key" not in answer.text
