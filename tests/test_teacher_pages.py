import re
from datetime import UTC, datetime
from html import unescape
from statistics import median

import pytest

from tests.rounds import a_class, choose_for_missing, play_weeks, send_all, set_clock
from tests.site import checked, typed_plan, words
from web.database.session import get_db_context
from web.games.classes import start_class
from web.games.models import FillIn, Game
from web.games.results import truck_fill
from web.games.rules import choose_due_time, choose_when_missing, choose_when_run
from web.games.running import run_week, settle
from web.games.sending import save_work, send_plan, take_back
from web.games.snapshot import take_snapshot
from web.games.standings import class_standings
from web.reminders import reminder_for_one, reminder_for_several
from web.when import full_date, full_time, short_time, visit_day, wall_clock

NEW_YORK = "America/New_York"
MONDAY = "2027-01-11T15:05:00+00:00"
FRIDAY = "2027-01-15T22:00:00+00:00"
FRIDAY_AT_FIVE = (4, "17:00", NEW_YORK)


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def link(game: Game) -> str:
    return f"/t/{game.teacher_key}"


def part(page: str, start: str, end: str) -> str:
    return page.split(start, 1)[1].split(end, 1)[0]


def rack(page: str, side: str) -> str:
    return words(part(page, f'id="rack-{side}"', "</section>"))


def said(page: str) -> str:
    return words(part(page, '<p class="say" role="status">', "</p>"))


def button(page: str) -> str:
    return part(page, '<button class="run"', ">")


def test_each_tab_has_its_own_address_and_marks_itself(client, db) -> None:
    game = a_class(db, 3)
    for page, tab in [
        ("", "This week"),
        ("/standings", "Standings"),
        ("/students", "Students"),
        ("/rules", "Class rules"),
    ]:
        text = client.get(link(game) + page).text
        current = re.findall(r'<a [^>]*aria-current="page">.*?</a>', text)
        assert [words(each) for each in current] == [tab]


def test_cards_say_how_far_each_student_is(client, db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 4)
    ana, ben, chi, _ = game.plants
    client.get(f"/s/{ana.key}")
    save_work(db, ben, 2, {"quality_budget": "9"})
    send_all(db, game, but=(1, 2, 4))
    page = client.get(link(game)).text

    out = part(page, 'id="rack-out"', "</section>")
    lines = re.findall(r'data-line="(\d)">(.*?)</span>', out)
    assert [(number, unescape(line)) for number, line in lines] == [
        ("1", "Opened, no plan started"),
        ("2", "Plan started, not sent"),
        ("4", "Hasn't opened week 2"),
    ]
    assert "Student 3 Company 3 Mon 3:05 pm UTC See plan" in rack(page, "in")
    assert chi.shown_name in part(page, 'id="plans"', "</section>")


def test_the_run_button_says_whether_it_is_safe(client, db) -> None:
    game = a_class(db, 3)
    nobody = client.get(link(game)).text
    assert "disabled" in button(nobody)
    assert 'data-run="off"' in nobody
    assert said(nobody) == "Week 2 is open. No plans yet."
    assert "Run it without any plans" in nobody
    assert 'id="plans"' not in nobody

    send_all(db, game, but=(2, 3))
    some = client.get(link(game)).text
    assert "disabled" not in button(some)
    assert 'data-run="early"' in some
    assert said(some) == (
        "2 students aren't in yet. Running now would skip a week of their decisions."
    )
    assert "1 of 3 in" in words(some)
    assert "Run it without any plans" not in some

    send_all(db, game, but=(1, 2))
    one = client.get(link(game)).text
    assert said(one).startswith("Student 2 isn't in yet.")

    db.expire_all()
    send_all(db, game, but=(1, 3))
    everyone = client.get(link(game)).text
    assert 'data-run="ready"' in everyone
    assert said(everyone) == "Everyone is in. Safe to run week 2."
    assert "missing-plans" not in everyone


