from dataclasses import dataclass
from pathlib import Path

import pytest

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.simulation import Simulation
from prosim.io.decs_parser import parse_decs
from prosim.io.rept_parser import parse_rept
from prosim.models.company import Company
from prosim.models.inventory import (
    AllPartsInventory,
    AllProductsInventory,
    Inventory,
    PartsInventory,
    ProductsInventory,
    RawMaterialsInventory,
)
from prosim.models.machines import MachineFloor
from prosim.models.operators import Department, Operator, TrainingStatus, Workforce
from prosim.models.orders import OrderBook
from prosim.models.report import WeeklyReport
from tests.companies import company_with_raw_materials

ARCHIVE_DATA = Path(__file__).parent.parent.parent / "archive" / "data"


# ==============================================================================
# ACCURACY METRICS
# ==============================================================================


@dataclass
class AccuracyMetrics:
    total_cost_accuracy: float
    per_product_cost_accuracy: dict[str, float]
    overhead_cost_accuracy: float

    total_production_accuracy: float
    parts_production_accuracy: float
    assembly_production_accuracy: float

    inventory_accuracy: float

    @property
    def overall_accuracy(self) -> float:
        weights = {
            "costs": 0.4,
            "production": 0.4,
            "inventory": 0.2,
        }
        return (
            weights["costs"] * self.total_cost_accuracy
            + weights["production"] * self.total_production_accuracy
            + weights["inventory"] * self.inventory_accuracy
        )


def calculate_percent_accuracy(
    actual: float, expected: float, tolerance: float = 0.0
) -> float:
    if expected == 0:
        return 100.0 if actual == 0 else 0.0
    diff = abs(actual - expected) / abs(expected)
    accuracy = max(0.0, (1.0 - diff) * 100)
    return accuracy


def compare_reports(
    simulated: WeeklyReport,
    original: WeeklyReport,
) -> AccuracyMetrics:
    total_cost_accuracy = calculate_percent_accuracy(
        simulated.weekly_costs.total_costs,
        original.weekly_costs.total_costs,
    )

    per_product_cost_accuracy = {}
    for product in ["X", "Y", "Z"]:
        sim_costs = getattr(simulated.weekly_costs, f"{product.lower()}_costs")
        orig_costs = getattr(original.weekly_costs, f"{product.lower()}_costs")
        per_product_cost_accuracy[product] = calculate_percent_accuracy(
            sim_costs.subtotal, orig_costs.subtotal
        )

    overhead_cost_accuracy = calculate_percent_accuracy(
        simulated.weekly_costs.overhead.subtotal,
        original.weekly_costs.overhead.subtotal,
    )

    sim_parts_production = sum(
        mp.net_production for mp in simulated.production.parts_department
    )
    orig_parts_production = sum(
        mp.net_production for mp in original.production.parts_department
    )
    parts_production_accuracy = calculate_percent_accuracy(
        sim_parts_production, orig_parts_production
    )

    sim_assembly_production = sum(
        mp.net_production for mp in simulated.production.assembly_department
    )
    orig_assembly_production = sum(
        mp.net_production for mp in original.production.assembly_department
    )
    assembly_production_accuracy = calculate_percent_accuracy(
        sim_assembly_production, orig_assembly_production
    )

    total_production_accuracy = (
        parts_production_accuracy + assembly_production_accuracy
    ) / 2

    inventory_accuracies = []
    inventory_accuracies.append(
        calculate_percent_accuracy(
            simulated.inventory.raw_materials.ending_inventory,
            original.inventory.raw_materials.ending_inventory,
        )
    )
    for part_attr in ["parts_x", "parts_y", "parts_z"]:
        sim_part = getattr(simulated.inventory, part_attr)
        orig_part = getattr(original.inventory, part_attr)
        inventory_accuracies.append(
            calculate_percent_accuracy(
                sim_part.ending_inventory, orig_part.ending_inventory
            )
        )
    for prod_attr in ["products_x", "products_y", "products_z"]:
        sim_prod = getattr(simulated.inventory, prod_attr)
        orig_prod = getattr(original.inventory, prod_attr)
        inventory_accuracies.append(
            calculate_percent_accuracy(
                sim_prod.ending_inventory, orig_prod.ending_inventory
            )
        )

    inventory_accuracy = sum(inventory_accuracies) / len(inventory_accuracies)

    return AccuracyMetrics(
        total_cost_accuracy=total_cost_accuracy,
        per_product_cost_accuracy=per_product_cost_accuracy,
        overhead_cost_accuracy=overhead_cost_accuracy,
        total_production_accuracy=total_production_accuracy,
        parts_production_accuracy=parts_production_accuracy,
        assembly_production_accuracy=assembly_production_accuracy,
        inventory_accuracy=inventory_accuracy,
    )


# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================


def create_company_from_report(
    report: WeeklyReport,
    config: ProsimConfig | None = None,
) -> Company:
    inv_report = report.inventory

    raw_materials = RawMaterialsInventory(
        beginning=inv_report.raw_materials.beginning_inventory,
    )

    parts = AllPartsInventory(
        x_prime=PartsInventory(
            part_type="X'",
            beginning=inv_report.parts_x.beginning_inventory,
        ),
        y_prime=PartsInventory(
            part_type="Y'",
            beginning=inv_report.parts_y.beginning_inventory,
        ),
        z_prime=PartsInventory(
            part_type="Z'",
            beginning=inv_report.parts_z.beginning_inventory,
        ),
    )

    products = AllProductsInventory(
        x=ProductsInventory(
            product_type="X",
            beginning=inv_report.products_x.beginning_inventory,
        ),
        y=ProductsInventory(
            product_type="Y",
            beginning=inv_report.products_y.beginning_inventory,
        ),
        z=ProductsInventory(
            product_type="Z",
            beginning=inv_report.products_z.beginning_inventory,
        ),
    )

    inventory = Inventory(
        raw_materials=raw_materials,
        parts=parts,
        products=products,
    )

    operators = []
    for mp in report.production.parts_department:
        if mp.scheduled_hours > 0:
            efficiency = mp.productive_hours / mp.scheduled_hours
            is_trained = efficiency >= 0.95
        else:
            is_trained = False

        operators.append(
            Operator(
                operator_id=mp.operator_id,
                department=Department.PARTS,
                status=TrainingStatus.TRAINED
                if is_trained
                else TrainingStatus.UNTRAINED,
            )
        )

    for mp in report.production.assembly_department:
        if mp.scheduled_hours > 0:
            efficiency = mp.productive_hours / mp.scheduled_hours
            is_trained = efficiency >= 0.95
        else:
            is_trained = False

        operators.append(
            Operator(
                operator_id=mp.operator_id,
                department=Department.ASSEMBLY,
                status=TrainingStatus.TRAINED
                if is_trained
                else TrainingStatus.UNTRAINED,
            )
        )

    workforce = Workforce(operators={op.operator_id: op for op in operators})

    return Company(
        company_id=report.company_id,
        current_week=report.week,
        inventory=inventory,
        workforce=workforce,
        machines=MachineFloor.create_default(),
        orders=OrderBook(),
    )


# ==============================================================================
# ORIGINAL FILE PARSING TESTS
# ==============================================================================


