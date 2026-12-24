import pytest

from tests.saved_games import every_row
from tests.site import new_class

GAME = "/game/0b0ad3b2-6f0b-4b2e-9c43-5a8f8a1c7f11"
ONCE_ANSWERED = [
    ("GET", "/new"),
    ("POST", "/new"),
    ("GET", "/help"),
    ("POST", "/theme"),
    ("GET", GAME),
    ("DELETE", GAME),
    ("GET", f"{GAME}/reports/3"),
    ("GET", f"{GAME}/decisions"),
    ("POST", f"{GAME}/decisions"),
    ("GET", f"{GAME}/teacher"),
    ("POST", f"{GAME}/teacher/auto-advance"),
    ("GET", f"{GAME}/teacher/competitors"),
    ("POST", f"{GAME}/teacher/competitors"),
    ("DELETE", f"{GAME}/teacher/competitors/7"),
    ("POST", f"{GAME}/teacher/competitors/process"),
]
NEIGHBOURS = [
    ("GET", "/theme"),
    ("GET", "/game"),
    ("GET", "/game/"),
    ("GET", "/teacher"),
    ("POST", "/teacher/anything"),
    ("HEAD", "/help"),
    ("PUT", "/new"),
]


@pytest.mark.parametrize(("method", "address"), ONCE_ANSWERED + NEIGHBOURS)
def test_an_old_address_ends_at_the_front_page(client, method, address) -> None:
    new_class(client)
    before = every_row()
    bodies = [{"name": "Acme", "week": "2"}, {"box": "a" * 300_000}, None]
    for body in bodies if method == "POST" else [None]:
        sent = client.request(method, address, data=body)
        assert (sent.status_code, sent.headers["location"]) == (303, "/")
        landed = client.request(method, address, data=body, follow_redirects=True)
        assert (landed.status_code, landed.url.path) == (200, "/")
        assert method == "HEAD" or "Run a factory" in landed.text
    assert every_row() == before


@pytest.mark.parametrize(
    "address",
    ["/games", "/news", "/helpful", "/gamer/1", "/teachers", "/themes", "/rule"]
    + ["/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect", "/static/css"],
)
def test_an_address_that_never_was_is_not_found(client, address) -> None:
    for method in ["GET", "POST", "DELETE"]:
        assert client.request(method, address).status_code in (
            {404, 405} if address.startswith("/static") else {404}
        )
