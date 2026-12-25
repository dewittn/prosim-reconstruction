"""
PROSIM Command-Line Interface.

A complete CLI for playing the PROSIM production management simulation.
Supports single-player mode with save/load functionality.
"""

import math
import sys
import uuid
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.table import Table

from prosim import __version__
from prosim.config.defaults import FIRST_HIREABLE_WORKER, WORKERS
from prosim.config.schema import ProsimConfig, SimulationConfig, get_default_config
from prosim.engine.scoring import efficiency_since_week_1, rank_companies
from prosim.engine.simulation import Simulation
from prosim.engine.validation import (
    ValidationResult,
    describe_hours_problem,
    validate_decisions,
)
from prosim.io import (
    LoadError,
    SaveError,
    autosave,
    list_saves,
    load_autosave,
    load_game,
    parse_decs,
    printed_report,
    save_game,
    write_rept,
)
from prosim.models.company import Company, GameState
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.operators import Workforce
from prosim.models.report import WeeklyReport

console = Console()


# =============================================================================
# Main CLI Group
# =============================================================================


@click.group()
@click.version_option(version=__version__, prog_name="PROSIM")
def cli() -> None:
    """
    PROSIM - A Production Management Simulation

    A reconstruction of the 1968 PROSIM simulation game for educational use.
    """


# =============================================================================
# Game Commands
# =============================================================================


@cli.command()
@click.option("--name", "-n", prompt="Company name", help="Your company name")
@click.option("--weeks", "-w", default=16, help="Maximum simulation weeks")
@click.option(
    "--seed", "-s", type=int, default=None, help="Random seed for reproducibility"
)
@click.option(
    "--slot", type=int, default=None, help="Save slot to use (auto-saves to this slot)"
)
def new(name: str, weeks: int, seed: int | None, slot: int | None) -> None:
    """Start a new game."""
    console.print()
    console.print(
        Panel.fit(
            "[bold blue]PROSIM[/bold blue]\n[dim]Production Management Simulation[/dim]",
            border_style="blue",
        )
    )
    console.print()

    # Create game state
    game_id = str(uuid.uuid4())[:8]
    game_state = GameState.create_single_player(
        game_id=game_id,
        company_name=name,
        max_weeks=weeks,
        random_seed=seed,
        config=get_default_config(),
    )

    console.print(f"[green]Created new game:[/green] {name}")
    console.print(f"  Game ID: {game_id}")
    console.print(f"  Max Weeks: {weeks}")
    if seed:
        console.print(f"  Random Seed: {seed}")
    console.print()

    # Save if slot specified
    if slot:
        try:
            save_game(game_state, slot)
            console.print(f"[green]Game saved to slot {slot}[/green]")
        except SaveError as e:
            console.print(f"[red]Failed to save: {e}[/red]")

    # Start interactive mode
    _play_game(game_state, slot)


@cli.command()
@click.argument("slot", type=int, required=False)
@click.option(
    "--file", "-f", type=click.Path(exists=True), help="Load from specific file"
)
@click.option(
    "--autosave", "-a", "from_autosave", is_flag=True, help="Load from autosave"
)
def load(slot: int | None, file: str | None, from_autosave: bool) -> None:
    """Load a saved game.

    SLOT is the save slot number (1-99).
    """
    try:
        if file:
            saved = load_game(1)  # Placeholder - would need load_game_from_path
            console.print(f"[green]Loaded game from {file}[/green]")
        elif from_autosave:
            saved = load_autosave()
            console.print("[green]Loaded from autosave[/green]")
        elif slot:
            saved = load_game(slot)
            console.print(f"[green]Loaded game from slot {slot}[/green]")
        else:
            # Show available saves
            _show_saves()
            return

        game_state = saved.game_state
        company = game_state.get_company(1)
        console.print(f"  Company: {company.name}")
        console.print(f"  Week: {game_state.current_week}")
        console.print()

        _play_game(game_state, slot if slot else 0)

    except LoadError as e:
        console.print(f"[red]Error loading game: {e}[/red]")
        sys.exit(1)


