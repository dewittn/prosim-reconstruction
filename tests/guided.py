from prosim.config.schema import get_default_config
from prosim.models.opening import opening_plan, opening_report
from web.games.plan_form import values_from_plan
from web.games.week_one import starting_sheet

STAGES = ["offered", "planning", "partway", "sent", "watched", "filed"]


def week_1_plan(**changes: str) -> dict[str, str]:
    plan = opening_plan(opening_report(1), get_default_config())
    return {**starting_sheet(), **values_from_plan(plan), **changes}


def save(client, home: str, saves: int = 0, **changes: str):
    form = {**week_1_plan(**changes), "do": "save", "based_on": str(saves)}
    return client.post(f"{home}/plan", data=form)


def send(client, home: str, saves: int | str = 0, **changes: str):
    form = {**week_1_plan(**changes), "do": "send", "based_on": str(saves)}
    return client.post(f"{home}/plan", data=form)


def bring_to(client, plant: str, stage: str) -> None:
    home, step = f"{plant}/week-1", STAGES.index(stage)
    if step >= 1:
        client.post(home, data={"do": "start"})
    if step == 2:
        save(client, home, m9_operator="0")
    if step >= 3:
        saves = client.get(f"{home}/news").json()["saves"]
        assert send(client, home, saves).status_code == 303
    if step >= 4:
        client.post(f"{home}/watched")
    if step >= 5:
        note_place(client, home, "file", "65")
        saved = client.post(f"{home}/file", data={"worker": "5", "estimate": "65"})
        assert saved.json()["file"]["estimate"] == 65


def note_place(client, home: str, place: str, answer: str = "") -> int:
    data = {"place": place, "answer": answer}
    return client.post(f"{home}/reading", data=data).status_code
