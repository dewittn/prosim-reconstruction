import time

import pytest

from prosim.config.schema import get_default_config
from prosim.engine.simulation import Simulation
from prosim.engine.validation import validate_decisions
from tests.rounds import (
    a_class,
    choose_for_missing,
    counted,
    own_states,
    plan_of,
    play_weeks,
    send_all,
    waiting_results,
)
from tests.saved_games import every_row, use_new_database
from web.database.session import get_db_context
from web.games.classes import add_students, name_company, why_closed_to_new_students
from web.games.models import FillIn
from web.games.problems import (
    GameOver,
    PlansMissing,
    ResultsAlreadySent,
    RunFailed,
    UndoToAddStudents,
    WeekAlreadyRun,
    WeekNotOpen,
    WeekNotRun,
)
from web.games.running import Choice, run_week, send_results, undo_run
from web.games.sending import save_work, send_plan


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def test_25_companies_get_the_same_reports_after_an_undo(db) -> None:
    game = a_class(db, 25)
    play_weeks(db, game, 1)
    send_all(db, game, but=(4, 9))
    missing = choose_for_missing(game)
    before, own = every_row(), own_states(game)

    started = time.perf_counter()
    run_week(db, game, 3, missing)
    assert time.perf_counter() - started < 10
    first = waiting_results(game)
    assert own_states(game) == own
    assert game.week == 3
    broken_down = [
        sum(
            getattr(plant.next_company.reports[-1].weekly_costs, costs).machine_repair
            for costs in ("x_costs", "y_costs", "z_costs")
        )
        for plant in game.plants
    ]
    assert len(set(broken_down)) > 2

    undo_run(db, game, 3)
    assert every_row() == before
    run_week(db, game, 3, missing)
    assert waiting_results(game) == first
    send_results(db, game, 3)

    assert own_states(game) == first
    assert waiting_results(game) == [None] * 25
    assert (game.week, game.is_run) == (4, False)
    assert {plant.company.reports[-1].week for plant in game.plants} == {3}


def test_a_failure_in_the_last_plant_moves_nobody(db, monkeypatch) -> None:
    game = a_class(db, 5)
    send_all(db, game, but=(2,))
    missing = choose_for_missing(game)
    before = every_row()
    process_week = Simulation.process_week

    def fail_for_the_last(self, company, plan):
        if company.company_id == 5:
            raise ZeroDivisionError
        return process_week(self, company, plan)

    with monkeypatch.context() as broken:
        broken.setattr(Simulation, "process_week", fail_for_the_last)
        with pytest.raises(RunFailed, match="No company has moved on"):
            run_week(db, game, 2, missing)

    assert every_row() == before
    run_week(db, game, 2, missing)
    assert all(waiting_results(game))


def test_missing_plans_need_a_choice(db) -> None:
    game = a_class(db, 3)
    send_all(db, game, but=(1, 3))
    before = every_row()

    with pytest.raises(PlansMissing, match="2 students haven't") as problem:
        run_week(db, game, 2)

    assert (problem.value.numbers, problem.value.suggested) == ([1, 3], "repeat")
    with pytest.raises(PlansMissing):
        run_week(db, game, 2, Choice(FillIn.IDLE, frozenset({1})))
    assert every_row() == before


def test_the_first_repeat_is_the_original_week_1(db) -> None:
    game = a_class(db, 1)
    run_week(db, game, 2, choose_for_missing(game))
    [plant] = game.plants
    plan = counted(plant, 2)
    report = plant.company.reports[0]

    assert plant.plan_for(2).filled_in == "repeat"
    assert (plan.quality_budget, plan.maintenance_budget) == (750, 500)
    assert sorted(plan.operators_training) == [2, 3, 6, 7, 9]
    assert [
        (row.operator_id, row.part_type_str, row.scheduled_hours)
        for row in plan.machine_decisions
    ] == [
        (row.operator_id, row.part_type.rstrip("'"), row.scheduled_hours)
        for row in report.production.all_machines
    ]
    assert plan.total_raw_materials_ordered + plan.total_parts_ordered == 0