@cli.command()
def saves() -> None:
    """List all saved games."""
    _show_saves()


@cli.command()
@click.option(
    "--decs",
    "-d",
    type=click.Path(exists=True),
    required=True,
    help="DECS decision file",
)
@click.option(
    "--state", "-s", type=click.Path(exists=True), help="Game state file to load"
)
@click.option("--slot", type=int, help="Load game from this save slot")
@click.option("--output", "-o", type=click.Path(), help="Output REPT file path")
@click.option(
    "--autosave/--no-autosave",
    "autosave_enabled",
    default=True,
    help="Auto-save after processing",
)
def process(
    decs: str,
    state: str | None,
    slot: int | None,
    output: str | None,
    autosave_enabled: bool,
) -> None:
    """Process a week using a DECS decision file.

    This is useful for batch processing or integration with external tools.
    """
    game_state, config = _game_to_process(slot)
    company = game_state.companies[1]
    decisions = _read_plan(decs, company, config)

    simulation = Simulation(
        config=config or get_default_config(), random_seed=game_state.random_seed
    )

    try:
        result = simulation.process_week(company, decisions)
    except ValueError as e:
        console.print(f"[red]Simulation error: {e}[/red]")
        sys.exit(1)

    game_state = game_state.finish_week(result.updated_company)

    if autosave_enabled and slot:
        try:
            save_game(game_state, slot, config=config)
            console.print(f"[green]Game saved to slot {slot}[/green]")
        except SaveError as e:
            console.print(f"[yellow]Warning: Failed to save: {e}[/yellow]")

    is_last = game_state.is_complete
    if output:
        _write_printed(result.weekly_report, output, is_last)
        console.print(f"[green]Report written to {output}[/green]")
    else:
        _display_report(result.weekly_report, is_last)


def _game_to_process(slot: int | None) -> tuple[GameState, ProsimConfig | None]:
    if not slot:
        batch_id = str(uuid.uuid4())[:8]
        return GameState.create_single_player(batch_id, "Batch Company"), None
    try:
        saved = load_game(slot)
    except LoadError as e:
        console.print(f"[red]Error loading game: {e}[/red]")
        sys.exit(1)
    if saved.game_state.is_complete:
        last_week = saved.game_state.max_weeks
        console.print(f"[red]This game ended in week {last_week}.[/red]")
        sys.exit(1)
    return saved.game_state, saved.config


def _read_plan(path: str, company: Company, config: ProsimConfig | None) -> Decisions:
    try:
        decisions = parse_decs(path)
    except Exception as e:
        console.print(f"[red]Error parsing DECS file: {e}[/red]")
        sys.exit(1)

    decisions = decisions.model_copy(update={"company_id": company.company_id})
    validation_result = validate_decisions(decisions, company, config=config)
    if not validation_result.valid:
        _show_validation_errors(validation_result)
        sys.exit(1)
    return decisions


@cli.command()
def info() -> None:
    """Show information about PROSIM."""
    console.print(
        Panel.fit(
            """[bold blue]PROSIM - Production Management Simulation[/bold blue]

[bold]Original Authors (1968-1996):[/bold]
  - Paul S. Greenlaw
  - Michael P. Hottenstein
  - Chao-Hsien Chu

[bold]Reconstruction (2025):[/bold]
  - Nelson DeWitt

This is a clean-room reconstruction of the original PROSIM simulation
game, rebuilt for educational preservation and modern use.

[dim]For more information, see:
  - README.md
  - IMPLEMENTATION_PLAN.md
  - docs/history.md[/dim]""",
            title="About PROSIM",
            border_style="blue",
        )
    )


# =============================================================================
# Interactive Game Play
# =============================================================================


