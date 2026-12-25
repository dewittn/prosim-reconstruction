import json
import re
from html import unescape

import pytest

from tests.rounds import a_class, choose_for_missing, play_weeks, send_all, set_clock
from tests.saved_games import every_row
from tests.site import new_solo, rows, sheet_mistakes, typed_plan, words
from tests.visits import tries
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import FillIn, Game, NamesShown, Plant
from web.games.plans import Progress, progress
from web.games.problems import GameOver
from web.games.rules import choose_due_time, choose_names_shown, choose_when_missing
from web.games.running import run_week, send_results, undo_run
from web.games.sending import save_work
from web.games.snapshot import take_snapshot
from web.games.standings import class_standings
from web.student_week import what_was_filled_in

MONDAY = "2027-01-11T15:05:00+00:00"
SATURDAY = "2027-01-16T15:05:00+00:00"


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def link(plant: Plant) -> str:
    return f"/s/{plant.key}"


def this_week(client, plant: Plant) -> str:
    page = client.get(link(plant)).text
    return words(page.split("<div data-status>")[1].split('<div class="paper">')[0])


def is_locked(page: str) -> bool:
    boxes = re.findall(r"<(?:input|select) class=\"c\"[^>]*>", page)
    disabled = [" disabled" in box for box in boxes]
    assert len(boxes) == 43
    assert len(set(disabled)) == 1
    assert ("data-plan" in page) != disabled[0]
    return disabled[0]


def change(client, plant: Plant, do: str, week: int = 2, **changes: str):
    form = {**typed_plan(week, **changes), "do": do}
    return client.post(f"{link(plant)}/plan", data=form)


def based_on(page: str) -> str:
    found = re.search(r'name="based_on" value="(\w*)"', page)
    assert found
    return found[1]


def budget(page: str) -> str:
    found = re.search(r'id="quality_budget"[^>]*value="([^"]*)"', page)
    assert found
    return found[1]


def says_saved(page: str) -> bool:
    return bool(re.search(r"data-save-state>Saved\.</p>", page))


def news(client, plant: Plant, week: int = 2) -> dict[str, str]:
    return client.get(f"{link(plant)}/news?week={week}").json()


def test_a_plan_is_saved_sent_taken_back_and_sent_again(client, db) -> None:
    game = a_class(db, 3)
    ana, ben, _ = game.plants
    assert this_week(client, ana).startswith("You haven't sent your week 2 plan yet.")
    assert not says_saved(client.get(link(ana)).text)

    saved = change(client, ana, "save", quality_budget="612")
    assert saved.headers["location"] == link(ana)
    form = client.get(link(ana)).text
    assert says_saved(form)
    assert budget(form) == "612"
    assert not is_locked(form)
    assert "You haven't sent your week 2 plan yet." in this_week(client, ana)

    assert change(client, ana, "send").headers["location"] == link(ana)
    told = this_week(client, ana)
    assert "Your week 2 plan is in." in told
    assert "1 of 3 companies are in." in told
    for name in ["Ben", "Student", "Company"]:
        assert name not in told
    assert client.get(f"{link(ana)}/plan").headers["location"] == link(ana)
    page = client.get(link(ana)).text
    assert is_locked(page)
    assert budget(page) == "750"
    assert "companies are in" not in this_week(client, ben)

    back = change(client, ana, "take back")
    assert back.headers["location"] == link(ana)
    assert budget(client.get(link(ana)).text) == "750"
    change(client, ana, "send", quality_budget="800")
    db.expire_all()
    [plan] = ana.plans
    assert plan.decisions.quality_budget == 800
    assert (game.week, game.is_run) == (2, False)


def test_a_plan_with_mistakes_is_saved_but_not_sent(client, db) -> None:
    ana = a_class(db, 1).plants[0]
    refused = change(client, ana, "send", m3_hours="7", quality_budget="431")
    assert refused.headers["location"] == f"{link(ana)}?check=1"
    page = client.get(refused.headers["location"]).text
    assert "Your week 2 plan wasn't sent.</b> 1 box needs a change." in page
    assert sheet_mistakes(page) == {"m3_hours": "Hours: Enter 0, or 20 to 60."}
    assert says_saved(page)
    assert budget(page) == "431"
    assert not is_locked(page)
    too_long = change(client, ana, "save", quality_budget="4" * 101)
    assert too_long.status_code == 422
    assert "Your week 2 plan wasn't saved or sent.</b> 1 box" in too_long.text
    assert sheet_mistakes(too_long.text) == {
        "quality_budget": "Enter at most 100 characters."
    }
    assert budget(too_long.text) == "4" * 101
    assert not says_saved(too_long.text)


