import sys
import uuid
from pathlib import Path

import click
from rich.panel import Panel

from prosim import __version__
from prosim.cli.play import play_game
from prosim.cli.screen import (
    console,
    show_problems,
    show_report,
    show_saves,
    write_printed,
)
from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.simulation import Simulation
from prosim.engine.validation import validate_decisions
from prosim.io import (
    LoadError,
    SaveError,
    load_autosave,
    load_game,
    load_game_from_path,
    parse_decs,
    save_game,
)
from prosim.models.company import Company, GameState
from prosim.models.decisions import Decisions


@click.group()
@click.version_option(version=__version__, prog_name="PROSIM")
def cli() -> None:
    """
    PROSIM - A Production Management Simulation

    A reconstruction of the 1968 PROSIM simulation game for educational use.
    """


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

    if slot:
        try:
            save_game(game_state, slot)
            console.print(f"[green]Game saved to slot {slot}[/green]")
        except SaveError as e:
            console.print(f"[red]Failed to save: {e}[/red]")

    play_game(game_state, slot)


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
            saved = load_game_from_path(Path(file))
            console.print(f"[green]Loaded game from {file}[/green]")
        elif from_autosave:
            saved = load_autosave()
            console.print("[green]Loaded from autosave[/green]")
        elif slot:
            saved = load_game(slot)
            console.print(f"[green]Loaded game from slot {slot}[/green]")
        else:
            show_saves()
            return

        game_state = saved.game_state
        company = game_state.companies[1]
        console.print(f"  Company: {company.name}")
        console.print(f"  Week: {game_state.current_week}")
        console.print()

        play_game(game_state, slot if slot else 0)

    except LoadError as e:
        console.print(f"[red]Error loading game: {e}[/red]")
        sys.exit(1)


@cli.command()
def saves() -> None:
    """List all saved games."""
    show_saves()


@cli.command()
@click.option(
    "--decs",
    "-d",
    type=click.Path(exists=True),
    required=True,
    help="DECS decision file",
)
@click.option("--state", "-s", type=click.Path(exists=True), help="Game file to load")
@click.option(
    "--slot",
    type=int,
    help="Save slot to use: loaded unless --state is given, saved afterwards",
)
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
    game_state, config = _game_to_process(state, slot)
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
        write_printed(result.weekly_report, output, is_last)
        console.print(f"[green]Report written to {output}[/green]")
    else:
        show_report(result.weekly_report, is_last)


def _game_to_process(
    state: str | None, slot: int | None
) -> tuple[GameState, ProsimConfig | None]:
    try:
        if state:
            saved = load_game_from_path(Path(state))
        elif slot:
            saved = load_game(slot)
        else:
            batch_id = str(uuid.uuid4())[:8]
            return GameState.create_single_player(batch_id, "Batch Company"), None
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
        show_problems(validation_result)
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
  - docs/history.md[/dim]""",
            title="About PROSIM",
            border_style="blue",
        )
    )


if __name__ == "__main__":
    cli()