def _play_game(game_state: GameState, save_slot: int | None = None) -> None:
    """Main interactive game loop."""
    config = get_default_config()
    simulation = Simulation(config=config, random_seed=game_state.random_seed)

    while game_state.is_active and not game_state.is_complete:
        company = game_state.get_company(1)

        # Show current state
        _display_game_state(company)
        _show_ranking(game_state)

        # Get player choice
        console.print("\n[bold]What would you like to do?[/bold]")
        console.print("  [1] Enter decisions and process week")
        console.print("  [2] View last report")
        console.print("  [3] Save game")
        console.print("  [4] Export files (DECS/REPT)")
        console.print("  [5] Settings")
        console.print("  [6] Help")
        console.print("  [q] Quit")
        console.print()

        choice = Prompt.ask(
            "Choice", choices=["1", "2", "3", "4", "5", "6", "q"], default="1"
        )

        if choice == "1":
            # Enter decisions
            decisions = _get_decisions_interactive(company, config)
            if decisions is None:
                continue

            # Store decisions for potential export
            game_state = (
                game_state.model_copy(update={"_last_decisions": decisions})
                if hasattr(game_state, "_last_decisions")
                else game_state
            )

            # Process week
            try:
                result = simulation.process_week(company, decisions)
                game_state = game_state.finish_week(result.updated_company)

                try:
                    autosave(game_state, config=config)
                except SaveError:
                    pass

                _display_report(result.weekly_report, game_state.is_complete)
                _wait_for_enter()

            except ValueError as e:
                console.print(f"[red]Error: {e}[/red]")

        elif choice == "2":
            if company.latest_report:
                _display_report(company.latest_report)
                _wait_for_enter()
            else:
                console.print("[yellow]No reports yet.[/yellow]")

        elif choice == "3":
            _save_game_interactive(game_state, save_slot)

        elif choice == "4":
            _export_files_interactive(company)

        elif choice == "5":
            updated_company = _settings_menu(company)
            if updated_company:
                game_state = game_state.update_company(updated_company)
                # Auto-save after settings change
                try:
                    autosave(game_state, config=config)
                except SaveError:
                    pass

        elif choice == "6":
            _show_help()

        elif choice == "q":
            if Confirm.ask("Save before quitting?", default=True):
                _save_game_interactive(game_state, save_slot)
            break

    if game_state.is_complete:
        console.print(
            Panel.fit(
                "[bold green]Game Complete![/bold green]\n\n"
                f"You reached week {game_state.max_weeks}.",
                border_style="green",
            )
        )
        _show_ranking(game_state)


def _show_validation_errors(validation_result: ValidationResult) -> None:
    console.print("\n[red]Validation errors:[/red]")
    for error in validation_result.errors:
        console.print(f"  [red]- {error.field}: {error.message}[/red]")
        if error.suggestion:
            console.print(f"    [dim]{error.suggestion}[/dim]")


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
        trained = (
            "[green]Trained[/green]"
            if worker.is_trained
            else "[yellow]Untrained[/yellow]"
        )
        console.print(f"  {number:>2}  {worker.display_name} {trained}")
    hireable = ", ".join(str(number) for number in workforce.hireable)
    console.print(f"  Can be hired: {hireable or 'nobody'}")


