from pathlib import Path

import pytest

from prosim.config.defaults import calculate_reject_rate
from prosim.engine.calibration import (
    CALIBRATION_DATA,
    ProductionRateAnalysis,
    analyze_operator_efficiency_from_report,
    analyze_production_rates_from_report,
    analyze_reject_rate_from_report,
    calculate_efficiency_statistics,
    derive_carrying_cost_rates,
    derive_cost_rates_from_report,
    derive_equipment_rate_from_costs,
    derive_labor_rate_from_report,
    derive_raw_material_cost_per_unit,
    estimate_machine_repair_probability_from_reports,
    get_stochastic_config,
    infer_training_status_from_efficiency,
    verify_production_formula,
)
from prosim.io.rept_parser import parse_rept

ARCHIVE_DATA = Path(__file__).parent.parent / "archive" / "data"


# ==============================================================================
# REJECT RATE CALIBRATION TESTS
# ==============================================================================


class TestRejectRateCalibration:
    def test_calibration_data_reject_rates(self) -> None:
        assert CALIBRATION_DATA["reject_rates_by_company"] == {
            12: 0.106,
            13: 0.130,
            14: 0.151,
        }

    def test_the_reject_curve_matches_company_14_at_750(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT14.DAT")
        observed = analyze_reject_rate_from_report(report).reject_rate

        assert calculate_reject_rate(750.0) == pytest.approx(observed, abs=0.0001)


# ==============================================================================
# PRODUCTION RATE ANALYSIS TESTS
# ==============================================================================


class TestProductionRateAnalysis:
    @pytest.fixture
    def rept14(self):
        return parse_rept(ARCHIVE_DATA / "REPT14.DAT")

    def test_analyze_reject_rate_from_report(self, rept14) -> None:
        analysis = analyze_reject_rate_from_report(rept14)

        assert analysis.company_id == 14
        assert analysis.week == 2
        assert analysis.total_production == 11707 + 2089
        assert analysis.total_rejects == 2089
        assert analysis.reject_rate == pytest.approx(0.1514, abs=0.0001)

    def test_empty_machines_have_no_production_rate(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")

        analysis = analyze_production_rates_from_report(report)

        assert {rate.part_type for rate in analysis} == {"X'", "Y'", "X", "Y"}

    def test_analyze_production_rates_from_report(self, rept14) -> None:
        analysis = analyze_production_rates_from_report(rept14)

        assert len(analysis) > 0

        for rate_analysis in analysis:
            assert isinstance(rate_analysis, ProductionRateAnalysis)
            assert rate_analysis.total_productive_hours >= 0
            if rate_analysis.total_productive_hours > 0:
                assert rate_analysis.observed_rate > 0


# ==============================================================================
# COST DERIVATION TESTS
# ==============================================================================


class TestCostDerivation:
    def test_derive_equipment_rate(self) -> None:
        rate = derive_equipment_rate_from_costs(
            total_equipment_cost=8000.0,
            total_scheduled_hours=360.0,
        )
        assert rate == pytest.approx(22.22, rel=0.01)

    def test_derive_raw_material_cost(self) -> None:
        cost = derive_raw_material_cost_per_unit(
            total_rm_cost=12451.0,
            total_rm_consumed=11099.0,
        )
        assert cost == pytest.approx(1.12, rel=0.01)

    def test_derive_raw_material_cost_zero_consumed(self) -> None:
        cost = derive_raw_material_cost_per_unit(
            total_rm_cost=1000.0,
            total_rm_consumed=0.0,
        )
        assert cost == 0.0

    def test_derive_carrying_cost_rates(self) -> None:
        parts_rate, products_rate = derive_carrying_cost_rates(
            parts_carrying_cost=298.0,
            products_carrying_cost=938.0,
            avg_parts_inventory=3000.0,
            avg_products_inventory=3800.0,
        )
        assert parts_rate > 0
        assert products_rate > 0


# ==============================================================================
# PRODUCTION FORMULA VERIFICATION TESTS
# ==============================================================================


class TestProductionFormulaVerification:
    def test_verify_production_formula_basic(self) -> None:
        result = verify_production_formula(
            scheduled_hours=40.0,
            setup_hours=0.0,
            efficiency=1.0,
            production_rate=60.0,
            reject_rate=0.178,
        )

        assert result["scheduled_hours"] == 40.0
        assert result["setup_hours"] == 0.0
        assert result["productive_hours"] == 40.0
        assert result["gross_production"] == 2400.0
        assert result["rejects"] == pytest.approx(427.2, rel=0.01)
        assert result["net_production"] == pytest.approx(1972.8, rel=0.01)

    def test_verify_production_formula_with_setup(self) -> None:
        result = verify_production_formula(
            scheduled_hours=40.0,
            setup_hours=2.0,
            efficiency=1.0,
            production_rate=60.0,
            reject_rate=0.178,
        )

        assert result["productive_hours"] == 38.0
        assert result["gross_production"] == 2280.0

    def test_verify_production_formula_with_efficiency(self) -> None:
        result = verify_production_formula(
            scheduled_hours=40.0,
            setup_hours=0.0,
            efficiency=0.80,
            production_rate=60.0,
            reject_rate=0.178,
        )

        assert result["productive_hours"] == 40.0
        assert result["gross_production"] == 1920.0

    def test_verify_production_formula_assembly(self) -> None:
        result = verify_production_formula(
            scheduled_hours=40.0,
            setup_hours=0.0,
            efficiency=1.0,
            production_rate=40.0,
            reject_rate=0.178,
        )

        assert result["gross_production"] == 1600.0
        assert result["net_production"] == pytest.approx(1315.2, rel=0.01)


# ==============================================================================
# CALIBRATION DATA VALIDATION TESTS
# ==============================================================================


class TestCalibrationDataValidation:
    def test_calibration_data_verified_costs(self) -> None:
        costs = CALIBRATION_DATA["verified_costs"]

        assert costs["labor_hourly"] == 10.0
        assert costs["repair_per_incident"] == 400.0
        assert costs["hiring_per_worker"] == 300.0
        assert costs["layoff_per_week"] == 200.0
        assert costs["termination"] == 400.0
        assert costs["fixed_expense"] == 1500.0

    def test_calibration_data_production_rates(self) -> None:
        rates = CALIBRATION_DATA["production_rates"]

        assert rates["parts"]["X'"] == 60
        assert rates["parts"]["Y'"] == 50
        assert rates["parts"]["Z'"] == 40

        assert rates["assembly"]["X"] == 40
        assert rates["assembly"]["Y"] == 30
        assert rates["assembly"]["Z"] == 20


# ==============================================================================
# ORIGINAL DATA VALIDATION TESTS
# ==============================================================================


# ==============================================================================
# OPERATOR EFFICIENCY CALIBRATION TESTS
# ==============================================================================


class TestOperatorEfficiencyCalibration:
    @pytest.fixture
    def rept14(self):
        return parse_rept(ARCHIVE_DATA / "REPT14.DAT")

    def test_analyze_operator_efficiency_from_report(self, rept14) -> None:
        efficiencies = analyze_operator_efficiency_from_report(rept14)

        assert "parts" in efficiencies
        assert "assembly" in efficiencies
        assert len(efficiencies["parts"]) > 0
        assert len(efficiencies["assembly"]) > 0

        for dept in ["parts", "assembly"]:
            for eff in efficiencies[dept]:
                assert 0.0 <= eff <= 1.0

    def test_infer_training_status_trained(self) -> None:
        assert infer_training_status_from_efficiency(1.0) == "trained"
        assert infer_training_status_from_efficiency(0.95) == "trained"
        assert infer_training_status_from_efficiency(0.97) == "trained"

    def test_infer_training_status_untrained(self) -> None:
        assert infer_training_status_from_efficiency(0.80) == "untrained"
        assert infer_training_status_from_efficiency(0.60) == "untrained"
        assert infer_training_status_from_efficiency(0.94) == "untrained"

    def test_calculate_efficiency_statistics_basic(self) -> None:
        efficiencies = [0.80, 0.85, 0.90, 1.0, 1.0]
        stats = calculate_efficiency_statistics(efficiencies)

        assert stats["min"] == 0.80
        assert stats["max"] == 1.0
        assert stats["mean"] == pytest.approx(0.91, rel=0.01)
        assert stats["trained_count"] == 2
        assert stats["untrained_count"] == 3

    def test_calculate_efficiency_statistics_empty(self) -> None:
        stats = calculate_efficiency_statistics([])

        assert stats["min"] == 0.0
        assert stats["max"] == 0.0
        assert stats["mean"] == 0.0
        assert stats["trained_count"] == 0
        assert stats["untrained_count"] == 0

    def test_observed_efficiencies_data_present(self) -> None:
        observed = CALIBRATION_DATA["observed_efficiencies"]

        assert "week1_parts_department" in observed
        assert "week1_assembly_department" in observed
        assert len(observed["week1_parts_department"]) == 4
        assert len(observed["week1_assembly_department"]) == 5

    def test_observed_efficiency_ranges(self) -> None:
        observed = CALIBRATION_DATA["observed_efficiencies"]

        parts_effs = observed["week1_parts_department"]
        assert min(parts_effs) == pytest.approx(0.8325, rel=0.01)
        assert max(parts_effs) == pytest.approx(0.925, rel=0.01)

        assembly_effs = observed["week1_assembly_department"]
        assert max(assembly_effs) == 1.0
        assert 0.90 in assembly_effs


class TestOriginalDataValidation:
    @pytest.mark.parametrize("company", [12, 13, 14])
    def test_reject_rate_matches_calibration(self, company: int) -> None:
        report = parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT")
        analysis = analyze_reject_rate_from_report(report)

        expected = CALIBRATION_DATA["reject_rates_by_company"][company]
        assert analysis.reject_rate == pytest.approx(expected, abs=0.001)

    def test_production_rates_in_expected_range(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT14.DAT")
        analysis = analyze_production_rates_from_report(report)

        for rate_analysis in analysis:
            if (
                rate_analysis.expected_rate > 0
                and rate_analysis.total_productive_hours > 0
            ):
                assert rate_analysis.rate_ratio > 0.5, (
                    f"{rate_analysis.part_type} rate too low: "
                    f"{rate_analysis.observed_rate} vs expected {rate_analysis.expected_rate}"
                )

    def test_operator_efficiency_within_bounds(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT14.DAT")
        efficiencies = analyze_operator_efficiency_from_report(report)

        all_effs = efficiencies["parts"] + efficiencies["assembly"]
        stats = calculate_efficiency_statistics(all_effs)

        assert stats["min"] >= 0.55
        assert stats["max"] <= 1.00


# ==============================================================================
# COST PARAMETER CALIBRATION FROM ORIGINAL DATA
# ==============================================================================


class TestCostParameterCalibration:
    @pytest.fixture
    def rept12(self):
        return parse_rept(ARCHIVE_DATA / "REPT12.DAT")

    @pytest.fixture
    def rept14(self):
        return parse_rept(ARCHIVE_DATA / "REPT14.DAT")

    def test_derive_labor_rate_from_report(self, rept12) -> None:
        rate = derive_labor_rate_from_report(rept12)

        assert rate == pytest.approx(10.0, rel=0.15)

    def test_derive_cost_rates_from_report(self, rept12) -> None:
        rates = derive_cost_rates_from_report(rept12)

        assert "labor_hourly" in rates
        assert "equipment_hourly" in rates
        assert "raw_materials_per_unit" in rates
        assert "fixed_expense" in rates

        assert rates["labor_hourly"] == pytest.approx(10.0, rel=0.15)

        assert rates["fixed_expense"] == pytest.approx(1500.0, rel=0.01)

    def test_verified_costs_match_documentation(self) -> None:
        costs = CALIBRATION_DATA["verified_costs"]

        assert costs["labor_hourly"] == 10.0
        assert costs["repair_per_incident"] == 400.0
        assert costs["hiring_per_worker"] == 300.0
        assert costs["layoff_per_week"] == 200.0
        assert costs["termination"] == 400.0
        assert costs["fixed_expense"] == 1500.0


# ==============================================================================
# STOCHASTIC ELEMENT CALIBRATION
# ==============================================================================


class TestStochasticElementCalibration:
    def test_estimate_repair_probability(self) -> None:
        reports = [
            parse_rept(ARCHIVE_DATA / f"REPT{company}.DAT") for company in [12, 13, 14]
        ]

        prob = estimate_machine_repair_probability_from_reports(reports)

        assert 0.0 <= prob <= 0.25

    def test_empty_machines_do_not_count_towards_repair_odds(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")
        costs = report.weekly_costs
        one_repair = costs.x_costs.model_copy(update={"machine_repair": 400.0})
        report = report.model_copy(
            update={"weekly_costs": costs.model_copy(update={"x_costs": one_repair})}
        )

        assert estimate_machine_repair_probability_from_reports([report]) == 1 / 8

    def test_get_stochastic_config_defaults(self) -> None:
        config = get_stochastic_config()

        assert config["machine_repair_probability"] == 0.10
        assert config["demand_variance_enabled"] is True
        assert config["random_seed"] is None

    def test_get_stochastic_config_custom(self) -> None:
        config = get_stochastic_config(
            repair_probability=0.15,
            demand_variance_enabled=False,
            random_seed=42,
        )

        assert config["machine_repair_probability"] == 0.15
        assert config["demand_variance_enabled"] is False
        assert config["random_seed"] == 42

    def test_machine_repair_observed_in_data(self) -> None:
        report = parse_rept(ARCHIVE_DATA / "REPT12.DAT")

        total_repair = (
            report.weekly_costs.x_costs.machine_repair
            + report.weekly_costs.y_costs.machine_repair
            + report.weekly_costs.z_costs.machine_repair
        )

        if total_repair > 0:
            assert total_repair % 400 == pytest.approx(0.0, abs=1.0)