@pytest.mark.parametrize("is_solo", [False, True])
@pytest.mark.parametrize("do", ["save", "send"])
def test_an_older_page_never_covers_newer_work(client, db, do, is_solo) -> None:
    ana = (
        find_plant(db, new_solo(client).removeprefix("/s/"))
        if is_solo
        else a_class(db, 1).plants[0]
    )
    opened = based_on(client.get(link(ana)).text)
    change(client, ana, "save", quality_budget="200", based_on=opened)
    before = every_row()["plans"]

    late = change(client, ana, do, quality_budget="100", based_on=opened)

    assert late.status_code == 409
    assert "changed in another window" in late.text
    assert "data-waits" in late.text
    assert not says_saved(late.text)
    assert budget(late.text) == "100"
    assert every_row()["plans"] == before
    again = based_on(late.text)
    pressed = change(client, ana, do, quality_budget="100", based_on=again)
    assert pressed.status_code == 303
    db.expire_all()
    assert ana.plans[0].work["quality_budget"] == "100"


def test_a_sent_plan_is_not_covered_by_an_older_page(client, db) -> None:
    ana = a_class(db, 2).plants[0]
    change(client, ana, "send")
    before = every_row()["plans"]
    for do in ["save", "send"]:
        late = change(client, ana, do, quality_budget="1", based_on="")
        assert late.status_code == 409
        assert "has already been sent. Take it back to change it" in late.text
        assert "Take it back and edit</button>" in late.text
        assert is_locked(late.text)
    assert every_row()["plans"] == before


def test_an_unknown_press_changes_nothing(client, db) -> None:
    ana = a_class(db, 1).plants[0]
    before = every_row()["plans"]
    assert change(client, ana, "nothing").headers["location"] == link(ana)
    assert every_row()["plans"] == before


def test_while_a_week_is_run_each_student_is_told_whether_their_plan_is_in(
    client, db
) -> None:
    game = a_class(db, 3)
    sent, started, idle = game.plants
    assert change(client, sent, "send").status_code == 303
    change(client, started, "save", quality_budget="431", m3_hours="7")
    run_week(db, game, 2, choose_for_missing(game))

    for plant in game.plants:
        assert what_was_filled_in(plant, 2) == ""
        told = this_week(client, plant)
        own = "Week 2 is being run. Plans are locked."
        none = "You didn't send a week 2 plan. The week is being run without it."
        end = "Results arrive when your teacher sends them."
        draft = "This is the plan you started. It wasn't sent."
        if plant is sent:
            assert told.startswith("In, ")
            assert told.endswith(f"{own} {end}")
        else:
            assert told == f"{none} {end}{f' {draft}' if plant is started else ''}"
        assert is_locked(client.get(link(plant)).text)
        assert "Take it back" not in told
        assert client.get(f"{link(plant)}/plan").headers["location"] == link(plant)
        assert client.get(f"{link(plant)}/reports/2").status_code == 404
        assert news(client, plant)["plan"].startswith("Week 2 is being run")
        for do in ["save", "send", "take back"]:
            late = change(client, plant, do)
            assert late.status_code == 409
            assert "Week 2 is being run, so its plans can't be changed" in unescape(
                late.text
            )
    assert budget(client.get(link(started)).text) == "431"
    assert budget(client.get(link(idle)).text) == "750"
    checked = client.get(f"{link(started)}?check=1").text
    assert is_locked(checked)
    assert sheet_mistakes(checked) == {}
    everything = [client.get(link(plant)).text for plant in (started, idle)]
    marks = [re.findall(r'data-mark="(\w+)"', page) for page in everything]
    assert marks[0] == marks[1]
    for page in everything:
        assert "repeat" not in page
        assert "idle" not in page

    undo_run(db, game, 2)
    assert "Your week 2 plan is in." in this_week(client, sent)
    started_page = client.get(link(started)).text
    assert budget(started_page) == "431"
    assert not is_locked(started_page)
    assert "haven't sent your week 2 plan" in this_week(client, idle)


@pytest.mark.parametrize(
    ("how", "told"),
    [
        (FillIn.REPEAT, "chose to repeat the week before"),
        (FillIn.IDLE, "chose to leave your plant idle"),
    ],
)
def test_the_report_says_when_a_plan_was_filled_in(client, db, how, told) -> None:
    game = a_class(db, 2)
    ana, ben = game.plants
    send_all(db, game, but=(1,))
    run_week(db, game, 2, choose_for_missing(game, how))
    send_results(db, game, 2)
    mine = words(client.get(f"{link(ana)}/reports/2").text)
    assert "You didn't send a plan for week 2. Your teacher ran the week" in mine
    assert told in mine
    assert "didn't send" not in words(client.get(f"{link(ben)}/reports/2").text)
    assert "didn't send" not in words(client.get(f"{link(ana)}/reports/1").text)


