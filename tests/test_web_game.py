import re

import pytest
from fastapi.testclient import TestClient

import web.config
import web.database.session as database
from prosim.models.company import Company
from web.app import app
from web.database.models import AICompetitor, GameSession, WeeklyDecision
from web.services.game_service import get_game_service
from web.services.simulation_service import get_simulation_service

USUAL_WORKERS = [str(number) for number in range(1, 10)]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PROSIM_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(web.config, "_config", None)
    monkeypatch.setattr(database, "_engine", None)
    monkeypatch.setattr(database, "_SessionLocal", None)
    with TestClient(app) as client:
        assert str(tmp_path) in str(database.get_engine().url)
        yield client


def new_game(client: TestClient, **settings: str) -> str:
    with database.get_db_context() as db:
        game = get_game_service().create_game(
            db,
            company_name=settings.get("company_name", "Test"),
            max_weeks=int(settings.get("max_weeks", "16")),
            random_seed=1,
        )
        return f"/game/{game.session_id}"


def a_plan(**changes: str) -> dict[str, str]:
    plan = {
        "quality_budget": "750",
        "maintenance_budget": "500",
        "raw_materials_regular": "10000",
        "raw_materials_expedited": "0",
        "part_orders_x": "0",
        "part_orders_y": "600",
        "part_orders_z": "0",
    }
    for machine in range(1, 10):
        plan |= {
            f"m{machine}_operator": str(machine),
            f"m{machine}_part_type": "1",
            f"m{machine}_hours": "40",
        }
    return {**plan, **changes}


def submit(client: TestClient, game: str, **changes: str):
    return client.post(
        f"{game}/decisions", data=a_plan(**changes), follow_redirects=False
    )


def field_value(page: str, name: str) -> str:
    match = re.search(rf'<input[^>]*name="{name}"[^>]*value="([^"]*)"', page)
    assert match, name
    return match[1]


def menu(page: str, name: str) -> str:
    match = re.search(rf'<select name="{name}">(.*?)</select>', page, re.DOTALL)
    assert match, name
    return match[1]


def chosen(page: str, name: str) -> str:
    selected = re.findall(r'<option value="([^"]*)" selected>', menu(page, name))
    assert len(selected) == 1, (name, selected)
    return selected[0]


def workers_chosen(page: str) -> list[str]:
    return [chosen(page, f"m{machine}_operator") for machine in range(1, 10)]


def test_every_page_loads(client) -> None:
    game = new_game(client)
    pages = ["/", "/help", game, f"{game}/decisions", f"{game}/teacher"]
    pages += [f"{game}/reports/1", f"{game}/teacher/competitors", "/health"]

    assert {page: client.get(page).status_code for page in pages} == dict.fromkeys(
        pages, 200
    )


def test_missing_pages_say_so(client) -> None:
    game = new_game(client)
    for page in ["/game/none", "/game/none/decisions", "/game/none/teacher"]:
        assert client.get(page).status_code == 404
    assert client.get(f"{game}/reports/9").status_code == 404
    assert client.post("/game/none/decisions", data=a_plan()).status_code == 404


def test_two_weeks_of_play(client) -> None:
    game = new_game(client)

    for week in [2, 3]:
        assert f"Week {week} Decisions" in client.get(f"{game}/decisions").text
        response = submit(client, game)
        assert response.headers["location"] == f"{game}/reports/{week}"
        report = client.get(response.headers["location"])
        assert report.status_code == 200
        assert "Efficiency" in report.text
        assert f"Week {week}" in report.text

    assert "Week 4 of 16" in client.get(game).text


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"m2_hours": "10"}, "20 is the least"),
        ({"m2_hours": "61"}, "60 is the most"),
        ({"quality_budget": "-5"}, "quality_budget"),
        ({"quality_budget": "nan"}, "quality_budget"),
        ({"part_orders_x": "inf"}, "x_prime"),
        ({"raw_materials_regular": "lots"}, "lots"),
        ({"m3_operator": "bob"}, "bob"),
    ],
)
def test_a_refused_plan_comes_back_as_typed(client, changes, message) -> None:
    game = new_game(client)
    plan = a_plan(
        **{
            "maintenance_budget": "0",
            "m1_operator": "26",
            "m4_operator": "82",
            "m5_part_type": "3",
            "m6_training": "1",
            **changes,
        }
    )

    response = client.post(f"{game}/decisions", data=plan, follow_redirects=False)

    assert response.status_code == 422
    assert message in response.text
    menus = {name for name in plan if name.endswith(("_operator", "_part_type"))}
    for name, value in plan.items():
        if name.endswith("_training"):
            continue
        read = chosen if name in menus else field_value
        assert read(response.text, name) == value
    assert re.findall(r'name="(m\d_training)"[^>]*checked', response.text) == [
        "m6_training"
    ]
    assert "Week 2 of 16" in client.get(game).text