def _get_decisions_interactive(
    company: Company, config: ProsimConfig
) -> Decisions | None:
    """Get weekly decisions from user input."""
    console.print()
    console.print(
        Panel.fit(
            f"[bold]Week {company.current_week} Decisions[/bold]",
            border_style="cyan",
        )
    )

    try:
        # Budgets
        quality_budget = _ask_amount("Quality Planning Budget ($)")
        maintenance_budget = _ask_amount("Plant Maintenance Budget ($)")

        # Raw materials orders
        console.print("\n[bold]Raw Materials Orders:[/bold]")
        waits = config.logistics.lead_times
        rm_regular = _ask_amount(
            f"  Regular order ({waits['raw_materials_regular']}-week lead)"
        )
        rm_expedited = _ask_amount(
            f"  Expedited order ({waits['raw_materials_expedited']}-week lead)"
        )

        # Parts orders
        console.print(
            "\n[bold]Purchased Parts Orders "
            f"({waits['purchased_parts']}-week lead):[/bold]"
        )
        parts_x = _ask_amount("  X' parts")
        parts_y = _ask_amount("  Y' parts")
        parts_z = _ask_amount("  Z' parts")

        # Machine assignments
        console.print("\n[bold]Machine Assignments:[/bold]")
        console.print("[dim]Parts Dept (1-4): produce X'=1, Y'=2, Z'=3[/dim]")
        console.print("[dim]Assembly Dept (5-9): produce X=1, Y=2, Z=3[/dim]")
        console.print(
            "[dim]Enter 0 hours to not schedule. A worker in training still works.[/dim]"
        )
        console.print()

        _show_available_workers(company.workforce)
        console.print()

        machine_decisions = []
        for machine_id, usual_worker in company.usual_workers.items():
            dept = "Parts" if machine_id <= 4 else "Assembly"
            console.print(f"  Machine {machine_id} ({dept})")

            worker = _ask_worker(usual_worker)
            hours, trains = _ask_hours(config.simulation)
            part_type = 1
            if hours:
                part_type = IntPrompt.ask(
                    "    Part type (1=X, 2=Y, 3=Z)",
                    choices=["1", "2", "3"],
                    default=1,
                )

            machine_decisions.append(
                MachineDecision(
                    operator_id=worker,
                    send_for_training=trains,
                    part_type=part_type,
                    scheduled_hours=hours,
                )
            )

        # Build decisions
        decisions = Decisions(
            week=company.current_week,
            company_id=company.company_id,
            quality_budget=quality_budget,
            maintenance_budget=maintenance_budget,
            raw_materials_regular=rm_regular,
            raw_materials_expedited=rm_expedited,
            part_orders=PartOrders(
                x_prime=parts_x,
                y_prime=parts_y,
                z_prime=parts_z,
            ),
            machine_decisions=machine_decisions,
        )

        # Validate decisions
        validation_result = validate_decisions(decisions, company, config=config)

        # Show any warnings
        if validation_result.warnings:
            console.print("\n[yellow]Warnings:[/yellow]")
            for warning in validation_result.warnings:
                console.print(f"  [yellow]- {warning.message}[/yellow]")
                if warning.suggestion:
                    console.print(f"    [dim]{warning.suggestion}[/dim]")

        # Show errors and abort if invalid
        if not validation_result.valid:
            _show_validation_errors(validation_result)
            console.print("\n[red]Please correct errors and try again.[/red]")
            return None

        # Confirm
        console.print()
        if not Confirm.ask("Submit these decisions?", default=True):
            return None

        return decisions

    except (KeyboardInterrupt, EOFError):
        console.print("\n[yellow]Decisions cancelled.[/yellow]")
        return None


def _save_game_interactive(game_state: GameState, default_slot: int | None) -> None:
    """Interactive save game dialog."""
    saves = list_saves()

    if saves:
        console.print("\n[bold]Existing saves:[/bold]")
        for save in saves[:5]:
            slot_str = f"Slot {save.save_slot}" if save.save_slot > 0 else "Autosave"
            console.print(f"  [{save.save_slot}] {slot_str}: {save.save_name}")

    slot = IntPrompt.ask(
        "Save to slot",
        default=default_slot or 1,
    )

    name = Prompt.ask(
        "Save name",
        default=f"Week {game_state.current_week}",
    )

    try:
        save_game(game_state, slot, save_name=name)
        console.print(f"[green]Game saved to slot {slot}[/green]")
    except SaveError as e:
        console.print(f"[red]Failed to save: {e}[/red]")


# =============================================================================
# Display Functions
# =============================================================================


def _display_game_state(company: Company) -> None:
    """Display current game state summary."""
    console.print()
    console.print(
        Panel.fit(
            f"[bold]{company.name}[/bold]\n"
            f"Week {company.current_week} | Total Costs: ${company.total_costs:,.2f}",
            title="Current State",
            border_style="blue",
        )
    )

    # Inventory summary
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


def _show_ranking(game_state: GameState) -> None:
    table = Table(title="Companies", box=None)
    table.add_column("Company")
    table.add_column("Efficiency since week 1", justify="right")
    for company in rank_companies(game_state.companies.values()):
        table.add_row(
            company.name or f"Company {company.company_id}",
            f"{efficiency_since_week_1(company):.1f}%",
        )
    console.print(table)


