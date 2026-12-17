import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import SOURCE
from app.fixture_api import app as fixture
from app.main import create_app


def test_snapshot():
    calls = []
    with TestClient(fixture, base_url="http://127.0.0.1:8012") as provider:
        def fetch(request):
            calls.append(str(request.url))
            return httpx.Response(200, content=provider.get("/scores").content)

        with TestClient(create_app(httpx.MockTransport(fetch)),
                        base_url="http://127.0.0.1:8002") as api:
            assert api.get("/scores/summary", headers={"Host": "bad"}).status_code == 400
            result = api.get("/scores/summary").json()
            assert result["count"] == 3
            assert result["average"] == 175 / 3
            assert [item["student_id"] for item in result["items"]] == ["S01","S02","S03"]
            assert calls == [SOURCE]


def request_summary(handler):
    with TestClient(create_app(httpx.MockTransport(handler)),
                    base_url="http://127.0.0.1:8002") as api:
        return api.get("/scores/summary")


@pytest.mark.parametrize("items", [
    None, [None], [{"student_id": "S01"}],
    [{"student_id": "S", "score": 1}] * 2,
    [{"student_id": str(i), "score": 10} for i in range(31)],
    *[[{"student_id": key, "score": 0}] for key in ("", " ", "x"*33, "x\n")],
    *[[{"student_id": "private", "score": value}] for value in (None, True, "5", -1, 101)],
])
def test_bad_snapshot(items):
    result = request_summary(lambda r: httpx.Response(200, json={"items": items}))
    assert result.status_code == 502
    assert result.json() == {"code": "invalid_source"}


@pytest.mark.parametrize("reply,expected", [
    (httpx.Response(200, content=b'{"items":[{"student_id":"x","score":NaN}]}'), 502),
    (httpx.Response(200, content=b'{"items":[]}' + b" " * 1048576), 502),
    (httpx.Response(200, json={}), 502),
    (httpx.Response(200, text="private"), 502),
    (httpx.Response(302, headers={"Location":"http://example.org/"}), 502),
    (httpx.Response(429), 503),
])
def test_failure(reply, expected):
    result = request_summary(lambda r: reply)
    assert result.status_code == expected
    assert "private" not in result.text


def test_timeout():
    def timeout(request):
        raise httpx.ReadTimeout("private")
    assert request_summary(timeout).status_code == 504


def test_empty():
    result = request_summary(lambda r: httpx.Response(200, json={"items":[]}))
    assert result.json() == dict(count=0, average=None, items=[])
