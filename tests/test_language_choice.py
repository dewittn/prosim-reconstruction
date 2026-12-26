import re
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select

from tests.languages import make_language, marked
from tests.pressing import press
from tests.rounds import SAME_LUCK, a_class, play_weeks, send_all
from tests.site import (
    CLASS_FORM,
    SOLO_FORM,
    new_class,
    new_solo,
    new_solo_with_offer,
    sheet_values,
    student_links,
    typed_plan,
    words,
)
from web import translations
from web.database.session import get_db_context
from web.games.links import find_class, find_plant
from web.games.models import Game, Plant
from web.games.rules import choose_due_time

IN_ESPERANTO = {"Accept-Language": "eo"}
WELCOME = marked("Welcome, Ana. You run your own plant in Monday class.")


def spoken(client, address: str, **headers: str) -> str:
    answer = client.get(address, headers=headers)
    [code] = re.findall(r'<html lang="([\w-]+)"', answer.text)
    assert ('src="/languages/' in answer.text) == (code != "en")
    return code


def offers(page: str) -> dict[str, str]:
    found = re.findall(
        r'<button[^>]*name="language" value="([^"]*)"[^>]*>([^<]*)</button>', page
    )
    return dict(found)


@pytest.fixture
def three(languages) -> None:
    make_language(languages, "fr", lambda text: f"[{text}]")


def every_page(client) -> Iterator[tuple[str, str]]:
    teacher = new_class(client)
    ana, _, _ = student_links(client, teacher)
    yield "naming page", ana
    client.post(ana, data={"company_name": "Acme"})
    solo = new_solo(client)
    yield "offer", new_solo_with_offer(client)
    guided = new_solo_with_offer(client)
    client.post(f"{guided}/week-1", data={"do": "start"})
    yield "week 1", f"{guided}/week-1"
    for name, plant in {"class": ana, "solo": solo}.items():
        for tab in ("", "/standings", "/reports/1"):
            yield f"{name} classic {tab}", plant + tab
    floor = new_solo(client)
    client.post(f"{floor}/view", data={"view": "floor"})
    for tab in ("", "/standings", "/reports/1"):
        yield f"floor {tab}", floor + tab
    yield "front", "/"


