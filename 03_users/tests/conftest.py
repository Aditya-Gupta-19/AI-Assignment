from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data" / "users.sqlite3"


@pytest.fixture
def sample():
    return Path(__file__).resolve().parents[1] / "fixtures" / "users.csv"


@pytest.fixture
def api(path):
    with TestClient(create_app(path), base_url="http://127.0.0.1:8003") as client:
        yield client
