from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt

from prosim.cli.export import export_files
from prosim.cli.planning import ask_for_plan
from prosim.cli.screen import (
    console,
    show_company,
    show_help,
    show_ranking,
    show_report,
    wait_for_enter,
)
from prosim.cli.workers import settings_menu
from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.simulation import Simulation
from prosim.io import SaveError, autosave, list_saves, save_game
from prosim.models.company import Company, GameState


def play_game(game_state: GameState, save_slot: int | None = None) -> None:
    config = get_default_config()
    simulation = Simulation(config=config, random_seed=game_state.random_seed)

    while game_state.is_active and not game_state.is_complete:
        company = game_state.companies[1]
        show_company(company)
        show_ranking(game_state)
        choice = _ask_what_next()

        if choice == "1":
            game_state = _play_week(game_state, simulation, config)
        elif choice == "2":
            _show_last_report(company)
        elif choice == "3":
            _save_to_slot(game_state, save_slot)
        elif choice == "4":
            export_files(company)
        elif choice == "5":
            updated_company = settings_menu(company)
            if updated_company:
                game_state = game_state.update_company(updated_company)
                _try_autosave(game_state, config)
        elif choice == "6":
            show_help()
        elif choice == "q":
            if Confirm.ask("Save before quitting?", default=True):
                _save_to_slot(game_state, save_slot)
            break

    if game_state.is_complete:
        console.print(
            Panel.fit(
                "[bold green]Game Complete![/bold green]\n\n"
                f"You reached week {game_state.max_weeks}.",
                border_style="green",
            )
        )
        show_ranking(game_state)


def _ask_what_next() -> str:
    console.print("\n[bold]What would you like to do?[/bold]")
    console.print("  [1] Enter decisions and process week")
    console.print("  [2] View last report")
    console.print("  [3] Save game")
    console.print("  [4] Export files (DECS/REPT)")
    console.print("  [5] Settings")
    console.print("  [6] Help")
    console.print("  [q] Quit")
    console.print()

    return Prompt.ask(
        "Choice", choices=["1", "2", "3", "4", "5", "6", "q"], default="1"
    )


def _play_week(
    game_state: GameState, simulation: Simulation, config: ProsimConfig
) -> GameState:
    company = game_state.companies[1]
    plan = ask_for_plan(company, config)
    if plan is None:
        return game_state

    try:
        result = simulation.process_week(company, plan)
        played = game_state.finish_week(result.updated_company)
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        return game_state

    _try_autosave(played, config)
    show_report(result.weekly_report, played.is_complete)
    wait_for_enter()
    return played


def _try_autosave(game_state: GameState, config: ProsimConfig) -> None:
    try:
        autosave(game_state, config=config)
    except SaveError:
        pass


def _show_last_report(company: Company) -> None:
    if company.latest_report:
        show_report(company.latest_report)
        wait_for_enter()
    else:
        console.print("[yellow]No reports yet.[/yellow]")


def _save_to_slot(game_state: GameState, default_slot: int | None) -> None:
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
