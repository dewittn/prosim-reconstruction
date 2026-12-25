import json
import re
from html import unescape

import pytest

from tests.rounds import a_class, play_weeks
from tests.site import words
from tests.test_ending import finished, how_it_went
from tests.test_finished_game import kept, solo_finished
from tests.test_teacher_pages import part
from web.database.session import get_db_context
from web.games.models import Game, NamesShown, View

LONG_COMPANY = "W" * 40
LONG_STUDENT = "M" * 60


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def big_screen(client, game: Game) -> str:
    page = client.get(f"/t/{game.teacher_key}/winners")
    assert page.status_code == 200
    return page.text


def after_asking(client, game: Game) -> str:
    address = f"/t/{game.teacher_key}/winners"
    client.get(address)
    answer = client.post(address, data={"do": "show"})
    if game.names_shown != NamesShown.OWN_PLACE:
        assert plates(answer.text) == plates(big_screen(client, game))
        return answer.text
    assert (answer.status_code, answer.headers["location"]) == (303, address)
    return big_screen(client, game)


def plates(page: str) -> list[str]:
    listed = part(page, '<ol class="plates', "</ol>")
    return [words(each) for each in re.findall(r"<li.*?</li>", listed, re.S)]


def on_the_podium(page: str) -> list[tuple[int, list[str]]]:
    [found] = re.findall(r'data-podium="(.*?)"', page)
    steps = json.loads(unescape(found))
    assert all(set(step) == {"place", "people"} for step in steps)
    return [(step["place"], step["people"]) for step in steps]


@pytest.mark.parametrize(
    ("scores", "podium"),
    [
        ([60, 71.84, 50, 40], [(1, [2]), (2, [1]), (3, [3])]),
        ([70, 70, 60, 50], [(1, [1, 2]), (3, [3])]),
        ([70, 60, 60, 50], [(1, [1]), (2, [2, 3])]),
        ([70, 65, 60, 60, 60], [(1, [1]), (2, [2]), (3, [3, 4, 5])]),
        ([70, 70, 70, 60], [(1, [1, 2, 3])]),
        ([70, 60], [(1, [1]), (2, [2])]),
        ([70], [(1, [1])]),
        ([70] * 25, [(1, list(range(1, 26)))]),
    ],
)
def test_everyone_placed_first_to_third_is_on_their_step(
    client, db, scores, podium
) -> None:
    game = finished(db, scores)
    page = big_screen(client, game)
    expected = [(place, [f"student-{each}" for each in on]) for place, on in podium]
    assert on_the_podium(page) == expected
    assert on_the_podium(how_it_went(client, game.plants[-1])) == expected
    for plate, (place, numbers) in zip(plates(page), podium, strict=True):
        assert plate.startswith({1: "1st", 2: "2nd", 3: "3rd"}[place] + " place")
        assert re.findall(r"Company (\d+)", plate) == [str(each) for each in numbers]
        assert plate.endswith(f"{scores[numbers[0] - 1]:.1f}%")


@pytest.mark.parametrize("names", list(NamesShown))
def test_students_are_named_only_when_the_class_rule_says_so(client, db, names) -> None:
    game = finished(db, [70, 60, 50], names=names)
    game.plants[1].company_name = None
    db.commit()
    page = after_asking(client, game)
    if names == NamesShown.STUDENT:
        assert plates(page)[0] == "1st place Company 1 Student 1 70.0%"
        assert plates(page)[1] == "2nd place Student 2 60.0%"
        assert 'data-said="1st place: Company 1 (Student 1), 70.0%."' in page
    else:
        assert plates(page)[1] == "2nd place Company 2 60.0%"
        assert 'data-said="2nd place: Company 2, 60.0%."' in page
        assert "Student 1" not in page and "Student 2" not in page


def test_the_own_place_rule_asks_before_it_shows_anyone(client, db) -> None:
    game = finished(db, [71.3, 62.4, 53.5], names=NamesShown.OWN_PLACE)
    address = f"/t/{game.teacher_key}/winners"
    asked = big_screen(client, game)
    assert "students see only their own place" in words(asked)
    for secret in ["Company", "Student 1", "71.3", "data-podium", "student-"]:
        assert secret not in asked
    unsure = client.post(address, data={"do": "anything"})
    assert (unsure.status_code, unsure.headers["location"]) == (303, address)
    before = kept(game.id)
    shown = after_asking(client, game)
    assert [each[:3] for each in plates(shown)] == ["1st", "2nd", "3rd"]
    assert kept(game.id) == before
    assert "Company" not in big_screen(client, game)
    for plant in game.plants:
        page = how_it_went(client, plant)
        assert "data-podium" not in page and "finale.js" not in page


