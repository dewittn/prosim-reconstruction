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

Everything that carries over from week to week lives in the company.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from prosim.config.defaults import calculate_reject_rate
from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.costs import (
    CostCalculationInput,
    CostCalculator,
    CumulativeCostReport,
    WeeklyCostReport,
)
from prosim.engine.demand import DemandManager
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
    read_cumulative_costs,
)
from prosim.engine.scoring import (
    score_since_week_1,
    score_week,
    units_shipped_on_time,
)
from prosim.engine.workforce import (
    OperatorManager,
    StaffingResult,
    WorkforceCostResult,
    real_pace,
)
from prosim.luck import luck_for, new_seed
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.inventory import Inventory
from prosim.models.machines import MachineFloor, part_type_from_code, product_for
from prosim.models.operators import Operator
from prosim.models.orders import DemandSchedule
from prosim.models.report import WeeklyReport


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
    fulfillment_result: DemandFulfillmentResult | None = None

    # Updated state
    updated_company: Company = field(default=None)  # type: ignore
    weekly_report: WeeklyReport = field(default=None)  # type: ignore


@dataclass
class _Shipment:
    fulfillment: DemandFulfillmentResult
    units_ordered: float
    units_on_time: float


class Simulation:
    """Main simulation engine that orchestrates all component engines.

    This class manages the complete simulation flow for a PROSIM game.
    It coordinates inventory, workforce, production, costs, and demand
    across simulation weeks.

    Usage:
        simulation = Simulation()
        company = Company.at_opening_week(company_id=1)
        decisions = parse_decs("DECS01.DAT")

        result = simulation.process_week(company, decisions)
        # result.updated_company contains the new state
        # result.weekly_report contains the generated report
    """

    def __init__(
        self,
        config: ProsimConfig | None = None,
        random_seed: int | None = None,
        reject_rate_for: Callable[[float], float] = calculate_reject_rate,
        pace_of: Callable[[Operator], float] = real_pace,
    ):
        self.config = config or get_default_config()
        self.random_seed = new_seed() if random_seed is None else random_seed
        self.reject_rate_for = reject_rate_for

        self.inventory_manager = InventoryManager(config=self.config)
        self.operator_manager = OperatorManager(config=self.config, pace_of=pace_of)
        self.production_engine = ProductionEngine(config=self.config)
        self.cost_calculator = CostCalculator(config=self.config)
        self.demand_manager = DemandManager(
            config=self.config, random_seed=self.random_seed
        )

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

    def draw_breakdowns(
        self, machine_floor: MachineFloor, company_id: int, week: int
    ) -> MachineFloor:
        odds = self.config.equipment.repair.probability_per_machine_per_week
        luck = luck_for(self.random_seed, "breakdowns", company_id, week)
        for machine_id in sorted(machine_floor.machines):
            machine = machine_floor.machines[machine_id]
            drew_a_breakdown = luck.random() < odds
            machine_floor = machine_floor.update_machine(
                machine.model_copy(
                    update={"needs_repair": drew_a_breakdown and machine.is_assigned}
                )
            )
        return machine_floor

    def _ship_orders(
        self, inventory: Inventory, demand_schedule: DemandSchedule, week: int
    ) -> tuple[Inventory, DemandSchedule, _Shipment | None]:
        if not self.demand_manager.is_shipping_week(week):
            return inventory, demand_schedule, None

        shipment = None
        demand = self.demand_manager.get_demand_for_week(demand_schedule, week)
        if demand:
            inventory, fulfillment = self.inventory_manager.fulfill_demand(
                inventory, demand
            )
            shipment = _Shipment(fulfillment, units_ordered=0.0, units_on_time=0.0)
            for forecast in demand_schedule.get_forecasts_for_week(week):
                product = forecast.product_type
                ordered = self.demand_manager.real_order(product, week)
                shipment.units_ordered += ordered
                shipment.units_on_time += units_shipped_on_time(
                    fulfillment.units_shipped[product], forecast.carryover
                )
                demand_schedule = demand_schedule.update_forecast(
                    product, week, actual_demand=ordered
                )

        demand_schedule = self.demand_manager.add_next_period_forecasts(
            demand_schedule, week, shipment.fulfillment.units_short if shipment else {}
        )
        return inventory, demand_schedule, shipment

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
                periods_ahead=1,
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

        machine_floor = self.draw_breakdowns(
            machine_floor, company.company_id, current_week
        )
        production_result = self.production_engine.calculate_from_machine_floor(
            machine_floor,
            staffing.paces,
            materials=MaterialsOnHand(
                raw_materials=self.inventory_manager.get_available_raw_materials(
                    inventory
                ),
                parts=self.inventory_manager.get_available_parts(inventory),
            ),
            reject_rate=self.reject_rate_for(decisions.quality_budget),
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

        inventory, demand_schedule, shipment = self._ship_orders(
            inventory, demand_schedule, current_week
        )
        demand_schedule = self.demand_manager.redraw_estimates(
            demand_schedule, current_week
        )
        shipped = shipment.fulfillment.units_shipped if shipment else {}
        short = shipment.fulfillment.units_short if shipment else {}

        workforce_costs = self.operator_manager.calculate_weekly_costs(staffing)

        cost_input = CostCalculationInput(
            week=current_week,
            production_result=production_result,
            inventory=inventory,
            order_book=order_book,
            workforce_costs=workforce_costs,
            quality_budget=decisions.quality_budget,
            maintenance_budget=decisions.maintenance_budget,
            demand_fulfilled=shipped,
            demand_shortage=short,
            expedited_orders_count=expedited_orders,
            regular_orders_count=regular_orders,
            parts_orders_count=parts_orders,
            machine_repairs=_count_repairs(machine_floor),
        )

        weekly_cost_report = self.cost_calculator.calculate_weekly_costs(cost_input)
        cumulative_cost_report = self.cost_calculator.accumulate_costs(
            read_cumulative_costs(company.latest_report), weekly_cost_report
        )

        shipping_week = self.demand_manager.next_shipping_week(current_week)

        weekly_performance = score_week(
            self.config.costs.standard,
            net_products,
            weekly_cost_report.total_costs,
            units_ordered=shipment.units_ordered if shipment else 0.0,
            units_on_time=shipment.units_on_time if shipment else 0.0,
        )
        last_report = company.latest_report
        cumulative_performance = score_since_week_1(
            last_report.cumulative_performance if last_report else None,
            weekly_performance,
        )

        weekly_report = WeeklyReport(
            week=current_week,
            company_id=company.company_id,
            weekly_costs=build_cost_report(weekly_cost_report),
            cumulative_costs=build_cost_report(cumulative_cost_report),
            production=build_production_report(production_result),
            trained_workers=staffing.trained,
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
            fulfillment_result=shipment.fulfillment if shipment else None,
            updated_company=updated_company,
            weekly_report=weekly_report,
        )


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
