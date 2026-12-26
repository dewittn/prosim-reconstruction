from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.languages import make_language
from tests.saved_games import use_new_database
from web import translations
from web.app import app

ARCHIVE_PATH = Path(__file__).parent.parent / "archive"
DATA_PATH = ARCHIVE_PATH / "data"


@pytest.fixture
def archive_path() -> Path:
    return ARCHIVE_PATH


@pytest.fixture
def data_path() -> Path:
    return DATA_PATH


@pytest.fixture
def sample_decs_file(data_path: Path) -> Path:
    return data_path / "DECS14.DAT"


@pytest.fixture
def sample_rept_file(data_path: Path) -> Path:
    return data_path / "REPT14.DAT"


@pytest.fixture
def human_readable_report(data_path: Path) -> Path:
    return data_path / "week1.txt"


@pytest.fixture
def languages(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "languages"
    make_language(folder)
    monkeypatch.setattr(translations, "FOLDER", folder)
    return folder


@pytest.fixture
def client(tmp_path, monkeypatch):
    use_new_database(tmp_path, monkeypatch)
    with TestClient(app, follow_redirects=False) as client:
        yield client
