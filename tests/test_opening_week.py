import io
import tomllib
from pathlib import Path

import pytest

from prosim.config.defaults import BOM
from prosim.io.rept_parser import write_rept_human_readable
from prosim.models.company import Company, GameState
from prosim.models.opening import OPENING_WEEK_FILE
from prosim.models.operators import Workforce
from prosim.models.orders import OrderType

REPO = Path(__file__).parent.parent
PACKAGE = REPO / "prosim"
WEEK_1 = REPO / "archive" / "data" / "week1.txt"
PRINTED_STANDARD_COSTS = "28913.0"
STANDARD_COSTS_FROM_THE_PRODUCTS_MADE = "28909.4"


def words_and_numbers(report: str) -> tuple[list[str], list[float]]:
    words, numbers = [], []
    for word in report.split():
        try:
            numbers.append(float(word))
        except ValueError:
            words.append(word)
    return words, numbers


@pytest.fixture
def company() -> Company:
    return Company.at_opening_week(company_id=7, name="Seven")


def test_the_first_report_reads_like_the_original(company) -> None:
    written = io.StringIO()
    write_rept_human_readable(company.reports[0], written)
    original = WEEK_1.read_text().replace(
        PRINTED_STANDARD_COSTS, STANDARD_COSTS_FROM_THE_PRODUCTS_MADE
    )

    our_words, our_numbers = words_and_numbers(written.getvalue())
    words, numbers = words_and_numbers(original)
    assert our_words == words
    assert our_numbers == pytest.approx(numbers, abs=0.5)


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
