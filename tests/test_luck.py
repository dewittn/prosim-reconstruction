import subprocess
import sys

import pytest
from click.testing import CliRunner
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from prosim.cli.main import cli
from prosim.engine.demand import DemandManager
from prosim.engine.simulation import Simulation
from prosim.io import load_autosave, load_game, save_game, write_decs
from prosim.models.company import Company, GameState
from prosim.models.decisions import Decisions, MachineDecision
from prosim.models.machines import MachineFloor
from web.database.models import AICompetitor, Base
from web.services.game_service import GameService
from web.services.teacher_service import TeacherService


def plan(week: int, company_id: int) -> Decisions:
    return Decisions(
        week=week,
        company_id=company_id,
        quality_budget=750.0,
        maintenance_budget=500.0,
        raw_materials_regular=15000.0,
        machine_decisions=[
            MachineDecision(operator_id=n, part_type=n % 3 + 1, scheduled_hours=40.0)
            for n in range(1, 10)
        ],
    )


def play_one_week(company: Company, simulation: Simulation) -> Company:
    decisions = plan(company.current_week, company.company_id)
    return simulation.process_week(company, decisions).updated_company


def played_straight_through(company_id: int, weeks: int = 10) -> Company:
    simulation = Simulation(random_seed=5)
    company = Company.at_opening_week(company_id)
    for _ in range(weeks):
        company = play_one_week(company, simulation)
    return company


def test_a_reloaded_game_plays_out_the_same() -> None:
    reloaded = Company.at_opening_week(company_id=1)
    for _ in range(10):
        saved = reloaded.model_dump_json()
        reloaded = play_one_week(
            Company.model_validate_json(saved), Simulation(random_seed=5)
        )

    assert reloaded == played_straight_through(company_id=1)


def test_the_order_companies_run_in_changes_nothing() -> None:
    def play(order: list[int]) -> dict[int, Company]:
        simulation = Simulation(random_seed=5)
        companies = {n: Company.at_opening_week(n) for n in sorted(order)}
        for _ in range(6):
            for number in order:
                companies[number] = play_one_week(companies[number], simulation)
        return companies

    assert play([1, 2, 3]) == play([3, 1, 2])


def broken_machines(company_id: int, week: int, seed: int = 5) -> list[int]:
    floor = MachineFloor.create_default()
    for machine in floor.machines.values():
        part = "X'" if machine.is_parts_machine else "X"
        floor = floor.update_machine(machine.assign(machine.machine_id, part, 40.0))
    floor = Simulation(random_seed=seed).draw_breakdowns(floor, company_id, week)
    return [m.machine_id for m in floor.machines.values() if m.needs_repair]


def test_breakdowns_differ_by_company_week_and_seed() -> None:
    weeks = range(1, 25)
    usual = [broken_machines(1, week) for week in weeks]

    assert usual == [broken_machines(1, week) for week in weeks]
    assert usual != [broken_machines(2, week) for week in weeks]
    assert usual != [broken_machines(1, week, seed=6) for week in weeks]
    assert len({tuple(broken) for broken in usual}) > 1


def test_every_company_in_a_game_has_the_same_demand() -> None:
    first, second = (played_straight_through(number) for number in (1, 2))

    def ordered(company: Company) -> list[tuple[str, int, float]]:
        return [
            (f.product_type, f.shipping_week, f.estimated_demand)
            for f in company.demand.forecasts
        ]

    assert ordered(first) == ordered(second)


def test_demand_differs_from_month_to_month() -> None:
    demand = played_straight_through(company_id=1, weeks=12).demand

    for product in "XYZ":
        months = [demand.get_forecast(product, week) for week in (8, 12, 16)]
        assert len({month.estimated_demand for month in months}) == 3


