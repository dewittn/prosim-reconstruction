import re
from pathlib import Path

import pytest
from click.testing import CliRunner

from prosim.cli.main import cli

ARCHIVE_DATA = Path(__file__).parent.parent / "archive" / "data"


def process(decs: Path, report: Path):
    return CliRunner().invoke(
        cli, ["process", "--decs", str(decs), "--output", str(report)]
    )


def test_process_plays_an_original_week_2_file(tmp_path) -> None:
    report = tmp_path / "report.txt"
    result = process(ARCHIVE_DATA / "DECS14.DAT", report)

    assert result.exit_code == 0, result.output
    assert "[Production Information]" in report.read_text()


@pytest.mark.parametrize(
    ("hours", "limit"), [("10", "20 is the least"), ("61", "60 is the most")]
)
def test_process_refuses_hours_out_of_range(tmp_path, hours, limit) -> None:
    plan = (ARCHIVE_DATA / "DECS14.DAT").read_text()
    decs = tmp_path / "DECS1.DAT"
    decs.write_text(plan.replace("40 ", f"{hours} ", 1))

    result = process(decs, tmp_path / "report.txt")

    assert result.exit_code == 1
    assert limit in result.output


BUDGETS_AND_ORDERS = [""] * 7
MACHINE_AT_DEFAULTS = ["", ""]
QUIT_WITHOUT_SAVING = ["q", "n"]


def play(tmp_path: Path, monkeypatch, answers: list[str]):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "saves"))
    monkeypatch.chdir(tmp_path)
    return CliRunner().invoke(
        cli, ["new", "--name", "Test", "--seed", "1"], input="\n".join(answers) + "\n"
    )


def week_of_play(first_machine: list[str]) -> list[str]:
    other_machines = MACHINE_AT_DEFAULTS * 8
    submit, close_report = "y", ""
    return [
        "1",
        *BUDGETS_AND_ORDERS,
        *first_machine,
        *other_machines,
        submit,
        close_report,
    ]


@pytest.mark.parametrize(
    ("hours", "limit"),
    [
        ("-5", "20 is the least"),
        ("1", "20 is the least"),
        ("19", "20 is the least"),
        ("61", "60 is the most"),
        ("inf", "60 is the most"),
        ("nan", "20 is the least"),
        ("forty", "20 is the least"),
    ],
)
def test_bad_hours_are_asked_for_again(tmp_path, monkeypatch, hours, limit) -> None:
    answers = week_of_play([hours, "40", "1"]) + QUIT_WITHOUT_SAVING
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert result.output.count(limit) == 1
    assert "Week 2 Report" in result.output


@pytest.mark.parametrize("part_type", ["0", "4", "-1", "x"])
def test_bad_part_types_are_asked_for_again(tmp_path, monkeypatch, part_type) -> None:
    answers = week_of_play(["40", part_type, "2"]) + QUIT_WITHOUT_SAVING
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert result.output.count("Part type") == 10
    assert "Week 2 Report" in result.output


def test_a_machine_can_be_off_or_training(tmp_path, monkeypatch) -> None:
    answers = [
        "1",
        *BUDGETS_AND_ORDERS,
        "0",
        "40t",
        "1",
        *MACHINE_AT_DEFAULTS * 7,
        "y",
        "",
        *QUIT_WITHOUT_SAVING,
    ]
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert result.output.count("Part type") == 8
    assert "Week 2 Report" in result.output
    assert re.search(r"Training Cost +200\.0", result.output)


@pytest.mark.parametrize(
    ("export", "expected"),
    [
        (["4", "1", "", ""], ["REPT01_week02.DAT"]),
        (["4", "2", "", ""], ["REPT01_week02.txt"]),
        (["4", "3", "dat", "."], ["REPT01_week01.DAT", "REPT01_week02.DAT"]),
        (["4", "3", "txt", "."], ["REPT01_week01.txt", "REPT01_week02.txt"]),
    ],
)
def test_exports_name_the_company_and_the_week(
    tmp_path, monkeypatch, export, expected
) -> None:
    answers = week_of_play(["40", "1"]) + export + QUIT_WITHOUT_SAVING
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert sorted(path.name for path in tmp_path.glob("REPT*")) == expected
