from dataclasses import dataclass

import pytest
from sqlalchemy import select

from tests.rounds import SAME_LUCK, choose_for_missing
from tests.saved_games import every_row
from tests.site import (
    CLASS_FORM,
    SOLO_FORM,
    new_class,
    new_solo,
    student_links,
    typed_plan,
)
from tests.visits import METHODS, OPEN_TO_ANYONE, addresses, everything_said, tries
from web.database.session import get_db_context
from web.games.models import Game, Plant
from web.games.running import run_week, send_results
from web.games.sending import send_plan

SECRET_BUDGET = 7391
SECRET_WORKER = "Wilhelmina"


@dataclass
class TwoStudents:
    ana: str
    ben: str
    teacher: str
    secrets: dict[str, str]


@pytest.fixture
def class_with_secrets(client) -> TwoStudents:
    teacher_link = new_class(client)
    ana, ben, _ = student_links(client, teacher_link)
    client.post(ana, data={"company_name": "Acme"})
    with get_db_context() as db:
        plant = db.scalars(select(Plant).where(Plant.student_name == "Ben")).one()
        plant.game.seed = SAME_LUCK
        company = plant.company
        company.workforce = company.workforce.rename_operator(1, SECRET_WORKER)
        plant.company = company
        db.commit()
        send_plan(db, plant, 2, typed_plan(2, quality_budget=str(SECRET_BUDGET)))
        run_week(db, plant.game, 2, choose_for_missing(plant.game))
        send_results(db, plant.game, 2)
        costs = plant.company.reports[-1].weekly_costs.total_costs
        spent = plant.company.total_costs
    secrets = {
        "link": ben.removeprefix("/s/"),
        "teacher link": teacher_link.removeprefix("/t/"),
        "plan": str(SECRET_BUDGET),
        "plan with a comma": f"{SECRET_BUDGET:,}",
        "worker": SECRET_WORKER,
        "report": f"{round(costs)}.0",
        "report with a comma": f"{costs:,.0f}",
        "spent": f"{round(spent)}.0",
    }
    return TwoStudents(ana, ben, teacher_link, secrets)


def not_anas(plants: list[tuple]) -> list[tuple]:
    return [plant for plant in plants if "Ana" not in plant]


def test_a_students_link_reaches_nothing_of_anyone_else(
    client, class_with_secrets
) -> None:
    before = every_row()
    answers = tries(client, class_with_secrets.ana.removeprefix("/s/"))

    assert {answer.status_code for answer in answers} >= {200, 303, 404, 409}
    for answer in answers:
        said = everything_said(answer)
        for kind, secret in class_with_secrets.secrets.items():
            assert secret not in said, (kind, answer.request.method, answer.url)

    after = every_row()
    assert not_anas(after["plants"][:3]) == not_anas(before["plants"])
    ana = next(plant[0] for plant in before["plants"] if "Ana" in plant)
    others = [
        [plan for plan in rows["plans"] if plan[1] != ana] for rows in (before, after)
    ]
    assert {file[1] for file in after["worker_files"]} == {ana}
    assert len(others[0]) == 2
    assert others[0] == others[1]
    assert after["games"][0] == before["games"][0]
    class_id = before["games"][0][0]
    assert all(plant[1] != class_id for plant in after["plants"][3:])


def test_the_secrets_do_show_where_they_should(client, class_with_secrets) -> None:
    ben = class_with_secrets.ben
    client.post(ben, data={"company_name": "Best"})
    shown = "".join(
        everything_said(client.get(address))
        for address in [ben, f"{ben}/reports/2", class_with_secrets.teacher]
    )
    for kind in ["link", "teacher link", "plan", "report"]:
        assert class_with_secrets.secrets[kind] in shown, kind
    assert SECRET_WORKER not in shown


def test_a_students_link_does_not_open_the_teachers_page(
    client, class_with_secrets
) -> None:
    before = every_row()
    address = class_with_secrets.ana.replace("/s/", "/t/")
    for method in METHODS:
        for form in [{"replace": "2"}, {"students": "Zoe"}]:
            answer = client.request(method, address, data=form)
            assert answer.status_code == 404
    assert every_row() == before


def test_a_teachers_link_does_not_open_a_plant(client, class_with_secrets) -> None:
    address = class_with_secrets.teacher.replace("/t/", "/s/")
    assert client.get(address).status_code == 404


def test_no_public_page_names_anyone_or_gives_a_link(client) -> None:
    teacher = new_class(client, name="Quokka class", students="Wilhelmina\nThaddeus")
    links = student_links(client, teacher)
    client.post(links[0], data={"company_name": "Zanzibar Works"})
    solo = new_solo(client, company_name="Xylophone Works")
    hidden = ["Quokka", "Wilhelmina", "Thaddeus", "Zanzibar", "Xylophone"]
    hidden += [link[3:] for link in [teacher, solo, *links]]
    public = [each for each in addresses("made-up") if each in OPEN_TO_ANYONE]
    public += ["/game/made-up/reports/2", "/teacher/made-up"]
    assert {"/", "/rules", "/class/new", "/solo/new", "/health"} <= set(public)
    not_mine = ["/s/made-up", "/t/made-up", "/s/made-up/plan", "/nothing-here"]

    answers = [
        client.get(address + query)
        for address in [*public, *not_mine]
        for query in ["", "?plant=1&number=1&class=1&game=1&replaced=1"]
    ]
    answers += [client.post(address, data={}) for address in [*public, *not_mine]]

    for answer in answers:
        for name in hidden:
            assert name not in everything_said(answer), answer.url


def test_the_seed_is_never_shown(client) -> None:
    teacher = new_class(client, **CLASS_FORM)
    student = student_links(client, teacher)[0]
    solo = new_solo(client, **SOLO_FORM)
    with get_db_context() as db:
        seeds = db.scalars(select(Game.seed)).all()
    assert len(seeds) == 2
    written = [form for seed in seeds for form in (f"{seed}", f"{seed:,}", f"{seed:x}")]

    for link in [student, solo, teacher]:
        for answer in tries(client, link[3:]):
            said = everything_said(answer)
            assert not any(seed in said for seed in written), answer.url
