"""
Main simulation engine for PROSIM.

This module orchestrates all the component engines to process a complete
week of simulation:
1. Apply decisions from DECS file
2. Staff the machines (hiring, training, layoffs)
3. Receive due orders
4. Place new orders
5. Draw breakdowns and calculate production (Parts and Assembly departments)
6. Update inventory (consumption, production, shipping)
7. Calculate costs
8. Generate weekly report
9. Advance to next week

The simulation maintains state across weeks and tracks cumulative metrics.
"""

import random
from dataclasses import dataclass, field

from prosim.config.defaults import calculate_reject_rate
from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.costs import (
    CostCalculationInput,
    CostCalculator,
    CumulativeCostReport,
    WeeklyCostReport,
)
from prosim.engine.demand import DemandManager, ShippingPeriodDemand
from prosim.engine.inventory import DemandFulfillmentResult, InventoryManager
from prosim.engine.production import (
    MaterialsOnHand,
    ProductionEngine,
    ProductionResult,
)
from prosim.engine.report_builder import (
    build_cost_report,
    build_demand_report,
    build_inventory_report,
    build_pending_orders_report,
    build_production_report,
)
from prosim.engine.workforce import (
    OperatorManager,
    StaffingResult,
    WorkforceCostResult,
)
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.machines import MachineFloor, part_type_from_code, product_for
from prosim.models.report import PerformanceMetrics, WeeklyReport


@dataclass
class SimulationWeekResult:
    """Results from processing a single week of simulation."""

    week: int
    company_id: int

    # Component results
    staffing_result: StaffingResult
    production_result: ProductionResult
    workforce_cost_result: WorkforceCostResult
    weekly_cost_report: WeeklyCostReport
    cumulative_cost_report: CumulativeCostReport

    # Shipping results (only on shipping weeks)
    shipping_demand: ShippingPeriodDemand | None = None
    fulfillment_result: DemandFulfillmentResult | None = None

    # Updated state
    updated_company: Company = field(default=None)  # type: ignore
    weekly_report: WeeklyReport = field(default=None)  # type: ignore


