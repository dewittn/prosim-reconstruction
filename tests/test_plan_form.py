import pytest

from prosim.models.company import Company
from tests.saved_games import a_plan
from tests.site import typed_plan
from web.games.plan_form import (
    AMOUNTS,
    find_mistakes,
    read_plan,
    values_from_plan,
    values_from_work,
)
from web.games.problems import PlanProblem

COMPANY = Company.at_opening_week(company_id=1, name="Test")


def test_a_typed_plan_is_read_as_it_was_typed() -> None:
    form = typed_plan(2, m3_operator="7", m3_training="1", m3_hours="45.5")
    plan = read_plan(form, 2, COMPANY)

    row = plan.machine_decisions[2]
    assert (row.operator_id, row.send_for_training, row.part_type) == (7, True, 3)
    assert row.scheduled_hours == 45.5
    assert not plan.machine_decisions[0].send_for_training
    assert (plan.week, plan.company_id, plan.quality_budget) == (2, 1, 750)
    assert plan.part_orders.y_prime == 600


@pytest.mark.parametrize("typed", ["-5", "-inf", "inf", "nan", "1e999", "lots", ""])
@pytest.mark.parametrize("field", [*AMOUNTS, "m4_hours"])
def test_amounts_that_make_no_sense_are_refused_in_plain_words(field, typed) -> None:
    told = "Enter a number, 0 or more, like 10000"
    if field == "m4_hours":
        told = "Enter 0, or 20 to 60"
    form = typed_plan(2, **{field: typed})
    assert find_mistakes(form, 2, COMPANY) == {field: told}


@pytest.mark.parametrize(
    ("field", "typed", "told"),
    [
        ("quality_budget", "1e308", "Enter 1000000000 or less"),
        ("part_orders_z", "1000000001", "Enter 1000000000 or less"),
        ("m2_hours", "19.9", "Enter 0, or 20 to 60"),
        ("m2_hours", "61", "Enter 0, or 20 to 60"),
        ("m3_operator", "bob", "Enter a whole number, or 0 for nobody"),
        ("m3_operator", "", "Enter a whole number, or 0 for nobody"),
        ("m3_operator", "2.5", "Enter a whole number, or 0 for nobody"),
        ("m3_operator", "-1", "Enter a whole number, or 0 for nobody"),
        ("m3_operator", "9" * 5000, "Enter a whole number, or 0 for nobody"),
        ("m9_part_type", "4", "Pick one from the list"),
        ("m9_part_type", "", "Pick one from the list"),
    ],
)
def test_a_mistake_is_told_for_the_box_it_is_in(field, typed, told) -> None:
    form = typed_plan(2, **{field: typed})
    assert find_mistakes(form, 2, COMPANY) == {field: told}


@pytest.mark.parametrize("typed", ["0", "3", " 7 ", "26", "82", "007"])
def test_any_whole_number_is_a_worker_even_twice(typed) -> None:
    form = typed_plan(2, m1_operator=typed, m2_operator=typed)
    plan = read_plan(form, 2, COMPANY)
    workers = [row.operator_id for row in plan.machine_decisions[:2]]
    assert workers == [int(typed)] * 2


def test_every_problem_is_listed_at_once() -> None:
    with pytest.raises(PlanProblem) as problem:
        read_plan({}, 2, COMPANY)
    assert len(problem.value.mistakes) == len(AMOUNTS) + 9 * 3


@pytest.mark.parametrize("machine_off", [1, 9])
def test_a_plan_is_shown_exactly_as_it_was(machine_off) -> None:
    plan = a_plan(2, quality_budget=0, raw_materials_regular=12345678.5)
    plan.machine_decisions[machine_off - 1].scheduled_hours = 0
    plan.machine_decisions[4].send_for_training = True

    values = values_from_plan(plan)

    assert values["quality_budget"] == "0"
    assert values["raw_materials_regular"] == "12345678.5"
    assert read_plan(values, 2, COMPANY) == plan


def test_work_saved_before_the_sheet_had_a_choice_for_training_trains_nobody() -> None:
    plan = a_plan(2)
    plan.machine_decisions[4].send_for_training = True
    old_work = typed_plan(2, m1_training="1")
    values = values_from_work(old_work, values_from_plan(plan))
    trained = [n for n in range(1, 10) if values[f"m{n}_training"] == "1"]
    assert trained == [1]
