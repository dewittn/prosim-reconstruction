import time
from collections.abc import Callable, Iterator
from threading import Thread

import pytest
import uvicorn
from playwright.sync_api import (
    Browser,
    BrowserContext,
    ConsoleMessage,
    Error,
    Page,
    Request,
    Response,
    sync_playwright,
)

from tests.saved_games import use_new_database
from web.app import app

INSTALL_IT = (
    "The browser tests need Chromium. Install it with:"
    " uv run playwright install --only-shell chromium"
)
SECONDS_TO_START = 10
SECONDS_TO_FALL_QUIET = 10
GIVEN_UP_BY_THE_PAGE = "net::ERR_ABORTED"
OpenBrowser = Callable[..., BrowserContext]


@pytest.fixture(scope="session")
def chromium() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Error as problem:
            if "Executable doesn't exist" in problem.message:
                pytest.exit(INSTALL_IT, returncode=1)
            raise
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def server(tmp_path_factory) -> Iterator[uvicorn.Server]:
    with pytest.MonkeyPatch.context() as patch:
        use_new_database(tmp_path_factory.mktemp("server"), patch)
        server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
        running = Thread(target=server.run, daemon=True)
        running.start()
        give_up = time.monotonic() + SECONDS_TO_START
        while not server.started:
            assert running.is_alive() and time.monotonic() < give_up, "No server"
            time.sleep(0.02)
        yield server
        server.should_exit = True
        running.join(SECONDS_TO_START)


@pytest.fixture
def site(server: uvicorn.Server, tmp_path, monkeypatch) -> Iterator[str]:
    use_new_database(tmp_path, monkeypatch)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    busy = server.server_state
    give_up = time.monotonic() + SECONDS_TO_FALL_QUIET
    while busy.connections or busy.tasks:
        assert time.monotonic() < give_up, "A page is still talking to the site"
        time.sleep(0.005)


@pytest.fixture
def trouble() -> Iterator[list[str]]:
    seen: list[str] = []
    yield seen
    assert not seen


@pytest.fixture
def open_browser(
    chromium: Browser, site: str, trouble: list[str]
) -> Iterator[OpenBrowser]:
    opened: list[BrowserContext] = []

    def note_console(message: ConsoleMessage) -> None:
        if message.type in ("error", "warning"):
            trouble.append(f"console: {message.text}")

    def note_answer(answer: Response) -> None:
        if answer.status >= 400:
            trouble.append(f"{answer.status}: {answer.request.method} {answer.url}")

    def note_failure(request: Request) -> None:
        if request.failure == GIVEN_UP_BY_THE_PAGE:
            return
        trouble.append(f"failed: {request.url}")

    def watch(page: Page) -> None:
        page.on("pageerror", lambda error: trouble.append(f"script: {error}"))

    def open_one(has_touch: bool = False) -> BrowserContext:
        context = chromium.new_context(
            base_url=site,
            permissions=["clipboard-read", "clipboard-write"],
            has_touch=has_touch,
        )
        context.set_default_timeout(5000)
        context.on("console", note_console)
        context.on("response", note_answer)
        context.on("requestfailed", note_failure)
        context.on("page", watch)
        opened.append(context)
        return context

    yield open_one
    for context in opened:
        context.close()
