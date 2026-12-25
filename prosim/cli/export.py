from pathlib import Path

from rich.panel import Panel
from rich.prompt import IntPrompt, Prompt

from prosim.cli.screen import console, write_printed
from prosim.io import write_rept
from prosim.models.company import Company
from prosim.models.report import WeeklyReport


def export_files(company: Company) -> None:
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
    try:
        if choice == "3":
            _export_all(company)
        else:
            _export_week(company, "DAT" if choice == "1" else "txt")
    except (KeyboardInterrupt, EOFError):
        console.print("\n[yellow]Cancelled.[/yellow]")
    except Exception as e:
        console.print(f"[red]Error exporting: {e}[/red]")


def _export_week(company: Company, extension: str) -> None:
    week = IntPrompt.ask("Week to export", default=company.reports[-1].week)
    report = company.get_report(week)
    if report is None:
        console.print(f"[red]No report found for week {week}.[/red]")
        return

    name = Prompt.ask("Output filename", default=_export_name(report, extension))
    _write(report, Path(name), extension)
    console.print(f"[green]Exported to {name}[/green]")


def _export_all(company: Company) -> None:
    choice = Prompt.ask("Format", choices=["dat", "txt"], default="txt")
    extension = "DAT" if choice == "dat" else "txt"
    directory = Prompt.ask("Output directory", default=".")
    Path(directory).mkdir(parents=True, exist_ok=True)

    for report in company.reports:
        _write(report, Path(directory) / _export_name(report, extension), extension)

    count = len(company.reports)
    console.print(f"[green]Exported {count} report(s) to {directory}/[/green]")


def _write(report: WeeklyReport, file: Path, extension: str) -> None:
    if extension == "DAT":
        write_rept(report, file)
    else:
        write_printed(report, file)


def _export_name(report: WeeklyReport, extension: str) -> str:
    return f"REPT{report.company_id:02d}_week{report.week:02d}.{extension}"