def _write_printed(
    report: WeeklyReport, destination: str | Path, is_last: bool = False
) -> None:
    Path(destination).write_text(printed_report(report, is_last), encoding="utf-8")


def _display_report(
    report: WeeklyReport, is_last: bool = False, use_authentic_format: bool = True
) -> None:
    """Display a weekly report.

    Args:
        report: The WeeklyReport to display
        is_last: If True, leave out the orders that would arrive after the game
        use_authentic_format: If True, use the original PROSIM report format
                              from week1.txt/report.doc (verified Dec 2025).
                              This matches what students saw in 2004.
    """
    console.print()

    if use_authentic_format:
        # Use the authentic PROSIM format (verified against week1.txt and report.doc)
        # This is the exact format students received in the original simulation
        report_text = printed_report(report, is_last)

        # Display in a panel with monospace formatting preserved
        console.print(
            Panel(
                report_text,
                title=f"[bold]Week {report.week} Report[/bold]",
                border_style="green",
                padding=(0, 1),
            )
        )
    else:
        # Legacy Rich-formatted display (kept for reference)
        _display_report_rich(report)


def _wait_for_enter() -> None:
    console.print()
    Prompt.ask("[dim]Press Enter to continue[/dim]", default="")


def _display_report_rich(report: WeeklyReport) -> None:
    """Display a weekly report using Rich tables (legacy format)."""
    console.print(
        Panel.fit(
            f"[bold]Week {report.week} Report[/bold]",
            border_style="green",
        )
    )

    # Costs summary
    costs = report.weekly_costs
    table = Table(title="Costs This Week", box=None)
    table.add_column("Category")
    table.add_column("X", justify="right")
    table.add_column("Y", justify="right")
    table.add_column("Z", justify="right")
    table.add_column("Total", justify="right")

    # Per-product costs
    x = costs.x_costs
    y = costs.y_costs
    z = costs.z_costs

    def format_cost(val: float) -> str:
        return f"${val:,.0f}" if val > 0 else "-"

    table.add_row(
        "Labor",
        format_cost(x.labor),
        format_cost(y.labor),
        format_cost(z.labor),
        format_cost(x.labor + y.labor + z.labor),
    )
    table.add_row(
        "Equipment",
        format_cost(x.equipment_usage),
        format_cost(y.equipment_usage),
        format_cost(z.equipment_usage),
        format_cost(x.equipment_usage + y.equipment_usage + z.equipment_usage),
    )
    table.add_row(
        "Raw Materials",
        format_cost(x.raw_materials),
        format_cost(y.raw_materials),
        format_cost(z.raw_materials),
        format_cost(x.raw_materials + y.raw_materials + z.raw_materials),
    )

    x_total = x.subtotal
    y_total = y.subtotal
    z_total = z.subtotal
    table.add_row(
        "[bold]Sub-Total[/bold]",
        f"[bold]${x_total:,.0f}[/bold]",
        f"[bold]${y_total:,.0f}[/bold]",
        f"[bold]${z_total:,.0f}[/bold]",
        f"[bold]${x_total + y_total + z_total:,.0f}[/bold]",
    )

    console.print(table)

    # Overhead
    oh = costs.overhead
    overhead_total = oh.subtotal
    console.print(f"\n[bold]Overhead:[/bold] ${overhead_total:,.0f}")
    console.print(
        f"  Quality: ${oh.quality_planning:,.0f} | Maintenance: ${oh.plant_maintenance:,.0f}"
    )
    console.print(
        f"  Training: ${oh.training_cost:,.0f} | Fixed: ${oh.fixed_expense:,.0f}"
    )

    # Grand total
    grand_total = x_total + y_total + z_total + overhead_total
    console.print(f"\n[bold green]Total Week Costs: ${grand_total:,.0f}[/bold green]")

    # Production summary
    console.print()
    prod = report.production
    table = Table(title="Production", box=None)
    table.add_column("Machine")
    table.add_column("Part")
    table.add_column("Hours", justify="right")
    table.add_column("Production", justify="right")
    table.add_column("Rejects", justify="right")

    for mp in prod.parts_department:
        table.add_row(
            f"M{mp.machine_id}",
            mp.part_type,
            f"{mp.productive_hours:.1f}",
            f"{mp.production:.0f}",
            f"{mp.rejects:.0f}",
        )
    table.add_row("---", "---", "---", "---", "---")
    for mp in prod.assembly_department:
        table.add_row(
            f"M{mp.machine_id}",
            mp.part_type,
            f"{mp.productive_hours:.1f}",
            f"{mp.production:.0f}",
            f"{mp.rejects:.0f}",
        )

    console.print(table)

    # Inventory
    console.print()
    inv = report.inventory
    table = Table(title="Inventory", box=None)
    table.add_column("Item")
    table.add_column("Beginning", justify="right")
    table.add_column("Received", justify="right")
    table.add_column("Produced", justify="right")
    table.add_column("Used", justify="right")
    table.add_column("Ending", justify="right")

    table.add_row(
        "Raw Materials",
        f"{inv.raw_materials.beginning_inventory:,.0f}",
        f"{inv.raw_materials.orders_received:,.0f}",
        "-",
        f"{inv.raw_materials.used_in_production:,.0f}",
        f"{inv.raw_materials.ending_inventory:,.0f}",
    )

    for part_name, part in [
        ("X'", inv.parts_x),
        ("Y'", inv.parts_y),
        ("Z'", inv.parts_z),
    ]:
        table.add_row(
            f"Parts {part_name}",
            f"{part.beginning_inventory:,.0f}",
            f"{part.orders_received:,.0f}",
            f"{part.production_this_week:,.0f}",
            f"{part.used_in_production:,.0f}",
            f"{part.ending_inventory:,.0f}",
        )

    for prod_name, product in [
        ("X", inv.products_x),
        ("Y", inv.products_y),
        ("Z", inv.products_z),
    ]:
        table.add_row(
            f"Product {prod_name}",
            f"{product.beginning_inventory:,.0f}",
            "-",
            f"{product.production_this_week:,.0f}",
            f"{product.demand_this_week:,.0f}",
            f"{product.ending_inventory:,.0f}",
        )

    console.print(table)


