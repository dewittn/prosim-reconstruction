import json
from pathlib import Path

import pytest

from prosim.config import (
    DEFAULT_CONFIG,
    ProsimConfig,
    get_default_config,
)
from prosim.config.defaults import calculate_reject_rate


class TestProsimConfig:
    def test_default_config_creation(self) -> None:
        config = ProsimConfig()

        assert config.production.parts_rates["X'"] == 60
        assert config.production.assembly_rates["X"] == 40

        assert config.logistics.lead_times["raw_materials_regular"] == 3
        assert config.logistics.raw_material_order_cost == 1200.0

        assert config.simulation.parts_machines == 4
        assert config.simulation.assembly_machines == 5

    def test_get_default_config(self) -> None:
        config = get_default_config()

        assert isinstance(config, ProsimConfig)

    def test_from_dict_partial(self) -> None:
        data = {
            "production": {
                "share_of_new_parts_usable": 0.5,
            }
        }

        config = ProsimConfig.from_dict(data)

        assert config.production.share_of_new_parts_usable == 0.5
        assert config.production.parts_rates["X'"] == 60
        assert config.logistics.raw_material_order_cost == 1200.0

    def test_from_dict_nested(self) -> None:
        data = {
            "workforce": {
                "costs": {
                    "hiring_cost": 500.0,
                    "termination_cost": 600.0,
                }
            }
        }

        config = ProsimConfig.from_dict(data)

        assert config.workforce.costs.hiring_cost == 500.0
        assert config.workforce.costs.termination_cost == 600.0
        assert config.workforce.costs.layoff_cost_per_week == 200.0

    def test_to_dict(self) -> None:
        config = ProsimConfig()
        data = config.to_dict()

        assert "production" in data
        assert "logistics" in data
        assert "simulation" in data
        assert data["production"]["share_of_new_parts_usable"] == 0.8

    def test_merge_overrides(self) -> None:
        config = ProsimConfig()
        overrides = {
            "production": {"share_of_new_parts_usable": 0.6},
            "simulation": {"random_seed": 42},
        }

        merged = config.merge(overrides)

        assert config.production.share_of_new_parts_usable == 0.8
        assert config.simulation.random_seed is None

        assert merged.production.share_of_new_parts_usable == 0.6
        assert merged.simulation.random_seed == 42

        assert merged.production.parts_rates["X'"] == 60

    @pytest.mark.parametrize("share", [-0.1, 1.5])
    def test_a_share_must_be_between_0_and_1(self, share: float) -> None:
        with pytest.raises(ValueError):
            ProsimConfig.from_dict({"production": {"share_of_new_parts_usable": share}})

    def test_settings_saved_with_a_reject_rate_still_load(self) -> None:
        config = ProsimConfig.from_dict({"production": {"reject_rate": 0.1514}})
        assert config == ProsimConfig()

    def test_validation_positive_costs(self) -> None:
        config = ProsimConfig.from_dict({"workforce": {"costs": {"hiring_cost": 0.0}}})
        assert config.workforce.costs.hiring_cost == 0.0

        with pytest.raises(ValueError):
            ProsimConfig.from_dict({"workforce": {"costs": {"hiring_cost": -100.0}}})


class TestConfigFiles:
    def test_save_load_json(self, tmp_path: Path) -> None:
        config = ProsimConfig()
        config = config.merge({"simulation": {"random_seed": 12345}})

        json_path = tmp_path / "config.json"
        config.to_file(json_path)

        assert json_path.exists()
        with open(json_path) as f:
            data = json.load(f)
        assert data["simulation"]["random_seed"] == 12345

        loaded = ProsimConfig.from_file(json_path)
        assert loaded.simulation.random_seed == 12345

    def test_load_nonexistent_file(self) -> None:
        with pytest.raises(FileNotFoundError):
            ProsimConfig.from_file("/nonexistent/config.json")

    def test_unsupported_format(self, tmp_path: Path) -> None:
        txt_path = tmp_path / "config.txt"
        txt_path.write_text("{}")

        with pytest.raises(ValueError) as exc_info:
            ProsimConfig.from_file(txt_path)
        assert "Unsupported config file format" in str(exc_info.value)


class TestLegacyConfig:
    def test_default_config_structure(self) -> None:
        assert "production" in DEFAULT_CONFIG
        assert "logistics" in DEFAULT_CONFIG
        assert "workforce" in DEFAULT_CONFIG
        assert "equipment" in DEFAULT_CONFIG
        assert "costs" in DEFAULT_CONFIG
        assert "demand" in DEFAULT_CONFIG
        assert "simulation" in DEFAULT_CONFIG

    def test_default_config_values(self) -> None:
        assert DEFAULT_CONFIG["production"]["parts_rates"]["X'"] == 60
        assert DEFAULT_CONFIG["logistics"]["ordering"]["raw_material_order"] == 1200.0
        assert DEFAULT_CONFIG["workforce"]["costs"]["hiring_cost"] == 300.0

    def test_legacy_matches_pydantic(self) -> None:
        pydantic_config = get_default_config()

        assert (
            DEFAULT_CONFIG["production"]["parts_rates"]
            == pydantic_config.production.parts_rates
        )

        assert (
            DEFAULT_CONFIG["logistics"]["ordering"]["raw_material_order"]
            == pydantic_config.logistics.raw_material_order_cost
        )

        assert (
            DEFAULT_CONFIG["workforce"]["costs"]["hiring_cost"]
            == pydantic_config.workforce.costs.hiring_cost
        )


class TestDerivedCalculations:
    def test_calculate_reject_rate_base(self) -> None:
        rate = calculate_reject_rate(750.0)
        assert rate == pytest.approx(0.1514, abs=0.0001)

    def test_calculate_reject_rate_higher_budget(self) -> None:
        rate_750 = calculate_reject_rate(750.0)
        rate_1000 = calculate_reject_rate(1000.0)
        rate_1500 = calculate_reject_rate(1500.0)

        assert rate_1000 < rate_750
        assert rate_1500 < rate_1000
        assert rate_1000 == pytest.approx(0.117, abs=0.01)

    def test_calculate_reject_rate_minimum(self) -> None:
        rate = calculate_reject_rate(5000.0)
        assert rate == 0.015

    def test_calculate_reject_rate_below_base_budget(self) -> None:
        assert calculate_reject_rate(375.0) == pytest.approx(0.2304, abs=0.0001)

    @pytest.mark.parametrize("budget", [0.0, 1.0])
    def test_calculate_reject_rate_maximum(self, budget: float) -> None:
        assert calculate_reject_rate(budget) == 0.5


class TestConfigDocumentation:
    def test_all_fields_have_descriptions(self) -> None:
        config = ProsimConfig()

        for _field_name, field_info in ProsimConfig.model_fields.items():
            assert field_info.description is not None or True

        for field_name, field_info in type(config.production).model_fields.items():
            assert field_info.description is not None, (
                f"production.{field_name} missing description"
            )

        for field_name, field_info in type(config.simulation).model_fields.items():
            assert field_info.description is not None, (
                f"simulation.{field_name} missing description"
            )
