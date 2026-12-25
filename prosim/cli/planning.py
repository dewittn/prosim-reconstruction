import math

from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt

from prosim.cli.screen import console, show_problems, training_label
from prosim.config.schema import ProsimConfig, SimulationConfig
from prosim.engine.validation import describe_hours_problem, validate_decisions
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.operators import Workforce


def ask_for_plan(company: Company, config: ProsimConfig) -> Decisions | None:
    console.print()
    console.print(
        Panel.fit(
            f"[bold]Week {company.current_week} Decisions[/bold]",
            border_style="cyan",
        )
    )
    try:
        plan = _ask_plan(company, config)
        return plan if _is_submitted(plan, company, config) else None
    except (KeyboardInterrupt, EOFError):
        console.print("\n[yellow]Decisions cancelled.[/yellow]")
        return None


def _ask_plan(company: Company, config: ProsimConfig) -> Decisions:
    quality_budget = _ask_amount("Quality Planning Budget ($)")
    maintenance_budget = _ask_amount("Plant Maintenance Budget ($)")

    console.print("\n[bold]Raw Materials Orders:[/bold]")
    waits = config.logistics.lead_times
    rm_regular = _ask_amount(
        f"  Regular order ({waits['raw_materials_regular']}-week lead)"
    )
    rm_expedited = _ask_amount(
        f"  Expedited order ({waits['raw_materials_expedited']}-week lead)"
    )

    console.print(
        f"\n[bold]Purchased Parts Orders ({waits['purchased_parts']}-week lead):[/bold]"
    )
    part_orders = PartOrders(
        x_prime=_ask_amount("  X' parts"),
        y_prime=_ask_amount("  Y' parts"),
        z_prime=_ask_amount("  Z' parts"),
    )

    return Decisions(
        week=company.current_week,
        company_id=company.company_id,
        quality_budget=quality_budget,
        maintenance_budget=maintenance_budget,
        raw_materials_regular=rm_regular,
        raw_materials_expedited=rm_expedited,
        part_orders=part_orders,
        machine_decisions=_ask_machines(company, config.simulation),
    )


def _ask_machines(company: Company, limits: SimulationConfig) -> list[MachineDecision]:
    console.print("\n[bold]Machine Assignments:[/bold]")
    console.print("[dim]Parts Dept (1-4): produce X'=1, Y'=2, Z'=3[/dim]")
    console.print("[dim]Assembly Dept (5-9): produce X=1, Y=2, Z=3[/dim]")
    console.print(
        "[dim]Enter 0 hours to not schedule. A worker in training still works.[/dim]"
    )
    console.print()

    _show_available_workers(company.workforce)
    console.print()

    return [
        _ask_machine(machine_id, usual_worker, limits)
        for machine_id, usual_worker in company.usual_workers.items()
    ]


def _ask_machine(
    machine_id: int, usual_worker: int, limits: SimulationConfig
) -> MachineDecision:
    dept = "Parts" if machine_id <= 4 else "Assembly"
    console.print(f"  Machine {machine_id} ({dept})")

    worker = _ask_worker(usual_worker)
    hours, trains = _ask_hours(limits)
    part_type = 1
    if hours:
        part_type = IntPrompt.ask(
            "    Part type (1=X, 2=Y, 3=Z)",
            choices=["1", "2", "3"],
            default=1,
        )
    return MachineDecision(
        operator_id=worker,
        send_for_training=trains,
        part_type=part_type,
        scheduled_hours=hours,
    )


def _is_submitted(plan: Decisions, company: Company, config: ProsimConfig) -> bool:
    checked = validate_decisions(plan, company, config=config)

    if checked.warnings:
        console.print("\n[yellow]Warnings:[/yellow]")
        for warning in checked.warnings:
            console.print(f"  [yellow]- {warning.message}[/yellow]")
            if warning.suggestion:
                console.print(f"    [dim]{warning.suggestion}[/dim]")

    if not checked.valid:
        show_problems(checked)
        console.print("\n[red]Please correct errors and try again.[/red]")
        return False

    console.print()
    return Confirm.ask("Submit these decisions?", default=True)


def _ask_hours(limits: SimulationConfig) -> tuple[float, bool]:
    hours_range = f"{limits.min_scheduled_hours:g}-{limits.max_scheduled_hours:g}"
    while True:
        answer = Prompt.ask(
            f"    Hours (0 for off, {hours_range}; add t to train, as in 40t)",
            default="40",
        ).lower()
        trains = answer.endswith("t")
        try:
            hours = float(answer.removesuffix("t"))
        except ValueError:
            hours = math.nan
        problem = describe_hours_problem(hours, limits)
        if problem is None:
            return hours, trains
        console.print(f"    [red]{problem}[/red]")


def _ask_amount(question: str) -> float:
    while True:
        try:
            amount = float(Prompt.ask(question, default="0"))
        except ValueError:
            amount = math.nan
        if amount >= 0 and math.isfinite(amount):
            return amount
        console.print("    [red]Enter a number, 0 or more[/red]")


def _ask_worker(usual_worker: int) -> int:
    while True:
        answer = Prompt.ask("    Worker (0 for nobody)", default=str(usual_worker))
        if answer.isdecimal():
            return int(answer)
        console.print("    [red]Enter a worker's number, or 0 for nobody[/red]")


def _show_available_workers(workforce: Workforce) -> None:
    for number, worker in sorted(workforce.operators.items()):
        console.print(f"  {number:>2}  {worker.display_name} {training_label(worker)}")
    hireable = ", ".join(str(number) for number in workforce.hireable)
    console.print(f"  Can be hired: {hireable or 'nobody'}")
