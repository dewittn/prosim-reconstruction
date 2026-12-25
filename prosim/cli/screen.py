from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from prosim.config.defaults import FIRST_HIREABLE_WORKER, WORKERS
from prosim.config.schema import get_default_config
from prosim.engine.scoring import efficiency_since_week_1, rank_companies
from prosim.engine.validation import ValidationResult
from prosim.io import list_saves, printed_report
from prosim.models.company import Company, GameState
from prosim.models.operators import Operator
from prosim.models.report import WeeklyReport

console = Console()


def show_problems(validation_result: ValidationResult) -> None:
    console.print("\n[red]Validation errors:[/red]")
    for error in validation_result.errors:
        console.print(f"  [red]- {error.field}: {error.message}[/red]")
        if error.suggestion:
            console.print(f"    [dim]{error.suggestion}[/dim]")


def show_company(company: Company) -> None:
    console.print()
    console.print(
        Panel.fit(
            f"[bold]{company.name}[/bold]\n"
            f"Week {company.current_week} | Total Costs: ${company.total_costs:,.2f}",
            title="Current State",
            border_style="blue",
        )
    )

    inv = company.inventory
    table = Table(title="Inventory Summary", box=None)
    table.add_column("Item")
    table.add_column("Quantity", justify="right")

    table.add_row("Raw Materials", f"{inv.raw_materials.ending:,.0f}")
    table.add_row("Parts X'", f"{inv.parts.x_prime.ending:,.0f}")
    table.add_row("Parts Y'", f"{inv.parts.y_prime.ending:,.0f}")
    table.add_row("Parts Z'", f"{inv.parts.z_prime.ending:,.0f}")
    table.add_row("Products X", f"{inv.products.x.ending:,.0f}")
    table.add_row("Products Y", f"{inv.products.y.ending:,.0f}")
    table.add_row("Products Z", f"{inv.products.z.ending:,.0f}")

    console.print(table)


def show_ranking(game_state: GameState) -> None:
    table = Table(title="Companies", box=None)
    table.add_column("Company")
    table.add_column("Efficiency since week 1", justify="right")
    for company in rank_companies(game_state.companies.values()):
        table.add_row(
            company.name or f"Company {company.company_id}",
            f"{efficiency_since_week_1(company):.1f}%",
        )
    console.print(table)


def write_printed(
    report: WeeklyReport, destination: str | Path, is_last: bool = False
) -> None:
    Path(destination).write_text(printed_report(report, is_last), encoding="utf-8")


def show_report(report: WeeklyReport, is_last: bool = False) -> None:
    console.print()
    console.print(
        Panel(
            printed_report(report, is_last),
            title=f"[bold]Week {report.week} Report[/bold]",
            border_style="green",
            padding=(0, 1),
        )
    )


def wait_for_enter() -> None:
    console.print()
    Prompt.ask("[dim]Press Enter to continue[/dim]", default="")


def show_saves() -> None:
    saves = list_saves()

    if not saves:
        console.print("[yellow]No saved games found.[/yellow]")
        return

    table = Table(title="Saved Games", box=None)
    table.add_column("Slot", justify="right")
    table.add_column("Name")
    table.add_column("Week", justify="right")
    table.add_column("Costs", justify="right")
    table.add_column("Updated")

    for save in saves:
        slot_str = str(save.save_slot) if save.save_slot > 0 else "Auto"
        table.add_row(
            slot_str,
            save.save_name,
            str(save.current_week),
            f"${save.total_costs:,.0f}",
            save.updated_at[:16].replace("T", " "),
        )

    console.print(table)


def show_help() -> None:
    rules = get_default_config()
    pace = {**rules.production.parts_rates, **rules.production.assembly_rates}
    wait = rules.logistics.lead_times
    console.print(
        Panel.fit(
            f"""[bold]PROSIM Help[/bold]

[bold cyan]Objective:[/bold cyan]
Manage a manufacturing company producing three products (X, Y, Z).
Companies are ranked by efficiency since week 1: the standard cost of the good
products they made, divided by what they spent.

[bold cyan]Production Flow:[/bold cyan]
Raw Materials -> Parts Dept (X', Y', Z') -> Assembly Dept (X, Y, Z)

[bold cyan]Machines:[/bold cyan]
- Parts Department: Machines 1-4
  - X': {pace["X'"]} parts/hour
  - Y': {pace["Y'"]} parts/hour
  - Z': {pace["Z'"]} parts/hour
- Assembly Department: Machines 5-9
  - X: {pace["X"]} units/hour, each from one X'
  - Y: {pace["Y"]} units/hour, each from one X' and one Y'
  - Z: {pace["Z"]} units/hour, each from one X', one Y' and one Z'

[bold cyan]Lead Times:[/bold cyan]
- Raw Materials (Regular), in weeks: {wait["raw_materials_regular"]}
- Raw Materials (Expedited), in weeks: {wait["raw_materials_expedited"]}
- Purchased Parts, in weeks: {wait["purchased_parts"]}

[bold cyan]Operators:[/bold cyan]
- An operator in training still works that week
- Scheduling a number from {FIRST_HIREABLE_WORKER} to {max(WORKERS)} hires that worker

[bold cyan]Shipping:[/bold cyan]
Products ship every {rules.simulation.shipping_frequency} weeks. Unfulfilled demand carries over with penalty.""",
            border_style="cyan",
        )
    )


def training_label(worker: Operator) -> str:
    return (
        "[green]Trained[/green]" if worker.is_trained else "[yellow]Untrained[/yellow]"
    )
