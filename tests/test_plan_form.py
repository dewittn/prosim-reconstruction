import pytest

from prosim.models.company import Company
from tests.saved_games import a_plan
from tests.site import typed_plan
from web.games.plan_form import AMOUNTS, read_plan, starting_values, worker_choices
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


@pytest.mark.parametrize("field", [*AMOUNTS, "m4_hours"])
@pytest.mark.parametrize("typed", ["-5", "-inf", "inf", "nan", "1e999", "lots", ""])
def test_amounts_that_make_no_sense_are_refused_in_plain_words(field, typed) -> None:
    label = AMOUNTS.get(field, "Machine 4 hours")
    with pytest.raises(PlanProblem) as problem:
        read_plan(typed_plan(2, **{field: typed}), 2, COMPANY)
    assert problem.value.details == [f"{label}: enter a number, 0 or more"]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"m3_operator": "bob"}, "Machine 3: pick a worker from the list"),
        ({"m3_operator": "-1"}, "Machine 3: pick a worker from the list"),
        ({"m3_operator": "9" * 5000}, "Machine 3: pick a worker from the list"),
        ({"m9_part_type": "4"}, "Machine 9: pick what it makes from the list"),
        ({"m9_part_type": ""}, "Machine 9: pick what it makes from the list"),
    ],
)
def test_choices_that_are_not_on_the_list_are_refused(changes, message) -> None:
    with pytest.raises(PlanProblem) as problem:
        read_plan(typed_plan(2, **changes), 2, COMPANY)
    assert problem.value.details == [message]


def test_every_problem_is_listed_at_once() -> None:
    with pytest.raises(PlanProblem) as problem:
        read_plan({}, 2, COMPANY)
    assert len(problem.value.details) == len(AMOUNTS) + 9 * 3


def test_a_first_plan_starts_with_the_usual_workers_at_40_hours() -> None:
    values = starting_values(COMPANY, None)
    machines = range(1, 10)
    assert [values[f"m{n}_operator"] for n in machines] == [str(n) for n in machines]
    assert {values[f"m{n}_hours"] for n in machines} == {"40"}
    assert read_plan(values, 2, COMPANY).week == 2


def test_a_first_plan_makes_what_each_machine_is_set_up_for() -> None:
    rows = read_plan(starting_values(COMPANY, None), 2, COMPANY).machine_decisions
    assert [row.part_type for row in rows] == [1, 2, 3, 1, 3, 2, 1, 3, 3]


@pytest.mark.parametrize("machine_off", [1, 9])
def test_the_next_plan_starts_from_the_last_one(machine_off) -> None:
    last_plan = a_plan(2, quality_budget=0, raw_materials_regular=12345678.5)
    last_plan.machine_decisions[machine_off - 1].scheduled_hours = 0
    last_plan.machine_decisions[4].send_for_training = True

    values = starting_values(COMPANY, last_plan)

    assert values["quality_budget"] == "0"
    assert values["raw_materials_regular"] == "12345678.5"
    assert read_plan(values, 2, COMPANY) == last_plan


def test_the_workers_offered_say_nothing_about_their_speed() -> None:
    choices = worker_choices(COMPANY.workforce)
    assert list(choices) == [str(number) for number in range(29)]
    assert choices["0"] == "Nobody"
    assert choices["3"] == "Operator 3"
    assert choices["10"] == "Operator 10 (new hire)"
