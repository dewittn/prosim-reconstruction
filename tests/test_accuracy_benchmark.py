import pytest

from prosim.config.schema import ProsimConfig
from prosim.engine.accuracy_benchmark import benchmark_cost_constants


def test_every_price_reproduces_the_printed_charges():
    assert benchmark_cost_constants().measured_accuracy == 100.0


@pytest.mark.parametrize(
    "wrong_price",
    [
        {"workforce": {"costs": {"hiring_cost": 2700.0}}},
        {"workforce": {"costs": {"training_cost_per_worker": 1000.0}}},
        {"costs": {"setup_per_hour": 40.0}},
        {"equipment": {"rates": {"per_scheduled_hour": 21.05}}},
        {"logistics": {"parts_order_cost": 100.0}},
    ],
)
def test_a_wrong_price_lowers_the_score(wrong_price):
    config = ProsimConfig.from_dict(wrong_price)

    assert benchmark_cost_constants(config).measured_accuracy < 100.0