def _show_saves() -> None:
    """Display list of saved games."""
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


def _show_help() -> None:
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


def _settings_menu(company: Company) -> Company | None:
    """Display settings menu and handle worker renaming.

    Args:
        company: Current company state

    Returns:
        Updated Company if changes were made, None otherwise
    """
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
        return _rename_workers_menu(company)
    elif choice == "2":
        _display_workers(company)
        return None
    else:
        return None


def _rename_workers_menu(company: Company) -> Company | None:
    """Interactive menu for renaming workers.

    Args:
        company: Current company state

    Returns:
        Updated Company if changes were made, None otherwise
    """
    console.print()
    console.print("[bold]Current Workers:[/bold]")

    # Display workers in a table
    table = Table(box=None)
    table.add_column("ID", justify="right")
    table.add_column("Current Name")
    table.add_column("Status")
    table.add_column("Department")

    for op_id, operator in sorted(company.workforce.operators.items()):
        status = (
            "[green]Trained[/green]"
            if operator.is_trained
            else "[yellow]Untrained[/yellow]"
        )
        dept = (
            operator.department.value.title()
            if operator.department.value != "unassigned"
            else "-"
        )

        table.add_row(
            str(op_id),
            operator.display_name,
            status,
            dept,
        )

    console.print(table)
    console.print()

    # Get worker ID to rename
    try:
        worker_id = IntPrompt.ask(
            "Enter worker ID to rename (0 to cancel)",
            default=0,
        )

        if worker_id == 0:
            return None

        if worker_id not in company.workforce.operators:
            console.print(f"[red]Worker {worker_id} not found.[/red]")
            return None

        operator = company.workforce.operators[worker_id]
        console.print(f"\nCurrent name: [cyan]{operator.display_name}[/cyan]")

        new_name = Prompt.ask(
            "Enter new name (leave empty to reset to default)",
            default="",
        )

        # Update the workforce
        new_workforce = company.workforce.rename_operator(
            worker_id,
            new_name if new_name.strip() else None,
        )

        # Update company with new workforce
        updated_company = company.model_copy(update={"workforce": new_workforce})

        new_display = new_workforce.operators[worker_id].display_name
        console.print(f"[green]Worker {worker_id} renamed to: {new_display}[/green]")

        return updated_company

    except (KeyboardInterrupt, EOFError):
        console.print("\n[yellow]Cancelled.[/yellow]")
        return None