class Simulation:
    """Main simulation engine that orchestrates all component engines.

    This class manages the complete simulation flow for a PROSIM game.
    It coordinates inventory, workforce, production, costs, and demand
    across simulation weeks.

    Usage:
        simulation = Simulation()
        company = Company.create_new(company_id=1)
        decisions = parse_decs("DECS01.DAT")

        result = simulation.process_week(company, decisions)
        # result.updated_company contains the new state
        # result.weekly_report contains the generated report
    """

    def __init__(
        self,
        config: ProsimConfig | None = None,
        random_seed: int | None = None,
    ):
        """Initialize the simulation engine.

        Args:
            config: Simulation configuration (uses defaults if None)
            random_seed: Random seed for reproducible simulations
        """
        self.config = config or get_default_config()
        self._random_seed = random_seed
        self._rng = random.Random(random_seed)

        # Initialize component engines
        self.inventory_manager = InventoryManager(config=self.config)
        self.operator_manager = OperatorManager(config=self.config)
        self.production_engine = ProductionEngine(config=self.config)
        self.cost_calculator = CostCalculator(config=self.config)
        self.demand_manager = DemandManager(config=self.config, random_seed=random_seed)

        # Cumulative tracking
        self._cumulative_costs: CumulativeCostReport | None = None

    def set_random_seed(self, seed: int | None) -> None:
        """Set random seed for reproducible simulations.

        Args:
            seed: Random seed (None for system random)
        """
        self._random_seed = seed
        self._rng = random.Random(seed)
        self.demand_manager.set_random_seed(seed)

    def apply_decisions_to_machines(
        self,
        machine_floor: MachineFloor,
        decisions: Decisions,
    ) -> MachineFloor:
        updated_floor = machine_floor
        machine_ids = sorted(machine_floor.machines)

        for machine_id, md in zip(
            machine_ids, decisions.machine_decisions, strict=False
        ):
            machine = machine_floor.machines[machine_id]
            updated_floor = updated_floor.update_machine(
                machine.assign(
                    operator_id=md.operator_id,
                    part_type=part_type_from_code(md.part_type, machine.department),
                    scheduled_hours=md.scheduled_hours,
                    send_for_training=md.send_for_training,
                )
            )

        return updated_floor

    def draw_breakdowns(self, machine_floor: MachineFloor) -> MachineFloor:
        odds = self.config.equipment.repair.probability_per_machine_per_week
        for machine_id in sorted(machine_floor.machines):
            machine = machine_floor.machines[machine_id]
            drew_a_breakdown = self._rng.random() < odds
            machine_floor = machine_floor.update_machine(
                machine.model_copy(
                    update={"needs_repair": drew_a_breakdown and machine.is_assigned}
                )
            )
        return machine_floor

    def calculate_performance_metrics(
        self,
        production_result: ProductionResult,
        weekly_costs: WeeklyCostReport,
        fulfillment_result: DemandFulfillmentResult | None,
    ) -> PerformanceMetrics:
        """Calculate weekly performance metrics.

        Args:
            production_result: Production results for the week
            weekly_costs: Weekly cost report
            fulfillment_result: Demand fulfillment result (if shipping week)

        Returns:
            PerformanceMetrics for the week
        """
        # Standard costs calculation (simplified - based on production rates)
        # In a more complete implementation, this would use standard cost per unit
        total_production = production_result.total_net_production
        standard_cost_estimate = (
            total_production * 10.0  # Placeholder standard cost per unit
        )

        actual_costs = weekly_costs.total_costs

        # Efficiency percentage
        if actual_costs > 0:
            efficiency = (standard_cost_estimate / actual_costs) * 100
        else:
            efficiency = 100.0

        # Variance per unit
        if total_production > 0:
            variance = (actual_costs - standard_cost_estimate) / total_production
        else:
            variance = 0.0

        # On-time delivery (only on shipping weeks)
        on_time_delivery = None
        if fulfillment_result:
            total_demand = sum(
                fulfillment_result.units_shipped.get(p, 0)
                + fulfillment_result.units_short.get(p, 0)
                for p in ["X", "Y", "Z"]
            )
            total_shipped = sum(fulfillment_result.units_shipped.values())
            if total_demand > 0:
                on_time_delivery = (total_shipped / total_demand) * 100

        return PerformanceMetrics(
            total_standard_costs=standard_cost_estimate,
            total_actual_costs=actual_costs,
            percent_efficiency=efficiency,
            variance_per_unit=variance,
            on_time_delivery=on_time_delivery,
        )

    def process_week(
        self,
        company: Company,
        decisions: Decisions,
    ) -> SimulationWeekResult:
        """Process a complete week of simulation.

        This is the main entry point for simulation processing.

        Args:
            company: Current company state
            decisions: Decisions from DECS file

        Returns:
            SimulationWeekResult with updated state and report
        """
        current_week = company.current_week

        if decisions.week != current_week:
            raise ValueError(
                f"Decisions week {decisions.week} doesn't match "
                f"company week {current_week}"
            )

        demand_schedule = company.demand
        if not demand_schedule.forecasts:
            demand_schedule = self.demand_manager.initialize_demand_schedule(
                start_week=current_week,
                periods_ahead=2,
            )

        machine_floor = self.apply_decisions_to_machines(company.machines, decisions)

        workforce, machine_floor, staffing = self.operator_manager.staff_machines(
            company.workforce, machine_floor
        )

        inventory = company.inventory
        order_book = company.orders
        inventory, order_book, receipt_result = self.inventory_manager.receive_orders(
            inventory, order_book, current_week
        )

        order_book = self.inventory_manager.place_orders(
            order_book,
            current_week,
            raw_materials_regular=decisions.raw_materials_regular,
            raw_materials_expedited=decisions.raw_materials_expedited,
            parts_x_prime=decisions.part_orders.x_prime,
            parts_y_prime=decisions.part_orders.y_prime,
            parts_z_prime=decisions.part_orders.z_prime,
        )

        regular_orders = 1 if decisions.raw_materials_regular > 0 else 0
        expedited_orders = 1 if decisions.raw_materials_expedited > 0 else 0
        parts_orders = sum(
            1
            for p in [
                decisions.part_orders.x_prime,
                decisions.part_orders.y_prime,
                decisions.part_orders.z_prime,
            ]
            if p > 0
        )

        machine_floor = self.draw_breakdowns(machine_floor)
        production_result = self.production_engine.calculate_from_machine_floor(
            machine_floor,
            staffing.paces,
            materials=MaterialsOnHand(
                raw_materials=self.inventory_manager.get_available_raw_materials(
                    inventory
                ),
                parts=self.inventory_manager.get_available_parts(inventory),
            ),
            reject_rate=calculate_reject_rate(decisions.quality_budget),
        )

        machine_floor = self.production_engine.update_machine_floor_after_production(
            machine_floor, production_result
        )

        gross_parts = production_result.parts_department.gross_production_by_type
        inventory, _ = self.inventory_manager.consume_raw_materials(
            inventory, gross_parts
        )

        net_parts = production_result.parts_department.net_production_by_type
        inventory = self.inventory_manager.add_parts_production(inventory, net_parts)

        gross_products = production_result.assembly_department.gross_production_by_type
        inventory, _ = self.inventory_manager.consume_parts(inventory, gross_products)

        net_products = production_result.assembly_department.net_production_by_type
        inventory = self.inventory_manager.add_products_production(
            inventory, net_products
        )

        shipping_demand: ShippingPeriodDemand | None = None
        fulfillment_result: DemandFulfillmentResult | None = None
        demand_shortage: dict[str, float] = {"X": 0.0, "Y": 0.0, "Z": 0.0}
        carryover: dict[str, float] = {"X": 0.0, "Y": 0.0, "Z": 0.0}

        if self.demand_manager.is_shipping_week(current_week):
            demand = self.demand_manager.get_demand_for_week(
                demand_schedule, current_week
            )
            if demand:
                inventory, fulfillment_result = self.inventory_manager.fulfill_demand(
                    inventory, demand
                )

                demand_schedule, shipping_demand, carryover = (
                    self.demand_manager.process_shipping_week(
                        demand_schedule,
                        current_week,
                        fulfillment_result.units_shipped,
                    )
                )

                demand_shortage = self.demand_manager.calculate_demand_penalty_units(
                    demand, fulfillment_result.units_shipped
                )

            demand_schedule = self.demand_manager.add_next_period_forecasts(
                demand_schedule, current_week, carryover
            )

        workforce_costs = self.operator_manager.calculate_weekly_costs(staffing)

        cost_input = CostCalculationInput(
            week=current_week,
            production_result=production_result,
            inventory=inventory,
            order_book=order_book,
            workforce_costs=workforce_costs,
            quality_budget=decisions.quality_budget,
            maintenance_budget=decisions.maintenance_budget,
            demand_fulfilled={
                p: fulfillment_result.units_shipped.get(p, 0.0)
                if fulfillment_result
                else 0.0
                for p in ["X", "Y", "Z"]
            },
            demand_shortage=demand_shortage,
            expedited_orders_count=expedited_orders,
            regular_orders_count=regular_orders,
            parts_orders_count=parts_orders,
            machine_repairs=_count_repairs(machine_floor),
        )

        weekly_cost_report = self.cost_calculator.calculate_weekly_costs(cost_input)
        cumulative_cost_report = self.cost_calculator.accumulate_costs(
            self._cumulative_costs, weekly_cost_report
        )
        self._cumulative_costs = cumulative_cost_report

        shipping_week = self.demand_manager.next_shipping_week(current_week)

        weekly_performance = self.calculate_performance_metrics(
            production_result, weekly_cost_report, fulfillment_result
        )

        cumulative_performance = PerformanceMetrics(
            total_standard_costs=cumulative_cost_report.total_costs * 0.8,  # Estimate
            total_actual_costs=cumulative_cost_report.total_costs,
            percent_efficiency=weekly_performance.percent_efficiency,
            variance_per_unit=weekly_performance.variance_per_unit,
            on_time_delivery=weekly_performance.on_time_delivery,
        )

        weekly_report = WeeklyReport(
            week=current_week,
            company_id=company.company_id,
            weekly_costs=build_cost_report(weekly_cost_report),
            cumulative_costs=build_cost_report(cumulative_cost_report),
            production=build_production_report(production_result),
            inventory=build_inventory_report(inventory),
            pending_orders=build_pending_orders_report(order_book),
            demand_x=build_demand_report(demand_schedule, shipping_week, "X"),
            demand_y=build_demand_report(demand_schedule, shipping_week, "Y"),
            demand_z=build_demand_report(demand_schedule, shipping_week, "Z"),
            weekly_performance=weekly_performance,
            cumulative_performance=cumulative_performance,
        )

        updated_company = company.model_copy(
            update={
                "inventory": inventory,
                "machines": machine_floor,
                "workforce": workforce,
                "orders": order_book,
                "demand": demand_schedule,
                "total_costs": company.total_costs + weekly_cost_report.total_costs,
            }
        )

        updated_company = updated_company.add_report(weekly_report)
        updated_company = updated_company.advance_week()

        return SimulationWeekResult(
            week=current_week,
            company_id=company.company_id,
            staffing_result=staffing,
            production_result=production_result,
            workforce_cost_result=workforce_costs,
            weekly_cost_report=weekly_cost_report,
            cumulative_cost_report=cumulative_cost_report,
            shipping_demand=shipping_demand,
            fulfillment_result=fulfillment_result,
            updated_company=updated_company,
            weekly_report=weekly_report,
        )

    def reset(self) -> None:
        """Reset simulation state for a new game."""
        self._cumulative_costs = None
        if self._random_seed is not None:
            self.set_random_seed(self._random_seed)


def _count_repairs(machine_floor: MachineFloor) -> dict[str, int]:
    repairs = {"X": 0, "Y": 0, "Z": 0}
    for machine in machine_floor.machines.values():
        if machine.needs_repair and machine.assignment and machine.assignment.part_type:
            repairs[product_for(machine.assignment.part_type)] += 1
    return repairs


def run_simulation(
    company: Company,
    decisions_list: list[Decisions],
    config: ProsimConfig | None = None,
    random_seed: int | None = None,
) -> list[SimulationWeekResult]:
    """Run simulation for multiple weeks.

    Convenience function to process multiple weeks of decisions.

    Args:
        company: Initial company state
        decisions_list: List of decisions for each week
        config: Simulation configuration
        random_seed: Random seed for reproducibility

    Returns:
        List of SimulationWeekResult for each week
    """
    simulation = Simulation(config=config, random_seed=random_seed)
    results = []
    current_company = company

    for decisions in decisions_list:
        result = simulation.process_week(current_company, decisions)
        results.append(result)
        current_company = result.updated_company

    return results