def test_with_english_alone_nothing_offers_a_language(
    client, tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(translations, "FOLDER", tmp_path)
    pages = [*every_page(client)]
    teacher = new_class(client)
    pages += [("new class", "/class/new"), ("rules", f"{teacher}/rules")]
    for name, address in pages:
        page = client.get(address, headers=IN_ESPERANTO).text
        assert 'name="language"' not in page, name
        assert 'id="languages"' not in page, name
        assert "/languages/" not in page, name
        assert '<html lang="en"' in page, name


def test_every_page_of_a_player_offers_every_language(client, languages) -> None:
    for name, address in every_page(client):
        answer = client.get(address)
        assert answer.status_code == 200, name
        found = offers(answer.text)
        assert found["eo"] == "Esperanto", name
        assert found["en"] == "English", name
        in_a_class = name == "naming page" or name.startswith("class")
        assert ("" in found) == in_a_class, name
        if in_a_class:
            assert found[""] == "Same as the class (English)"


def test_pressing_a_language_on_any_page_changes_it_and_nothing_else(
    client, languages
) -> None:
    for name, address in every_page(client):
        with get_db_context() as db:
            names = [plant.company_name for plant in db.scalars(select(Plant))]
        answer = press(client, address, "Esperanto")
        assert answer.status_code == (200 if name == "naming page" else 303), name
        assert answer.headers.get("location", address).split("?")[0] == address, name
        assert spoken(client, address) == "eo", name
        press(client, address, "English")
        assert spoken(client, address) == "en", name
        with get_db_context() as db:
            kept = [plant.company_name for plant in db.scalars(select(Plant))]
        assert kept == names, name


def test_the_front_page_choice_is_kept_in_this_browser(client, languages) -> None:
    assert spoken(client, "/") == "en"
    answer = press(client, "/", "Esperanto")
    assert (answer.status_code, answer.headers["location"]) == (303, "/")
    for page in ("/", "/class/new", "/solo/new", "/rules", "/week-1", "/s/nobody"):
        assert spoken(client, page) == "eo", page
    client.post("/language", data={"language": "nonsense"})
    assert spoken(client, "/") == "eo"
    client.post("/language", data={"language": "en"})
    assert spoken(client, "/", **IN_ESPERANTO) == "en"


@pytest.mark.parametrize(
    ("header", "code"),
    [
        ("eo", "eo"),
        ("EO-us", "eo"),
        ("de, eo;q=0.5, en;q=0.4", "eo"),
        ("en;q=0.4, eo;q=0.9", "eo"),
        ("en, eo;q=0.9", "en"),
        ("eo;q=0, en", "en"),
        ("de", "en"),
        (";;,q=,eo;q=lots", "en"),
        ("", "en"),
    ],
)
def test_a_new_visitor_is_met_in_their_browsers_language(
    client, languages, header, code
) -> None:
    assert spoken(client, "/", **{"Accept-Language": header}) == code


def test_a_cookie_that_means_nothing_counts_as_none(client, languages) -> None:
    client.cookies.set("language", "../../nonsense")
    assert spoken(client, "/", **IN_ESPERANTO) == "eo"


def test_shared_caches_keep_the_languages_apart(client, languages) -> None:
    for page in ("/", "/s/nobody"):
        vary = client.get(page).headers["vary"]
        assert "Cookie" in vary and "Accept-Language" in vary
    solo = new_solo(client)
    assert "Accept-Language" not in client.get(solo).headers.get("vary", "")
    assert "vary" not in client.get("/static/css/hud.css").headers


def test_news_of_a_practice_week_tells_the_settled_language(client, languages) -> None:
    headers = {**IN_ESPERANTO, "X-Page-Language": "en"}
    answer = client.get("/week-1/news", headers=headers)
    assert answer.json()["language"] == "eo"
    vary = {each.strip() for each in answer.headers["vary"].split(",")}
    assert vary == {"Cookie", "Accept-Language", "X-Page-Language"}


def test_a_solo_game_starts_in_the_language_of_the_page(client, languages) -> None:
    answer = client.post("/solo/new", data=SOLO_FORM, headers=IN_ESPERANTO)
    solo = answer.headers["location"]
    assert spoken(client, solo) == "eo"
    client.post(f"{solo}/week-1", data={"do": "leave"})
    client.post(f"{solo}/language", data={"language": "en"})
    assert spoken(client, solo, **IN_ESPERANTO) == "en"


def test_a_class_starts_in_the_language_picked_on_its_form(client, languages) -> None:
    form = client.get("/class/new", headers=IN_ESPERANTO).text
    assert 'value="eo" checked' in form
    refused = client.post(
        "/class/new", data={**CLASS_FORM, "name": "", "language": "eo"}
    )
    assert refused.status_code == 422
    assert 'value="eo" checked' in refused.text
    teacher = new_class(client, language="eo")
    for tab in ("", "/standings", "/students", "/rules"):
        assert spoken(client, teacher + tab) == "eo"
    ana, *_ = student_links(client, teacher)
    assert spoken(client, ana) == "eo"
    assert WELCOME in words(client.get(ana).text)


def test_the_teacher_changes_the_language_while_the_game_runs(
    client, languages
) -> None:
    teacher = new_class(client)
    ana, ben, chi = student_links(client, teacher)
    client.post(ben, data={"company_name": "Best"})
    client.post(f"{ben}/language", data={"language": "en"})
    rules = client.get(f"{teacher}/rules").text
    assert "Students start in this language, and each can pick their own." in rules

    saved = press(client, f"{teacher}/rules", "Save", "language", language="eo")
    assert saved.status_code == 303
    assert spoken(client, f"{teacher}/rules") == "eo"
    assert [spoken(client, each) for each in (ana, ben, chi)] == ["eo", "en", "eo"]

    wrong = client.post(f"{teacher}/rules", data={"rule": "language", "language": "xx"})
    assert wrong.status_code == 422
    assert marked("Pick one of the choices.") in words(wrong.text)
    assert spoken(client, teacher) == "eo"


def test_a_students_own_language_comes_before_every_other(client, three) -> None:
    teacher = new_class(client, language="fr")
    ana, *_ = student_links(client, teacher)
    client.post("/language", data={"language": "en"})
    assert spoken(client, ana, **IN_ESPERANTO) == "fr"
    client.post(f"{ana}/language", data={"language": "eo"})
    assert spoken(client, ana) == "eo"
    page = client.get(ana).text
    assert offers(page)[""] == marked("Same as the class (Français)")
    client.post(f"{ana}/language", data={"language": ""})
    assert spoken(client, ana) == "fr"
    client.post(f"{ana}/language", data={"language": "xx"})
    assert spoken(client, ana) == "fr"


def test_a_language_whose_file_is_gone_counts_as_not_set(client, three, languages):
    teacher = new_class(client, language="fr")
    ana, ben, _ = student_links(client, teacher)
    client.post(f"{ana}/language", data={"language": "eo"})
    with get_db_context() as db:
        find_plant(db, ana.removeprefix("/s/")).language = "xx"
        db.commit()
    assert spoken(client, ana) == "fr"
    with get_db_context() as db:
        find_class(db, teacher.removeprefix("/t/")).language = "xx"
        db.commit()
    assert [spoken(client, each) for each in (teacher, ana, ben)] == ["en"] * 3


def test_a_solo_game_cannot_follow_a_class(client, languages) -> None:
    solo = new_solo(client)
    client.post(f"{solo}/language", data={"language": "eo"})
    client.post(f"{solo}/language", data={"language": ""})
    assert spoken(client, solo) == "eo"


def test_a_name_being_typed_survives_the_change(client, languages) -> None:
    ana, *_ = student_links(client, new_class(client))
    page = press(client, ana, "Esperanto", company_name='Half "typed').text
    assert 'value="Half &#34;typed"' in page
    assert WELCOME in words(page)
    assert client.get(f"{ana}/language").headers["location"] == ana
    assert WELCOME in words(client.get(ana).text)
    empty = press(client, ana, "English", company_name="").text
    assert "Enter a name for the company." not in empty
    assert client.post(ana, data={"company_name": "Acme"}).status_code == 303


def test_a_half_typed_plan_survives_the_change_without_scripts(
    client, languages
) -> None:
    solo = new_solo(client)
    answer = press(client, solo, "Esperanto", m1_hours="lots", quality_budget="")
    assert answer.status_code == 303
    page = client.get(answer.headers["location"]).text
    assert '<html lang="eo"' in page
    kept = sheet_values(page)
    assert (kept["m1_hours"], kept["quality_budget"]) == ("lots", "")


def test_a_plan_changed_elsewhere_keeps_the_language_and_the_typing(
    client, languages
) -> None:
    solo = new_solo(client)
    client.post(f"{solo}/plan", data={**typed_plan(2), "do": "save"})
    form = {**typed_plan(2, m1_hours="31"), "based_on": "9", "language": "eo"}
    answer = client.post(f"{solo}/language", data=form)
    assert answer.status_code == 409
    assert '<html lang="en"' in answer.text
    assert sheet_values(answer.text)["m1_hours"] == "31"


@pytest.mark.parametrize(
    ("here", "lands"),
    [
        ("{home}/reports/1?week=1", "{home}/reports/1?week=1"),
        ("{home}?offer=1", "{home}?offer=1"),
        ("https://example.org/", "{home}"),
        ("//example.org", "{home}"),
        ("{home}x/plan", "{home}"),
        ("", "{home}"),
    ],
)
def test_the_change_comes_back_to_the_same_page(client, languages, here, lands) -> None:
    solo = new_solo(client)
    form = {"language": "eo", "here": here.format(home=solo)}
    answer = client.post(f"{solo}/language", data=form)
    assert answer.headers["location"] == lands.format(home=solo)


def test_scripts_are_told_what_happened(client, languages) -> None:
    solo = new_solo(client)
    script = {"X-From-Script": "1"}
    answer = client.post(f"{solo}/language", data={"language": "xx"}, headers=script)
    assert (answer.status_code, answer.json()) == (
        422,
        {"problem": "Pick one of the choices."},
    )
    client.post(f"{solo}/language", data={"language": "eo"}, headers=script)
    assert client.get(f"{solo}/news").json()["language"] == "eo"


def test_an_open_page_is_answered_in_the_language_it_is_in(client, languages) -> None:
    solo = new_solo(client)
    client.post(f"{solo}/plan", data={**typed_plan(2), "do": "save"})
    client.post(f"{solo}/language", data={"language": "eo"})
    stale = {**typed_plan(2, m1_hours="31"), "based_on": "9", "do": "save"}
    script = {"X-From-Script": "1"}
    changed = "Nothing was saved, because this plan was changed in another window"
    for spoken_there, code in (("en", "en"), ("eo", "eo"), ("xx", "eo")):
        headers = {**script, "X-Page-Language": spoken_there}
        page = client.post(f"{solo}/plan", data=stale, headers=headers).text
        assert f'<html lang="{code}" data-language="eo">' in page
        assert (f"«{changed}" in page) == (code == "eo")
        assert changed in page
        assert client.get(f"{solo}/news", headers=headers).json()["language"] == "eo"


def test_the_texts_for_scripts_are_kept_until_they_change(client, languages) -> None:
    page = client.get("/", headers=IN_ESPERANTO).text
    [address] = re.findall(r'<script src="(/languages/[^"]+)"', page)
    answer = client.get(address)
    assert "immutable" in answer.headers["cache-control"]
    assert "text/javascript" in answer.headers["content-type"]
    assert "whichForm" in answer.text
    old = client.get("/languages/eo.js?v=old")
    assert old.headers["cache-control"] == "no-cache"
    assert client.get("/languages/xx.js").status_code == 404


def test_reminders_speak_to_whoever_reads_them(client, languages) -> None:
    teacher = new_class(client, language="eo")
    ana, *_ = student_links(client, teacher)
    client.post(f"{ana}/language", data={"language": "en"})
    page = client.get(teacher).text
    assert "Hi Ana, your week 2 plan for Monday class isn&#39;t in yet." in page
    assert "«Hi Ana" not in page
    assert "«Hi Ben, your week 2 plan for Monday class isn&#39;t in yet.»" in page
    many = "\n".join(f"Student {number}" for number in range(30))
    page = client.get(new_class(client, language="eo", students=many)).text
    assert "«Hi, your week 2 plan for Monday class isn&#39;t in yet.»" in page
    assert spoken(client, teacher) == "eo"


def test_two_students_play_in_two_languages_at_once(client, languages) -> None:
    teacher = new_class(client)
    with get_db_context() as db:
        game = db.scalars(select(Game)).one()
        game.seed = SAME_LUCK
        game.names_shown = "own"
        db.commit()
    ana, ben, _ = student_links(client, teacher)
    for plant, language in ((ana, "eo"), (ben, "en")):
        client.post(plant, data={"company_name": plant[-5:]})
        client.post(f"{plant}/language", data={"language": language})
    with get_db_context() as db:
        for plant in db.scalars(select(Plant)):
            plant.company_name = f"Company {plant.number}"
        db.commit()
        play_weeks(db, db.scalars(select(Game)).one(), 1)

    def read(plant: str) -> list[str]:
        return [client.get(f"{plant}/standings").text for _ in range(20)]

    with ThreadPoolExecutor() as pool:
        in_esperanto, in_english = pool.map(read, (ana, ben))
    assert {'<html lang="eo"' in page for page in in_esperanto} == {True}
    assert {'<html lang="en"' in page for page in in_english} == {True}
    assert "«You are in place" in in_esperanto[0]
    assert "«" not in in_english[0]
    client.post(f"{ana}/language", data={"language": "en"})
    english = client.get(f"{ana}/reports/2").text
    client.post(f"{ana}/language", data={"language": "eo"})
    esperanto = client.get(f"{ana}/reports/2").text
    figures = re.compile(r"\d[\d,.]*")
    assert figures.findall(words(esperanto)) == figures.findall(words(english))
    assert marked("Total Costs") in esperanto


def test_a_language_never_makes_a_plant_look_changed(client, languages) -> None:
    with get_db_context() as db:
        game = a_class(db, 1)
        choose_due_time(db, game, 4, "17:00")
        send_all(db, game)
        news = f"/s/{game.plants[0].key}/news?week=2"
    answers = [
        client.get(news, headers={"X-Page-Language": language}).json()
        for language in ("en", "eo")
    ]
    assert answers[0]["plan"] != answers[1]["plan"]
    marks = {answer["plant"] for answer in answers}
    assert len(marks) == 1
