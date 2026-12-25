import pytest

from prosim.config.schema import ProductionRatesConfig, ProsimConfig
from prosim.engine.production import (
    DepartmentProductionResult,
    MachineProductionResult,
    ProductionEngine,
    ProductionInput,
    ProductionResult,
)
from prosim.models.machines import Machine, MachineAssignment, MachineFloor
from prosim.models.operators import Department

REJECT_RATE = 0.1514


def run_machine(
    engine: ProductionEngine, production_input: ProductionInput
) -> MachineProductionResult:
    result = engine.calculate_production([production_input])
    [machine] = (
        result.parts_department.machine_results
        + result.assembly_department.machine_results
    )
    return machine


def create_parts_machine(
    machine_id: int,
    operator_id: int,
    part_type: str,
    scheduled_hours: float,
    last_part_type: str | None = None,
) -> Machine:
    return Machine(
        machine_id=machine_id,
        department=Department.PARTS,
        last_part_type=last_part_type,
        assignment=MachineAssignment(
            operator_id=operator_id,
            part_type=part_type,
            scheduled_hours=scheduled_hours,
        ),
    )


def create_assembly_machine(
    machine_id: int,
    operator_id: int,
    product_type: str,
    scheduled_hours: float,
    last_part_type: str | None = None,
) -> Machine:
    return Machine(
        machine_id=machine_id,
        department=Department.ASSEMBLY,
        last_part_type=last_part_type,
        assignment=MachineAssignment(
            operator_id=operator_id,
            part_type=product_type,
            scheduled_hours=scheduled_hours,
        ),
    )


class TestSetupTimeCalculations:
    def test_no_setup_time_first_production(self):
        engine = ProductionEngine()
        machine = Machine(
            machine_id=1,
            department=Department.PARTS,
            last_part_type=None,
        )

        setup_time = engine.calculate_setup_time(machine, "X'")

        assert setup_time == 0.0

    def test_no_setup_time_same_part_type(self):
        engine = ProductionEngine()
        machine = Machine(
            machine_id=1,
            department=Department.PARTS,
            last_part_type="X'",
        )

        setup_time = engine.calculate_setup_time(machine, "X'")

        assert setup_time == 0.0

    def test_setup_time_different_part_type_parts_dept(self):
        engine = ProductionEngine()
        machine = Machine(
            machine_id=1,
            department=Department.PARTS,
            last_part_type="X'",
        )

        setup_time = engine.calculate_setup_time(machine, "Y'")

        assert setup_time == 3.0

    def test_setup_time_different_part_type_assembly_dept(self):
        engine = ProductionEngine()
        machine = Machine(
            machine_id=5,
            department=Department.ASSEMBLY,
            last_part_type="X",
        )

        setup_time = engine.calculate_setup_time(machine, "Y")

        assert setup_time == 3.0

    def test_setup_time_none_part_type(self):
        engine = ProductionEngine()
        machine = Machine(
            machine_id=1,
            department=Department.PARTS,
            last_part_type="X'",
        )

        setup_time = engine.calculate_setup_time(machine, None)

        assert setup_time == 0.0

    def test_custom_setup_times(self):
        config = ProsimConfig(
            production=ProductionRatesConfig(setup_hours={"X": 1.0, "Y": 5.0, "Z": 6.0})
        )
        engine = ProductionEngine(config)

        parts_machine = Machine(
            machine_id=1, department=Department.PARTS, last_part_type="X'"
        )
        assembly_machine = Machine(
            machine_id=5, department=Department.ASSEMBLY, last_part_type="X"
        )

        assert engine.calculate_setup_time(parts_machine, "Y'") == 5.0
        assert engine.calculate_setup_time(assembly_machine, "Z") == 6.0


