import pytest
from sqlalchemy import event

from tests.rounds import a_class, now_in, play_weeks, send_all
from tests.saved_games import a_plan, use_new_database
from web.database.session import get_db_context, get_engine
from web.games.classes import add_students, start_class
from web.games.links import find_class
from web.games.models import Game, Plant
from web.games.results import week_results
from web.games.rules import choose_names_shown
from web.games.running import run_week, send_results
from web.games.snapshot import take_snapshot
from web.games.solo import play_week, start_solo
from web.games.standings import StudentStandings, class_standings, student_standings

ALL_RIVALS = ["conservative", "balanced", "aggressive"]


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def own_view(plant: Plant) -> StudentStandings:
    return student_standings(now_in(plant.game), plant.number)


def set_efficiency(plant: Plant, efficiency: float) -> None:
    company = plant.company
    company.reports[-1].cumulative_performance.percent_efficiency = efficiency
    plant.company = company


def test_everyone_is_first_at_the_start(tmp_path, monkeypatch) -> None:
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        for game in [
            start_class(db, "Class", "Zoe\nAna\nBen"),
            start_solo(db, "Harbor", 8, ALL_RIVALS).game,
        ]:
            table = class_standings(now_in(game)).rows
            assert {row.place for row in table} == {1}
            assert [row.number for row in table] == [
                plant.number for plant in game.plants
            ]
            assert [row.name for row in table] == [
                plant.shown_name for plant in game.plants
            ]


def test_level_companies_share_a_place(tmp_path, monkeypatch) -> None:
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        game = start_class(db, "Class", "Ana\nBen\nChi\nDee\nEli")
        for plant, score in zip(game.plants, [50, 80, 50, 90, 40], strict=True):
            set_efficiency(plant, score)
        db.commit()

        assert [
            (row.place, row.name) for row in class_standings(now_in(game)).rows
        ] == [
            (1, "Dee"),
            (2, "Ben"),
            (3, "Ana"),
            (3, "Chi"),
            (5, "Eli"),
        ]


def test_the_best_efficiency_since_week_1_comes_first(tmp_path, monkeypatch) -> None:
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        player = start_solo(db, "Harbor", 8, ALL_RIVALS)
        for week in range(2, 6):
            play_week(db, player, a_plan(week))
        scores = {
            plant.number: (
                plant.company.latest_report.cumulative_performance.percent_efficiency
            )
            for plant in player.game.plants
        }
        table = class_standings(now_in(player.game)).rows

    assert [row.efficiency for row in table] == sorted(scores.values(), reverse=True)
    assert {row.number: row.efficiency for row in table} == scores
    assert [row.place for row in table] == [1, 2, 3, 4]


def scores_by_hand(plant: Plant, weeks: int) -> float:
    reports = [each for each in plant.company.reports if each.week <= weeks]
    standard = sum(each.weekly_performance.total_standard_costs for each in reports)
    spent = sum(each.weekly_costs.total_costs for each in reports)
    return standard / spent * 100


def places_by_hand(game: Game, weeks: int) -> dict[int, int]:
    scores = {plant.number: scores_by_hand(plant, weeks) for plant in game.plants}
    best_first = sorted((round(score, 6) for score in scores.values()), reverse=True)
    return {
        number: best_first.index(round(score, 6)) + 1
        for number, score in scores.items()
    }


@pytest.mark.parametrize("students", [5, 25])
def test_places_match_a_calculation_from_the_reports(db, students) -> None:
    game = a_class(db, students)
    play_weeks(db, game, 1)
    assert {row.movement for row in class_standings(now_in(game)).rows} == {None}
    play_weeks(db, game, 3)

    now, before = places_by_hand(game, 5), places_by_hand(game, 4)
    rows = class_standings(now_in(game)).rows

    assert len(set(now.values())) > students / 2
    assert {row.number: row.place for row in rows} == now
    assert [row.place for row in rows] == sorted(now.values())
    assert {row.number: row.movement for row in rows} == {
        number: before[number] - place for number, place in now.items()
    }
    assert any(row.movement for row in rows)
    for row in rows:
        assert row.efficiency == pytest.approx(
            scores_by_hand(game.plants[row.number - 1], 5)
        )


def test_a_run_week_shows_only_in_the_teachers_results(db) -> None:
    game = a_class(db, 5)
    play_weeks(db, game, 1)
    before = [own_view(plant) for plant in game.plants]
    teachers = class_standings(now_in(game))
    send_all(db, game)
    run_week(db, game, 3)

    assert [own_view(plant) for plant in game.plants] == before
    assert class_standings(now_in(game)) == teachers
    results = [result.standing for result in week_results(now_in(game))]
    send_results(db, game, 3)
    assert class_standings(now_in(game)).rows == results != teachers.rows