def test_a_worker_can_be_hired_by_number(client) -> None:
    game = new_game(client)
    page = client.get(f"{game}/decisions").text
    assert workers_chosen(page) == USUAL_WORKERS
    offered = re.findall(r'<option value="(\d+)"', menu(page, "m1_operator"))
    assert offered == [str(number) for number in range(0, 29)]

    report = client.get(submit(client, game, m4_operator="26").headers["location"])

    assert re.search(r"Hiring Cost\s+300", report.text)
    page = client.get(f"{game}/decisions").text
    assert chosen(page, "m4_operator") == "26"
    assert "26 (new hire)" not in page


def test_machines_keep_their_workers_from_week_to_week(client) -> None:
    game = new_game(client)
    submit(client, game, m1_operator="9", m9_operator="1", m2_hours="0")

    page = client.get(f"{game}/decisions").text

    assert workers_chosen(page) == ["9", "2", "3", "4", "5", "6", "7", "8", "1"]
    assert field_value(page, "m2_hours") == "0.0"


def test_a_worker_who_left_is_not_replaced_by_someone_else(client) -> None:
    game = new_game(client)
    submit(client, game, m3_operator="0")
    submit(client, game, m3_operator="0")

    page = client.get(f"{game}/decisions").text

    assert chosen(page, "m3_operator") == "0"
    offered = re.findall(r'<option value="(\d+)"', menu(page, "m3_operator"))
    assert "3" not in offered


def test_a_budget_of_nothing_stays_nothing(client) -> None:
    game = new_game(client)
    submit(client, game, maintenance_budget="0")

    page = client.get(f"{game}/decisions").text

    assert float(field_value(page, "maintenance_budget")) == 0


def test_the_shipping_week_is_announced_in_week_4(client) -> None:
    game = new_game(client)
    announced = []
    for _ in range(4):
        announced.append(
            (
                "This is a shipping week" in client.get(game).text,
                "This is a shipping week" in client.get(f"{game}/decisions").text,
            )
        )
        submit(client, game)

    assert announced == [(False, False), (False, False), (True, True), (False, False)]


@pytest.mark.parametrize("max_weeks", ["4", "20"])
def test_a_game_with_a_rival(client, max_weeks) -> None:
    game = new_game(client, max_weeks=max_weeks)
    rival = {"company_name": "Rival Works", "difficulty": "hard"}
    assert "Rival Works" in client.post(f"{game}/teacher/competitors", data=rival).text

    submit(client, game)
    listed = client.get(f"{game}/teacher/competitors").text
    assert "<td>3</td>" in listed

    advanced = client.post(
        f"{game}/teacher/auto-advance",
        data={"num_weeks": max_weeks, "strategy": "balanced"},
    )
    assert advanced.status_code == 200
    assert "Game Complete" in advanced.text
    listed = client.get(f"{game}/teacher/competitors").text
    assert f"<td>{int(max_weeks) + 1}</td>" in listed
    assert "Done" in listed

    assert submit(client, game).headers["location"] == game
    assert "Efficiency since week 1" in client.get(game).text


def saved_weeks(game: str) -> dict[str, object]:
    with database.get_db_context() as db:
        db_game = db.query(GameSession).filter_by(session_id=game[-36:]).one()
        rivals = db.query(AICompetitor).filter_by(game_session_id=db_game.id)
        plans = db.query(WeeklyDecision).filter_by(game_session_id=db_game.id)
        return {
            "student": db_game.current_week,
            "plans": plans.count(),
            "rivals": [rival.current_week for rival in rivals],
        }


def plan_too_few_hours(monkeypatch, strategy: str) -> None:
    service = get_simulation_service()
    config = service.config.merge({"rivals": {strategy: {"most_hours": 10.0}}})
    monkeypatch.setattr(service, "config", config)


def test_the_student_and_the_rivals_are_saved_together(client, monkeypatch) -> None:
    game = new_game(client)
    for difficulty in ["easy", "hard"]:
        rival = {"company_name": difficulty, "difficulty": difficulty}
        client.post(f"{game}/teacher/competitors", data=rival)
    before = {"student": 2, "plans": 0, "rivals": [2, 2]}
    assert saved_weeks(game) == before

    with monkeypatch.context() as patch:
        plan_too_few_hours(patch, "aggressive")
        refused = submit(client, game, quality_budget="812")
        assert refused.status_code == 500
        assert "The aggressive plan was refused" in refused.text
        assert "20 is the least hours" in refused.text
        assert field_value(refused.text, "quality_budget") == "812"
        assert saved_weeks(game) == before

        with pytest.raises(ValueError, match="aggressive plan was refused"):
            client.post(f"{game}/teacher/auto-advance", data={"num_weeks": "2"})
        assert saved_weeks(game) == before

    assert submit(client, game).status_code == 303
    assert saved_weeks(game) == {"student": 3, "plans": 1, "rivals": [3, 3]}