def test_unsent_work_can_be_the_start_of_the_next_plan(client, db) -> None:
    game = a_class(db, 2)
    ana, ben = game.plants
    change(client, ana, "save", quality_budget="431")
    run_week(db, game, 2, choose_for_missing(game))
    assert "week 2 plan and didn't send" not in client.get(link(ana)).text
    send_results(db, game, 2)

    usual = client.get(link(ana)).text
    assert "You started a week 2 plan and didn't send it." in unescape(usual)
    assert budget(usual) == "750"
    assert 'value="1" selected>Train' in usual
    before = every_row()["plans"]
    unsent = client.get(f"{link(ana)}?start=unsent").text
    assert budget(unsent) == "431"
    assert 'value="1" selected>Train' not in unsent
    assert not says_saved(unsent)
    assert "You started a week 2 plan" not in unsent
    assert every_row()["plans"] == before
    change(client, ana, "save", week=3, quality_budget="555")
    for page in ["", "?start=unsent"]:
        own = client.get(link(ana) + page).text
        assert budget(own) == "555"
        assert says_saved(own)
        assert "You started a week 2 plan" not in own
    bens = client.get(f"{link(ben)}?start=unsent").text
    assert "You started" not in bens
    assert "You didn't send a week 2 plan. Your teacher ran the week" in unescape(bens)
    assert budget(bens) == "750"


