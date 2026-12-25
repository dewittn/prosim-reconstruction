from collections.abc import Mapping
from dataclasses import dataclass

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.models.machines import Machine, MachineFloor, product_for
from prosim.models.operators import Department

RAW_MATERIALS = "raw materials"


@dataclass
class MachineProductionResult:
    """Production result for a single machine."""

    machine_id: int
    department: Department
    operator_id: int | None
    part_type: str | None
    scheduled_hours: float
    setup_hours: float
    productive_hours: float
    efficiency: float
    gross_production: float
    rejects: float
    net_production: float
    repair_hours: float = 0.0
    ran_out_of: str | None = None


@dataclass
class DepartmentProductionResult:
    """Production result for a department."""

    department: Department
    machine_results: list[MachineProductionResult]
    total_scheduled_hours: float
    total_setup_hours: float
    total_productive_hours: float
    gross_production_by_type: dict[str, float]
    rejects_by_type: dict[str, float]
    net_production_by_type: dict[str, float]
    total_gross_production: float
    total_rejects: float
    total_net_production: float


@dataclass
class ProductionResult:
    """Complete production result for a week."""

    parts_department: DepartmentProductionResult
    assembly_department: DepartmentProductionResult
    total_gross_production: float
    total_rejects: float
    total_net_production: float


@dataclass
class ProductionInput:
    machine: Machine
    reject_rate: float
    pace: float = 0.0
    hours_worked: float | None = None


@dataclass
class MaterialsOnHand:
    raw_materials: float
    parts: dict[str, float]


@dataclass
class _MachineRun:
    machine: Machine
    operator_id: int | None
    part_type: str | None
    scheduled_hours: float
    setup_hours: float
    hours_worked: float
    pace: float
    rate: float
    reject_rate: float
    repair_hours: float = 0.0
    ran_out_of: str | None = None

    @property
    def gross_production(self) -> float:
        return self.hours_worked * self.rate * self.pace

    @property
    def net_production(self) -> float:
        return self.gross_production * (1 - self.reject_rate)

    def result(self) -> MachineProductionResult:
        return MachineProductionResult(
            machine_id=self.machine.machine_id,
            department=self.machine.department,
            operator_id=self.operator_id,
            part_type=self.part_type,
            scheduled_hours=self.scheduled_hours,
            setup_hours=self.setup_hours,
            productive_hours=self.hours_worked,
            efficiency=self.pace,
            gross_production=self.gross_production,
            rejects=self.gross_production * self.reject_rate,
            net_production=self.net_production,
            repair_hours=self.repair_hours,
            ran_out_of=self.ran_out_of,
        )


