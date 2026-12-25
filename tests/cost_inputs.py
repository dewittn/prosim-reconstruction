from prosim.engine.production import (
    DepartmentProductionResult,
    MachineProductionResult,
    ProductionResult,
)
from prosim.engine.workforce import WorkforceCostResult
from prosim.models.inventory import (
    AllPartsInventory,
    AllProductsInventory,
    Inventory,
    PartsInventory,
    ProductsInventory,
    RawMaterialsInventory,
)
from prosim.models.operators import Department


def create_mock_production_result(
    parts_by_type: dict[str, float] | None = None,
    assembly_by_type: dict[str, float] | None = None,
) -> ProductionResult:
    if parts_by_type is None:
        parts_by_type = {}
    if assembly_by_type is None:
        assembly_by_type = {}

    parts_machine_results = []
    for part_type, hours in parts_by_type.items():
        parts_machine_results.append(
            MachineProductionResult(
                machine_id=1,
                department=Department.PARTS,
                operator_id=1,
                part_type=part_type,
                scheduled_hours=hours,
                setup_hours=0.0,
                productive_hours=hours,
                efficiency=1.0,
                gross_production=hours * 60,
                rejects=hours * 60 * 0.1514,
                net_production=hours * 60 * 0.8486,
            )
        )

    assembly_machine_results = []
    for product_type, hours in assembly_by_type.items():
        assembly_machine_results.append(
            MachineProductionResult(
                machine_id=5,
                department=Department.ASSEMBLY,
                operator_id=2,
                part_type=product_type,
                scheduled_hours=hours,
                setup_hours=0.0,
                productive_hours=hours,
                efficiency=1.0,
                gross_production=hours * 40,
                rejects=hours * 40 * 0.1514,
                net_production=hours * 40 * 0.8486,
            )
        )

    parts_result = DepartmentProductionResult(
        department=Department.PARTS,
        machine_results=parts_machine_results,
        total_scheduled_hours=sum(parts_by_type.values()) if parts_by_type else 0,
        total_setup_hours=0.0,
        total_productive_hours=sum(parts_by_type.values()) if parts_by_type else 0,
        gross_production_by_type={k: v * 60 for k, v in parts_by_type.items()},
        rejects_by_type={k: v * 60 * 0.1514 for k, v in parts_by_type.items()},
        net_production_by_type={k: v * 60 * 0.8486 for k, v in parts_by_type.items()},
        total_gross_production=sum(v * 60 for v in parts_by_type.values())
        if parts_by_type
        else 0,
        total_rejects=sum(v * 60 * 0.1514 for v in parts_by_type.values())
        if parts_by_type
        else 0,
        total_net_production=sum(v * 60 * 0.8486 for v in parts_by_type.values())
        if parts_by_type
        else 0,
    )

    assembly_result = DepartmentProductionResult(
        department=Department.ASSEMBLY,
        machine_results=assembly_machine_results,
        total_scheduled_hours=sum(assembly_by_type.values()) if assembly_by_type else 0,
        total_setup_hours=0.0,
        total_productive_hours=sum(assembly_by_type.values())
        if assembly_by_type
        else 0,
        gross_production_by_type={k: v * 40 for k, v in assembly_by_type.items()},
        rejects_by_type={k: v * 40 * 0.1514 for k, v in assembly_by_type.items()},
        net_production_by_type={
            k: v * 40 * 0.8486 for k, v in assembly_by_type.items()
        },
        total_gross_production=sum(v * 40 for v in assembly_by_type.values())
        if assembly_by_type
        else 0,
        total_rejects=sum(v * 40 * 0.1514 for v in assembly_by_type.values())
        if assembly_by_type
        else 0,
        total_net_production=sum(v * 40 * 0.8486 for v in assembly_by_type.values())
        if assembly_by_type
        else 0,
    )

    return ProductionResult(
        parts_department=parts_result,
        assembly_department=assembly_result,
        total_gross_production=parts_result.total_gross_production
        + assembly_result.total_gross_production,
        total_rejects=parts_result.total_rejects + assembly_result.total_rejects,
        total_net_production=parts_result.total_net_production
        + assembly_result.total_net_production,
    )


def create_mock_inventory(
    rm_ending: float = 0.0,
    parts_ending: dict[str, float] | None = None,
    products_ending: dict[str, float] | None = None,
    parts_received: dict[str, float] | None = None,
) -> Inventory:
    if parts_ending is None:
        parts_ending = {"X'": 0.0, "Y'": 0.0, "Z'": 0.0}
    if products_ending is None:
        products_ending = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    if parts_received is None:
        parts_received = {"X'": 0.0, "Y'": 0.0, "Z'": 0.0}

    return Inventory(
        raw_materials=RawMaterialsInventory(beginning=rm_ending),
        parts=AllPartsInventory(
            x_prime=PartsInventory(
                part_type="X'",
                beginning=parts_ending.get("X'", 0.0),
                orders_received=parts_received.get("X'", 0.0),
            ),
            y_prime=PartsInventory(
                part_type="Y'",
                beginning=parts_ending.get("Y'", 0.0),
                orders_received=parts_received.get("Y'", 0.0),
            ),
            z_prime=PartsInventory(
                part_type="Z'",
                beginning=parts_ending.get("Z'", 0.0),
                orders_received=parts_received.get("Z'", 0.0),
            ),
        ),
        products=AllProductsInventory(
            x=ProductsInventory(
                product_type="X", beginning=products_ending.get("X", 0.0)
            ),
            y=ProductsInventory(
                product_type="Y", beginning=products_ending.get("Y", 0.0)
            ),
            z=ProductsInventory(
                product_type="Z", beginning=products_ending.get("Z", 0.0)
            ),
        ),
    )


def create_mock_workforce_costs(
    training: float = 0.0,
    hiring: float = 0.0,
    layoff: float = 0.0,
    termination: float = 0.0,
) -> WorkforceCostResult:
    return WorkforceCostResult(
        training_cost=training,
        hiring_cost=hiring,
        layoff_cost=layoff,
        termination_cost=termination,
        total_cost=training + hiring + layoff + termination,
        operators_hired=int(hiring / 300) if hiring else 0,
        operators_terminated=int(termination / 400) if termination else 0,
        operators_trained=int(training / 200) if training else 0,
        operators_laid_off=int(layoff / 200) if layoff else 0,
    )