class TestProductionRates:
    def test_parts_department_rates(self):
        engine = ProductionEngine()

        assert engine.get_production_rate("X'", Department.PARTS) == 60.0
        assert engine.get_production_rate("Y'", Department.PARTS) == 50.0
        assert engine.get_production_rate("Z'", Department.PARTS) == 40.0

    def test_assembly_department_rates(self):
        engine = ProductionEngine()

        assert engine.get_production_rate("X", Department.ASSEMBLY) == 40.0
        assert engine.get_production_rate("Y", Department.ASSEMBLY) == 30.0
        assert engine.get_production_rate("Z", Department.ASSEMBLY) == 20.0

    def test_unknown_part_type_returns_zero(self):
        engine = ProductionEngine()

        assert engine.get_production_rate("W'", Department.PARTS) == 0.0
        assert engine.get_production_rate("W", Department.ASSEMBLY) == 0.0

    def test_custom_production_rates(self):
        config = ProsimConfig(
            production=ProductionRatesConfig(
                parts_rates={"X'": 100, "Y'": 80, "Z'": 60},
                assembly_rates={"X": 50, "Y": 40, "Z": 30},
            )
        )
        engine = ProductionEngine(config)

        assert engine.get_production_rate("X'", Department.PARTS) == 100.0
        assert engine.get_production_rate("X", Department.ASSEMBLY) == 50.0


class TestMachineProductionCalculations:
    def test_basic_parts_production(self):
        engine = ProductionEngine()

        machine = create_parts_machine(1, 1, "X'", 40.0)
        production_input = ProductionInput(
            machine=machine, reject_rate=REJECT_RATE, pace=1.0
        )

        result = run_machine(engine, production_input)

        assert result.machine_id == 1
        assert result.department == Department.PARTS
        assert result.scheduled_hours == 40.0
        assert result.setup_hours == 0.0
        assert result.productive_hours == 40.0
        assert result.gross_production == 2400.0
        assert result.rejects == pytest.approx(363.36, rel=0.01)
        assert result.net_production == pytest.approx(2036.64, rel=0.01)

    def test_parts_production_with_efficiency(self):
        engine = ProductionEngine()

        machine = create_parts_machine(1, 1, "Y'", 50.0)
        production_input = ProductionInput(
            machine=machine, reject_rate=REJECT_RATE, pace=0.80
        )

        result = run_machine(engine, production_input)

        assert result.productive_hours == 50.0
        assert result.gross_production == 2000.0

    def test_production_with_setup_time(self):
        engine = ProductionEngine()

        machine = create_parts_machine(1, 1, "Y'", 40.0, last_part_type="X'")
        production_input = ProductionInput(
            machine=machine, reject_rate=REJECT_RATE, pace=1.0
        )

        result = run_machine(engine, production_input)

        assert result.setup_hours == 3.0
        assert result.productive_hours == 37.0
        assert result.gross_production == 1850.0

    def test_assembly_production(self):
        engine = ProductionEngine()

        machine = create_assembly_machine(5, 1, "X", 40.0)
        production_input = ProductionInput(
            machine=machine, reject_rate=REJECT_RATE, pace=1.0
        )

        result = run_machine(engine, production_input)

        assert result.department == Department.ASSEMBLY
        assert result.gross_production == 1600.0

    def test_unassigned_machine_zero_production(self):
        engine = ProductionEngine()

        machine = Machine(machine_id=1, department=Department.PARTS)
        production_input = ProductionInput(machine=machine, reject_rate=REJECT_RATE)

        result = run_machine(engine, production_input)

        assert result.scheduled_hours == 0.0
        assert result.productive_hours == 0.0
        assert result.gross_production == 0.0
        assert result.net_production == 0.0

    def test_rejects_are_a_share_of_everything_made(self):
        machine = create_parts_machine(1, 1, "X'", 40.0)
        production_input = ProductionInput(machine=machine, reject_rate=0.10, pace=1.0)

        result = run_machine(ProductionEngine(), production_input)

        assert result.gross_production == 2400.0
        assert result.rejects == 240.0
        assert result.net_production == 2160.0