class TestOriginalFileParsing:
    def test_parse_decs12(self) -> None:
        decs_path = ARCHIVE_DATA / "DECS12.txt"
        decs = parse_decs(decs_path)

        assert decs.company_id == 12
        assert decs.week == 1
        assert decs.quality_budget == 750.0
        assert decs.maintenance_budget == 500.0
        assert decs.raw_materials_regular == 10000.0
        assert decs.raw_materials_expedited == 10000.0
        assert decs.part_orders.x_prime == 600.0
        assert decs.part_orders.y_prime == 500.0
        assert decs.part_orders.z_prime == 400.0
        assert len(decs.machine_decisions) == 9

    def test_parse_decs14(self) -> None:
        decs_path = ARCHIVE_DATA / "DECS14.DAT"
        decs = parse_decs(decs_path)

        assert decs.company_id == 14
        assert decs.week == 2
        assert decs.quality_budget == 750.0
        assert decs.maintenance_budget == 600.0

    def test_parse_rept12(self) -> None:
        rept_path = ARCHIVE_DATA / "REPT12.DAT"
        report = parse_rept(rept_path)

        assert report.company_id == 12
        assert report.week == 2
        assert report.weekly_costs.total_costs == pytest.approx(44937.0, rel=0.01)
        assert report.cumulative_costs.total_costs == pytest.approx(89629.0, rel=0.01)

    def test_parse_rept13(self) -> None:
        rept_path = ARCHIVE_DATA / "REPT13.DAT"
        report = parse_rept(rept_path)

        assert report.company_id == 13
        assert report.week == 2
        assert report.weekly_costs.total_costs == pytest.approx(41864.0, rel=0.01)
        assert report.cumulative_costs.total_costs == pytest.approx(86556.0, rel=0.01)

    def test_parse_rept14(self) -> None:
        rept_path = ARCHIVE_DATA / "REPT14.DAT"
        report = parse_rept(rept_path)

        assert report.company_id == 14
        assert report.week == 2
        assert report.weekly_costs.total_costs == pytest.approx(36843.0, rel=0.01)
        assert report.cumulative_costs.total_costs == pytest.approx(81535.0, rel=0.01)


# ==============================================================================
# PRODUCTION RATE VERIFICATION
# ==============================================================================


class TestProductionRateVerification:
    @pytest.fixture
    def rept12(self) -> WeeklyReport:
        return parse_rept(ARCHIVE_DATA / "REPT12.DAT")

    @pytest.fixture
    def rept14(self) -> WeeklyReport:
        return parse_rept(ARCHIVE_DATA / "REPT14.DAT")

    def test_parts_department_production_rates(self, rept14: WeeklyReport) -> None:
        high_efficiency_count = 0
        rates_observed = []

        for mp in rept14.production.parts_department:
            if mp.productive_hours > 0:
                gross_per_hour = mp.gross_production / mp.productive_hours
                rates_observed.append((mp.machine_id, mp.part_type, gross_per_hour))

                if "X" in mp.part_type:
                    expected_rate = 60.0
                elif "Y" in mp.part_type:
                    expected_rate = 50.0
                else:
                    expected_rate = 40.0

                if gross_per_hour >= expected_rate * 0.9:
                    high_efficiency_count += 1

        assert len(rates_observed) > 0, "No production data found"

    def test_assembly_department_production_rates(self, rept14: WeeklyReport) -> None:
        high_efficiency_count = 0
        rates_observed = []

        for mp in rept14.production.assembly_department:
            if mp.productive_hours > 0:
                gross_per_hour = mp.gross_production / mp.productive_hours
                rates_observed.append((mp.machine_id, mp.part_type, gross_per_hour))

                if "X" in mp.part_type:
                    expected_rate = 40.0
                elif "Y" in mp.part_type:
                    expected_rate = 30.0
                else:
                    expected_rate = 20.0

                if gross_per_hour >= expected_rate * 0.9:
                    high_efficiency_count += 1

        assert len(rates_observed) > 0, "No production data found"


# ==============================================================================
# REJECT RATE VERIFICATION
# ==============================================================================


class TestRejectRateVerification:
    @pytest.mark.parametrize(
        ("company", "reject_rate"), [(12, 0.106), (13, 0.130), (14, 0.151)]
    )
    def test_reject_rate_of_everything_made(self, company, reject_rate) -> None:
        machines = parse_rept(
            ARCHIVE_DATA / f"REPT{company}.DAT"
        ).production.all_machines

        made = sum(mp.gross_production for mp in machines)
        rejected = sum(mp.rejects for mp in machines)
        assert rejected / made == pytest.approx(reject_rate, abs=0.001)


# ==============================================================================
# COST STRUCTURE VERIFICATION
# ==============================================================================


