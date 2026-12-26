import json
import re
from html import unescape

import pytest

from tests.rounds import a_class, choose_for_missing, play_weeks, send_all
from tests.site import words
from tests.test_teacher_pages import part
from web.database.session import get_db_context
from web.ending_view import _truck
from web.games.models import FillIn, Game, NamesShown, Plant, View
from web.games.running import run_week, send_results


@pytest.fixture
def db(client):
    with get_db_context() as db:
        yield db


def finished(
    db,
    scores: list[float],
    view: View = View.FLOOR,
    names: NamesShown = NamesShown.COMPANY,
) -> Game:
    game = a_class(db, len(scores), view)
    game.weeks, game.names_shown = 2, names
    db.commit()
    play_weeks(db, game, 1)
    for plant, score in zip(game.plants, scores, strict=True):
        company = plant.company
        company.reports[-1].cumulative_performance.percent_efficiency = score
        plant.company = company
        plant.watched_week = 2
    db.commit()
    return game


def how_it_went(client, plant: Plant) -> str:
    page = client.get(f"/s/{plant.key}/game")
    assert page.status_code == 200
    return page.text


def lead(client, plant: Plant) -> tuple[str, str]:
    head = part(how_it_went(client, plant), '<div class="head">', "</div>")
    title, about = re.findall(r"<(?:h2|p)>(.*?)</(?:h2|p)>", head)
    return words(title), words(about)


def test_the_page_says_the_place_and_who_won(client, db) -> None:
    ana, ben, chi = finished(db, [60, 71.84, 50]).plants
    assert lead(client, ana) == (
        "You finished 2nd of 3",
        "Your efficiency was 60.0% over 2 weeks. Company 2 won with 71.8%.",
    )
    assert lead(client, ben) == (
        "You won",
        "Your efficiency was 71.8% over 2 weeks. Company 1 came next, at 60.0%.",
    )
    assert lead(client, chi)[0] == "You finished 3rd of 3"


def test_level_companies_share_their_place(client, db) -> None:
    ana, ben, chi, dee = finished(db, [70, 70, 60, 60]).plants
    assert lead(client, ana) == (
        "You shared first place",
        "Your efficiency was 70.0% over 2 weeks. Company 2 finished level with you.",
    )
    shared = "Company 1 and Company 2 shared first place with 70.0%."
    for plant in (chi, dee):
        title, about = lead(client, plant)
        assert title == "You finished 3rd of 4"
        assert about.endswith(shared)
    assert lead(client, ben)[0] == "You shared first place"


def test_companies_level_behind_the_winner_are_all_named(client, db) -> None:
    winner = finished(db, [70, 60, 60, 60]).plants[0]
    about = lead(client, winner)[1]
    assert about.endswith("Company 2, Company 3 and Company 4 came next, at 60.0%.")
    crowd = finished(db, [70, *[60] * 9]).plants[0]
    assert lead(client, crowd)[1].endswith("9 companies came next, at 60.0%.")


def test_a_class_of_one_has_nobody_to_beat(client, db) -> None:
    [plant] = finished(db, [60]).plants
    assert lead(client, plant) == (
        "You finished the game",
        "Your efficiency was 60.0% over 2 weeks.",
    )


@pytest.mark.parametrize("scores", [[70, 61.3], [70, 70], [61.3, 70]])
def test_the_own_place_rule_names_nobody(client, db, scores) -> None:
    ana, ben = finished(db, scores, names=NamesShown.OWN_PLACE).plants
    page = how_it_went(client, ana)
    place = 1 if scores[0] >= scores[1] else 2
    assert lead(client, ana) == (
        f"You finished {'1st' if place == 1 else '2nd'} of 2",
        f"Your efficiency was {scores[0]:.1f}% over 2 weeks.",
    )
    for secret in [ben.company_name, ben.student_name, ben.key]:
        assert secret not in unescape(page)
    if scores[0] != scores[1]:
        assert f"{scores[1]:.1f}%" not in words(page)
    [chart] = re.findall(r'data-chart="(.*?)"', page)
    drawn = json.loads(unescape(chart))
    assert [line["number"] for line in drawn["lines"]] == [1]
    assert drawn["lines"][0]["efficiency"][-1] == scores[0]
    assert drawn["lowest"] is drawn["highest"] is drawn["middle"] is None


@pytest.mark.parametrize(
    ("fill", "fine", "percent", "told"),
    [
        (99.99, 1234.4, 99, "$1,234 fine"),
        (100.0, 0.2, 99, "Under $1 fine"),
        (99.9999, 0, 100, ""),
        (100.0, 0, 100, ""),
        (43.9, 5000, 43, "$5,000 fine"),
        (0.0, 5000, 0, "$5,000 fine"),
    ],
)
def test_only_a_truck_without_a_fine_was_full(fill, fine, percent, told) -> None:
    truck = _truck(4, fill, fine)
    assert (truck.percent, truck.fine) == (percent, told)
    assert truck.is_weak == (percent < 80)


def test_every_truck_is_listed_with_its_fine(client, db) -> None:
    game = a_class(db, 1, View.FLOOR)
    game.weeks = 8
    db.commit()
    play_weeks(db, game, 7)
    [plant] = game.plants
    listed = words(part(how_it_went(client, plant), 'id="trucks"', "</ul>"))
    for week in (4, 8):
        costs = plant.company.get_report(week).weekly_costs
        fine = sum(costs.get_product_costs(each).demand_penalty for each in "XYZ")
        assert fine > 1
        assert re.search(rf"Week {week} \d+% full \${fine:,.0f} fine", listed)


