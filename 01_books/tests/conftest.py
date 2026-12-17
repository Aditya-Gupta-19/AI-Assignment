import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def sample():
    path = Path(__file__).resolve().parents[1] / "fixtures/books.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def db(tmp_path):
    return tmp_path / "private" / "books.sqlite3"


@pytest.fixture
def server(db):
    def make(handler):
        return TestClient(create_app(db, httpx.MockTransport(handler)),
                          base_url="http://127.0.0.1:8001")
    return make


@pytest.fixture
def offline():
    def fail(request):
        pytest.fail("Unexpected upstream request")
    return fail
