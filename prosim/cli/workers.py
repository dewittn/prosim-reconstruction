from rich.panel import Panel
from rich.prompt import IntPrompt, Prompt
from rich.table import Table

from prosim.cli.screen import console, training_label, wait_for_enter
from prosim.models.company import Company
from prosim.models.operators import Department, Operator


def settings_menu(company: Company) -> Company | None:
    console.print()
    console.print(
        Panel.fit(
            "[bold]Settings[/bold]",
            border_style="magenta",
        )
    )

    console.print("\n[bold]Options:[/bold]")
    console.print("  [1] Rename workers")
    console.print("  [2] View all workers")
    console.print("  [b] Back to main menu")
    console.print()

    choice = Prompt.ask("Choice", choices=["1", "2", "b"], default="b")

    if choice == "1":
        return _rename_worker(company)
    elif choice == "2":
        _show_workers(company)
        return None
    else:
        return None


def _rename_worker(company: Company) -> Company | None:
    console.print()
    console.print("[bold]Current Workers:[/bold]")

    table = Table(box=None)
    table.add_column("ID", justify="right")
    table.add_column("Current Name")
    table.add_column("Status")
    table.add_column("Department")
    for worker_id, worker in sorted(company.workforce.operators.items()):
        table.add_row(*_worker_cells(worker_id, worker))

    console.print(table)
    console.print()

    try:
        return _ask_new_name(company)
    except (KeyboardInterrupt, EOFError):
        console.print("\n[yellow]Cancelled.[/yellow]")
        return None


def _ask_new_name(company: Company) -> Company | None:
    worker_id = IntPrompt.ask("Enter worker ID to rename (0 to cancel)", default=0)
    if worker_id == 0:
        return None
    if worker_id not in company.workforce.operators:
        console.print(f"[red]Worker {worker_id} not found.[/red]")
        return None

    worker = company.workforce.operators[worker_id]
    console.print(f"\nCurrent name: [cyan]{worker.display_name}[/cyan]")
    new_name = Prompt.ask(
        "Enter new name (leave empty to reset to default)", default=""
    )

    workforce = company.workforce.rename_operator(
        worker_id, new_name if new_name.strip() else None
    )
    shown_name = workforce.operators[worker_id].display_name
    console.print(f"[green]Worker {worker_id} renamed to: {shown_name}[/green]")
    return company.model_copy(update={"workforce": workforce})


def _show_workers(company: Company) -> None:
    console.print()
    console.print(Panel.fit("[bold]Workforce[/bold]", border_style="blue"))

    table = Table(title="All Workers")
    table.add_column("ID", justify="right")
    table.add_column("Name")
    table.add_column("Status")
    table.add_column("Department")
    table.add_column("Weeks Unscheduled", justify="right")
    for worker_id, worker in sorted(company.workforce.operators.items()):
        weeks_off = str(worker.consecutive_weeks_unscheduled)
        table.add_row(*_worker_cells(worker_id, worker), weeks_off)

    console.print(table)
    wait_for_enter()


def _worker_cells(worker_id: int, worker: Operator) -> tuple[str, str, str, str]:
    has_department = worker.department != Department.UNASSIGNED
    department = worker.department.value.title() if has_department else "-"
    return str(worker_id), worker.display_name, training_label(worker), department
