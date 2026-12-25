import re
from pathlib import Path

import pytest
from click.testing import CliRunner

from prosim.cli.main import cli
from prosim.config.schema import get_default_config
from prosim.io import load_autosave, load_game, printed_report, save_game
from prosim.models.company import GameState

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
WORKER_AT_DEFAULT = ""
MACHINE_AT_DEFAULTS = [WORKER_AT_DEFAULT, "", ""]
QUIT_WITHOUT_SAVING = ["q", "n"]


def play(tmp_path: Path, monkeypatch, answers: list[str], *options: str):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "saves"))
    monkeypatch.chdir(tmp_path)
    return CliRunner().invoke(
        cli,
        ["new", "--name", "Test", "--seed", "1", *options],
        input="\n".join(answers) + "\n",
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
    answers = week_of_play([WORKER_AT_DEFAULT, hours, "40", "1"]) + QUIT_WITHOUT_SAVING
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert result.output.count(limit) == 1
    assert "Week 2 Report" in result.output


@pytest.mark.parametrize("part_type", ["0", "4", "-1", "x"])
def test_bad_part_types_are_asked_for_again(tmp_path, monkeypatch, part_type) -> None:
    answers = (
        week_of_play([WORKER_AT_DEFAULT, "40", part_type, "2"]) + QUIT_WITHOUT_SAVING
    )
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert result.output.count("Part type") == 10
    assert "Week 2 Report" in result.output


def test_a_machine_can_be_off_or_training(tmp_path, monkeypatch) -> None:
    answers = [
        "1",
        *BUDGETS_AND_ORDERS,
        *[WORKER_AT_DEFAULT, "0"],
        *[WORKER_AT_DEFAULT, "40t", "1"],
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
    answers = week_of_play(MACHINE_AT_DEFAULTS) + export + QUIT_WITHOUT_SAVING
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert sorted(path.name for path in tmp_path.glob("REPT*")) == expected


@pytest.mark.parametrize("question", range(7))
@pytest.mark.parametrize("amount", ["-5", "nan", "inf", "lots"])
def test_bad_budgets_and_orders_are_asked_for_again(
    tmp_path, monkeypatch, question, amount
) -> None:
    amounts = [""] * question + [amount, "600"] + [""] * (6 - question)
    answers = ["1", *amounts, *MACHINE_AT_DEFAULTS * 9, "y", "", *QUIT_WITHOUT_SAVING]
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert result.output.count("Enter a number, 0 or more") == 1
    assert "Week 2 Report" in result.output


def test_the_order_questions_give_the_waits_in_the_settings(
    tmp_path, monkeypatch
) -> None:
    waits = {
        "raw_materials_regular": 5,
        "raw_materials_expedited": 2,
        "purchased_parts": 4,
    }
    config = get_default_config().merge({"logistics": {"lead_times": waits}})
    monkeypatch.setattr("prosim.cli.play.get_default_config", lambda: config)
    result = play(
        tmp_path, monkeypatch, week_of_play(MACHINE_AT_DEFAULTS) + QUIT_WITHOUT_SAVING
    )

    assert "Regular order (5-week lead)" in result.output
    assert "Expedited order (2-week lead)" in result.output
    assert "Purchased Parts Orders (4-week lead)" in result.output


@pytest.mark.parametrize("worker", ["-1", "2.5", "bob"])
def test_bad_worker_numbers_are_asked_for_again(tmp_path, monkeypatch, worker) -> None:
    answers = week_of_play([worker, "7", "40", "1"]) + QUIT_WITHOUT_SAVING
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert result.output.count("Enter a worker's number") == 1


def test_any_worker_can_go_on_any_machine(tmp_path, monkeypatch) -> None:
    swapped = [
        *["26", "", ""],
        *["9", "", ""],
        *MACHINE_AT_DEFAULTS * 6,
        *["2", "", ""],
    ]
    answers = ["1", *BUDGETS_AND_ORDERS, *swapped, "y", "", *QUIT_WITHOUT_SAVING]
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    assert re.search(r"Hiring Cost +300", result.output)
    report = load_autosave().game_state.companies[1].latest_report
    workers = [row.operator_id for row in report.production.all_machines]
    assert workers == [26, 9, 3, 4, 5, 6, 7, 8, 2]


def test_each_machine_offers_its_worker_from_last_week(tmp_path, monkeypatch) -> None:
    first = ["1", *BUDGETS_AND_ORDERS, "9", "", "", *MACHINE_AT_DEFAULTS * 7]
    second = ["1", *BUDGETS_AND_ORDERS, *MACHINE_AT_DEFAULTS * 9, "y", ""]
    answers = [*first, "1", "", "", "y", "", *second, *QUIT_WITHOUT_SAVING]
    result = play(tmp_path, monkeypatch, answers)

    assert result.exit_code == 0, result.output
    report = load_autosave().game_state.companies[1].latest_report
    assert report.week == 3
    workers = [row.operator_id for row in report.production.all_machines]
    assert workers == [9, 2, 3, 4, 5, 6, 7, 8, 1]


def test_the_game_stops_after_its_last_week(tmp_path, monkeypatch) -> None:
    answers = week_of_play(MACHINE_AT_DEFAULTS) * 2
    result = play(tmp_path, monkeypatch, answers, "--weeks", "3")

    assert result.exit_code == 0, result.output
    assert "Game Complete" in result.output
    saved = load_autosave().game_state
    assert saved.current_week == 4
    assert not saved.is_active


@pytest.mark.parametrize(("weeks", "is_listed"), [("2", False), ("3", True)])
def test_only_the_last_report_leaves_out_orders_on_the_way(
    tmp_path, monkeypatch, weeks, is_listed
) -> None:
    orders_of_600 = ["", "", "600", "600", "600", "600", "600"]
    answers = ["1", *orders_of_600, *MACHINE_AT_DEFAULTS * 9, "y", ""]
    result = play(
        tmp_path, monkeypatch, answers + QUIT_WITHOUT_SAVING, "--weeks", weeks
    )

    assert result.exit_code == 0, result.output
    assert load_autosave().game_state.companies[1].latest_report.pending_orders
    assert ("(Reg)" in result.output) == is_listed


@pytest.fixture
def saved_game(tmp_path, monkeypatch) -> GameState:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "saves"))
    game = GameState.create_single_player(game_id="test", max_weeks=2, random_seed=1)
    save_game(game, 1)
    return game


