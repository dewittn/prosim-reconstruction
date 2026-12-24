import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from prosim.engine.simulation import Simulation
from prosim.models.company import Company
from tests.saved_games import a_plan, every_row, use_new_database
from web.database.session import get_db_context
from web.games.classes import FIRST_WEEK, add_students, name_company, start_class
from web.games.links import find_class, find_plant
from web.games.problems import ClassHasStarted, CompanyAlreadyNamed, FieldProblem
from web.games.solo import start_solo

TWENTY_FIVE_NAMES = "\n".join(f"Student {number}" for number in range(1, 26))


@pytest.fixture
def db(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with get_db_context() as db:
        yield db


def names(plants) -> list[str]:
    return [plant.student_name for plant in plants]


def start_of(plant) -> dict:
    start = plant.company.model_dump()
    del start["company_id"], start["name"]
    for report in start["reports"]:
        del report["company_id"]
    return start


def test_a_pasted_list_gives_one_plant_a_name(db) -> None:
    game = start_class(
        db, " Monday   class ", "  Ana  Silva \n\n\t\nBen\r\n Chi\u00a0Lo "
    )

    assert (game.name, game.kind, game.weeks, game.week) == (
        "Monday class",
        "class",
        16,
        2,
    )
    assert names(game.plants) == ["Ana Silva", "Ben", "Chi Lo"]
    assert [plant.number for plant in game.plants] == [1, 2, 3]
    assert [plant.shown_name for plant in game.plants] == names(game.plants)


@pytest.mark.parametrize(
    ("typed", "saved"),
    [
        ("\ufeffAna", "Ana"),
        ("\u202eAna", "Ana"),
        ("A\u200bna\u034f", "Ana"),
        ("e\u200b\u0301", "\u00e9"),
        ("Ana\u3164Silva", "Ana Silva"),
        ("\u200dAna\u200c", "Ana"),
        ("\u0645\u06cc\u200c\u062e", "\u0645\u06cc\u200c\u062e"),
        ("\U0001f469\u200d\U0001f527", "\U0001f469\u200d\U0001f527"),
    ],
)
def test_invisible_characters_are_not_saved(db, typed, saved) -> None:
    plant = start_class(db, typed, typed).plants[0]
    assert (plant.game.name, plant.student_name) == (saved, saved)


@pytest.mark.parametrize(
    "blank", ["\u3164", "\u2800", "\u034f", "\ufeff", "\u200d", "\ufe0f", "\u202e "]
)
def test_a_name_that_looks_blank_is_refused(db, blank) -> None:
    plant = start_class(db, "Class", f"Ana\n{blank}\nBen").plants[0]
    assert names(plant.game.plants) == ["Ana", "Ben"]
    with pytest.raises(FieldProblem, match="Enter a name for the company"):
        name_company(db, plant, blank)


def test_every_plant_starts_equal(db) -> None:
    game = start_class(db, "Class", TWENTY_FIVE_NAMES)

    assert len(game.plants) == 25
    assert all(start_of(plant) == start_of(game.plants[0]) for plant in game.plants)
    for plant in game.plants:
        assert plant.company == Company.at_opening_week(
            plant.number, plant.student_name
        )
        assert plant.company.current_week == FIRST_WEEK


def test_a_class_shares_its_orders_but_not_its_breakdowns(db) -> None:
    game = start_class(db, "Class", TWENTY_FIVE_NAMES)
    game.seed = 1
    simulation = Simulation(random_seed=game.seed)
    companies = [plant.company for plant in game.plants]
    repairs: list[list[float]] = [[] for _ in companies]
    trucks = 0

    for week in range(FIRST_WEEK, game.weeks + 1):
        orders = set()
        for place, company in enumerate(companies):
            plan = a_plan(week, company_id=company.company_id)
            result = simulation.process_week(company, plan)
            companies[place] = result.updated_company
            costs = result.weekly_report.weekly_costs
            performance = result.weekly_report.weekly_performance
            repairs[place].append(
                costs.x_costs.machine_repair
                + costs.y_costs.machine_repair
                + costs.z_costs.machine_repair
            )
            orders.add(
                (
                    round(performance.units_ordered, 6),
                    *(
                        (each.product_type, each.shipping_week, each.estimated_demand)
                        for each in result.updated_company.demand.forecasts
                    ),
                )
            )
        assert len(orders) == 1
        trucks += next(iter(orders))[0] > 0

    assert trucks == 4
    assert len({tuple(each) for each in repairs}) == 25


@pytest.mark.parametrize("weeks", [12, 16, 20, 24])
def test_a_class_can_run_for(db, weeks) -> None:
    assert start_class(db, "Class", "Ana", weeks).weeks == weeks


@pytest.mark.parametrize(
    ("name", "students", "weeks", "field", "message"),
    [
        (" ", "Ana", 16, "name", "Enter a name for the class"),
        ("\u200b", "Ana", 16, "name", "Enter a name for the class"),
        ("x" * 81, "Ana", 16, "name", "at most 80 characters"),
        ("Class", "Ana", 8, "weeks", "Pick 12, 16, 20 or 24 weeks"),
        ("Class", " \n \u200b \n", 16, "students", "at least one student"),
        ("Class", "Ana\n" + "x" * 61, 16, "students", "at most 60 characters"),
        ("Class", "Ana Silva\nBen\nana  silva", 16, "students", "ana silva"),
        ("Class", "Jos\u00e9\nJose\u0301", 16, "students", "Jos\u00e9"),
        ("Class", "Ana\nAna\u200b", 16, "students", "More than one student"),
        (
            "Class",
            "\n".join(f"Student {number}" for number in range(41)),
            16,
            "students",
            "at most 40 students",
        ),
    ],
)
def test_mistakes_in_a_new_class_are_explained(
    db, name, students, weeks, field, message
) -> None:
    with pytest.raises(FieldProblem) as problem:
        start_class(db, name, students, weeks)

    assert problem.value.field == field
    assert message in problem.value.message
    assert not any(every_row().values())


SLOW_TO_TIDY = "a" + "\u0315\u0300\u05ae\u0301" * 25_000


def test_a_huge_name_or_list_is_refused_at_once(db) -> None:
    [plant] = start_class(db, "Class", "Ana").plants
    before = every_row()
    started = time.perf_counter()

    for field, limit, refused in [
        ("name", "at most 80", lambda: start_class(db, SLOW_TO_TIDY, "Ana")),
        ("students", "at most 10,000", lambda: start_class(db, "C", SLOW_TO_TIDY)),
        (
            "students",
            "at most 10,000",
            lambda: add_students(db, plant.game, SLOW_TO_TIDY),
        ),
        ("company_name", "at most 40", lambda: name_company(db, plant, SLOW_TO_TIDY)),
        (
            "company_name",
            "at most 40",
            lambda: start_solo(db, SLOW_TO_TIDY, 8, ["balanced"]),
        ),
    ]:
        with pytest.raises(FieldProblem, match=limit) as problem:
            refused()
        assert problem.value.field == field

    assert time.perf_counter() - started < 0.5
    assert every_row() == before


def test_the_longest_names_and_list_are_allowed(db) -> None:
    students = [f"{number:02}" + "x" * 58 for number in range(40)]
    game = start_class(db, "x" * 80, "\n".join(students))
    assert names(game.plants) == students


def test_students_can_join_before_the_first_shared_week(db) -> None:
    game = start_class(db, "Class", "Ana\nBen")

    added = add_students(db, game, "\n Chi \nDee")

    assert names(added) == ["Chi", "Dee"]
    assert [(plant.number, plant.student_name) for plant in game.plants] == [
        (1, "Ana"),
        (2, "Ben"),
        (3, "Chi"),
        (4, "Dee"),
    ]
    assert start_of(added[0]) == start_of(game.plants[0])
    assert find_plant(db, added[1].key).id == added[1].id


def test_students_cannot_join_after_the_first_shared_week(db) -> None:
    game = start_class(db, "Class", "Ana")
    game.week = FIRST_WEEK + 1
    db.commit()
    before = every_row()

    with pytest.raises(ClassHasStarted):
        add_students(db, game, "Ben")

    assert every_row() == before


@pytest.mark.parametrize(
    ("students", "message"),
    [
        ("Ben\nANA", "Already used in this class: ANA"),
        ("ben\nBen", "More than one student has this name: Ben"),
        ("Acme works", "Already used in this class: Acme works"),
        ("", "at least one student"),
        ("\n".join(f"New {n}" for n in range(40)), "This would make 41"),
    ],
)
def test_added_students_follow_the_same_rules(db, students, message) -> None:
    game = start_class(db, "Class", "Ana")
    name_company(db, game.plants[0], "Acme Works")
    before = every_row()

    with pytest.raises(FieldProblem, match=message):
        add_students(db, game, students)

    assert every_row() == before


def test_a_company_is_named_once(db) -> None:
    plant = start_class(db, "Class", "Ana\nBen").plants[0]

    name_company(db, plant, "  Acme   Works ")

    assert plant.company_name == plant.shown_name == plant.company.name == "Acme Works"
    with pytest.raises(CompanyAlreadyNamed, match="Acme Works"):
        name_company(db, plant, "Other")
    assert plant.company_name == "Acme Works"


@pytest.mark.parametrize("name", ["", "x" * 41, "acme WORKS", "ana"])
def test_a_company_name_that_cannot_be_used(db, name) -> None:
    ana, ben = start_class(db, "Class", "Ana\nBen").plants
    name_company(db, ana, "Acme Works")

    with pytest.raises(FieldProblem) as problem:
        name_company(db, ben, name)

    assert problem.value.field == "company_name"
    assert ben.company_name is None
    name_company(db, ben, "Ben")
    assert ben.shown_name == "Ben"


def test_two_classes_can_use_the_same_company_name(db) -> None:
    for name in ["Monday", "Tuesday"]:
        name_company(db, start_class(db, name, "Ana").plants[0], "Acme")


def test_two_students_cannot_take_one_name_at_once(db) -> None:
    game = start_class(db, "Class", "Ana\nBen")
    keys = [plant.key for plant in game.plants]
    together = Barrier(2)

    def take(key: str) -> str:
        with get_db_context() as own_db:
            plant = find_plant(own_db, key)
            assert [each.company_name for each in plant.game.plants] == [None, None]
            together.wait()
            try:
                name_company(own_db, plant, "Acme")
            except FieldProblem:
                return "refused"
            return "named"

    with ThreadPoolExecutor() as pool:
        assert sorted(pool.map(take, keys)) == ["named", "refused"]


def test_two_lists_added_at_once_are_both_kept_in_order(db) -> None:
    teacher_key = start_class(db, "Class", "Ana").teacher_key
    together = Barrier(2)

    def add(student: str) -> None:
        with get_db_context() as own_db:
            game = find_class(own_db, teacher_key)
            assert len(game.plants) == 1
            together.wait()
            add_students(own_db, game, student)

    with ThreadPoolExecutor() as pool:
        list(pool.map(add, ["Ben", "Chi"]))

    db.expire_all()
    plants = find_class(db, teacher_key).plants
    assert [plant.number for plant in plants] == [1, 2, 3]
    assert set(names(plants)) == {"Ana", "Ben", "Chi"}


def test_a_plant_number_is_used_once_in_a_class(db) -> None:
    start_class(db, "Class", "Ana\nBen")
    with pytest.raises(IntegrityError, match="plants.game_id, plants.number"):
        db.execute(text("update plants set number = 1"))
    db.rollback()


def test_a_plant_needs_a_real_game(db) -> None:
    start_class(db, "Class", "Ana")
    with pytest.raises(IntegrityError):
        db.execute(text("update plants set game_id = 99"))
    db.rollback()
