from collections.abc import Callable
from dataclasses import dataclass, field

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.production import MachineProductionResult, ProductionResult
from prosim.engine.workforce import WorkforceCostResult
from prosim.models.inventory import Inventory
from prosim.models.machines import product_for
from prosim.models.operators import Department
from prosim.models.orders import OrderBook


@dataclass
class ProductCosts:
    """Costs for a single product type (X, Y, or Z)."""

    product_type: str
    labor: float = 0.0
    machine_setup: float = 0.0
    machine_repair: float = 0.0
    raw_materials: float = 0.0
    purchased_parts: float = 0.0
    equipment_usage: float = 0.0
    parts_carrying: float = 0.0
    products_carrying: float = 0.0
    demand_penalty: float = 0.0

    @property
    def total(self) -> float:
        """Total cost for this product."""
        return (
            self.labor
            + self.machine_setup
            + self.machine_repair
            + self.raw_materials
            + self.purchased_parts
            + self.equipment_usage
            + self.parts_carrying
            + self.products_carrying
            + self.demand_penalty
        )


@dataclass
class OverheadCosts:
    """Overhead costs not attributed to specific products."""

    quality_planning: float = 0.0
    plant_maintenance: float = 0.0
    training_cost: float = 0.0
    hiring_cost: float = 0.0
    layoff_firing_cost: float = 0.0
    raw_materials_carrying: float = 0.0
    ordering_cost: float = 0.0
    fixed_expense: float = 0.0

    @property
    def total(self) -> float:
        """Total overhead costs."""
        return (
            self.quality_planning
            + self.plant_maintenance
            + self.training_cost
            + self.hiring_cost
            + self.layoff_firing_cost
            + self.raw_materials_carrying
            + self.ordering_cost
            + self.fixed_expense
        )


@dataclass
class WeeklyCostReport:
    """Complete cost report for a week."""

    week: int
    product_costs: dict[str, ProductCosts]  # X, Y, Z -> costs
    overhead_costs: OverheadCosts
    product_subtotal: float
    overhead_subtotal: float
    total_costs: float


@dataclass
class CumulativeCostReport:
    """Cumulative costs across all weeks."""

    through_week: int
    product_costs: dict[str, ProductCosts]  # X, Y, Z -> cumulative costs
    overhead_costs: OverheadCosts
    product_subtotal: float
    overhead_subtotal: float
    total_costs: float


@dataclass
class CostCalculationInput:
    """Input data needed for cost calculations."""

    week: int
    production_result: ProductionResult
    inventory: Inventory
    order_book: OrderBook
    workforce_costs: WorkforceCostResult
    quality_budget: float = 0.0
    maintenance_budget: float = 0.0
    demand_fulfilled: dict[str, float] = field(default_factory=dict)
    demand_shortage: dict[str, float] = field(default_factory=dict)
    expedited_orders_count: int = 0
    regular_orders_count: int = 0
    parts_orders_count: int = 0
    machine_repairs: dict[str, int] = field(
        default_factory=dict
    )  # Product type -> repair count


