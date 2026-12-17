import httpx
import pytest

from app import client


@pytest.mark.parametrize("reply", [
    httpx.Response(200, content=b"{"),
    httpx.Response(200, content=b'{"docs":[],"extra":NaN}'),
    httpx.Response(200, json={}),
    httpx.Response(200, json={"docs": None}),
    httpx.Response(302, headers={"Location":"https://example.org"}),
    httpx.Response(200, content=b'{"docs":[]}' + b" "*1048576),
    httpx.Response(500, text="private"),
])
def test_provider_failure(server, reply):
    def handler(request):
        assert request.url.host == "openlibrary.org"
        return reply
    with server(handler) as api:
        result = api.post("/books/import", json={"query":"x"})
        assert result.status_code == 502
        assert "private" not in result.text


def test_throttle(server):
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After":"60"})
    with server(handler) as api:
        for _ in range(2):
            assert api.post("/books/import", json={"query":"x"}).status_code == 503
        assert len(calls) == 1


def test_timeout(server):
    def timeout(request):
        raise httpx.ReadTimeout("private")
    with server(timeout) as api:
        result = api.post("/books/import", json={"query":"x"})
        assert result.status_code == 504
        assert "private" not in result.text


def test_spacing_consumes_budget(server, monkeypatch):
    monkeypatch.setattr(client, "BUDGET", 0.5)
    with server(lambda r: httpx.Response(200,json={"docs":[]})) as api:
        assert api.post("/books/import", json={"query":"x"}).status_code == 200
        assert api.post("/books/import", json={"query":"x"}).status_code == 504


def test_stream_limit(server):
    def chunks():
        yield b'{"docs":[]}'
        yield b" " * 1048576
        pytest.fail("Read beyond response budget")

    with server(lambda r: httpx.Response(200, content=chunks())) as api:
        assert api.post("/books/import", json={"query": "x"}).status_code == 502