def test_students_see_when_plans_are_due(client, db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    ana = game.plants[0]
    assert "due" not in this_week(client, ana)
    choose_due_time(db, game, 4, "17:00", "America/New_York")
    due = "Friday, January 15 at 5:00 pm."
    assert f"Plans are due {due}" in this_week(client, ana)
    set_clock(monkeypatch, SATURDAY)
    late = this_week(client, ana)
    assert f"Plans were due {due} A late plan still counts" in late
    assert change(client, ana, "send").status_code == 303
    run_week(db, game, 2)
    assert "due" not in this_week(client, ana)


def test_the_news_changes_when_the_page_would(client, db) -> None:
    game = a_class(db, 3)
    ana, ben, _ = game.plants
    seen = [news(client, ana)["plant"]]
    assert news(client, ana)["saves"] == "0"
    change(client, ana, "save", quality_budget="612")
    assert news(client, ana)["saves"] == "1"

    def note(*, is_new: bool) -> None:
        now = news(client, ana)["plant"]
        assert (now not in seen) == is_new
        for page in ["/standings", "/reports/1"]:
            assert f'data-mark="{now}"' in client.get(link(ana) + page).text
        seen.append(now)

    change(client, ben, "send")
    note(is_new=False)
    change(client, ana, "send")
    note(is_new=True)
    assert "has been sent" in news(client, ana)["plan"]
    change(client, ben, "take back")
    note(is_new=True)
    run_week(db, game, 2, choose_for_missing(game))
    note(is_new=True)
    choose_names_shown(db, game, NamesShown.STUDENT)
    note(is_new=True)
    send_results(db, game, 2)
    note(is_new=True)
    assert "Week 2 is over." in news(client, ana)["plan"]
    assert news(client, ana, week=3)["plan"] == ""
    choose_names_shown(db, game, NamesShown.OWN_PLACE)
    note(is_new=True)
    finish(db, game)
    note(is_new=True)
    choose_names_shown(db, game, NamesShown.COMPANY)
    note(is_new=True)


def test_a_look_at_the_news_is_not_a_visit(client, db) -> None:
    game = a_class(db, 1)
    ana = game.plants[0]
    for look, expected in [("/news", Progress.NOT_OPENED), ("", Progress.OPENED)]:
        client.get(link(ana) + look)
        seat = take_snapshot(db, game).seats[0]
        assert progress(seat, game.opened_at) == expected


def chart_on(page: str) -> dict:
    found = re.search(r'data-chart="([^"]*)"', page)
    assert found
    return json.loads(unescape(found[1]))


@pytest.mark.parametrize("names", list(NamesShown))
def test_a_small_class_sees_what_the_rule_allows(client, db, names) -> None:
    game = a_class(db, 4)
    play_weeks(db, game, 2)
    choose_names_shown(db, game, names)
    ana = game.plants[0]
    page = client.get(f"{link(ana)}/standings").text
    table = rows(page, "After week 3")
    everyone = class_standings(take_snapshot(db, game)).rows
    shown = [
        row for row in everyone if names != NamesShown.OWN_PLACE or row.number == 1
    ]

    assert [(int(row[0].split()[0]), row[2]) for row in table] == [
        (row.place, f"{row.efficiency:.1f}%") for row in shown
    ]
    moves = {row.number: row.movement for row in everyone}
    for cells, row in zip(table, shown, strict=True):
        places = moves[row.number]
        moved = f" up {places}" if places > 0 else f" down {-places}" if places else ""
        assert cells[0] == f"{row.place}{moved}"
    assert ("Student 2" in page) == (names == NamesShown.STUDENT)
    assert ("Company 2" in page) == (names != NamesShown.OWN_PLACE)
    mine = next(row for row in everyone if row.number == 1)
    alone = f"You are in place {mine.place} of 4."
    assert (alone in words(page)) == (names == NamesShown.OWN_PLACE)
    assert len(chart_on(page)["lines"]) == len(shown)
    assert chart_on(page)["picked"] == 1


def test_a_full_class_shows_the_top_and_the_nearest(client, db) -> None:
    game = a_class(db, 12)
    play_weeks(db, game, 2)
    order = [row.number for row in class_standings(take_snapshot(db, game)).rows]
    mine = game.plants[order[7] - 1]
    page = client.get(f"{link(mine)}/standings").text
    keys = re.findall(r'data-key="place-(\d+)"', page)
    assert [int(key) for key in keys] == [*order[:3], *order[6:9]]
    assert "Show all 12 companies" in page
    assert "The shaded band runs from" in page
    whole = client.get(f"{link(mine)}/standings?show=all").text
    keys = re.findall(r'data-key="place-(\d+)"', whole)
    assert [int(key) for key in keys] == order
    assert [line["number"] for line in chart_on(page)["lines"]] == [order[0], order[7]]
    for words_shown in ["Middle of class", "Lowest", "Highest"]:
        assert words_shown in page


def finish(db, game: Game) -> None:
    game.weeks = game.week - 1
    db.commit()


def test_a_finished_class_takes_no_plans(client, db) -> None:
    game = a_class(db, 2)
    choose_when_missing(db, game, "idle")
    play_weeks(db, game, 1)
    finish(db, game)
    ana = game.plants[0]
    assert client.get(link(ana)).headers["location"] == f"{link(ana)}/standings"
    page = client.get(f"{link(ana)}/standings").text
    assert "Student 1, finished after 2 weeks" in page
    assert "Final standings" in page
    assert client.get(f"{link(ana)}/plan").headers["location"] == link(ana)
    assert change(client, ana, "send", week=3).status_code == 409
    with pytest.raises(GameOver, match="ended after week 2"):
        save_work(db, ana, 3, {})


@pytest.mark.parametrize("has_work", [True, False])
def test_before_results_are_sent_nothing_tells_how_a_plan_was_filled_in(
    client, db, has_work
) -> None:
    game = a_class(db, 2)
    ana = game.plants[0]
    if has_work:
        change(client, ana, "save", quality_budget="431")

    def everything_told(how: FillIn) -> list[tuple]:
        run_week(db, game, 2, choose_for_missing(game, how))
        answers = tries(client, ana.key, week=2)
        undo_run(db, game, 2)
        return [
            (answer.status_code, dict(answer.headers), answer.text)
            for answer in answers
            if answer.url.path.startswith("/s/")
        ]

    everything_told(FillIn.REPEAT)
    repeated, idle = (everything_told(how) for how in FillIn)
    assert len(repeated) > 50
    assert repeated == idle


@pytest.mark.parametrize("do", ["save", "send"])
def test_a_box_too_long_gets_the_usual_answer_when_the_week_is_closed(
    client, db, do
) -> None:
    game = a_class(db, 1)
    ana = game.plants[0]
    too_long = "4" * 101

    def answer(week: int = 2) -> str:
        late = change(client, ana, do, week=week, quality_budget=too_long)
        assert late.status_code == 409
        assert "data-closed" in late.text
        assert "data-plan" not in late.text
        return unescape(late.text)

    change(client, ana, "send")
    assert "has already been sent" in answer()
    run_week(db, game, 2)
    assert "is being run" in answer()
    send_results(db, game, 2)
    finish(db, game)
    assert "The game ended after week 2." in answer(week=3)