def test_the_tabs_change_when_the_game_is_over(client, db) -> None:
    [plant] = a_class(db, 1, View.FLOOR).plants
    link = f"/s/{plant.key}"
    assert client.get(f"{link}/game").headers["location"] == link
    before = part(client.get(link).text, '<nav class="tools"', "</nav>")
    assert "How it went" not in before
    [plant] = finished(db, [60]).plants
    link = f"/s/{plant.key}"
    assert client.get(link).headers["location"] == f"{link}/game"
    for page, tab in [
        ("game", "How it went"),
        ("reports/2", "Reports"),
        ("standings", "Standings"),
    ]:
        nav = part(client.get(f"{link}/{page}").text, '<nav class="tools"', "</nav>")
        keys = re.findall(r'<a class="key" href="([^"]*)"(.*?)</a>', nav, re.DOTALL)
        assert [address for address, _ in keys] == [
            f"{link}/{each}" for each in ("game", "reports/2", "standings")
        ]
        assert [words(f"<a {rest}") for _, rest in keys if "aria-current" in rest] == [
            tab
        ]


def test_the_last_playback_comes_before_how_it_went(client, db) -> None:
    [plant] = finished(db, [60]).plants
    plant.watched_week = 1
    db.commit()
    link = f"/s/{plant.key}"
    assert client.get(link).headers["location"] == f"{link}/weeks/2/watch"
    client.post(f"{link}/watched", data={"week": "2"})
    assert client.get(link).headers["location"] == f"{link}/game"


def test_the_view_switch_leads_to_the_final_standings_and_back(client, db) -> None:
    [plant] = finished(db, [60]).plants
    link = f"/s/{plant.key}"
    assert f'data-here="{link}/game"' in how_it_went(client, plant)
    asked = client.get(f"{link}/game?view=classic").headers["location"]
    assert asked == f"{link}/standings?view=classic"
    assert "Final standings" in client.get(asked).text
    client.post(f"{link}/view", data={"view": "classic"})
    assert client.get(link).headers["location"] == f"{link}/standings"
    assert client.get(f"{link}/game").headers["location"] == f"{link}/standings"
    classic = client.get(f"{link}/standings").text
    assert f'data-here="{link}/game"' in classic
    client.post(f"{link}/view", data={"view": "floor"})
    assert "How it went" in how_it_went(client, plant)


def test_week_keys_take_the_place_of_the_picker(client, db) -> None:
    game = a_class(db, 1, View.FLOOR)
    play_weeks(db, game, 2)
    [plant] = game.plants
    address = f"/s/{plant.key}/reports/3"
    during = client.get(address).text
    assert "data-look-back" in during and 'class="weeks"' not in during
    assert 'id="coming"' in during
    game.weeks = 3
    db.commit()
    after = client.get(address).text
    assert "data-look-back" not in after
    keys = part(after, '<nav class="weeks"', "</nav>")
    assert re.findall(r"/reports/(\d+)", keys) == ["1", "2", "3"]
    assert re.findall(r'aria-label="([^"]*)" aria-current="page"', keys) == ["Week 3"]
    assert 'id="coming"' not in after
    assert 'id="coming"' in client.get(f"/s/{plant.key}/reports/2").text


def test_the_last_printed_report_lists_no_orders(client, db) -> None:
    game = a_class(db, 1)
    play_weeks(db, game, 1)
    [plant] = game.plants
    address = f"/s/{plant.key}/reports/2"
    during = part(client.get(address).text, "<pre", "</pre>")
    assert "(Reg)" in during
    game.weeks = 2
    db.commit()
    after = part(client.get(address).text, "<pre", "</pre>")
    assert "(Reg)" not in after
    assert "* * No (More) Scheduled Receipt * *" in after
    assert part(after, "[Production", "</pre>") == part(during, "[Production", "</pre>")


@pytest.mark.parametrize("view", list(View))
@pytest.mark.parametrize(
    ("missed", "told"),
    [
        ([], []),
        ([5], ["You didn't send a plan for week 5."]),
        ([3], ["Your teacher ran week 3 without a plan from you."]),
        ([2, 4], ["Your teacher ran weeks 2 and 4 without a plan from you."]),
        (
            [2, 3, 4, 5],
            [
                "You didn't send a plan for week 5.",
                "Your teacher also ran weeks 2, 3 and 4 without a plan from you.",
            ],
        ),
    ],
)
def test_plans_never_sent_are_told_at_the_end(client, db, view, missed, told) -> None:
    game = a_class(db, 2, view)
    game.weeks = 5
    db.commit()
    for week in range(2, 6):
        send_all(db, game, but=(1,) if week in missed else ())
        run_week(db, game, week, choose_for_missing(game, FillIn.IDLE))
        send_results(db, game, week)
    ana, ben = game.plants
    page = "game" if view == View.FLOOR else "standings"
    said = words(client.get(f"/s/{ana.key}/{page}").text)
    for each in told:
        assert each in said
    assert ("without" in said) == bool(told)
    if 5 in missed:
        report = client.get(f"/s/{ana.key}/reports/5").text
        [filled_in] = re.findall(r'id="filled-in">(.*?)</p>', report)
        assert words(filled_in) in said
    assert "without" not in words(client.get(f"/s/{ben.key}/{page}").text)