def test_a_full_class_shows_the_picked_card_and_the_weakest_plans(client, db) -> None:
    game = a_class(db, 12)
    send_all(db, game, but=(5,))
    page = client.get(link(game)).text
    assert "Pick a card to see more about a student." in page
    fills = [int(each) for each in re.findall(r"<td>(\d+)%</td>", page)]
    assert len(fills) == 6
    assert "Show all 11 plans" in page

    everyone = client.get(f"{link(game)}?plans=all").text
    all_fills = [int(each) for each in re.findall(r"<td>(\d+)%</td>", everyone)]
    assert all_fills == sorted(all_fills)
    assert (len(all_fills), all_fills[:6]) == (11, fills)

    waiting = client.get(f"{link(game)}?card=5").text
    assert "Student 5 Company 5 Hasn't opened week 2" in words(
        part(waiting, 'id="about"', "</div>")
    )
    sent = words(part(client.get(f"{link(game)}?card=3").text, 'id="about"', "</div>"))
    assert re.search(r"Truck forecast \d+% full\. [\d,]+ hours, 1 in training\.", sent)


@pytest.mark.parametrize("missing", [(2,), (1, 2, 3)])
def test_running_with_missing_plans_asks_first(client, db, missing) -> None:
    game = a_class(db, 3)
    send_all(db, game, but=missing)
    asked = client.post(link(game), data={"do": "run", "week": "2"})

    question = part(asked.text, 'id="missing-plans"', "</dialog>")
    assert part(asked.text, 'id="missing-plans"', ">").endswith("open")
    assert re.findall(r'name="missing" value="(\d)"', question) == [
        str(number) for number in missing
    ]
    assert checked(question, "choice") == ["repeat"]
    title = (
        "Student 2 hasn't sent a plan"
        if missing == (2,)
        else "3 students haven't sent a plan"
    )
    assert title in words(question)
    assert "The list changed" not in question

    form = {"do": "run", "week": "2", "choice": "idle", "missing": missing}
    ran = client.post(link(game), data=form)
    assert ran.headers["location"] == f"{link(game)}?just=ran"
    db.expire_all()
    assert [plant.number for plant in game.plants if plant.plans[0].filled_in] == [
        *missing
    ]
    assert "no plan, stood idle" in client.get(link(game)).text


def test_a_plan_taken_back_meanwhile_is_asked_about_again(client, db) -> None:
    game = a_class(db, 3)
    send_all(db, game, but=(2,))
    take_back(db, game.plants[0], 2)
    form = {"do": "run", "week": "2", "choice": "idle", "missing": "2"}

    again = client.post(link(game), data=form).text

    question = part(again, 'id="missing-plans"', "</dialog>")
    assert "The list changed while you were deciding" in question
    assert re.findall(r'name="missing" value="(\d)"', question) == ["1", "2"]
    db.expire_all()
    assert not game.is_run


def test_results_can_be_checked_undone_and_sent(client, db) -> None:
    game = a_class(db, 3)
    send_all(db, game)
    client.post(link(game), data={"do": "run", "week": "2"})
    page = words(client.get(link(game)).text)
    assert "Week 2 is ready to send Only you can see this." in page
    assert "Truck" not in part(client.get(link(game)).text, "<thead>", "</thead>")

    undone = client.post(link(game), data={"do": "undo", "week": "2"})
    assert undone.headers["location"] == link(game)
    assert "Everyone is in." in client.get(link(game)).text

    client.post(link(game), data={"do": "run", "week": "2"})
    sent = client.post(link(game), data={"do": "send", "week": "2"})
    assert sent.headers["location"] == f"{link(game)}?sent=2"
    after = words(client.get(sent.headers["location"]).text)
    assert "Week 2 is back with the class." in after
    assert "Week 3 of 16" in after


@pytest.mark.parametrize(
    ("form", "status", "answer"),
    [
        ({"do": "undo", "week": "2"}, 409, "hasn't been run"),
        ({"do": "send", "week": "2"}, 409, "hasn't been run"),
        ({"do": "run", "week": "9"}, 409, "week"),
        ({"do": "run"}, 409, "Nothing was changed"),
        ({"do": "nothing"}, 303, ""),
        ({}, 303, ""),
    ],
)
def test_a_late_press_changes_nothing(client, db, form, status, answer) -> None:
    game = a_class(db, 2)
    send_all(db, game)
    response = client.post(link(game), data=form)
    assert response.status_code == status
    if status == 409:
        problem = part(response.text, 'id="problem"', "</p>")
        assert answer in unescape(problem)
    db.expire_all()
    assert (game.week, game.is_run) == (2, False)


