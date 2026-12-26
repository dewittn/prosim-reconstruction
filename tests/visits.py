from starlette.routing import Mount, Route

from tests.site import every_route, typed_plan
from web.app import app

METHODS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"]
OLD_ADDRESSES = {"/new", "/help", "/theme", "/game", "/teacher"}
OLD_ADDRESSES |= {"/game/{rest:path}", "/teacher/{rest:path}"}
OPEN_TO_ANYONE = {"/", "/rules", "/class/new", "/solo/new", "/health"}
OPEN_TO_ANYONE |= {"/static", "/s", "/t", *OLD_ADDRESSES}
OPEN_TO_ANYONE |= {"/language", "/languages/{code}.js"}
PARTS = ["plan", "forecast", "workers", "news", "watched", "watch", "report"]
PARTS += ["reading", "file"]
PRACTICE = ["/week-1", *(f"/week-1/{part}" for part in PARTS)]
NO_SUCH_METHOD = 405
VALUES = {"week": ["1", "2"], "code": ["en"]}
THE_REST = "{rest:path}"


def addresses(key: str) -> list[str]:
    found = []
    for route in every_route(app):
        path = route.path
        if isinstance(route, Mount):
            found += [path, f"{path}/{key}", f"{path}/{key}/anything"]
            continue
        assert isinstance(route, Route), route
        if path in PRACTICE:
            continue
        names = set(route.param_convertors) - {"rest"}
        assert names <= {"key", *VALUES}, f"Say what {path} should be tried with"
        assert "key" in names or path in OPEN_TO_ANYONE, (
            f"{path} takes no key. Is it open to anyone?"
        )
        filled = [path.replace("{key}", key).replace(THE_REST, f"{key}/reports/2")]
        for name in names - {"key"}:
            filled = [
                each.replace(f"{{{name}}}", value)
                for each in filled
                for value in VALUES[name]
            ]
        found += filled
    return found


def tries(client, key: str, week: int = 3) -> list:
    forms = [
        {},
        {"company_name": "Zed"},
        typed_plan(week - 1),
        {**typed_plan(week, m9_operator="26"), "do": "save"},
        typed_plan(week, m1_hours="1"),
        typed_plan(week),
        {"do": "take back", "week": str(week)},
        typed_plan(week),
        {"replace": "2"},
        {"students": "Zoe"},
        {"do": "run", "week": "2"},
        {"do": "run", "week": "2", "choice": "idle", "missing": ["1", "2", "3"]},
        {"do": "undo", "week": "2"},
        {"do": "send", "week": "2"},
        {"rule": "names_shown", "names_shown": "student"},
        {"rule": "due", "due": "weekly", "weekday": "2", "time": "09:00"},
        {"worker": "3", "estimate": "91", "note": "Quick", "based_on": "0"},
        {"worker": "3", "estimate": "92", "based_on": "9"},
        {"view": "classic"},
        {"language": ""},
        {"language": "en"},
        {**typed_plan(week), "based_on": "9", "language": "en"},
        {"do": "start"},
        {"do": "leave"},
        {"week": "2"},
        {"plant": "2", "number": "2", "student": "Ben", "company_id": "2"},
    ]
    queries = [
        "",
        "?plant=2&number=2&student=Ben&company_id=2&replaced=2&card=2&company=2"
        "&sort=spent&plans=all&show=all&start=unsent&check=1&week=3",
    ]
    answers = []
    for address in addresses(key):
        for method in METHODS:
            for form in forms if method == "POST" else [None]:
                tried = [
                    client.request(method, address + query, data=form)
                    for query in queries + ([] if form else ["?view=floor"])
                ]
                answers += tried
                if tried[0].status_code == NO_SUCH_METHOD:
                    break
    return answers


def everything_said(answer) -> str:
    return answer.text + "\n".join(f"{k}: {v}" for k, v in answer.headers.items())