def test_luck_is_the_same_in_another_python_process() -> None:
    script = (
        "from prosim.luck import luck_for;"
        "print(luck_for(5, 'demand', 4, 8, 'X').random())"
    )
    draws = {
        subprocess.run(
            [sys.executable, "-c", script],
            env={"PYTHONHASHSEED": hash_seed},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for hash_seed in ("1", "2")
    }
    assert len(draws) == 1


def test_a_new_game_without_a_seed_gets_one() -> None:
    games = [GameState.create_single_player(game_id="test") for _ in range(2)]

    assert games[0].random_seed != games[1].random_seed
    saved = games[0].model_dump_json()
    assert GameState.model_validate_json(saved).random_seed == games[0].random_seed


def test_a_seed_of_zero_is_kept() -> None:
    assert GameState.create_single_player("test", random_seed=0).random_seed == 0
    assert Simulation(random_seed=0).random_seed == 0


def test_an_old_save_without_a_seed_gets_one() -> None:
    old_save = GameState.create_single_player("test").model_dump()
    old_save["random_seed"] = None

    assert isinstance(GameState.model_validate(old_save).random_seed, int)


@pytest.fixture
def database(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        yield session
    engine.dispose()


def test_a_web_game_starts_at_week_2_with_a_seed(database) -> None:
    game = GameService().create_game(database, "Test")

    assert game.current_week == 2
    assert game.total_costs == pytest.approx(44693.0, abs=0.5)
    assert game.random_seed == GameService().get_game_state(game).random_seed


def month_2_demand(company: Company) -> list[float]:
    return [company.demand.get_forecast(p, 8).estimated_demand for p in "XYZ"]


def month_2_demand_for(seed: int) -> list[float]:
    manager = DemandManager(random_seed=seed)
    return [manager.generate_forecast(p, 8, 4).estimated_demand for p in "XYZ"]


def test_a_web_game_plays_with_its_seed(database) -> None:
    game = GameService().create_game(database, "Test", random_seed=5)
    TeacherService().auto_advance(database, game, num_weeks=3)

    company = GameService().get_company(game)
    assert company.current_week == 5
    assert month_2_demand(company) == month_2_demand_for(seed=5)


def test_rivals_use_the_game_seed_and_their_own_number(database) -> None:
    game = GameService().create_game(database, "Test", random_seed=5)
    game.current_week = 5
    teacher = TeacherService()
    first = teacher.create_ai_competitor(database, game, "balanced", "First")
    teacher.create_ai_competitor(database, game, "balanced", "Second")
    teacher.delete_competitor(database, game, first)
    teacher.create_ai_competitor(database, game, "balanced", "Third")

    rivals = [
        Company.model_validate_json(rival.company_state_json)
        for rival in database.query(AICompetitor).all()
    ]
    assert sorted(rival.company_id for rival in rivals) == [101, 102]
    for rival in rivals:
        assert rival.current_week == 5
        assert month_2_demand(rival) == month_2_demand_for(seed=5)


def test_a_command_line_game_plays_with_its_seed(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    enter_plan = "1"
    accept_defaults = [""] * 7 + ["", "", ""] * 9
    submit, close_report = "y", ""
    week = [enter_plan, *accept_defaults, submit, close_report]
    result = CliRunner().invoke(
        cli,
        ["new", "--name", "Test", "--seed", "5"],
        input="\n".join([*week * 3, "q", "n"]) + "\n",
    )

    assert result.exit_code == 0, result.output
    company = load_autosave().game_state.companies[1]
    assert company.current_week == 5
    assert month_2_demand(company) == month_2_demand_for(seed=5)


def test_a_processed_decision_file_uses_the_saved_seed(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    game = GameState.create_single_player("test", random_seed=5)
    company = game.companies[1]
    for _ in range(2):
        company = play_one_week(company, Simulation(random_seed=5))
    save_game(game.update_company(company).model_copy(update={"current_week": 4}), 1)
    decs = tmp_path / "DECS.DAT"
    write_decs(plan(week=4, company_id=1), decs)

    report = tmp_path / "report.txt"
    result = CliRunner().invoke(
        cli,
        ["process", "--decs", str(decs), "--slot", "1", "--output", str(report)],
    )

    assert result.exit_code == 0, result.output
    company = load_game(1).game_state.companies[1]
    assert company.current_week == 5
    assert month_2_demand(company) == month_2_demand_for(seed=5)
