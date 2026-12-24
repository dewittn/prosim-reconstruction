from prosim.config.schema import ProsimConfig, get_default_config
from prosim.luck import luck_for, new_seed
from prosim.models.orders import DemandForecast, DemandSchedule


class DemandManager:
    def __init__(
        self,
        config: ProsimConfig | None = None,
        random_seed: int | None = None,
        base_demand: dict[str, float] | None = None,
    ):
        self.config = config or get_default_config()
        self.random_seed = new_seed() if random_seed is None else random_seed
        self.base_demand = base_demand or self.config.demand.base_demand.copy()

    def set_random_seed(self, seed: int | None) -> None:
        self.random_seed = new_seed() if seed is None else seed

    def get_forecast_std_dev(self, weeks_until_shipping: int) -> float:
        """Get forecast standard deviation based on weeks until shipping.

        Args:
            weeks_until_shipping: Number of weeks until shipping period

        Returns:
            Standard deviation for forecast uncertainty
        """
        std_devs = self.config.demand.forecast_std_dev_weeks_out
        # Use configured value or default to 0 if beyond known range
        return float(std_devs.get(weeks_until_shipping, 0))

    def generate_forecast(
        self,
        product_type: str,
        shipping_week: int,
        current_week: int,
        carryover: float = 0.0,
    ) -> DemandForecast:
        base = self.base_demand.get(product_type, 0.0)
        weeks_out = shipping_week - current_week

        # Get standard deviation for this many weeks out
        std_dev = self.get_forecast_std_dev(weeks_out)

        # Generate estimated demand with uncertainty
        if std_dev > 0:
            # Use normal distribution for forecast uncertainty
            luck = luck_for(
                self.random_seed, "demand", current_week, shipping_week, product_type
            )
            variation = luck.gauss(0, std_dev)
            estimated = max(0.0, base + variation)  # Demand can't be negative
        else:
            estimated = base

        return DemandForecast(
            product_type=product_type,
            shipping_week=shipping_week,
            estimated_demand=estimated,
            actual_demand=None,
            carryover=carryover,
        )

    def is_shipping_week(self, week: int) -> bool:
        """Check if the given week is a shipping week.

        Args:
            week: Week number to check

        Returns:
            True if this is a shipping week
        """
        frequency = self.config.simulation.shipping_frequency
        return week % frequency == 0

    def next_shipping_week(self, current_week: int) -> int:
        """Calculate the next shipping week.

        Args:
            current_week: Current simulation week

        Returns:
            Next shipping week number
        """
        frequency = self.config.simulation.shipping_frequency
        remainder = current_week % frequency
        if remainder == 0:
            return current_week
        return current_week + (frequency - remainder)

    def initialize_demand_schedule(
        self,
        start_week: int,
        periods_ahead: int = 2,
    ) -> DemandSchedule:
        """Initialize demand schedule with forecasts for upcoming periods.

        Args:
            start_week: Starting week of simulation
            periods_ahead: How many shipping periods ahead to forecast

        Returns:
            Initialized DemandSchedule
        """
        schedule = DemandSchedule(
            shipping_frequency=self.config.simulation.shipping_frequency,
        )

        # Find the first shipping week at or after start_week
        first_shipping = self.next_shipping_week(start_week)

        # Generate forecasts for each period
        for i in range(periods_ahead):
            shipping_week = first_shipping + (
                i * self.config.simulation.shipping_frequency
            )

            for product_type in ["X", "Y", "Z"]:
                forecast = self.generate_forecast(
                    product_type=product_type,
                    shipping_week=shipping_week,
                    current_week=start_week,
                    carryover=0.0,
                )
                schedule = schedule.add_forecast(forecast)

        return schedule

    def add_next_period_forecasts(
        self,
        schedule: DemandSchedule,
        current_week: int,
        carryover: dict[str, float],
    ) -> DemandSchedule:
        """Add forecasts for the next shipping period.

        Called after processing a shipping week to add forecasts for the
        newly visible period.

        Args:
            schedule: Current demand schedule
            current_week: Current simulation week
            carryover: Carryover from the just-completed shipping period

        Returns:
            Updated schedule with new forecasts
        """
        # Calculate the new shipping week to forecast
        frequency = self.config.simulation.shipping_frequency

        # Find the furthest shipping week we already have forecasts for
        max_shipping_week = 0
        for forecast in schedule.forecasts:
            if forecast.shipping_week > max_shipping_week:
                max_shipping_week = forecast.shipping_week

        # Add forecasts for the next period after max
        new_shipping_week = max_shipping_week + frequency

        updated_schedule = schedule
        for product_type in ["X", "Y", "Z"]:
            forecast = self.generate_forecast(
                product_type=product_type,
                shipping_week=new_shipping_week,
                current_week=current_week,
                carryover=carryover.get(product_type, 0.0),
            )
            updated_schedule = updated_schedule.add_forecast(forecast)

        return updated_schedule

    def get_demand_for_week(
        self,
        schedule: DemandSchedule,
        week: int,
    ) -> dict[str, float] | None:
        """Get demand amounts for a shipping week.

        Returns actual demand if available, otherwise estimated demand.

        Args:
            schedule: Current demand schedule
            week: Week to get demand for

        Returns:
            Demand by product type, or None if not a shipping week
        """
        if not self.is_shipping_week(week):
            return None

        forecasts = schedule.get_forecasts_for_week(week)
        if not forecasts:
            return None

        demand = {}
        for forecast in forecasts:
            # Use actual if available, else estimated
            base_demand = (
                forecast.actual_demand
                if forecast.actual_demand is not None
                else forecast.estimated_demand
            )
            demand[forecast.product_type] = base_demand + forecast.carryover

        return demand