@pytest.mark.parametrize("names", list(NamesShown))
def test_the_projected_pages_hold_no_key(client, db, names) -> None:
    game = finished(db, [70, 60, 50], names=names)
    for page in [big_screen(client, game), after_asking(client, game)]:
        for key in [game.teacher_key, *(plant.key for plant in game.plants)]:
            assert key not in page
        assert 'action="standings"' in page


def test_a_browser_without_cookies_is_answered_at_once(client, db) -> None:
    game = finished(db, [70, 60, 50], names=NamesShown.OWN_PLACE)
    address = f"/t/{game.teacher_key}/winners"
    asked = client.get(address)
    cookie = asked.headers["set-cookie"]
    assert cookie == f"keeps_cookies=yes; HttpOnly; Path={address}; SameSite=lax"
    client.cookies.clear()
    shown = client.post(address, data={"do": "show"})
    assert shown.status_code == 200
    assert "set-cookie" not in shown.headers
    assert len(plates(shown.text)) == 3
    for asking in ["", "?do=show"]:
        client.cookies.clear()
        assert "data-podium" not in client.get(address + asking).text
        assert "data-podium" not in client.get(address + asking).text


def test_a_preview_does_not_use_up_the_answer(client, db) -> None:
    game = finished(db, [70, 60], names=NamesShown.OWN_PLACE)
    address = f"/t/{game.teacher_key}/winners"
    client.get(address)
    client.post(address, data={"do": "show"})
    assert "data-podium" not in client.head(address).text
    assert len(plates(big_screen(client, game))) == 2


@pytest.mark.parametrize(
    ("scores", "is_crowded", "is_alone"),
    [
        ([70] * 3, False, False),
        ([70] * 4, True, True),
        ([70, *[60] * 4], True, False),
        ([70], False, False),
    ],
)
def test_a_crowded_place_gets_smaller_letters_and_the_room_there_is(
    client, db, scores, is_crowded, is_alone
) -> None:
    page = big_screen(client, finished(db, scores))
    [look] = re.findall(r'<ol class="(plates[^"]*)"', page)
    assert ("alone" in look) == is_alone
    assert (" crowded" in page) == is_crowded


def test_there_are_no_winners_before_the_end(client, db) -> None:
    game = a_class(db, 3, View.FLOOR)
    play_weeks(db, game, 1)
    address = f"/t/{game.teacher_key}"
    asked = client.get(f"{address}/winners")
    assert (asked.status_code, asked.headers["location"]) == (303, address)
    told = client.post(f"{address}/winners", data={"do": "show"}, follow_redirects=True)
    assert "data-podium" not in told.text
    assert "/winners" not in client.get(f"{address}/standings").text


def test_the_finished_page_leads_to_the_winners(client, db) -> None:
    game = finished(db, [70, 60, 50])
    page = client.get(f"/t/{game.teacher_key}/standings").text
    link = f'href="/t/{game.teacher_key}/winners">Show the winners on the big screen<'
    assert link in page
    banner = words(part(big_screen(client, game), "<h1>", "</header>"))
    assert banner == "Monday class 3 companies, 2 weeks"
    alone = finished(db, [70])
    assert "1 company, 2 weeks" in words(big_screen(client, alone))


def test_long_and_awkward_names_are_shown_whole(client, db) -> None:
    game = finished(db, [70, 60], names=NamesShown.STUDENT)
    first, second = game.plants
    first.company_name, first.student_name = LONG_COMPANY, LONG_STUDENT
    second.company_name = '"><script>alert(1)</script>'
    db.commit()
    page = big_screen(client, game)
    assert plates(page)[0] == f"1st place {LONG_COMPANY} {LONG_STUDENT} 70.0%"
    assert "<script>alert" not in page


def test_a_solo_podium_has_the_rivals_on_it(client, db) -> None:
    player = solo_finished(db)
    steps = on_the_podium(how_it_went(client, player))
    people = [who for _place, there in steps for who in there]
    assert sorted(people) == ["aggressive", "conservative", "student-1"]