class CostCalculator:
    def __init__(self, config: ProsimConfig | None = None):
        self.config = config or get_default_config()

    def _labor_for_hours(self, scheduled_hours: float) -> float:
        labor = self.config.costs.labor
        overtime = max(0.0, scheduled_hours - self.config.simulation.regular_hours)
        paid_hours = scheduled_hours + overtime * (labor.overtime_multiplier - 1.0)
        return paid_hours * labor.regular_hourly

    def _equipment_rate(self, result: MachineProductionResult) -> float:
        rates = self.config.equipment.rates
        position = result.machine_id - self.config.simulation.parts_machines
        if (
            result.department == Department.ASSEMBLY
            and position == rates.higher_priced_assembly_machine
        ):
            return rates.higher_priced_assembly_machine_per_hour
        return rates.per_scheduled_hour

    def calculate_labor_costs(
        self,
        production_result: ProductionResult,
    ) -> dict[str, float]:
        return _charge_machines(
            production_result,
            lambda result: self._labor_for_hours(result.scheduled_hours),
        )

    def calculate_setup_costs(
        self,
        production_result: ProductionResult,
    ) -> dict[str, float]:
        return _charge_machines(
            production_result,
            lambda result: result.setup_hours * self.config.costs.setup_per_hour,
        )

    def calculate_equipment_costs(
        self,
        production_result: ProductionResult,
    ) -> dict[str, float]:
        return _charge_machines(
            production_result,
            lambda result: result.scheduled_hours * self._equipment_rate(result),
        )

    def calculate_repair_costs(
        self,
        machine_repairs: dict[str, int],
    ) -> dict[str, float]:
        """Calculate machine repair costs by product type.

        Args:
            machine_repairs: Number of repairs by product type

        Returns:
            Repair costs by product type
        """
        repair_cost = self.config.equipment.repair.cost_per_repair
        return {
            product_type: count * repair_cost
            for product_type, count in machine_repairs.items()
        }

    def calculate_raw_material_costs(
        self,
        production_result: ProductionResult,
        rm_cost_per_unit: float | None = None,
    ) -> dict[str, float]:
        """Calculate raw material costs by product type.

        RM units consumed = gross parts * per-type factor {X':1, Y':2, Z':3};
        cost = units * weighted-average RM unit price (verified vs REPT14,
        Discovery #19). Based on gross production (materials consumed regardless
        of rejects).

        Args:
            production_result: Production results for the week
            rm_cost_per_unit: Weighted-average RM unit price. Defaults to the
                config value (raw_materials_weighted_avg_unit_price).

        Returns:
            Raw material costs by product type
        """
        if rm_cost_per_unit is None:
            rm_cost_per_unit = (
                self.config.production.raw_materials_weighted_avg_unit_price
            )

        costs: dict[str, float] = {"X": 0.0, "Y": 0.0, "Z": 0.0}
        rm_per_part = self.config.production.raw_materials_per_part

        for (
            part_type,
            gross_qty,
        ) in production_result.parts_department.gross_production_by_type.items():
            product_type = part_type.replace("'", "")
            if product_type in costs:
                units_per_part = rm_per_part.get(part_type, 1.0)
                costs[product_type] += gross_qty * units_per_part * rm_cost_per_unit

        return costs

    def calculate_purchased_parts_costs(self, inventory: Inventory) -> dict[str, float]:
        parts = inventory.parts
        return {
            product_for(part.part_type): part.bought_parts_charged
            * self.config.costs.purchased_parts[part.part_type]
            for part in (parts.x_prime, parts.y_prime, parts.z_prime)
        }

    def calculate_parts_carrying_costs(
        self,
        inventory: Inventory,
    ) -> dict[str, float]:
        """Calculate parts inventory carrying costs by product type.

        Args:
            inventory: Current inventory state

        Returns:
            Parts carrying costs by product type
        """
        # Value-scaled per-type rates (verified vs REPT14, Discovery #19).
        rates = self.config.costs.carrying.parts
        return {
            "X": inventory.parts.x_prime.ending * rates["X'"],
            "Y": inventory.parts.y_prime.ending * rates["Y'"],
            "Z": inventory.parts.z_prime.ending * rates["Z'"],
        }

    def calculate_products_carrying_costs(
        self,
        inventory: Inventory,
    ) -> dict[str, float]:
        """Calculate products inventory carrying costs by product type.

        Args:
            inventory: Current inventory state

        Returns:
            Products carrying costs by product type
        """
        # Value-scaled per-type rates (verified vs REPT14, Discovery #19).
        rates = self.config.costs.carrying.products
        return {
            "X": inventory.products.x.ending * rates["X"],
            "Y": inventory.products.y.ending * rates["Y"],
            "Z": inventory.products.z.ending * rates["Z"],
        }

    def calculate_demand_penalty(
        self,
        demand_shortage: dict[str, float],
    ) -> dict[str, float]:
        return {
            product_type: shortage * self.config.costs.late_products[product_type]
            for product_type, shortage in demand_shortage.items()
        }

    def calculate_raw_materials_carrying(
        self,
        inventory: Inventory,
    ) -> float:
        """Calculate raw materials carrying cost.

        Args:
            inventory: Current inventory state

        Returns:
            Raw materials carrying cost
        """
        rate = self.config.costs.carrying.raw_materials
        return inventory.raw_materials.ending * rate

    def calculate_ordering_cost(
        self,
        expedited_count: int,
        regular_count: int,
        parts_count: int,
    ) -> float:
        prices = self.config.logistics
        return (
            expedited_count + regular_count
        ) * prices.raw_material_order_cost + parts_count * prices.parts_order_cost

    def calculate_product_costs(
        self,
        calc_input: CostCalculationInput,
    ) -> dict[str, ProductCosts]:
        """Calculate all per-product costs.

        Args:
            calc_input: All input data for cost calculations

        Returns:
            ProductCosts for each product type
        """
        # Calculate each cost category
        labor = self.calculate_labor_costs(calc_input.production_result)
        setup = self.calculate_setup_costs(calc_input.production_result)
        repair = self.calculate_repair_costs(calc_input.machine_repairs)
        raw_materials = self.calculate_raw_material_costs(calc_input.production_result)

        purchased_parts = self.calculate_purchased_parts_costs(calc_input.inventory)
        equipment = self.calculate_equipment_costs(calc_input.production_result)
        parts_carrying = self.calculate_parts_carrying_costs(calc_input.inventory)
        products_carrying = self.calculate_products_carrying_costs(calc_input.inventory)
        demand_penalty = self.calculate_demand_penalty(calc_input.demand_shortage)

        # Assemble costs for each product type
        result = {}
        for product_type in ["X", "Y", "Z"]:
            result[product_type] = ProductCosts(
                product_type=product_type,
                labor=labor.get(product_type, 0.0),
                machine_setup=setup.get(product_type, 0.0),
                machine_repair=repair.get(product_type, 0.0),
                raw_materials=raw_materials.get(product_type, 0.0),
                purchased_parts=purchased_parts.get(product_type, 0.0),
                equipment_usage=equipment.get(product_type, 0.0),
                parts_carrying=parts_carrying.get(product_type, 0.0),
                products_carrying=products_carrying.get(product_type, 0.0),
                demand_penalty=demand_penalty.get(product_type, 0.0),
            )

        return result

    def calculate_overhead_costs(
        self,
        calc_input: CostCalculationInput,
    ) -> OverheadCosts:
        """Calculate all overhead costs.

        Args:
            calc_input: All input data for cost calculations

        Returns:
            OverheadCosts for the week
        """
        rm_carrying = self.calculate_raw_materials_carrying(calc_input.inventory)
        ordering = self.calculate_ordering_cost(
            calc_input.expedited_orders_count,
            calc_input.regular_orders_count,
            calc_input.parts_orders_count,
        )

        return OverheadCosts(
            quality_planning=calc_input.quality_budget,
            plant_maintenance=calc_input.maintenance_budget,
            training_cost=calc_input.workforce_costs.training_cost,
            hiring_cost=calc_input.workforce_costs.hiring_cost,
            layoff_firing_cost=(
                calc_input.workforce_costs.layoff_cost
                + calc_input.workforce_costs.termination_cost
            ),
            raw_materials_carrying=rm_carrying,
            ordering_cost=ordering,
            fixed_expense=self.config.costs.fixed.fixed_expense_per_week,
        )

    def calculate_weekly_costs(
        self,
        calc_input: CostCalculationInput,
    ) -> WeeklyCostReport:
        """Calculate all costs for a week.

        This is the main entry point for weekly cost calculations.

        Args:
            calc_input: All input data for cost calculations

        Returns:
            WeeklyCostReport with all costs
        """
        product_costs = self.calculate_product_costs(calc_input)
        overhead_costs = self.calculate_overhead_costs(calc_input)

        product_subtotal = sum(pc.total for pc in product_costs.values())
        overhead_subtotal = overhead_costs.total
        total = product_subtotal + overhead_subtotal

        return WeeklyCostReport(
            week=calc_input.week,
            product_costs=product_costs,
            overhead_costs=overhead_costs,
            product_subtotal=product_subtotal,
            overhead_subtotal=overhead_subtotal,
            total_costs=total,
        )

    def accumulate_costs(
        self,
        current_cumulative: CumulativeCostReport | None,
        weekly_report: WeeklyCostReport,
    ) -> CumulativeCostReport:
        """Add weekly costs to cumulative totals.

        Args:
            current_cumulative: Current cumulative totals (None for first week)
            weekly_report: This week's cost report

        Returns:
            Updated cumulative cost report
        """
        if current_cumulative is None:
            # First week - cumulative equals weekly
            return CumulativeCostReport(
                through_week=weekly_report.week,
                product_costs={
                    pt: ProductCosts(
                        product_type=pt,
                        labor=pc.labor,
                        machine_setup=pc.machine_setup,
                        machine_repair=pc.machine_repair,
                        raw_materials=pc.raw_materials,
                        purchased_parts=pc.purchased_parts,
                        equipment_usage=pc.equipment_usage,
                        parts_carrying=pc.parts_carrying,
                        products_carrying=pc.products_carrying,
                        demand_penalty=pc.demand_penalty,
                    )
                    for pt, pc in weekly_report.product_costs.items()
                },
                overhead_costs=OverheadCosts(
                    quality_planning=weekly_report.overhead_costs.quality_planning,
                    plant_maintenance=weekly_report.overhead_costs.plant_maintenance,
                    training_cost=weekly_report.overhead_costs.training_cost,
                    hiring_cost=weekly_report.overhead_costs.hiring_cost,
                    layoff_firing_cost=weekly_report.overhead_costs.layoff_firing_cost,
                    raw_materials_carrying=weekly_report.overhead_costs.raw_materials_carrying,
                    ordering_cost=weekly_report.overhead_costs.ordering_cost,
                    fixed_expense=weekly_report.overhead_costs.fixed_expense,
                ),
                product_subtotal=weekly_report.product_subtotal,
                overhead_subtotal=weekly_report.overhead_subtotal,
                total_costs=weekly_report.total_costs,
            )

        # Add weekly to cumulative
        new_product_costs = {}
        for pt in ["X", "Y", "Z"]:
            curr = current_cumulative.product_costs[pt]
            week = weekly_report.product_costs[pt]
            new_product_costs[pt] = ProductCosts(
                product_type=pt,
                labor=curr.labor + week.labor,
                machine_setup=curr.machine_setup + week.machine_setup,
                machine_repair=curr.machine_repair + week.machine_repair,
                raw_materials=curr.raw_materials + week.raw_materials,
                purchased_parts=curr.purchased_parts + week.purchased_parts,
                equipment_usage=curr.equipment_usage + week.equipment_usage,
                parts_carrying=curr.parts_carrying + week.parts_carrying,
                products_carrying=curr.products_carrying + week.products_carrying,
                demand_penalty=curr.demand_penalty + week.demand_penalty,
            )

        curr_oh = current_cumulative.overhead_costs
        week_oh = weekly_report.overhead_costs
        new_overhead = OverheadCosts(
            quality_planning=curr_oh.quality_planning + week_oh.quality_planning,
            plant_maintenance=curr_oh.plant_maintenance + week_oh.plant_maintenance,
            training_cost=curr_oh.training_cost + week_oh.training_cost,
            hiring_cost=curr_oh.hiring_cost + week_oh.hiring_cost,
            layoff_firing_cost=curr_oh.layoff_firing_cost + week_oh.layoff_firing_cost,
            raw_materials_carrying=curr_oh.raw_materials_carrying
            + week_oh.raw_materials_carrying,
            ordering_cost=curr_oh.ordering_cost + week_oh.ordering_cost,
            fixed_expense=curr_oh.fixed_expense + week_oh.fixed_expense,
        )

        new_product_subtotal = sum(pc.total for pc in new_product_costs.values())
        new_overhead_subtotal = new_overhead.total

        return CumulativeCostReport(
            through_week=weekly_report.week,
            product_costs=new_product_costs,
            overhead_costs=new_overhead,
            product_subtotal=new_product_subtotal,
            overhead_subtotal=new_overhead_subtotal,
            total_costs=new_product_subtotal + new_overhead_subtotal,
        )


def _charge_machines(
    production_result: ProductionResult,
    charge: Callable[[MachineProductionResult], float],
) -> dict[str, float]:
    costs = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    results = (
        production_result.parts_department.machine_results
        + production_result.assembly_department.machine_results
    )
    for result in results:
        if result.part_type:
            costs[product_for(result.part_type)] += charge(result)
    return costs