def test_a_failed_run_says_so_and_keeps_every_plan(client, db, monkeypatch) -> None:
    game = a_class(db, 2)
    send_all(db, game)

    def fails(*_: object) -> None:
        raise RuntimeError("planted")

    monkeypatch.setattr("web.games.running.Simulation.process_week", fails)
    response = client.post(link(game), data={"do": "run", "week": "2"})
    assert response.status_code == 500
    assert 'role="alert"' in response.text
    assert "planted" not in response.text
    db.expire_all()
    assert not game.is_run


def test_a_week_that_ran_by_itself_says_when(client, db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    choose_when_run(db, game, "auto")
    send_all(db, game)
    ready = said(client.get(link(game)).text)
    assert ready == "Everyone is in. Week 2 runs by itself Fri 5:00 pm, or run it now."
    set_clock(monkeypatch, "2027-01-16T09:00:00+00:00")
    assert (
        "Week 2 ran by itself on Friday at 5:00 pm. Check it, then send it."
        in client.get(link(game)).text
    )


def test_a_run_undone_and_pressed_again_did_not_run_by_itself(
    client, db, monkeypatch
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    choose_when_run(db, game, "auto")
    send_all(db, game)
    set_clock(monkeypatch, FRIDAY)
    assert "ran by itself" in client.get(link(game)).text
    client.post(link(game), data={"do": "undo", "week": "2"})
    client.post(link(game), data={"do": "run", "week": "2"})
    page = client.get(link(game)).text
    assert "Week 2 is ready to send" in page
    assert "by itself" not in page


def test_a_waiting_week_does_not_promise_to_run_by_itself(
    client, db, monkeypatch
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    choose_when_run(db, game, "auto")
    send_all(db, game, but=(2,))
    set_clock(monkeypatch, FRIDAY)
    settle(db, game)
    send_all(db, game, but=(1,))
    page = client.get(link(game)).text
    assert said(page) == "Everyone is in. Safe to run week 2."


def test_sent_times_are_told_in_the_zone_of_the_class(client, db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 1)
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    send_all(db, game)
    assert "Mon 10:05 am" in rack(client.get(link(game)).text, "in")
    student = words(client.get(f"/s/{game.plants[0].key}").text)
    assert "You sent it on Monday at 10:05 am." in student


def test_only_the_week_just_sent_is_told_as_sent(client, db) -> None:
    game = a_class(db, 1)
    play_weeks(db, game, 2)
    for asked, is_told in [("3", True), ("2", False), ("4", False), ("", False)]:
        page = client.get(f"{link(game)}?sent={asked}").text
        assert ("is back with the class" in page) == is_told, asked


def test_a_new_link_is_told_once(client, db) -> None:
    game = a_class(db, 2)
    page = f"{link(game)}/students"
    client.post(page, data={"replace": "2"})
    assert "This link is new" in client.get(page).text
    assert "This link is new" not in client.get(page).text


def test_a_truck_far_short_is_a_heads_up(client, db) -> None:
    game = a_class(db, 1)
    nothing = {f"m{machine}_hours": "0" for machine in range(1, 10)}
    send_plan(db, game.plants[0], 2, typed_plan(2, **nothing))
    plans = words(part(client.get(link(game)).text, 'id="plans"', "</section>"))
    assert "Truck will leave far short" in plans
    assert "None" not in plans


def test_the_last_truck_is_the_latest(client, db) -> None:
    game = a_class(db, 2)
    play_weeks(db, game, 8)
    page = client.get(f"{link(game)}/standings").text
    for plant in game.plants:
        fills = [truck_fill(each) for each in plant.company.reports]
        first, *_, last = [int(fill) for fill in fills if fill is not None]
        assert first != last
        row = part(page, f'<tr data-key="row-{plant.number}"', "</tr>")
        assert f"{last}% full" in row


def test_missing_plans_at_the_due_time_wait_for_the_teacher(
    client, db, monkeypatch
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    choose_when_run(db, game, "auto")
    send_all(db, game, but=(2,))
    set_clock(monkeypatch, FRIDAY)
    page = client.get(link(game)).text
    assert said(page) == (
        "Student 2 isn't in yet. Plans were missing at the due time, so the week"
        " waits for you."
    )
    assert "Plans were due Fri 5:00 pm" in page


def test_a_failed_run_at_the_due_time_says_so(client, db, monkeypatch) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    choose_when_run(db, game, "auto")
    send_all(db, game)
    set_clock(monkeypatch, FRIDAY)
    with monkeypatch.context() as broken:
        broken.setattr("web.games.running.Simulation.process_week", None)
        settle(db, game)
    page = words(client.get(link(game)).text)
    assert "Week 2 should have run by itself on Friday at 5:00 pm" in page
    assert "every plan is still here" in page


def test_the_rule_for_missing_plans_is_told_after_the_due_time(
    client, db, monkeypatch
) -> None:
    set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    choose_when_missing(db, game, "idle")
    send_all(db, game, but=(2,))
    before = client.get(link(game)).text
    assert checked(before, "choice") == ["idle"]
    set_clock(monkeypatch, FRIDAY)
    after = client.get(link(game)).text
    assert "missing-plans" not in after
    assert "so their plants will stand idle." in said(after)
    client.post(link(game), data={"do": "run", "week": "2"})
    db.expire_all()
    assert game.plants[1].plans[0].filled_in == FillIn.IDLE


def test_a_full_class_can_be_sorted(client, db) -> None:
    game = a_class(db, 9)
    play_weeks(db, game, 2)
    send_all(db, game)
    run_week(db, game, 4)
    address = link(game)

    def column(sort: str, cell: int) -> list[str]:
        table = part(client.get(f"{address}?sort={sort}").text, 'id="everyone"', "</se")
        rows = re.findall(r'<tr data-key="row-.*?</tr>', table, re.DOTALL)
        assert len(rows) == 9
        return [words(re.findall(r"<t[dh].*?</t[dh]>", r, re.S)[cell]) for r in rows]

    def numbers(sort: str, cell: int) -> list[float]:
        return [float(re.sub(r"[$,%]| .*", "", each)) for each in column(sort, cell)]

    assert numbers("place", 0) == sorted(numbers("place", 0))
    assert column("company", 1) == sorted(column("company", 1))
    assert numbers("efficiency", 2) == sorted(numbers("place", 2), reverse=True)
    assert numbers("truck", 3) == sorted(numbers("place", 3))
    assert numbers("spent", 4) == sorted(numbers("place", 4), reverse=True)
    assert column("nonsense", 0) == column("place", 0)
    page = client.get(f"{address}?sort=spent").text
    assert re.findall(r'aria-sort="(\w+)"><a class="link" id="sort-(\w+)"', page) == [
        ("descending", "spent")
    ]
    assert "Worth raising in class" in page


@pytest.mark.parametrize("students", [4, 10])
def test_standings_show_the_road_and_the_same_numbers(client, db, students) -> None:
    game = a_class(db, students)
    play_weeks(db, game, 3)
    page = client.get(f"{link(game)}/standings?company=2").text
    road = part(page, 'id="road"', "</section>")
    assert "After week 4" in words(road)
    assert len(re.findall(r'data-truck="plain"', road)) == students - 1
    assert 'aria-current="true">Company 2<' in road
    places = [float(each) for each in re.findall(r"left: ([\d.]+)%\" aria-", road)]
    assert places == sorted(places, reverse=True)
    assert 0 <= places[-1] and places[0] <= 100
    numbers = part(page, 'id="numbers"', "</details>")
    assert numbers.count('data-key="numbers-') == students
    assert [f"Week {week}" in numbers for week in range(1, 6)] == [True] * 4 + [False]
    chart = unescape(part(page, 'data-chart="', '"'))
    assert ('"middle": null' in chart) == (students <= 8)
    assert ("The shaded band runs from" in page) == (students > 8)
    sums = re.findall(
        r'<th scope="row">(Middle of class|Lowest|Highest)</th>(.*?)</tr>', numbers
    )
    assert len(sums) == (0 if students <= 8 else 3)
    history = [
        [report.cumulative_performance.percent_efficiency for report in reports]
        for reports in (plant.company.reports for plant in game.plants)
    ]
    for name, cells in sums:
        how = {"Middle of class": median, "Lowest": min, "Highest": max}[name]
        assert re.findall(r"<td>([\d.]+)%", cells) == [
            f"{how(week):.1f}" for week in zip(*history, strict=True)
        ]


def test_up_and_down_are_told_the_right_way_round(client, db) -> None:
    game = a_class(db, 9)
    play_weeks(db, game, 3)
    standings = client.get(f"{link(game)}/standings").text
    rows = class_standings(take_snapshot(db, game)).rows
    assert {row.movement > 0 for row in rows if row.movement} == {True, False}
    for row in rows:
        cell = part(standings, f'<tr data-key="row-{row.number}"', "</td>")
        told = re.findall(r'<em class="moved (\w+)">(\w+) (\d+)</em>', cell)
        way = "up" if row.movement > 0 else "down"
        assert told == ([(way, way, str(abs(row.movement)))] if row.movement else [])


def test_a_finished_class_opens_on_the_final_standings(client, db) -> None:
    game = start_class(db, "Class", "Ana\nBen", 12)
    game.week = 13
    db.commit()
    assert client.get(link(game)).headers["location"] == f"{link(game)}/standings"
    page = client.get(f"{link(game)}/standings").text
    assert "Final standings" in page
    assert "This week" not in page
    late = client.post(link(game), data={"do": "run", "week": "12"})
    assert late.headers["location"] == f"{link(game)}/standings"


def test_the_last_week_sends_to_the_final_standings(client, db) -> None:
    game = start_class(db, "Class", "Ana\nBen", 12)
    play_weeks(db, game, 10)
    send_all(db, game)
    run_week(db, game, 12)
    page = client.get(link(game)).text
    assert "This is the last week." in page
    assert "Send the last results" in page
    sent = client.post(link(game), data={"do": "send", "week": "12"})
    assert sent.headers["location"] == f"{link(game)}/standings"


def test_a_run_week_says_how_to_add_students(client, db) -> None:
    game = a_class(db, 1)
    run_week(db, game, 2, choose_for_missing(game))
    page = client.get(f"{link(game)}/students").text
    assert "Undo the run to add them." in page


def test_reminders_say_the_class_the_week_and_the_due_time(db, monkeypatch) -> None:
    now = set_clock(monkeypatch, MONDAY)
    game = a_class(db, 2)
    assert reminder_for_several(game, now) == (
        "Hi, your week 2 plan for Monday class isn't in yet. Please send it when"
        " it's ready."
    )
    choose_due_time(db, game, *FRIDAY_AT_FIVE)
    assert reminder_for_one(game, "Ana", now) == (
        "Hi Ana, your week 2 plan for Monday class isn't in yet. Plans are due"
        " Friday at 5:00 pm. Here is your link:"
    )
    late = datetime(2027, 1, 16, tzinfo=UTC)
    assert "Plans were due Friday at 5:00 pm, so please send it soon." in (
        reminder_for_several(game, late)
    )


def test_a_reminder_for_all_holds_nobodys_link(client, db) -> None:
    game = a_class(db, 9)
    page = client.get(link(game)).text
    everyone = part(page, 'id="remind-all"', ">")
    assert "/s/" not in everyone
    one = client.get(f"{link(game)}?card=2").text
    assert part(one, 'id="act-2"', ">").count(f"/s/{game.plants[1].key}") == 1


def test_times_are_told_in_the_zone_of_the_class() -> None:
    moment = datetime(2027, 1, 12, 3, 5, tzinfo=UTC)
    assert wall_clock(moment, NEW_YORK).hands == "22:05"
    assert short_time(moment, NEW_YORK) == "Mon 10:05 pm"
    assert short_time(moment, "UTC") == "Tue 3:05 am UTC"
    assert full_time(moment, NEW_YORK) == "Monday at 10:05 pm"
    assert full_date(moment, "UTC") == "Tuesday, January 12 at 3:05 am UTC"
    noon = datetime(2027, 1, 12, 17, 0, tzinfo=UTC)
    assert short_time(noon, NEW_YORK) == "Tue 12:00 pm"


@pytest.mark.parametrize(
    ("visit", "told"),
    [
        ("2027-01-12T04:59:00+00:00", "Yesterday"),
        ("2027-01-12T05:00:00+00:00", "Today"),
        ("2027-01-12T23:00:00+00:00", "Today"),
        ("2027-01-07T12:00:00+00:00", "Thursday"),
        ("2027-01-05T12:00:00+00:00", "Jan 5, 2027"),
    ],
)
def test_the_last_visit_counts_days_where_the_class_is(visit, told) -> None:
    now = datetime(2027, 1, 12, 20, 0, tzinfo=UTC)
    assert visit_day(datetime.fromisoformat(visit), now, NEW_YORK) == told