class TestDepartmentAggregation:
    def test_aggregate_parts_department(self):
        engine = ProductionEngine()

        machine_results = [
            MachineProductionResult(
                machine_id=1,
                department=Department.PARTS,
                operator_id=1,
                part_type="X'",
                scheduled_hours=40.0,
                setup_hours=0.0,
                productive_hours=40.0,
                efficiency=1.0,
                gross_production=2400.0,
                rejects=427.2,
                net_production=1972.8,
            ),
            MachineProductionResult(
                machine_id=2,
                department=Department.PARTS,
                operator_id=2,
                part_type="Y'",
                scheduled_hours=40.0,
                setup_hours=0.0,
                productive_hours=40.0,
                efficiency=1.0,
                gross_production=2000.0,
                rejects=356.0,
                net_production=1644.0,
            ),
        ]

        result = engine.aggregate_department_results(machine_results, Department.PARTS)

        assert result.department == Department.PARTS
        assert len(result.machine_results) == 2
        assert result.total_scheduled_hours == 80.0
        assert result.total_gross_production == 4400.0
        assert result.gross_production_by_type == {"X'": 2400.0, "Y'": 2000.0}
        assert result.net_production_by_type["X'"] == pytest.approx(1972.8, rel=0.01)

    def test_aggregate_filters_by_department(self):
        engine = ProductionEngine()

        machine_results = [
            MachineProductionResult(
                machine_id=1,
                department=Department.PARTS,
                operator_id=1,
                part_type="X'",
                scheduled_hours=40.0,
                setup_hours=0.0,
                productive_hours=40.0,
                efficiency=1.0,
                gross_production=2400.0,
                rejects=427.2,
                net_production=1972.8,
            ),
            MachineProductionResult(
                machine_id=5,
                department=Department.ASSEMBLY,
                operator_id=2,
                part_type="X",
                scheduled_hours=40.0,
                setup_hours=0.0,
                productive_hours=40.0,
                efficiency=1.0,
                gross_production=1600.0,
                rejects=284.8,
                net_production=1315.2,
            ),
        ]

        parts_result = engine.aggregate_department_results(
            machine_results, Department.PARTS
        )
        assembly_result = engine.aggregate_department_results(
            machine_results, Department.ASSEMBLY
        )

        assert len(parts_result.machine_results) == 1
        assert parts_result.total_gross_production == 2400.0

        assert len(assembly_result.machine_results) == 1
        assert assembly_result.total_gross_production == 1600.0


class TestFullProduction:
    def test_calculate_production_full_workflow(self):
        engine = ProductionEngine()

        production_inputs = [
            ProductionInput(
                machine=create_parts_machine(1, 1, "X'", 40.0),
                reject_rate=REJECT_RATE,
                pace=1.0,
            ),
            ProductionInput(
                machine=create_parts_machine(2, 2, "Y'", 40.0),
                reject_rate=REJECT_RATE,
                pace=0.9,
            ),
            ProductionInput(
                machine=create_assembly_machine(5, 3, "X", 40.0),
                reject_rate=REJECT_RATE,
                pace=1.0,
            ),
            ProductionInput(
                machine=create_assembly_machine(6, 4, "Y", 40.0),
                reject_rate=REJECT_RATE,
                pace=0.95,
            ),
        ]

        result = engine.calculate_production(production_inputs)

        assert len(result.parts_department.machine_results) == 2
        assert result.parts_department.total_scheduled_hours == 80.0

        assert len(result.assembly_department.machine_results) == 2
        assert result.assembly_department.total_scheduled_hours == 80.0

        assert result.total_gross_production > 0
        assert result.total_rejects > 0
        assert result.total_net_production > 0
        assert result.total_net_production < result.total_gross_production

    def test_calculate_from_machine_floor(self):
        engine = ProductionEngine()

        machine_floor = MachineFloor.create_default(
            num_parts_machines=2, num_assembly_machines=2
        )

        machine1 = machine_floor.get_machine(1)
        machine1 = machine1.assign(1, "X'", 40.0)
        machine_floor = machine_floor.update_machine(machine1)

        machine3 = machine_floor.get_machine(3)
        machine3 = machine3.assign(2, "X", 40.0)
        machine_floor = machine_floor.update_machine(machine3)

        result = engine.calculate_from_machine_floor(
            machine_floor, {1: 1.0, 2: 1.0}, REJECT_RATE
        )

        assert result.parts_department.total_gross_production > 0
        assert result.assembly_department.total_gross_production > 0


