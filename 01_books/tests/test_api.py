import sqlite3
from contextlib import closing

import httpx
import pytest


@pytest.mark.parametrize("data", [
    {}, {"query": " "}, {"query": "x\n"}, {"query": "x"*101}, {"query": 1},
    {"query": "x", "url": "private"}, *[{"query": "x", "limit": n} for n in (0, 26, "2", True, 1.0)]
])
def test_validation(server, offline, data):
    with server(offline) as api:
        response = api.post("/books/import", json=data)
        assert response.status_code == 422
        assert set(response.json()) == {"message", "code"}
        assert "private" not in response.text


def test_local(server, offline):
    with server(offline) as api:
        assert api.get("/books", headers={"Host": "external.org"}).status_code == 400
        assert api.post("/books/import", headers={"Origin":"null"}).status_code == 403
        for query in ("limit=101", "limit=0", "offset=-1"):
            assert api.get("/books?" + query).status_code == 422
        assert api.post("/books/import", content=b"x"*1048577,
                        headers={"Content-Type":"application/json"}).status_code == 413


def test_repeat_restart(server, db, sample, offline):
    def source(request):
        assert request.url.host == "openlibrary.org"
        assert request.url.params["q"] == "a & b"
        assert request.url.params["limit"] == "10"
        return httpx.Response(200, json=sample)

    with server(source) as api:
        for _ in range(2):
            response = api.post("/books/import", json={"query":" a & b "})
            assert response.status_code == 200
            assert response.json() == dict(received=3, accepted=1, invalid=1, duplicate_in_batch=1)
    with closing(sqlite3.connect(db)) as connection:
        assert connection.execute("SELECT work_id,title FROM books").fetchall() == [
            ("OL1W", "O'Brien's Atlas; --")
        ]
    with server(offline) as api:
        assert api.get("/books").json() == dict(items=[
            dict(work_id="OL1W", title="O'Brien's Atlas; --", authors=["Lee, M.", "A. Roy"],
                 first_publish_year=1984)
        ], total=1, limit=25, offset=0)


def test_pagination(server):
    docs = [dict(key=f"OL{i}W", title=t) for i,t in enumerate(["Z","A","A"])]
    with server(lambda r: httpx.Response(200,json={"docs":docs[::-1]})) as api:
        assert api.post("/books/import", json={"query":"x"}).status_code == 200
        page = api.get("/books?limit=1&offset=1").json()
        assert page["total"] == 3
        assert [b["work_id"] for b in page["items"]] == ["OL2W"]
        assert api.get("/books?offset=3").json()["items"] == []
