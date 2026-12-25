from enum import Enum

from pydantic import BaseModel, Field

from prosim.models.operators import Department


class PartType(str, Enum):  # noqa: UP042
    X_PRIME = "X'"
    Y_PRIME = "Y'"
    Z_PRIME = "Z'"


class ProductType(str, Enum):  # noqa: UP042
    X = "X"
    Y = "Y"
    Z = "Z"


PART_TYPE_CODES = {
    1: PartType.X_PRIME,
    2: PartType.Y_PRIME,
    3: PartType.Z_PRIME,
}

PRODUCT_TYPE_CODES = {
    1: ProductType.X,
    2: ProductType.Y,
    3: ProductType.Z,
}
CODES_BY_PRODUCT = {product.value: code for code, product in PRODUCT_TYPE_CODES.items()}


class MachineAssignment(BaseModel):
    operator_id: int | None = Field(
        default=None, description="Assigned operator ID (None if unassigned)"
    )
    part_type: str | None = Field(
        default=None, description="Part or product type to produce"
    )
    scheduled_hours: float = Field(
        default=0.0,
        ge=0,
        description="Hours scheduled for production",
    )
    send_for_training: bool = Field(
        default=False, description="Whether operator should be sent for training"
    )


class Machine(BaseModel):
    machine_id: int = Field(ge=1, description="Unique machine identifier")
    department: Department = Field(description="Department this machine belongs to")
    assignment: MachineAssignment | None = Field(
        default=None, description="Current week's assignment"
    )
    needs_repair: bool = Field(
        default=False, description="Whether machine broke down and needed repair"
    )
    setup_hours: float = Field(
        default=0.0, ge=0, description="Setup time if switching product types"
    )
    last_part_type: str | None = Field(
        default=None, description="Part type produced last week (for setup calculation)"
    )

    @property
    def is_parts_machine(self) -> bool:
        return self.department == Department.PARTS

    @property
    def is_assembly_machine(self) -> bool:
        return self.department == Department.ASSEMBLY

    @property
    def is_assigned(self) -> bool:
        return self.assignment is not None and self.assignment.scheduled_hours > 0

    def assign(
        self,
        operator_id: int,
        part_type: str,
        scheduled_hours: float,
        send_for_training: bool = False,
    ) -> "Machine":
        return self.model_copy(
            update={
                "assignment": MachineAssignment(
                    operator_id=operator_id,
                    part_type=part_type,
                    scheduled_hours=scheduled_hours,
                    send_for_training=send_for_training,
                )
            }
        )

    def clear_assignment(self) -> "Machine":
        return self.model_copy(update={"assignment": None})

    def leave_empty(self) -> "Machine":
        planned_part = self.assignment.part_type if self.assignment else None
        return self.model_copy(
            update={"assignment": MachineAssignment(part_type=planned_part)}
        )

    def advance_week(self) -> "Machine":
        return self.model_copy(
            update={"assignment": None, "needs_repair": False, "setup_hours": 0.0}
        )


class MachineFloor(BaseModel):
    machines: dict[int, Machine] = Field(
        default_factory=dict, description="Map of machine_id to Machine"
    )

    def get_machine(self, machine_id: int) -> Machine | None:
        return self.machines.get(machine_id)

    @property
    def parts_machines(self) -> list[Machine]:
        return [m for m in self.machines.values() if m.is_parts_machine]

    @property
    def assembly_machines(self) -> list[Machine]:
        return [m for m in self.machines.values() if m.is_assembly_machine]

    @property
    def assigned_machines(self) -> list[Machine]:
        return [m for m in self.machines.values() if m.is_assigned]

    def update_machine(self, machine: Machine) -> "MachineFloor":
        new_machines = {**self.machines, machine.machine_id: machine}
        return self.model_copy(update={"machines": new_machines})

    def advance_week(self) -> "MachineFloor":
        new_machines = {mid: m.advance_week() for mid, m in self.machines.items()}
        return self.model_copy(update={"machines": new_machines})

    @classmethod
    def create_default(
        cls,
        num_parts_machines: int = 4,
        num_assembly_machines: int = 5,
    ) -> "MachineFloor":
        machines = {}

        for i in range(1, num_parts_machines + 1):
            machines[i] = Machine(machine_id=i, department=Department.PARTS)

        start_id = num_parts_machines + 1
        for i in range(start_id, start_id + num_assembly_machines):
            machines[i] = Machine(machine_id=i, department=Department.ASSEMBLY)

        return cls(machines=machines)


def product_for(part_type: str) -> str:
    return part_type.rstrip("'")


def part_type_from_code(code: int, department: Department) -> str:
    if department == Department.PARTS:
        return PART_TYPE_CODES.get(code, PartType.X_PRIME).value
    else:
        return PRODUCT_TYPE_CODES.get(code, ProductType.X).value
