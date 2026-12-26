import math
from collections.abc import Mapping

from prosim.config.schema import get_default_config
from prosim.engine.validation import describe_hours_problem
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from web.games.problems import PlanProblem
from web.saying import say, to_say

AMOUNTS = {
    "quality_budget": to_say("Quality Planning"),
    "maintenance_budget": to_say("Plant Maintenance"),
    "raw_materials_regular": to_say("Raw Materials (Reg)"),
    "raw_materials_expedited": to_say("Raw Materials (Exp)"),
    "part_orders_x": to_say("Finished Part X'"),
    "part_orders_y": to_say("Finished Part Y'"),
    "part_orders_z": to_say("Finished Part Z'"),
}
KINDS = ("1", "2", "3")
LARGEST_AMOUNT = 1_000_000_000


def values_from_plan(plan: Decisions) -> dict[str, str]:
    amounts = (
        plan.quality_budget,
        plan.maintenance_budget,
        plan.raw_materials_regular,
        plan.raw_materials_expedited,
        plan.part_orders.x_prime,
        plan.part_orders.y_prime,
        plan.part_orders.z_prime,
    )
    values = {
        field: _plain(amount) for field, amount in zip(AMOUNTS, amounts, strict=True)
    }
    for machine, row in enumerate(plan.machine_decisions, start=1):
        values[f"m{machine}_operator"] = str(row.operator_id)
        values[f"m{machine}_training"] = "1" if row.send_for_training else "0"
        values[f"m{machine}_part_type"] = str(row.part_type)
        values[f"m{machine}_hours"] = _plain(row.scheduled_hours)
    return values


def values_from_work(
    work: Mapping[str, str], usual: Mapping[str, str]
) -> dict[str, str]:
    nobody_trains = {field: "0" for field in usual if field.endswith("_training")}
    return {**usual, **nobody_trains, **work}


def find_mistakes(
    form: Mapping[str, str], week: int, company: Company
) -> dict[str, str]:
    try:
        read_plan(form, week, company)
    except PlanProblem as problem:
        return problem.mistakes
    return {}


def read_plan(form: Mapping[str, str], week: int, company: Company) -> Decisions:
    mistakes: dict[str, str] = {}
    amounts = {field: _read_amount(form, field, mistakes) for field in AMOUNTS}
    rows = [
        _read_machine(form, machine, mistakes) for machine in company.machines.machines
    ]
    if mistakes:
        raise PlanProblem(mistakes)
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


def _read_machine(
    form: Mapping[str, str], machine: int, mistakes: dict[str, str]
) -> MachineDecision:
    kind = form.get(f"m{machine}_part_type", "")
    if kind not in KINDS:
        mistakes[f"m{machine}_part_type"] = say("Pick one from the list")
    return MachineDecision(
        operator_id=_read_worker(form, f"m{machine}_operator", mistakes),
        send_for_training=form.get(f"m{machine}_training") == "1",
        part_type=int(kind) if kind in KINDS else 1,
        scheduled_hours=_read_hours(form, f"m{machine}_hours", mistakes),
    )


def _read_worker(form: Mapping[str, str], field: str, mistakes: dict[str, str]) -> int:
    typed = form.get(field, "").strip()
    try:
        if typed.isdecimal():
            return int(typed)
    except ValueError:
        pass
    mistakes[field] = say("Enter a whole number, or 0 for nobody")
    return 0


def _read_hours(form: Mapping[str, str], field: str, mistakes: dict[str, str]) -> float:
    limits = get_default_config().simulation
    hours = _number(form.get(field, ""))
    if hours is not None and describe_hours_problem(hours, limits) is None:
        return hours
    least, most = limits.min_scheduled_hours, limits.max_scheduled_hours
    mistakes[field] = say(
        "Enter 0, or {least} to {most}", least=f"{least:g}", most=f"{most:g}"
    )
    return 0.0


def _read_amount(
    form: Mapping[str, str], field: str, mistakes: dict[str, str]
) -> float:
    amount = _number(form.get(field, ""))
    if amount is None:
        mistakes[field] = say("Enter a number, 0 or more, like 10000")
    elif amount > LARGEST_AMOUNT:
        mistakes[field] = say("Enter {most} or less", most=LARGEST_AMOUNT)
    else:
        return amount
    return 0.0


def _number(typed: str) -> float | None:
    try:
        number = float(typed)
    except ValueError:
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _plain(amount: float) -> str:
    return str(int(amount)) if amount == int(amount) else str(amount)
