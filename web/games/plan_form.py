import math
from collections.abc import Mapping

from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.machines import CODES_BY_PRODUCT, Machine, product_for
from prosim.models.operators import Workforce
from web.games.problems import PlanProblem

AMOUNTS = {
    "quality_budget": "Quality budget",
    "maintenance_budget": "Maintenance budget",
    "raw_materials_regular": "Regular raw materials",
    "raw_materials_expedited": "Expedited raw materials",
    "part_orders_x": "X' parts",
    "part_orders_y": "Y' parts",
    "part_orders_z": "Z' parts",
}
KINDS = ("1", "2", "3")
LONGEST_WORKER_NUMBER = 2


def worker_choices(workforce: Workforce) -> dict[str, str]:
    on_payroll = {
        str(number): worker.display_name
        for number, worker in sorted(workforce.operators.items())
    }
    can_be_hired = {
        str(number): f"Operator {number} (new hire)" for number in workforce.hireable
    }
    return {"0": "Nobody", **on_payroll, **can_be_hired}


def starting_values(company: Company, last_plan: Decisions | None) -> dict[str, str]:
    workers = {
        f"m{machine}_operator": str(worker)
        for machine, worker in company.usual_workers.items()
    }
    if last_plan is None:
        return {**_first_plan(company), **workers}
    amounts = (
        last_plan.quality_budget,
        last_plan.maintenance_budget,
        last_plan.raw_materials_regular,
        last_plan.raw_materials_expedited,
        last_plan.part_orders.x_prime,
        last_plan.part_orders.y_prime,
        last_plan.part_orders.z_prime,
    )
    values = {
        field: _plain(amount) for field, amount in zip(AMOUNTS, amounts, strict=True)
    }
    for machine, row in enumerate(last_plan.machine_decisions, start=1):
        values[f"m{machine}_training"] = "1" if row.send_for_training else "0"
        values[f"m{machine}_part_type"] = str(row.part_type)
        values[f"m{machine}_hours"] = _plain(row.scheduled_hours)
    return {**values, **workers}


def values_from_work(
    work: Mapping[str, str], usual: Mapping[str, str]
) -> dict[str, str]:
    nobody_trains = {field: "0" for field in usual if field.endswith("_training")}
    return {**usual, **nobody_trains, **work}


def read_plan(form: Mapping[str, str], week: int, company: Company) -> Decisions:
    problems: list[str] = []
    amounts = {
        field: _amount(form.get(field, ""), label, problems)
        for field, label in AMOUNTS.items()
    }
    rows = [
        _machine_row(form, machine, problems) for machine in company.machines.machines
    ]
    if problems:
        raise PlanProblem(problems)
    return Decisions(
        week=week,
        company_id=company.company_id,
        quality_budget=amounts["quality_budget"],
        maintenance_budget=amounts["maintenance_budget"],
        raw_materials_regular=amounts["raw_materials_regular"],
        raw_materials_expedited=amounts["raw_materials_expedited"],
        part_orders=PartOrders(
            x_prime=amounts["part_orders_x"],
            y_prime=amounts["part_orders_y"],
            z_prime=amounts["part_orders_z"],
        ),
        machine_decisions=rows,
    )


def _first_plan(company: Company) -> dict[str, str]:
    values = dict.fromkeys(AMOUNTS, "0")
    values |= {"quality_budget": "500", "maintenance_budget": "500"}
    for machine in company.machines.machines.values():
        values[f"m{machine.machine_id}_part_type"] = _kind_set_up(machine)
        values[f"m{machine.machine_id}_hours"] = "40"
    return values


def _kind_set_up(machine: Machine) -> str:
    if machine.last_part_type is None:
        return KINDS[0]
    return str(CODES_BY_PRODUCT[product_for(machine.last_part_type)])


def _machine_row(
    form: Mapping[str, str], machine: int, problems: list[str]
) -> MachineDecision:
    def read(field: str) -> str:
        return form.get(f"m{machine}_{field}", "")

    worker, kind = read("operator"), read("part_type")
    is_number = worker.isdecimal() and len(worker) <= LONGEST_WORKER_NUMBER
    if not is_number:
        problems.append(f"Machine {machine}: pick a worker from the list")
    if kind not in KINDS:
        problems.append(f"Machine {machine}: pick what it makes from the list")
    return MachineDecision(
        operator_id=int(worker) if is_number else 0,
        send_for_training=read("training") == "1",
        part_type=int(kind) if kind in KINDS else 1,
        scheduled_hours=_amount(read("hours"), f"Machine {machine} hours", problems),
    )


def _amount(typed: str, label: str, problems: list[str]) -> float:
    try:
        amount = float(typed)
    except ValueError:
        amount = math.nan
    if math.isfinite(amount) and amount >= 0:
        return amount
    problems.append(f"{label}: enter a number, 0 or more")
    return 0.0


def _plain(amount: float) -> str:
    return str(int(amount)) if amount == int(amount) else str(amount)