def test_no_company_orders_past_the_last_week(client) -> None:
    game = new_game(client, max_weeks="6")
    client.post(f"{game}/teacher/competitors", data={"company_name": "Rival Works"})
    client.post(
        f"{game}/teacher/auto-advance", data={"num_weeks": "6", "strategy": "balanced"}
    )

    with database.get_db_context() as db:
        db_game = db.query(GameSession).one()
        rival = db.query(AICompetitor).one()
        companies = [
            get_game_service().get_game_state(db_game).companies[1],
            Company.model_validate_json(rival.company_state_json),
        ]
    for company in companies:
        assert company.current_week == 7
        assert all(order.week_due <= 6 for order in company.orders.orders)


def rows_of_the_last_table(page: str) -> list[list[str]]:
    table = page.split("<tbody>")[-1].split("</tbody>")[0]
    return [
        [
            re.sub(r"<[^>]*>", "", cell).strip()
            for cell in re.findall(r"<td>(.*?)</td>", row, re.DOTALL)
        ]
        for row in table.split("</tr>")[:-1]
    ]


def test_companies_are_listed_by_efficiency_since_week_1(client) -> None:
    game = new_game(client, company_name="Student Works")
    for difficulty in ["easy", "hard", "medium"]:
        rival = {"company_name": f"{difficulty} rival", "difficulty": difficulty}
        client.post(f"{game}/teacher/competitors", data=rival)
    advanced = client.post(
        f"{game}/teacher/auto-advance", data={"num_weeks": "8", "strategy": "balanced"}
    )

    scores = {}
    with database.get_db_context() as db:
        student = get_game_service().get_game_state(db.query(GameSession).one())
        companies = [
            student.companies[1],
            *(
                Company.model_validate_json(rival.company_state_json)
                for rival in db.query(AICompetitor)
            ),
        ]
    for company in companies:
        performance = company.latest_report.cumulative_performance
        scores[company.name] = performance.percent_efficiency
    ranked = sorted(scores, key=lambda name: -scores[name])
    assert ranked != list(scores)
    rivals = [name for name in ranked if name != "Student Works"]
    printed = {name: f"{score:.1f}%" for name, score in scores.items()}

    for page, names in [
        (client.get(f"{game}/teacher").text, ranked),
        (advanced.text, ranked),
        (client.get(f"{game}/teacher/competitors").text, rivals),
    ]:
        rows = rows_of_the_last_table(page)
        assert [(row[0], row[3]) for row in rows] == [
            (name, printed[name]) for name in names
        ]


def test_a_new_game_uses_the_shipping_weeks_in_the_settings(
    client, monkeypatch
) -> None:
    service = get_simulation_service()
    config = service.config.merge({"simulation": {"shipping_frequency": 3}})
    monkeypatch.setattr(service, "config", config)
    game = new_game(client)
    client.post(f"{game}/teacher/competitors", data={"company_name": "Rival Works"})

    page = client.get(game).text
    assert "Next shipping: 1 week(s)" in page
    assert "<td>Week 3</td>" in page
    submit(client, game)
    assert "This is a shipping week" in client.get(f"{game}/decisions").text
    submit(client, game)

    with database.get_db_context() as db:
        rival = Company.model_validate_json(
            db.query(AICompetitor).one().company_state_json
        )
        student = get_game_service().get_game_state(db.query(GameSession).one())
    for company in [student.companies[1], rival]:
        assert company.latest_report.weekly_performance.units_ordered > 0


def test_a_last_plan_that_cannot_be_read_is_logged(client, caplog) -> None:
    game = new_game(client)
    submit(client, game)
    with database.get_db_context() as db:
        db.query(WeeklyDecision).one().decisions_json = '{"week": 0}'

    assert client.get(f"{game}/decisions").status_code == 200

    [record] = [r for r in caplog.records if r.name == "web.routes.game"]
    assert game[-36:] in record.getMessage()
    assert "greater than or equal to 1" in record.getMessage()


def test_rivals_can_join_late_and_leave(client) -> None:
    game = new_game(client)
    submit(client, game)
    submit(client, game)

    joined = client.post(
        f"{game}/teacher/competitors", data={"company_name": "Late Works"}
    )
    assert "<td>4</td>" in joined.text
    competitor = re.search(r"/teacher/competitors/([\w-]+)", joined.text)[1]

    left = client.delete(f"{game}/teacher/competitors/{competitor}")
    assert "Late Works" not in left.text
    assert client.post(f"{game}/teacher/competitors/process").status_code == 200


def test_the_help_page_shows_the_prices_in_the_settings(client) -> None:
    page = " ".join(client.get("/help").text.split())

    for fact in [
        "Each Z uses 1 X' + 1 Y' + 1 Z'",
        "X $3.22, Y $7.56, Z $13.93",
        "$200 a worker each week",
        "$300 a new hire",
        "$1,200 a raw material order",
        "$400 for each kind of part",
        "machine 9 is $40",
        "X' $2.55, Y' $4.43, Z' $6.45",
        "X $0.65, Y $1.50, Z $2.80",
        "20 to 60",
    ]:
        assert fact in page.replace("&#39;", "'"), fact
