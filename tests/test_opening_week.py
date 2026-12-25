import tomllib
from pathlib import Path

import pytest

from prosim.config.defaults import BOM
from prosim.config.schema import get_default_config
from prosim.io.decs_parser import parse_decs
from prosim.models.company import Company, GameState
from prosim.models.decisions import Decisions
from prosim.models.opening import OPENING_WEEK_FILE, opening_plan
from prosim.models.operators import Workforce
from prosim.models.orders import OrderType

REPO = Path(__file__).parent.parent
PACKAGE = REPO / "prosim"
ARCHIVE = REPO / "archive" / "data"
WEEK_1 = ARCHIVE / "week1.txt"
PLAN_OF_WEEK_1 = ARCHIVE / "DECS14_Aroot.DAT"


@pytest.fixture
def company() -> Company:
    return Company.at_opening_week(company_id=7, name="Seven")


def test_parts_used_follow_from_the_products_made() -> None:
    lines = [line.split() for line in WEEK_1.read_text().splitlines()]
    assembly = lines.index(["Assembly", "Department:"])
    made = dict.fromkeys("XYZ", 0.0)
    for words in lines[assembly:]:
        if len(words) == 7 and words[2] in made:
            made[words[2]] += float(words[5]) + float(words[6])
    printed = {
        words[0]: float(words[3])
        for words in lines[assembly:]
        if words and words[0] in ("X'", "Y'", "Z'")
    }

    used = dict.fromkeys(printed, 0.0)
    for product, recipe in BOM.items():
        for part, each in recipe.items():
            used[part] += made[product] * each

    assert made == {"X": 1658.0, "Y": 1092.0, "Z": 1470.0}
    assert used == pytest.approx(printed, abs=1.0)


def test_it_is_the_end_of_week_1(company) -> None:
    assert (company.company_id, company.name) == (7, "Seven")
    assert company.current_week == 2
    assert [(r.company_id, r.week) for r in company.reports] == [(7, 1)]
    assert company.total_costs == pytest.approx(44693.0, abs=0.5)


def test_stock(company) -> None:
    stock = company.inventory
    assert stock.raw_materials.beginning == 0.0
    assert [stock.parts.get(p).beginning for p in ("X'", "Y'", "Z'")] == [
        1139.0,
        492.0,
        1517.0,
    ]
    assert [stock.products.get(p).beginning for p in "XYZ"] == [1472.0, 1032.0, 1317.0]


def test_orders_still_to_come(company) -> None:
    assert sorted(
        (order.order_type, order.week_due, order.amount)
        for order in company.orders.orders
    ) == sorted(
        [
            (OrderType.RAW_MATERIALS_EXPEDITED, 2, 10000.0),
            (OrderType.RAW_MATERIALS_REGULAR, 2, 12000.0),
            (OrderType.RAW_MATERIALS_REGULAR, 4, 10000.0),
            (OrderType.PARTS_X_PRIME, 2, 600.0),
            (OrderType.PARTS_Y_PRIME, 2, 500.0),
            (OrderType.PARTS_Z_PRIME, 2, 400.0),
        ]
    )


def test_last_part_type_on_each_machine(company) -> None:
    machines = company.machines.machines
    assert " ".join(str(machines[i].last_part_type) for i in range(1, 10)) == (
        "X' Y' Z' X' Z Y X Z Z"
    )


def test_week_1_training_is_applied(company) -> None:
    starting = Workforce.create_initial().operators
    levels_gained = {
        number: worker.training_level - starting[number].training_level
        for number, worker in company.workforce.operators.items()
    }
    assert [number for number, gain in levels_gained.items() if gain == 1] == [
        2,
        3,
        6,
        7,
        9,
    ]
    assert sum(levels_gained.values()) == 5


def test_demand_is_due_in_week_4(company) -> None:
    assert [
        (f.product_type, f.shipping_week, f.total_demand)
        for f in company.demand.forecasts
    ] == [("X", 4, 8467.0), ("Y", 4, 6973.0), ("Z", 4, 5475.0)]


def test_two_companies_do_not_share_anything() -> None:
    first = Company.at_opening_week(company_id=1)
    first.reports[0].weekly_costs.x_costs.labor = 0.0

    second = Company.at_opening_week(company_id=2)
    assert second.reports[0].weekly_costs.x_costs.labor == 1200.0