class TestMaterialConsumption:
    def test_get_raw_materials_needed(self):
        engine = ProductionEngine()

        parts_result = DepartmentProductionResult(
            department=Department.PARTS,
            machine_results=[],
            total_scheduled_hours=80.0,
            total_setup_hours=0.0,
            total_productive_hours=80.0,
            gross_production_by_type={"X'": 1000.0, "Y'": 500.0, "Z'": 300.0},
            rejects_by_type={},
            net_production_by_type={},
            total_gross_production=1800.0,
            total_rejects=0.0,
            total_net_production=0.0,
        )

        rm_needed = engine.get_raw_materials_needed(parts_result)

        assert rm_needed == 2900.0

    def test_get_raw_materials_needed_custom_rates(self):
        config = ProsimConfig(
            production=ProductionRatesConfig(
                raw_materials_per_part={"X'": 2.0, "Y'": 1.5, "Z'": 1.0}
            )
        )
        engine = ProductionEngine(config)

        parts_result = DepartmentProductionResult(
            department=Department.PARTS,
            machine_results=[],
            total_scheduled_hours=80.0,
            total_setup_hours=0.0,
            total_productive_hours=80.0,
            gross_production_by_type={"X'": 100.0, "Y'": 100.0, "Z'": 100.0},
            rejects_by_type={},
            net_production_by_type={},
            total_gross_production=300.0,
            total_rejects=0.0,
            total_net_production=0.0,
        )

        rm_needed = engine.get_raw_materials_needed(parts_result)

        assert rm_needed == 450.0

    def test_get_parts_needed(self):
        engine = ProductionEngine()

        assembly_result = DepartmentProductionResult(
            department=Department.ASSEMBLY,
            machine_results=[],
            total_scheduled_hours=80.0,
            total_setup_hours=0.0,
            total_productive_hours=80.0,
            gross_production_by_type={"X": 100.0, "Y": 150.0, "Z": 200.0},
            rejects_by_type={},
            net_production_by_type={},
            total_gross_production=450.0,
            total_rejects=0.0,
            total_net_production=0.0,
        )

        parts_needed = engine.get_parts_needed(assembly_result)

        assert parts_needed == {"X'": 450.0, "Y'": 350.0, "Z'": 200.0}


class TestMachineFloorUpdates:
    def test_update_machine_floor_last_part_type(self):
        engine = ProductionEngine()

        machine_floor = MachineFloor.create_default(
            num_parts_machines=2, num_assembly_machines=1
        )

        machine1 = machine_floor.get_machine(1)
        machine1 = machine1.assign(1, "X'", 40.0)
        machine_floor = machine_floor.update_machine(machine1)

        parts_result = DepartmentProductionResult(
            department=Department.PARTS,
            machine_results=[
                MachineProductionResult(
                    machine_id=1,
                    department=Department.PARTS,
                    operator_id=1,
                    part_type="X'",
                    scheduled_hours=40.0,
                    setup_hours=0.0,
                    productive_hours=40.0,
                    efficiency=1.0,
                    gross_production=2400.0,
                    rejects=427.2,
                    net_production=1972.8,
                ),
            ],
            total_scheduled_hours=40.0,
            total_setup_hours=0.0,
            total_productive_hours=40.0,
            gross_production_by_type={"X'": 2400.0},
            rejects_by_type={"X'": 427.2},
            net_production_by_type={"X'": 1972.8},
            total_gross_production=2400.0,
            total_rejects=427.2,
            total_net_production=1972.8,
        )

        assembly_result = DepartmentProductionResult(
            department=Department.ASSEMBLY,
            machine_results=[],
            total_scheduled_hours=0.0,
            total_setup_hours=0.0,
            total_productive_hours=0.0,
            gross_production_by_type={},
            rejects_by_type={},
            net_production_by_type={},
            total_gross_production=0.0,
            total_rejects=0.0,
            total_net_production=0.0,
        )

        production_result = ProductionResult(
            parts_department=parts_result,
            assembly_department=assembly_result,
            total_gross_production=2400.0,
            total_rejects=427.2,
            total_net_production=1972.8,
        )

        updated_floor = engine.update_machine_floor_after_production(
            machine_floor, production_result
        )

        updated_machine1 = updated_floor.get_machine(1)
        assert updated_machine1.last_part_type == "X'"


class TestIntegration:
    def test_production_formulas_match_case_study(self):
        engine = ProductionEngine()

        machine = create_parts_machine(1, 1, "X'", 40.0)
        production_input = ProductionInput(
            machine=machine, reject_rate=REJECT_RATE, pace=0.90
        )

        result = run_machine(engine, production_input)

        expected_productive = 40.0
        expected_gross = expected_productive * 60 * 0.90
        expected_rejects = expected_gross * 0.1514
        expected_net = expected_gross - expected_rejects

        assert result.productive_hours == pytest.approx(expected_productive, rel=0.01)
        assert result.gross_production == pytest.approx(expected_gross, rel=0.01)
        assert result.rejects == pytest.approx(expected_rejects, rel=0.01)
        assert result.net_production == pytest.approx(expected_net, rel=0.01)
