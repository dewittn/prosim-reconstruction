import random
import re
import secrets
from pathlib import Path
from typing import NamedTuple

from fastapi.testclient import TestClient
from sqlalchemy import select

from prosim.models.company import Company
from prosim.models.decisions import MachineDecision, PartOrders
from tests.rounds import choose_for_missing
from tests.saved_games import a_plan, use_new_database
from tests.site import new_class, rows, student_links
from tests.visits import tries
from web.app import app
from web.database.session import get_db_context
from web.games.clock import now
from web.games.models import Plan, Plant
from web.games.running import run_week, send_results

STANDINGS = re.compile(r"(?<=<h2>Standings</h2>).*?</table>", re.DOTALL)
ONE_WAY: dict[str, object] = {"quality_budget": 7391}
OTHER_WAY: dict[str, object] = {
    "quality_budget": 91524,
    "maintenance_budget": 1234,
    "raw_materials_regular": 4321,
    "raw_materials_expedited": 987,
    "part_orders": PartOrders(x_prime=111, y_prime=222, z_prime=333),
    "machine_decisions": [
        MachineDecision(
            operator_id=worker,
            part_type=machine % 3 + 1,
            scheduled_hours=31,
            send_for_training=machine == 2,
        )
        for machine, worker in enumerate([26, 27, 3, 4, 5, 6, 7, 8, 28], start=1)
    ],
}


class Played(NamedTuple):
    answers: list
    ben: Company


def play(folder: Path, monkeypatch, bens_plans: dict[str, object]) -> Played:
    chance = random.Random(1)
    monkeypatch.setattr(secrets, "token_urlsafe", lambda n: f"{chance.getrandbits(99)}")
    monkeypatch.setattr(secrets, "randbelow", chance.randrange)
    folder.mkdir()
    use_new_database(folder, monkeypatch)
    with TestClient(app, follow_redirects=False) as client:
        ana, ben, _ = student_links(client, new_class(client))
        client.post(ana, data={"company_name": "Acme"})
        client.post(ben, data={"company_name": "Best"})
        with get_db_context() as db:
            plant = db.scalars(select(Plant).where(Plant.student_name == "Ben")).one()
            for week in [2, 3]:
                plan = a_plan(week, company_id=2, **bens_plans)
                plant.plans.append(
                    Plan(
                        week=week, decisions_json=plan.model_dump_json(), sent_at=now()
                    )
                )
                db.commit()
                run_week(db, plant.game, week, choose_for_missing(plant.game))
                send_results(db, plant.game, week)
            company = plant.company
        return Played(tries(client, ana.removeprefix("/s/")), company)


def without_bens_score(page: str) -> str:
    return STANDINGS.sub(lambda table: _without_bens_score(table[0]), page)


def _without_bens_score(table: str) -> str:
    body = re.sub(r"</?t(head|body)>", "", table)
    each_row = [
        re.sub(r"<td>[1-3]</td>", "<td>place</td>", row.strip(), count=1)
        for row in body.split("</tr>")
    ]
    return "</tr>".join(
        sorted(
            re.sub(r"<td>\d+\.\d%</td>", "<td>efficiency</td>", row, count=1)
            if ">Best<" in row
            else row
            for row in each_row
        )
    )


def what_ana_gets(answer) -> tuple:
    headers = [each for each in answer.headers.items() if each[0] != "content-length"]
    return answer.status_code, headers, without_bens_score(answer.text)


def test_nothing_ana_gets_depends_on_bens_plans(tmp_path, monkeypatch) -> None:
    one = play(tmp_path / "one", monkeypatch, ONE_WAY)
    other = play(tmp_path / "other", monkeypatch, OTHER_WAY)

    for part in ["inventory", "workforce", "machines", "orders", "total_costs"]:
        assert getattr(one.ben, part) != getattr(other.ben, part), part
    assert one.ben.reports[-1].production != other.ben.reports[-1].production
    assert len(one.answers) == len(other.answers)
    for first, second in zip(one.answers, other.answers, strict=True):
        asked = (first.request.method, str(first.url), first.request.content)
        assert asked == (second.request.method, str(second.url), second.request.content)
        assert what_ana_gets(first) == what_ana_gets(second), asked


def test_only_bens_score_and_the_order_are_left_out(tmp_path, monkeypatch) -> None:
    played = play(tmp_path / "one", monkeypatch, ONE_WAY)
    page = next(each.text for each in played.answers if "Standings" in each.text)
    places = {name: (place, score) for place, name, score in rows(page, "Standings")}
    best_place, best_score = places["Best"]
    left = without_bens_score(page)

    assert best_score not in left
    assert places["Chi"][1] in left
    assert best_place in ["1", "3"]
    for extra in ["$91,524", "7", "<td>12.3%</td>"]:
        leaked = page.replace(f"{best_score}</td>", f"{best_score}</td>{extra}")
        assert leaked != page
        assert without_bens_score(leaked) != left