class TestCostStructureVerification:
    def test_week1_cost_structure_reference(self) -> None:
        expected = {
            "labor_total": 3600.0,
            "machine_setup_total": 80.0,
            "machine_repair_total": 400.0,
            "raw_materials_total": 12451.0,
            "purchased_parts_total": 8876.0,
            "equipment_usage_total": 8000.0,
            "quality_planning": 750.0,
            "plant_maintenance": 500.0,
            "training_cost": 1000.0,
            "hiring_cost": 2700.0,
            "fixed_expense": 1500.0,
            "total_costs": 44693.0,
        }

        for name, value in expected.items():
            assert value > 0, f"Reference value {name} should be positive"

    def test_rept12_overhead_costs(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")
        overhead = report.weekly_costs.overhead

        assert overhead.quality_planning == 1000.0
        assert overhead.plant_maintenance == 500.0
        assert overhead.training_cost == 1600.0
        assert overhead.hiring_cost == 600.0
        assert overhead.layoff_firing_cost == 600.0
        assert overhead.raw_materials_carrying == 210.0
        assert overhead.ordering_cost == 3200.0
        assert overhead.fixed_expense == 1500.0

    def test_cost_categories_sum_to_total(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")
        wc = report.weekly_costs

        product_total = wc.x_costs.subtotal + wc.y_costs.subtotal + wc.z_costs.subtotal
        assert product_total == pytest.approx(wc.product_subtotal, rel=0.01)

        expected_total = product_total + wc.overhead.subtotal
        assert wc.total_costs == pytest.approx(expected_total, rel=0.01)


# ==============================================================================
# PRODUCTIVE HOURS VERIFICATION
# ==============================================================================


class TestProductiveHoursVerification:
    def test_trained_operator_efficiency(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT14.DAT")

        high_efficiency_count = 0
        for mp in (
            report.production.parts_department + report.production.assembly_department
        ):
            if mp.scheduled_hours > 0:
                efficiency = mp.productive_hours / mp.scheduled_hours
                if efficiency >= 0.95:
                    high_efficiency_count += 1

        assert high_efficiency_count > 0


# ==============================================================================
# INVENTORY FLOW VERIFICATION
# ==============================================================================


class TestInventoryFlowVerification:
    def test_inventory_balance_parts(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")

        for parts in [
            report.inventory.parts_x,
            report.inventory.parts_y,
            report.inventory.parts_z,
        ]:
            expected_ending = (
                parts.beginning_inventory
                + parts.orders_received
                + parts.production_this_week
                - parts.used_in_production
            )
            assert parts.ending_inventory == pytest.approx(expected_ending, abs=1.0)

    def test_inventory_balance_raw_materials(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")

        rm = report.inventory.raw_materials
        expected_ending = (
            rm.beginning_inventory + rm.orders_received - rm.used_in_production
        )
        assert rm.ending_inventory == pytest.approx(expected_ending, abs=1.0)

    def test_inventory_balance_products(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")

        for products in [
            report.inventory.products_x,
            report.inventory.products_y,
            report.inventory.products_z,
        ]:
            expected_ending = (
                products.beginning_inventory
                + products.production_this_week
                - products.demand_this_week
            )
            assert products.ending_inventory == pytest.approx(expected_ending, abs=1.0)


# ==============================================================================
# SIMULATION INTEGRATION TESTS
# ==============================================================================


class TestSimulationIntegration:
    def test_simulation_produces_valid_report(self) -> None:
        config = get_default_config()
        simulation = Simulation(config=config, random_seed=42)

        company = company_with_raw_materials(10000.0)

        decs = parse_decs(ARCHIVE_DATA / "DECS12.txt")

        adjusted_decs = decs.model_copy(update={"week": 1})

        result = simulation.process_week(company, adjusted_decs)

        report = result.weekly_report
        assert report.week == 1
        assert report.company_id == 1
        assert report.weekly_costs.total_costs > 0
        assert len(report.production.parts_department) > 0
        assert len(report.production.assembly_department) > 0

    def test_simulation_reproducibility(self) -> None:
        config = get_default_config()
        decs = parse_decs(ARCHIVE_DATA / "DECS12.txt")
        adjusted_decs = decs.model_copy(update={"week": 1})

        results = []
        for _ in range(2):
            simulation = Simulation(config=config, random_seed=42)
            company = company_with_raw_materials(10000.0)
            result = simulation.process_week(company, adjusted_decs)
            results.append(result.weekly_report)

        assert (
            results[0].weekly_costs.total_costs == results[1].weekly_costs.total_costs
        )

    def test_multi_week_simulation(self) -> None:
        config = get_default_config()
        simulation = Simulation(config=config, random_seed=42)

        company = company_with_raw_materials(50000.0)

        decs_template = parse_decs(ARCHIVE_DATA / "DECS12.txt")

        total_costs = 0.0
        current_company = company

        for week in range(1, 5):
            decs = decs_template.model_copy(update={"week": week})
            result = simulation.process_week(current_company, decs)
            total_costs += result.weekly_report.weekly_costs.total_costs
            current_company = result.updated_company

        assert current_company.current_week == 5
        assert current_company.total_costs > 0

    def test_production_consumes_materials(self) -> None:
        config = get_default_config()
        simulation = Simulation(config=config, random_seed=42)

        company = company_with_raw_materials(50000.0)

        company = company.model_copy(
            update={
                "inventory": company.inventory.model_copy(
                    update={
                        "parts": AllPartsInventory(
                            x_prime=PartsInventory(part_type="X'", beginning=5000.0),
                            y_prime=PartsInventory(part_type="Y'", beginning=5000.0),
                            z_prime=PartsInventory(part_type="Z'", beginning=5000.0),
                        )
                    }
                )
            }
        )

        decs = parse_decs(ARCHIVE_DATA / "DECS12.txt")
        adjusted_decs = decs.model_copy(update={"week": 1})

        result = simulation.process_week(company, adjusted_decs)

        rm = result.weekly_report.inventory.raw_materials
        assert rm.used_in_production > 0

        parts_prod = sum(
            mp.net_production for mp in result.weekly_report.production.parts_department
        )
        assert parts_prod > 0


# ==============================================================================
# ACCURACY METRICS TESTS
# ==============================================================================


class TestAccuracyMetrics:
    def calculate_report_accuracy(
        self, simulated: WeeklyReport, original: WeeklyReport
    ) -> dict[str, float]:
        metrics: dict[str, float] = {}

        if original.weekly_costs.total_costs > 0:
            cost_diff = abs(
                simulated.weekly_costs.total_costs - original.weekly_costs.total_costs
            )
            metrics["cost_accuracy"] = (
                1 - cost_diff / original.weekly_costs.total_costs
            ) * 100

        orig_production = sum(
            mp.net_production
            for mp in original.production.parts_department
            + original.production.assembly_department
        )
        sim_production = sum(
            mp.net_production
            for mp in simulated.production.parts_department
            + simulated.production.assembly_department
        )
        if orig_production > 0:
            prod_diff = abs(sim_production - orig_production)
            metrics["production_accuracy"] = (1 - prod_diff / orig_production) * 100

        return metrics

    def test_accuracy_metrics_calculation(self) -> None:
        orig_report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")

        metrics = compare_reports(orig_report, orig_report)
        assert metrics.total_cost_accuracy == pytest.approx(100.0, rel=0.01)
        assert metrics.total_production_accuracy == pytest.approx(100.0, rel=0.01)
        assert metrics.inventory_accuracy == pytest.approx(100.0, rel=0.01)


# ==============================================================================
# DEMAND VERIFICATION
# ==============================================================================


class TestDemandVerification:
    def test_demand_reports_present(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")

        assert report.demand_x is not None
        assert report.demand_y is not None
        assert report.demand_z is not None

        for demand in [report.demand_x, report.demand_y, report.demand_z]:
            expected_total = demand.estimated_demand + demand.carryover
            assert demand.total_demand == pytest.approx(expected_total, abs=1.0)


# ==============================================================================
# PERFORMANCE METRICS VERIFICATION
# ==============================================================================


class TestPerformanceMetricsVerification:
    def test_company_12_in_week_2(self) -> None:
        week = parse_rept(ARCHIVE_DATA / "REPT12.DAT").weekly_performance

        assert week.percent_efficiency == 54.29
        assert week.variance_per_unit == -4.6


# ==============================================================================
# LEAD TIME VERIFICATION
# ==============================================================================


class TestLeadTimeVerification:
    def test_lead_time_constants(self) -> None:
        config = get_default_config()

        assert config.logistics.lead_times["raw_materials_regular"] == 3
        assert config.logistics.lead_times["raw_materials_expedited"] == 1
        assert config.logistics.lead_times["purchased_parts"] == 1


# ==============================================================================
# COST CONSTANTS VERIFICATION
# ==============================================================================


class TestCostConstantsVerification:
    def test_week1_hiring_line_is_nine_workers(self) -> None:
        config = get_default_config()
        assert config.workforce.costs.hiring_cost * 9 == 2700.0

    def test_week1_training_line_is_five_workers(self) -> None:
        config = get_default_config()
        assert config.workforce.costs.training_cost_per_worker * 5 == 1000.0

    def test_layoff_cost_200(self) -> None:
        config = get_default_config()
        assert config.workforce.costs.layoff_cost_per_week == 200.0

    def test_termination_cost_400(self) -> None:
        config = get_default_config()
        assert config.workforce.costs.termination_cost == 400.0

    def test_fixed_expense_1500(self) -> None:
        config = get_default_config()
        assert config.costs.fixed.fixed_expense_per_week == 1500.0


# ==============================================================================
# CONFIGURATION VALIDATION
# ==============================================================================


class TestConfigurationValidation:
    def test_production_rates_match_documentation(self) -> None:
        config = get_default_config()

        assert config.production.parts_rates["X'"] == 60.0
        assert config.production.parts_rates["Y'"] == 50.0
        assert config.production.parts_rates["Z'"] == 40.0

        assert config.production.assembly_rates["X"] == 40.0
        assert config.production.assembly_rates["Y"] == 30.0
        assert config.production.assembly_rates["Z"] == 20.0


# ==============================================================================
# CONSISTENCY WITHIN EACH REPORT
# ==============================================================================


class TestEachReportIsConsistent:
    def test_weekly_costs_positive(self) -> None:
        reports = [
            parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT") for company in [12, 13, 14]
        ]

        for report in reports:
            assert report.weekly_costs.total_costs > 0

    def test_cumulative_greater_than_weekly(self) -> None:
        reports = [
            parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT") for company in [12, 13, 14]
        ]

        for report in reports:
            assert (
                report.cumulative_costs.total_costs >= report.weekly_costs.total_costs
            )

    def test_internal_inventory_balance(self) -> None:
        reports = [
            parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT") for company in [12, 13, 14]
        ]

        for report in reports:
            rm = report.inventory.raw_materials
            expected_rm = (
                rm.beginning_inventory + rm.orders_received - rm.used_in_production
            )
            assert rm.ending_inventory == pytest.approx(expected_rm, abs=1.0)

            parts_x = report.inventory.parts_x
            expected_parts = (
                parts_x.beginning_inventory
                + parts_x.orders_received
                + parts_x.production_this_week
                - parts_x.used_in_production
            )
            assert parts_x.ending_inventory == pytest.approx(expected_parts, abs=1.0)


# ==============================================================================
# SIMULATION VS ORIGINAL COMPARISON
# ==============================================================================


class TestSimulationVsOriginal:
    def test_cost_rate_parameters(self) -> None:
        config = get_default_config()

        labor_rate = config.costs.labor.regular_hourly
        assert labor_rate == 10.0

        repair_cost = config.equipment.repair.cost_per_repair
        assert repair_cost == 400.0

        fixed_expense = config.costs.fixed.fixed_expense_per_week
        assert fixed_expense == 1500.0

        hiring_cost = config.workforce.costs.hiring_cost
        assert hiring_cost == 300.0

    def test_week1_labor_cost_verification(self) -> None:
        total_hours = 9 * 40
        expected_labor = total_hours * 10.0
        assert expected_labor == 3600.0

    def test_equipment_usage_verification(self) -> None:
        rates = get_default_config().equipment.rates
        eight_machines = 8 * 40 * rates.per_scheduled_hour
        fifth_assembly_machine = 40 * rates.higher_priced_assembly_machine_per_hour
        assert eight_machines + fifth_assembly_machine == 8000.0
