from tests.saved_games import a_plan, use_new_database
from web.database.session import get_db_context
from web.games.classes import start_class
from web.games.models import Plant
from web.games.solo import play_week, start_solo
from web.games.standings import standings

ALL_RIVALS = ["conservative", "balanced", "aggressive"]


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
            table = standings(game)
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

        assert [(row.place, row.name) for row in standings(game)] == [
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
        table = standings(player.game)

    assert [row.efficiency for row in table] == sorted(scores.values(), reverse=True)
    assert {row.number: row.efficiency for row in table} == scores
    assert [row.place for row in table] == [1, 2, 3, 4]