def test_process_saves_without_waiting_for_anyone(saved_game) -> None:
    decs = str(ARCHIVE_DATA / "DECS14.DAT")
    result = CliRunner().invoke(cli, ["process", "--decs", decs, "--slot", "1"])

    assert result.exit_code == 0, result.output
    assert "Week 2 Report" in result.output
    assert load_game(1).game_state.current_week == 3


def test_the_terminal_and_the_file_show_the_same_printed_report(
    saved_game, tmp_path
) -> None:
    decs = str(ARCHIVE_DATA / "DECS14.DAT")
    shown = CliRunner().invoke(cli, ["process", "--decs", decs, "--slot", "1"]).output
    report = load_game(1).game_state.companies[1].latest_report
    assert report is not None
    assert report.pending_orders
    printed = printed_report(report, is_last=True).splitlines()
    assert printed != printed_report(report).splitlines()

    save_game(saved_game, 1)
    written = tmp_path / "report.txt"
    process_again = ["process", "--decs", decs, "--slot", "1", "--output", str(written)]
    assert CliRunner().invoke(cli, process_again).exit_code == 0

    assert written.read_text().splitlines() == printed
    in_panel = [line[2:-1].rstrip() for line in shown.splitlines() if line[:1] == "│"]
    assert in_panel == [*printed, ""]


def test_process_saves_before_it_writes_the_report(saved_game, tmp_path) -> None:
    decs = str(ARCHIVE_DATA / "DECS14.DAT")
    nowhere = str(tmp_path / "missing" / "report.txt")
    result = CliRunner().invoke(
        cli, ["process", "--decs", decs, "--slot", "1", "--output", nowhere]
    )

    assert result.exit_code != 0
    assert load_game(1).game_state.current_week == 3


@pytest.fixture
def game_file(saved_game, tmp_path) -> Path:
    named = GameState.create_single_player("other", "From a File", max_weeks=9)
    file = save_game(named, 7, saves_dir=tmp_path / "elsewhere")
    assert saved_game.companies[1].name != "From a File"
    return file


def test_load_opens_the_file_it_is_given(game_file) -> None:
    result = CliRunner().invoke(cli, ["load", "--file", str(game_file)], input="q\nn\n")

    assert result.exit_code == 0, result.output
    assert "Company: From a File" in result.output


def test_load_says_when_a_file_is_not_a_game(tmp_path) -> None:
    file = tmp_path / "notes.json"
    file.write_text("{}")
    result = CliRunner().invoke(cli, ["load", "--file", str(file)])

    assert result.exit_code == 1
    assert "Error loading game" in result.output


def test_process_plays_the_file_it_is_given_and_saves_to_the_slot(game_file) -> None:
    before = game_file.read_text()
    decs = str(ARCHIVE_DATA / "DECS14.DAT")
    options = ["process", "--decs", decs, "--state", str(game_file), "--slot", "3"]
    result = CliRunner().invoke(cli, options)

    assert result.exit_code == 0, result.output
    assert game_file.read_text() == before
    played = load_game(3).game_state
    assert played.companies[1].name == "From a File"
    assert played.current_week == 3


def test_process_refuses_a_game_file_that_is_over(saved_game, tmp_path) -> None:
    over = saved_game.model_copy(update={"current_week": 3})
    file = save_game(over, 7, saves_dir=tmp_path / "elsewhere")
    decs = str(ARCHIVE_DATA / "DECS14.DAT")
    result = CliRunner().invoke(cli, ["process", "--decs", decs, "--state", str(file)])

    assert result.exit_code == 1
    assert "ended in week 2" in result.output


def test_process_refuses_a_game_that_is_over(saved_game) -> None:
    decs = str(ARCHIVE_DATA / "DECS14.DAT")
    CliRunner().invoke(cli, ["process", "--decs", decs, "--slot", "1"])
    result = CliRunner().invoke(cli, ["process", "--decs", decs, "--slot", "1"])

    assert result.exit_code == 1
    assert "ended in week 2" in result.output


def test_companies_are_listed_by_efficiency_since_week_1(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    game = GameState.create_multiplayer("test", num_companies=3)
    for number, efficiency in [(1, 55.0), (2, 61.0), (3, 58.0)]:
        company = game.companies[number]
        report = company.latest_report
        score = report.cumulative_performance.model_copy(
            update={"percent_efficiency": efficiency}
        )
        game = game.update_company(
            company.add_report(
                report.model_copy(update={"cumulative_performance": score})
            )
        )
    save_game(game, 1)

    result = CliRunner().invoke(cli, ["load", "1"], input="q\nn\n")

    assert result.exit_code == 0, result.output
    assert re.findall(r"Company (\d) +([\d.]+%)", result.output) == [
        ("2", "61.0%"),
        ("3", "58.0%"),
        ("1", "55.0%"),
    ]
