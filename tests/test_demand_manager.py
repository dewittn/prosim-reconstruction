from prosim.config.schema import ProsimConfig, SimulationConfig
from prosim.engine.demand import DemandManager
from prosim.models.orders import DemandSchedule


class TestDemandManagerInit:
    def test_init_with_defaults(self):
        manager = DemandManager()
        assert manager.config is not None
        assert manager.base_demand == {"X": 8467.0, "Y": 6973.0, "Z": 5475.0}

    def test_init_with_custom_config(self):
        config = ProsimConfig(
            simulation=SimulationConfig(shipping_frequency=6),
        )
        manager = DemandManager(config=config)
        assert manager.config.simulation.shipping_frequency == 6

    def test_init_with_random_seed(self):
        manager1 = DemandManager(random_seed=42)
        manager2 = DemandManager(random_seed=42)

        forecast1 = manager1.generate_forecast("X", shipping_week=4, current_week=1)
        forecast2 = manager2.generate_forecast("X", shipping_week=4, current_week=1)
        assert forecast1.estimated_demand == forecast2.estimated_demand

    def test_init_with_custom_base_demand(self):
        custom_demand = {"X": 500.0, "Y": 300.0, "Z": 100.0}
        manager = DemandManager(base_demand=custom_demand)
        assert manager.base_demand == custom_demand

    def test_set_random_seed(self):
        manager = DemandManager()
        manager.set_random_seed(42)

        forecast1 = manager.generate_forecast("X", shipping_week=4, current_week=1)
        manager.set_random_seed(42)
        forecast2 = manager.generate_forecast("X", shipping_week=4, current_week=1)
        assert forecast1.estimated_demand == forecast2.estimated_demand


class TestForecastGeneration:
    def test_generate_forecast_basic(self):
        manager = DemandManager(random_seed=42)
        forecast = manager.generate_forecast(
            product_type="X",
            shipping_week=4,
            current_week=1,
        )
        assert forecast.product_type == "X"
        assert forecast.shipping_week == 4
        assert forecast.estimated_demand > 0
        assert forecast.actual_demand is None
        assert forecast.carryover == 0.0

    def test_generate_forecast_with_carryover(self):
        manager = DemandManager(random_seed=42)
        forecast = manager.generate_forecast(
            product_type="Y",
            shipping_week=8,
            current_week=4,
            carryover=50.0,
        )
        assert forecast.carryover == 50.0
        assert forecast.total_demand == forecast.estimated_demand + 50.0

    def test_forecast_uncertainty_decreases_over_time(self):
        manager = DemandManager(random_seed=123)

        assert manager.get_forecast_std_dev(4) == 300
        assert manager.get_forecast_std_dev(2) == 200
        assert manager.get_forecast_std_dev(1) == 100
        assert manager.get_forecast_std_dev(0) == 0

    def test_nothing_is_uncertain_in_the_shipping_week(self):
        manager = DemandManager(random_seed=42)

        for product in "XYZ":
            forecast = manager.generate_forecast(product, 4, 4)
            assert forecast.product_type == product
            assert forecast.estimated_demand == manager.real_order(product, 4)


class TestShippingWeekHelpers:
    def test_is_shipping_week_default_frequency(self):
        manager = DemandManager()

        assert not manager.is_shipping_week(1)
        assert not manager.is_shipping_week(2)
        assert not manager.is_shipping_week(3)
        assert manager.is_shipping_week(4)
        assert not manager.is_shipping_week(5)
        assert manager.is_shipping_week(8)
        assert manager.is_shipping_week(12)

    def test_is_shipping_week_custom_frequency(self):
        config = ProsimConfig(simulation=SimulationConfig(shipping_frequency=6))
        manager = DemandManager(config=config)

        assert not manager.is_shipping_week(4)
        assert manager.is_shipping_week(6)
        assert not manager.is_shipping_week(8)
        assert manager.is_shipping_week(12)

    def test_next_shipping_week_basic(self):
        manager = DemandManager()

        assert manager.next_shipping_week(1) == 4
        assert manager.next_shipping_week(2) == 4
        assert manager.next_shipping_week(3) == 4
        assert manager.next_shipping_week(4) == 4
        assert manager.next_shipping_week(5) == 8
        assert manager.next_shipping_week(9) == 12

    def test_next_shipping_week_custom_frequency(self):
        config = ProsimConfig(simulation=SimulationConfig(shipping_frequency=3))
        manager = DemandManager(config=config)

        assert manager.next_shipping_week(1) == 3
        assert manager.next_shipping_week(3) == 3
        assert manager.next_shipping_week(4) == 6


