import json
import random
import re
import secrets
from html import escape, unescape
from pathlib import Path
from typing import NamedTuple

import pytest
from fastapi.testclient import TestClient

from prosim.models.company import Company
from tests.rounds import set_clock
from tests.saved_games import use_new_database
from tests.site import new_class, student_links, typed_plan
from tests.visits import tries
from web.app import app
from web.database.session import get_db_context
from web.games.links import find_plant
from web.games.models import NamesShown

BEN = 2
WEEKS_SENT = 3
STANDINGS = re.compile(
    r'<section class="[a-z ]+" id="(?:standings|by-week)">.*?</section>', re.DOTALL
)
CHART = re.compile(r'(?<=data-chart=")[^"]*')
PLACE = re.compile(
    r'<td>[1-3](<span class="mv (up|dn)"><svg[^>]*><path[^>]*/></svg>'
    r" (up|down) [12]</span>)?</td>"
    r'|<td><b class="place">[1-3]</b>'
    r'(<em class="moved (up|down)">(up|down) [12]</em>)?</td>'
)
PLACE_TOLD = re.compile(r'(?<=<p id="place">)You (are still|moved from) [^<]*')
ON_THE_ROAD = re.compile(r'(?<=style="left: )[\d.]+%')
MARKS = re.compile(r'<span class="marks".*?</span>')
ONE_WAY = typed_plan(2, quality_budget="7391")
OTHER_WAY = typed_plan(
    2,
    quality_budget="91524",
    maintenance_budget="1234",
    raw_materials_regular="4321",
    raw_materials_expedited="987",
    part_orders_x="111",
    part_orders_y="222",
    part_orders_z="333",
    m2_training="1",
    **{f"m{machine}_hours": "31" for machine in range(1, 10)},
    **{f"m{machine}_part_type": str(machine % 3 + 1) for machine in range(1, 10)},
    m1_operator="26",
    m2_operator="27",
    m9_operator="28",
)


class Played(NamedTuple):
    answers: list
    ben: Company


def play(
    folder: Path, monkeypatch, bens_plan: dict[str, str], names: str, is_sent: bool
) -> Played:
    chance = random.Random(1)
    monkeypatch.setattr(secrets, "token_urlsafe", lambda n: f"{chance.getrandbits(99)}")
    monkeypatch.setattr(secrets, "randbelow", chance.randrange)
    set_clock(monkeypatch, "2027-01-11T15:05:00+00:00")
    folder.mkdir()
    use_new_database(folder, monkeypatch)
    with TestClient(app, follow_redirects=False) as client:
        teacher = new_class(client)
        ana, ben, _ = student_links(client, teacher)
        client.post(ana, data={"company_name": "Acme"})
        client.post(ben, data={"company_name": "Best"})
        client.post(
            f"{teacher}/rules", data={"rule": "names_shown", "names_shown": names}
        )

        def run(week: int) -> None:
            for link, plan in [(ana, typed_plan(week)), (ben, bens_plan)]:
                sent = client.post(f"{link}/plan", data={**plan, "week": str(week)})
                assert sent.headers["location"] == link
            form = {"do": "run", "week": str(week), "choice": "repeat", "missing": "3"}
            assert "just=ran" in client.post(teacher, data=form).headers["location"]

        for week in [2, 3]:
            run(week)
            client.post(teacher, data={"do": "send", "week": str(week)})
        if not is_sent:
            run(4)
        with get_db_context() as db:
            company = find_plant(db, ben.removeprefix("/s/")).company
        return Played(tries(client, ana.removeprefix("/s/"), week=4), company)


def without_bens_score(page: str) -> str:
    page = PLACE_TOLD.sub("place", page)
    return STANDINGS.sub(lambda section: _without_bens_score(section[0]), page)


def _without_bens_score(section: str) -> str:
    section = CHART.sub(lambda chart: _chart_without_ben(chart[0]), section)
    section = ON_THE_ROAD.sub("along", MARKS.sub("marks", section))
    section = re.sub(r"in place <b>[1-3]<", "in place <b>some<", section)
    body = re.sub(r"</?t(head|body)>", "", section)
    return "</tr>".join(sorted(_row_without_ben(row) for row in body.split("</tr>")))


def _chart_without_ben(chart: str) -> str:
    data = json.loads(unescape(chart))
    data["lines"].sort(key=lambda line: line["number"])
    for line in data["lines"]:
        if line["number"] == BEN:
            assert len(line["efficiency"]) == WEEKS_SENT
            line["efficiency"] = "left out"
    return escape(json.dumps(data))


def _row_without_ben(row: str) -> str:
    key = re.search(r'data-key="(place|numbers)-(\d)"', row)
    if not key:
        return row.strip()
    if key[1] == "place":
        row = PLACE.sub("<td>place</td>", row, count=1)
    if int(key[2]) == BEN:
        cells = 1 if key[1] == "place" else WEEKS_SENT
        row = re.sub(r"<td>\d+\.\d%</td>", "<td>efficiency</td>", row, count=cells)
        row = re.sub(r"<td>[+−]\d+\.\d</td>", "<td>change</td>", row, count=1)
    return row.strip()


def what_ana_gets(answer) -> tuple:
    headers = [each for each in answer.headers.items() if each[0] != "content-length"]
    return answer.status_code, headers, without_bens_score(answer.text)


@pytest.mark.parametrize("is_sent", [True, False], ids=["sent", "not sent yet"])
@pytest.mark.parametrize("names", list(NamesShown))
def test_nothing_ana_gets_depends_on_bens_plans(
    tmp_path, monkeypatch, names, is_sent
) -> None:
    one = play(tmp_path / "one", monkeypatch, ONE_WAY, names, is_sent)
    other = play(tmp_path / "other", monkeypatch, OTHER_WAY, names, is_sent)

    for part in ["inventory", "workforce", "machines", "orders", "total_costs"]:
        assert getattr(one.ben, part) != getattr(other.ben, part), part
    assert one.ben.reports[-1].production != other.ben.reports[-1].production
    assert len(one.answers) == len(other.answers)
    for first, second in zip(one.answers, other.answers, strict=True):
        asked = (first.request.method, str(first.url), first.request.content)
        assert asked == (second.request.method, str(second.url), second.request.content)
        assert what_ana_gets(first) == what_ana_gets(second), asked


def test_only_bens_score_and_the_order_are_left_out(tmp_path, monkeypatch) -> None:
    played = play(tmp_path / "one", monkeypatch, ONE_WAY, "company", True)
    page = next(each.text for each in played.answers if 'id="standings"' in each.text)
    left = without_bens_score(page)
    scores = [
        each.cumulative_performance.percent_efficiency for each in played.ben.reports
    ]

    assert len(scores) == WEEKS_SENT
    for score in scores[1:]:
        assert f"{score:.1f}%" in page
        assert f"{score:.1f}%" not in left
        assert str(score) not in left
    for number in [1, 3]:
        [line] = re.findall(rf'<tr data-key="numbers-{number}">.*?</tr>', page, re.S)
        assert line.removesuffix("</tr>") in left
    best_row = re.search(r'<tr data-key="place-2">.*?</tr>', page, re.S)
    assert best_row
    for extra in ["$91,524", "7", "<td>12.3%</td>", "<td>+4.5</td>"]:
        leaked = page.replace(
            best_row[0], best_row[0].replace("</tr>", f"{extra}</tr>")
        )
        assert leaked != page
        assert without_bens_score(leaked) != left