def test_every_company_in_a_new_game_starts_there() -> None:
    game = GameState.create_multiplayer("test", num_companies=3)

    assert game.current_week == 2
    assert [c.current_week for c in game.companies.values()] == [2, 2, 2]


def test_the_wheel_includes_every_data_file() -> None:
    config = tomllib.loads((REPO / "pyproject.toml").read_text())
    patterns = config["tool"]["setuptools"]["package-data"]["prosim"]
    packaged = {path for pattern in patterns for path in PACKAGE.glob(pattern)}
    data_files = {
        path
        for path in PACKAGE.rglob("*")
        if path.is_file()
        and path.suffix not in (".py", ".pyc")
        and not path.name.startswith(".")
    }

    assert OPENING_WEEK_FILE in packaged
    assert packaged == data_files


@pytest.fixture
def plan(company) -> Decisions:
    return opening_plan(company.reports[0], get_default_config())


def printed(heading: str) -> list[list[str]]:
    lines = [line.split() for line in WEEK_1.read_text().splitlines()]
    return lines[lines.index(heading.split()) :]


def test_the_plan_of_week_1_is_the_one_in_the_archive(plan) -> None:
    sent = parse_decs(PLAN_OF_WEEK_1)
    assert sent.week == plan.week == 1
    assert plan == sent.model_copy(update={"company_id": plan.company_id})


def test_the_plan_of_week_1_is_what_the_report_prints(plan) -> None:
    machines = [
        (int(words[1]), float(words[3]), words[2])
        for heading in ("Part Department:", "Assembly Department:")
        for words in printed(heading)[:12]
        if len(words) == 7 and words[0].isdigit()
    ][:9]
    codes = {"X": 1, "Y": 2, "Z": 3}
    assert [
        (row.operator_id, row.scheduled_hours, row.part_type)
        for row in plan.machine_decisions
    ] == [(worker, hours, codes[made[0]]) for worker, hours, made in machines]


def test_before_week_1_the_stock_is_what_the_report_starts_with() -> None:
    before = Company.before_opening_week(company_id=7, name="Seven")
    after = Company.at_opening_week(company_id=7).reports[0].inventory
    stock = before.inventory
    assert (before.company_id, before.name, before.current_week) == (7, "Seven", 1)
    assert (before.reports, before.workforce.operators) == ([], {})
    assert stock.raw_materials.beginning == after.raw_materials.beginning_inventory
    assert stock.raw_materials.beginning == 9999.0
    assert [stock.parts.get(p).beginning for p in ("X'", "Y'", "Z'")] == [
        1541.0,
        1356.0,
        952.0,
    ]
    assert [stock.products.get(p).beginning for p in "XYZ"] == [65.0, 105.0, 70.0]


def test_only_orders_from_earlier_weeks_are_on_the_way_before_week_1() -> None:
    before = Company.before_opening_week(company_id=1)
    assert [
        (order.order_type, order.week_due, order.amount)
        for order in before.orders.orders
    ] == [
        (OrderType.RAW_MATERIALS_REGULAR, 1, 1100.0),
        (OrderType.PARTS_X_PRIME, 1, 1000.0),
        (OrderType.PARTS_Y_PRIME, 1, 700.0),
        (OrderType.PARTS_Z_PRIME, 1, 500.0),
        (OrderType.RAW_MATERIALS_REGULAR, 2, 12000.0),
    ]


def test_only_the_machine_that_was_set_up_in_week_1_is_unknown_before_it() -> None:
    before = Company.before_opening_week(company_id=1).machines.machines
    after = Company.at_opening_week(company_id=1).machines.machines
    changed = {
        number: machine.last_part_type
        for number, machine in before.items()
        if machine.last_part_type != after[number].last_part_type
    }
    assert changed == {9: None}


def test_anybody_can_be_hired_only_while_nobody_has_worked_there() -> None:
    assert Workforce().will_show_up(1)
    assert not Workforce().will_show_up(50)
    let_go = Workforce.create_initial().model_copy(update={"let_go": [9]})
    without = {n: w for n, w in let_go.operators.items() if n != 9}
    assert not let_go.model_copy(update={"operators": without}).will_show_up(9)
    nobody_left = Workforce(let_go=[9])
    assert not nobody_left.will_show_up(9)