class TestDemandScheduleManagement:
    def test_initialize_demand_schedule_basic(self):
        manager = DemandManager(random_seed=42)
        schedule = manager.initialize_demand_schedule(start_week=1, periods_ahead=2)

        assert isinstance(schedule, DemandSchedule)
        assert len(schedule.forecasts) == 6

        week4_forecasts = schedule.get_forecasts_for_week(4)
        week8_forecasts = schedule.get_forecasts_for_week(8)
        assert len(week4_forecasts) == 3
        assert len(week8_forecasts) == 3

    def test_initialize_demand_schedule_from_mid_period(self):
        manager = DemandManager(random_seed=42)
        schedule = manager.initialize_demand_schedule(start_week=6, periods_ahead=2)

        week8_forecasts = schedule.get_forecasts_for_week(8)
        week12_forecasts = schedule.get_forecasts_for_week(12)
        assert len(week8_forecasts) == 3
        assert len(week12_forecasts) == 3

    def test_add_next_period_forecasts(self):
        manager = DemandManager(random_seed=42)
        schedule = manager.initialize_demand_schedule(start_week=1, periods_ahead=1)

        assert len(schedule.forecasts) == 3

        carryover = {"X": 50.0, "Y": 0.0, "Z": 0.0}
        updated = manager.add_next_period_forecasts(
            schedule=schedule,
            current_week=4,
            carryover=carryover,
        )

        assert len(updated.forecasts) == 6
        week8_forecasts = updated.get_forecasts_for_week(8)
        assert len(week8_forecasts) == 3

        x_forecast = next(f for f in week8_forecasts if f.product_type == "X")
        assert x_forecast.carryover == 50.0


class TestGetDemandForWeek:
    def test_get_demand_for_shipping_week(self):
        manager = DemandManager(random_seed=42)
        schedule = manager.initialize_demand_schedule(start_week=1, periods_ahead=2)

        demand = manager.get_demand_for_week(schedule, week=4)

        assert demand is not None
        assert "X" in demand
        assert "Y" in demand
        assert "Z" in demand

    def test_get_demand_for_non_shipping_week(self):
        manager = DemandManager()
        schedule = manager.initialize_demand_schedule(start_week=1, periods_ahead=2)

        demand = manager.get_demand_for_week(schedule, week=3)
        assert demand is None

    def test_a_truck_takes_the_real_order_and_what_is_late(self):
        manager = DemandManager(random_seed=42)
        schedule = manager.initialize_demand_schedule(start_week=1, periods_ahead=1)
        schedule = schedule.update_forecast("X", 4, carryover=50.0)

        assert manager.get_demand_for_week(schedule, week=4) == {
            "X": manager.real_order("X", 4) + 50.0,
            "Y": manager.real_order("Y", 4),
            "Z": manager.real_order("Z", 4),
        }


class TestReproducibility:
    def test_same_seed_same_forecasts(self):
        manager1 = DemandManager(random_seed=12345)
        manager2 = DemandManager(random_seed=12345)

        forecasts1 = [
            manager1.generate_forecast("X", 4, 1),
            manager1.generate_forecast("Y", 4, 1),
            manager1.generate_forecast("Z", 4, 1),
        ]
        forecasts2 = [
            manager2.generate_forecast("X", 4, 1),
            manager2.generate_forecast("Y", 4, 1),
            manager2.generate_forecast("Z", 4, 1),
        ]

        for f1, f2 in zip(forecasts1, forecasts2, strict=True):
            assert f1.estimated_demand == f2.estimated_demand

    def test_different_seeds_different_forecasts(self):
        manager1 = DemandManager(random_seed=111)
        manager2 = DemandManager(random_seed=222)

        forecast1 = manager1.generate_forecast("X", 4, 1)
        forecast2 = manager2.generate_forecast("X", 4, 1)

        assert forecast1.estimated_demand != forecast2.estimated_demand