def test_names_follow_the_rule(db) -> None:
    game = a_class(db, 3)
    [zoe] = add_students(db, game, "Zoe")
    play_weeks(db, game, 2)
    ana = game.plants[0]

    shown = own_view(ana)
    assert {row.student for row in shown.rows} == {None}
    assert {row.name for row in shown.rows} == {
        "Company 1",
        "Company 2",
        "Company 3",
        "Zoe",
    }

    choose_names_shown(db, game, "student")
    assert {(row.name, row.student) for row in own_view(ana).rows} == {
        ("Company 1", "Student 1"),
        ("Company 2", "Student 2"),
        ("Company 3", "Student 3"),
        ("Zoe", None),
    }

    choose_names_shown(db, game, "own")
    own = own_view(ana)
    everyone = class_standings(now_in(game))
    mine = next(row for row in everyone.rows if row.number == ana.number)
    assert own.rows == own.nearest == [own.mine]
    assert (own.mine.place, own.mine.efficiency) == (mine.place, mine.efficiency)
    assert (own.mine.movement, own.companies) == (mine.movement, 4)
    assert mine.movement is not None
    assert [line.number for line in own.chart.lines] == [ana.number]
    assert (own.chart.middle, own.chart.lowest, own.chart.highest) == (None,) * 3
    for other in game.plants[1:]:
        assert other.shown_name not in repr(own)
        assert f"{scores_by_hand(other, 3):.6f}"[:7] not in repr(own)
    assert zoe.company_name is None


@pytest.mark.parametrize(
    ("place", "nearest"),
    [
        (1, [1, 2, 3]),
        (3, [1, 2, 3, 4]),
        (4, [1, 2, 3, 4, 5]),
        (7, [1, 2, 3, 6, 7, 8]),
        (9, [1, 2, 3, 8, 9]),
    ],
)
def test_a_student_in_a_big_class_sees_the_nearest_first(db, place, nearest) -> None:
    game = a_class(db, 9)
    for plant in game.plants:
        set_efficiency(plant, 100 - plant.number)
    db.commit()
    shown = own_view(game.plants[place - 1])
    assert [row.place for row in shown.nearest] == nearest
    assert [row.place for row in shown.rows] == list(range(1, 10))


def test_a_small_class_has_a_line_for_each_company(db) -> None:
    game = a_class(db, 8)
    play_weeks(db, game, 2)
    shown = own_view(game.plants[4])
    assert shown.nearest == shown.rows
    assert shown.chart.weeks == [1, 2, 3]
    assert shown.chart.middle is None
    for line in shown.chart.lines:
        assert line.efficiency == pytest.approx(
            [scores_by_hand(game.plants[line.number - 1], week) for week in (1, 2, 3)]
        )
    assert len(shown.chart.lines) == 8


def test_a_big_class_has_the_leader_the_student_the_middle_and_the_range(db) -> None:
    game = a_class(db, 9)
    play_weeks(db, game, 2)
    rows = class_standings(now_in(game)).rows
    chart = own_view(game.plants[rows[5].number - 1]).chart

    assert [line.number for line in chart.lines] == [rows[0].number, rows[5].number]
    for at, week in enumerate(chart.weeks):
        scores = sorted(scores_by_hand(plant, week) for plant in game.plants)
        shown = [chart.lowest[at], chart.middle[at], chart.highest[at]]
        assert shown == pytest.approx([scores[0], scores[4], scores[8]])
    leader = own_view(game.plants[rows[0].number - 1]).chart
    assert [line.number for line in leader.lines] == [rows[0].number]


def test_a_send_cut_into_a_reading_never_mixes_two_weeks(db) -> None:
    game = a_class(db, 5)
    play_weeks(db, game, 1)
    send_all(db, game)
    run_week(db, game, 3)
    before = week_results(now_in(game))
    key, questions, sent = game.teacher_key, [], []

    def send() -> None:
        sent.append(True)
        with get_db_context() as other_db:
            send_results(other_db, find_class(other_db, key), 3)

    def send_before_the_second_question(*_: object) -> None:
        if questions and not sent:
            send()
        questions.append(True)

    event.listen(get_engine(), "before_cursor_execute", send_before_the_second_question)
    snapshot = take_snapshot(db, game)
    if not sent:
        send()
    shown = class_standings(snapshot)
    results = week_results(snapshot)

    assert (snapshot.game.week, snapshot.game.is_run) == (3, True)
    assert shown.chart.weeks == [1, 2]
    assert results == before
    later = take_snapshot(db, game)
    assert (later.game.week, later.game.is_run) == (4, False)
    assert class_standings(later).chart.weeks == [1, 2, 3]
    assert week_results(later) == before
