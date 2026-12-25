import json
import re
from collections.abc import Iterator
from html import unescape

import pytest

from prosim.config import defaults
from prosim.config.schema import get_default_config
from prosim.models import operators
from tests.rounds import a_class, play_weeks, send_all, set_clock
from tests.saved_games import use_new_database
from tests.visits import addresses, everything_said, tries
from web.database.session import get_db_context
from web.games import student_forecasts, teacher_forecasts
from web.games.links import find_plant
from web.games.running import run_week
from web.student_floor import work_out

KEY = "a-key-for-this-test"
OTHER_WORKER = {"quality_tier": 1, "training_level": 9, "proficiency": 0.63}
OTHER_LUCK = 77
FIRST_PACE = 7300
SECRET_NAMES = {
    "pace",
    "efficiency",
    "proficiency",
    "quality_tier",
    "tier",
    "training_level",
    "ability",
    "seed",
    "actual_demand",
}


def play(weeks: int, is_run: bool, last_week: int) -> None:
    with get_db_context() as db:
        game = a_class(db, 2)
        game.weeks = last_week
        game.plants[0].key = KEY
        db.commit()
        play_weeks(db, game, weeks)
        if is_run:
            send_all(db, game)
            run_week(db, game, game.week)


def change_every_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    others = {number: defaults.WorkerProfile(1, 9, 0.63) for number in defaults.WORKERS}
    monkeypatch.setattr(operators, "WORKERS", others)
    with get_db_context() as db:
        plant = find_plant(db, KEY)
        plant.game.seed = OTHER_LUCK
        plant.company = _with_other_workers(plant.company)
        if waiting := plant.next_company:
            other = _with_other_workers(waiting)
            for row in other.reports[-1].production.all_machines:
                row.repair_hours, row.setup_hours = 9.0, 9.0
                row.ran_out_of, row.production = "Z'", 1.0
            plant.next_company = other


def _with_other_workers(company):
    workers = company.workforce.operators
    for number, worker in workers.items():
        workers[number] = worker.model_copy(update=OTHER_WORKER)
    return company


def everything_told(client, week: int) -> list[tuple[str, int, str]]:
    own = {each for each in addresses(KEY) if each.startswith("/s/")}
    return [
        (str(answer.url), answer.status_code, everything_said(answer))
        for answer in tries(client, KEY, week)
        if answer.url.path in own
    ]


def names_in(value: object) -> Iterator[str]:
    if isinstance(value, dict):
        yield from value
        value = list(value.values())
    if isinstance(value, list):
        for each in value:
            yield from names_in(each)


STAGES = pytest.mark.parametrize(
    ("weeks", "is_run", "last_week"),
    [(1, False, 16), (2, False, 16), (1, True, 16), (3, False, 4)],
    ids=["open", "truck week", "being run", "over"],
)


@STAGES
def test_no_answer_to_a_student_depends_on_a_secret(
    client, tmp_path, monkeypatch, weeks, is_run, last_week
) -> None:
    set_clock(monkeypatch, "2027-01-11T14:00:00+00:00")
    told = []
    for changes in (False, True):
        folder = tmp_path / str(changes)
        folder.mkdir()
        use_new_database(folder, monkeypatch)
        play(weeks, is_run, last_week)
        if changes:
            change_every_secret(monkeypatch)
        told.append(everything_told(client, week=2 + weeks))

    assert len(told[0]) > 100
    assert any("/forecast" in url and status == 200 for url, status, _ in told[0]) == (
        last_week == 16
    )
    for first, second in zip(*told, strict=True):
        assert first == second


def give_everyone_a_pace_of_their_own() -> dict[int, int]:
    rules = get_default_config().production
    rates = {**rules.parts_rates, **rules.assembly_rates}
    with get_db_context() as db:
        plant = find_plant(db, KEY)
        company = plant.company
        for report in company.reports:
            for row in report.production.all_machines:
                if row.operator_id:
                    row.production, row.rejects = 9000.0, 1000.0
                    pace = (FIRST_PACE + row.operator_id) / 100
                    row.productive_hours = 10_000 / rates[row.part_type] / pace
        plant.company = company
        return {
            number: worked.percent
            for number in company.workforce.operators
            if (worked := work_out(company, number))
        }


def facts_in(said: str) -> Iterator[object]:
    held = re.findall(r"<script[^>]*data-facts>(.*?)</script>", said, re.DOTALL)
    yield from map(json.loads, held)
    for chart in re.findall(r'data-chart="(.*?)"', said):
        drawn = json.loads(unescape(chart))
        for company in drawn["lines"]:
            del company["efficiency"]
        yield drawn


def paces_in(value: object) -> Iterator[object]:
    if isinstance(value, dict):
        yield from (value[name] for name in value if name == "worked_out")
        value = list(value.values())
    if isinstance(value, list):
        for each in value:
            yield from paces_in(each)


@STAGES
def test_no_pace_and_no_secret_is_told_even_after_the_game(
    client, weeks, is_run, last_week
) -> None:
    play(weeks, is_run, last_week)
    paces = give_everyone_a_pace_of_their_own()
    assert len(set(paces.values())) == len(paces) >= 9
    assert min(paces.values()) > FIRST_PACE
    written = [f"{pace:,}" for pace in paces.values()] + [
        text
        for pace in paces.values()
        for text in (str(pace), f"{pace / 100:.2f}", f"{pace / 100:.1f}")
    ]
    a_pace = re.compile(rf"(?<![\d.,])({'|'.join(map(re.escape, written))})(?!\d)")
    told, facts = [], 0
    for answer in tries(client, KEY, 2 + weeks):
        if not answer.url.path.startswith("/s/") or not answer.text:
            continue
        found = a_pace.search(answer.text)
        assert not found, (str(answer.url), answer.text[found.start() - 80 :][:120])
        is_json = answer.headers.get("content-type") == "application/json"
        for value in [answer.json()] if is_json else facts_in(answer.text):
            facts += 1
            told += paces_in(value)
            assert not SECRET_NAMES & set(names_in(value)), answer.url
    assert facts > 20
    assert told and set(told) == {None}


def test_a_students_link_never_asks_for_the_teachers_forecast(
    client, monkeypatch
) -> None:
    play(1, False, 16)
    asked = []
    for name in ("forecast", "forecast_week"):
        monkeypatch.setattr(
            teacher_forecasts, name, lambda *_, name=name: asked.append(name)
        )
    monkeypatch.setattr("web.week_view.forecast", lambda *_: asked.append("week"))
    everything_told(client, week=3)
    assert asked == []
    assert not hasattr(student_forecasts, "teacher_forecasts")