def test_a_repeated_plan_orders_nothing(db) -> None:
    game = a_class(db, 2)
    ana = game.plants[0]
    rush = {**plan_of(ana, 2), "raw_materials_expedited": "300"}
    send_plan(db, ana, 2, rush)
    run_week(db, game, 2, choose_for_missing(game))
    send_results(db, game, 2)
    sent = counted(ana, 2)
    assert sent.raw_materials_regular and sent.part_orders.y_prime
    assert sent.raw_materials_expedited == 300

    run_week(db, game, 3, choose_for_missing(game))

    plan = counted(ana, 3)
    assert plan.machine_decisions == sent.machine_decisions
    assert plan.quality_budget == sent.quality_budget
    assert plan.maintenance_budget == sent.maintenance_budget
    assert plan.total_raw_materials_ordered + plan.total_parts_ordered == 0
    assert ana.next_company.reports[-1].weekly_costs.overhead.ordering_cost == 0


def test_an_idle_plant_pays_only_for_standing_still(db) -> None:
    game = a_class(db, 1)
    [plant] = game.plants
    run_week(db, game, 2, choose_for_missing(game, FillIn.IDLE))

    plan = counted(plant, 2)
    assert validate_decisions(plan, plant.company).errors == []
    assert plant.plan_for(2).filled_in == "idle"
    costs = plant.next_company.reports[-1].weekly_costs
    assert costs.overhead.fixed_expense == 1500
    assert costs.overhead.layoff_firing_cost == 9 * 200
    assert costs.overhead.quality_planning == costs.overhead.plant_maintenance == 0
    assert costs.x_costs.labor + costs.y_costs.labor + costs.z_costs.labor == 0


def test_an_idle_plant_pays_the_truck_fines(db) -> None:
    game = a_class(db, 2)
    play_weeks(db, game, 2)
    assert get_default_config().simulation.next_shipping_week(4) == 4
    run_week(db, game, 4, choose_for_missing(game, FillIn.IDLE))
    for plant in game.plants:
        costs = plant.next_company.reports[-1].weekly_costs
        fines = [costs.get_product_costs(product).demand_penalty for product in "XYZ"]
        assert sum(fines) > 0
        assert costs.total_costs > sum(fines)


def test_undo_takes_out_only_what_was_filled_in(db) -> None:
    game = a_class(db, 3)
    sent, started, nothing = game.plants
    send_plan(db, sent, 2, plan_of(sent, 2))
    save_work(db, started, 2, {"quality_budget": "9"})
    before = every_row()

    run_week(db, game, 2, choose_for_missing(game))
    undo_run(db, game, 2)

    assert every_row() == before
    assert nothing.plans == []


def test_late_presses_change_nothing(db) -> None:
    game = a_class(db, 2)
    send_all(db, game)
    for act in [undo_run, send_results]:
        with pytest.raises(WeekNotRun):
            act(db, game, 2)
    run_week(db, game, 2)
    ran = every_row()
    with pytest.raises(WeekAlreadyRun):
        run_week(db, game, 2)
    assert every_row() == ran

    send_results(db, game, 2)
    sent = every_row()
    with pytest.raises(ResultsAlreadySent):
        undo_run(db, game, 2)
    with pytest.raises(ResultsAlreadySent):
        send_results(db, game, 2)
    with pytest.raises(WeekAlreadyRun):
        run_week(db, game, 2)
    with pytest.raises(WeekNotOpen):
        run_week(db, game, 4)
    assert every_row() == sent


def test_a_class_ends_after_its_last_week(db) -> None:
    game = a_class(db, 1)
    game.weeks = 3
    db.commit()
    play_weeks(db, game, 2)
    assert game.is_over
    with pytest.raises(GameOver):
        run_week(db, game, 4)


def test_students_join_only_while_week_2_has_not_run(db) -> None:
    game = a_class(db, 1)
    send_all(db, game)
    run_week(db, game, 2)
    assert why_closed_to_new_students(game)
    with pytest.raises(UndoToAddStudents, match="Undo the run to add them"):
        add_students(db, game, "Zoe")

    undo_run(db, game, 2)
    assert why_closed_to_new_students(game) is None
    add_students(db, game, "Zoe")
    assert len(game.plants) == 2


def test_a_company_named_while_results_wait_keeps_its_name(db) -> None:
    game = a_class(db, 1)
    [zoe] = add_students(db, game, "Zoe")
    run_week(db, game, 2, choose_for_missing(game))
    name_company(db, zoe, "Zed Works")
    send_results(db, game, 2)
    assert zoe.company.name == zoe.company_name == "Zed Works"