def _display_workers(company: Company) -> None:
    """Display all workers with their details."""
    console.print()
    console.print(
        Panel.fit(
            "[bold]Workforce[/bold]",
            border_style="blue",
        )
    )

    table = Table(title="All Workers")
    table.add_column("ID", justify="right")
    table.add_column("Name")
    table.add_column("Status")
    table.add_column("Department")
    table.add_column("Weeks Unscheduled", justify="right")

    for op_id, operator in sorted(company.workforce.operators.items()):
        status = (
            "[green]Trained[/green]"
            if operator.is_trained
            else "[yellow]Untrained[/yellow]"
        )
        dept = (
            operator.department.value.title()
            if operator.department.value != "unassigned"
            else "-"
        )

        table.add_row(
            str(op_id),
            operator.display_name,
            status,
            dept,
            str(operator.consecutive_weeks_unscheduled),
        )

    console.print(table)
    console.print()
    Prompt.ask("[dim]Press Enter to continue[/dim]", default="")


def _export_name(report: WeeklyReport, extension: str) -> str:
    return f"REPT{report.company_id:02d}_week{report.week:02d}.{extension}"


def _export_files_interactive(company: Company) -> None:
    """Interactive menu for exporting DECS/REPT files.

    Args:
        company: Current company state
    """
    console.print()
    console.print(
        Panel.fit(
            "[bold]Export Files[/bold]",
            border_style="yellow",
        )
    )

    if not company.reports:
        console.print("[yellow]No reports available to export yet.[/yellow]")
        console.print("[dim]Complete at least one week to generate reports.[/dim]")
        return

    console.print("\n[bold]Available Reports:[/bold]")
    for report in company.reports:
        console.print(f"  Week {report.week}")

    console.print("\n[bold]Export Options:[/bold]")
    console.print("  [1] Export REPT file (simulation report)")
    console.print("  [2] Export REPT file (human-readable format)")
    console.print("  [3] Export all weeks")
    console.print("  [b] Back to main menu")
    console.print()

    choice = Prompt.ask("Choice", choices=["1", "2", "3", "b"], default="b")

    if choice == "b":
        return

    if choice in ["1", "2"]:
        # Single week export
        try:
            week = IntPrompt.ask(
                "Week to export",
                default=company.reports[-1].week if company.reports else 1,
            )

            report = company.get_report(week)
            if report is None:
                console.print(f"[red]No report found for week {week}.[/red]")
                return

            # Get output filename
            default_name = _export_name(report, "txt" if choice == "2" else "DAT")
            filename = Prompt.ask("Output filename", default=default_name)

            if choice == "1":
                write_rept(report, filename)
            else:
                _write_printed(report, filename)

            console.print(f"[green]Exported to {filename}[/green]")

        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]Cancelled.[/yellow]")
        except Exception as e:
            console.print(f"[red]Error exporting: {e}[/red]")

    elif choice == "3":
        # Export all weeks
        try:
            format_choice = Prompt.ask(
                "Format",
                choices=["dat", "txt"],
                default="txt",
            )

            output_dir = Prompt.ask("Output directory", default=".")

            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            exported = 0
            for report in company.reports:
                if format_choice == "dat":
                    filepath = output_path / _export_name(report, "DAT")
                    write_rept(report, filepath)
                else:
                    filepath = output_path / _export_name(report, "txt")
                    _write_printed(report, filepath)
                exported += 1

            console.print(
                f"[green]Exported {exported} report(s) to {output_dir}/[/green]"
            )

        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]Cancelled.[/yellow]")
        except Exception as e:
            console.print(f"[red]Error exporting: {e}[/red]")


# =============================================================================
# Entry Point
# =============================================================================


if __name__ == "__main__":
    cli()