class ProductionEngine:
    def __init__(self, config: ProsimConfig | None = None):
        self.config = config or get_default_config()

    def calculate_setup_time(
        self,
        machine: Machine,
        new_part_type: str | None,
    ) -> float:
        if new_part_type is None or machine.last_part_type in (None, new_part_type):
            return 0.0
        return self.config.production.setup_hours[product_for(new_part_type)]

    def get_production_rate(
        self,
        part_type: str,
        department: Department,
    ) -> float:
        """Get production rate for a part/product type.

        Args:
            part_type: The part or product type (X', Y', Z' or X, Y, Z)
            department: The department (determines which rate table to use)

        Returns:
            Units per productive hour
        """
        if department == Department.PARTS:
            return float(self.config.production.parts_rates.get(part_type, 0))
        else:
            return float(self.config.production.assembly_rates.get(part_type, 0))

    def _plan_run(self, production_input: ProductionInput) -> _MachineRun:
        machine = production_input.machine
        assignment = machine.assignment
        part_type = assignment.part_type if assignment else None

        run = _MachineRun(
            machine=machine,
            operator_id=None,
            part_type=part_type,
            scheduled_hours=0.0,
            setup_hours=0.0,
            hours_worked=0.0,
            pace=0.0,
            rate=self.get_production_rate(part_type or "", machine.department),
            reject_rate=production_input.reject_rate,
        )
        if assignment and assignment.operator_id and machine.is_assigned:
            run.operator_id = assignment.operator_id
            run.scheduled_hours = assignment.scheduled_hours
            run.setup_hours = self.calculate_setup_time(machine, part_type)
            run.repair_hours = self._repair_hours(run)
            run.pace = production_input.pace
            run.hours_worked = (
                self._hours_before_shortages(run)
                if production_input.hours_worked is None
                else production_input.hours_worked
            )
        return run

    def _repair_hours(self, run: _MachineRun) -> float:
        if not run.machine.needs_repair:
            return 0.0
        return run.scheduled_hours * self.config.equipment.repair.share_of_hours_lost

    def _hours_before_shortages(self, run: _MachineRun) -> float:
        return max(0.0, run.scheduled_hours - run.setup_hours - run.repair_hours)

    def _share_out_materials(
        self, runs: list[_MachineRun], materials: MaterialsOnHand
    ) -> None:
        rules = self.config.production
        parts_runs = [run for run in runs if run.machine.is_parts_machine]
        assembly_runs = [run for run in runs if run.machine.is_assembly_machine]

        _cut_hours_to_fit(
            parts_runs,
            rules.raw_materials_per_part,
            materials.raw_materials,
            RAW_MATERIALS,
        )
        for part_type in rules.part_shortage_order:
            new_parts = sum(
                run.net_production for run in parts_runs if run.part_type == part_type
            )
            _cut_hours_to_fit(
                assembly_runs,
                {
                    product: recipe[part_type]
                    for product, recipe in rules.bom.items()
                    if part_type in recipe
                },
                materials.parts.get(part_type, 0.0)
                + new_parts * rules.share_of_new_parts_usable,
                part_type,
            )

    def aggregate_department_results(
        self,
        machine_results: list[MachineProductionResult],
        department: Department,
    ) -> DepartmentProductionResult:
        """Aggregate machine results into department totals.

        Args:
            machine_results: List of individual machine results
            department: The department being aggregated

        Returns:
            DepartmentProductionResult with totals and breakdowns
        """
        # Filter to just this department
        dept_results = [r for r in machine_results if r.department == department]

        # Initialize aggregates
        gross_by_type: dict[str, float] = {}
        rejects_by_type: dict[str, float] = {}
        net_by_type: dict[str, float] = {}

        total_scheduled = 0.0
        total_setup = 0.0
        total_productive = 0.0
        total_gross = 0.0
        total_rejects = 0.0
        total_net = 0.0

        for result in dept_results:
            total_scheduled += result.scheduled_hours
            total_setup += result.setup_hours
            total_productive += result.productive_hours
            total_gross += result.gross_production
            total_rejects += result.rejects
            total_net += result.net_production

            if result.part_type:
                gross_by_type[result.part_type] = (
                    gross_by_type.get(result.part_type, 0.0) + result.gross_production
                )
                rejects_by_type[result.part_type] = (
                    rejects_by_type.get(result.part_type, 0.0) + result.rejects
                )
                net_by_type[result.part_type] = (
                    net_by_type.get(result.part_type, 0.0) + result.net_production
                )

        return DepartmentProductionResult(
            department=department,
            machine_results=dept_results,
            total_scheduled_hours=total_scheduled,
            total_setup_hours=total_setup,
            total_productive_hours=total_productive,
            gross_production_by_type=gross_by_type,
            rejects_by_type=rejects_by_type,
            net_production_by_type=net_by_type,
            total_gross_production=total_gross,
            total_rejects=total_rejects,
            total_net_production=total_net,
        )

    def calculate_production(
        self,
        production_inputs: list[ProductionInput],
        materials: MaterialsOnHand | None = None,
    ) -> ProductionResult:
        runs = [
            self._plan_run(production_input) for production_input in production_inputs
        ]
        if materials is not None:
            self._share_out_materials(runs, materials)
        machine_results = [run.result() for run in runs]

        parts_result = self.aggregate_department_results(
            machine_results, Department.PARTS
        )
        assembly_result = self.aggregate_department_results(
            machine_results, Department.ASSEMBLY
        )

        total_gross = (
            parts_result.total_gross_production + assembly_result.total_gross_production
        )
        total_rejects = parts_result.total_rejects + assembly_result.total_rejects
        total_net = (
            parts_result.total_net_production + assembly_result.total_net_production
        )

        return ProductionResult(
            parts_department=parts_result,
            assembly_department=assembly_result,
            total_gross_production=total_gross,
            total_rejects=total_rejects,
            total_net_production=total_net,
        )

    def calculate_from_machine_floor(
        self,
        machine_floor: MachineFloor,
        paces: dict[int, float],
        reject_rate: float,
        materials: MaterialsOnHand | None = None,
    ) -> ProductionResult:
        production_inputs = []
        for machine in machine_floor.machines.values():
            worker = machine.assignment.operator_id if machine.assignment else None
            production_inputs.append(
                ProductionInput(
                    machine=machine,
                    pace=paces.get(worker, 0.0) if worker else 0.0,
                    reject_rate=reject_rate,
                )
            )
        return self.calculate_production(production_inputs, materials)

    def update_machine_floor_after_production(
        self,
        machine_floor: MachineFloor,
        production_result: ProductionResult,
    ) -> MachineFloor:
        results = (
            production_result.parts_department.machine_results
            + production_result.assembly_department.machine_results
        )
        for result in results:
            machine = machine_floor.machines[result.machine_id]
            ran = result.operator_id is not None
            machine_floor = machine_floor.update_machine(
                machine.model_copy(
                    update={
                        "setup_hours": result.setup_hours,
                        "last_part_type": result.part_type
                        if ran
                        else machine.last_part_type,
                    }
                )
            )
        return machine_floor

    def get_raw_materials_needed(
        self,
        parts_production: DepartmentProductionResult,
    ) -> float:
        """Calculate raw materials needed for parts production.

        Uses gross production (before rejects) since raw materials
        are consumed regardless of whether parts pass QC.

        Args:
            parts_production: Parts department production result

        Returns:
            Total raw materials needed
        """
        rm_per_part = self.config.production.raw_materials_per_part
        total_rm = 0.0

        for part_type, gross_qty in parts_production.gross_production_by_type.items():
            rate = rm_per_part.get(part_type, 1.0)
            total_rm += gross_qty * rate

        return total_rm

    def get_parts_needed(
        self,
        assembly_production: DepartmentProductionResult,
    ) -> dict[str, float]:
        """Calculate parts needed for assembly production.

        Uses gross production (before rejects) since parts are
        consumed regardless of whether products pass QC.

        Args:
            assembly_production: Assembly department production result

        Returns:
            Parts needed by type
        """
        bom = self.config.production.bom
        parts_needed: dict[str, float] = {}

        for (
            product_type,
            gross_qty,
        ) in assembly_production.gross_production_by_type.items():
            if product_type in bom:
                for part_type, parts_per_product in bom[product_type].items():
                    parts_needed[part_type] = (
                        parts_needed.get(part_type, 0.0) + gross_qty * parts_per_product
                    )

        return parts_needed


def _cut_hours_to_fit(
    runs: list[_MachineRun],
    units_each: Mapping[str, float],
    available: float,
    material: str,
) -> None:
    users = [run for run in runs if run.part_type in units_each]
    needed = sum(
        run.gross_production * units_each[run.part_type or ""] for run in users
    )
    if needed <= available:
        return
    for run in users:
        if run.gross_production:
            run.ran_out_of = material
        run.hours_worked *= available / needed
