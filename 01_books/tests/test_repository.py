import sqlite3
from contextlib import closing

import httpx


def test_refresh(server, sample):
    batches = iter([sample, {"docs":[{"key":"OL1W","title":"Updated","author_name":None}]}])
    with server(lambda r: httpx.Response(200,json=next(batches))) as api:
        for _ in range(2):
            assert api.post("/books/import", json={"query":"x"}).status_code == 200
        assert api.get("/books").json()["items"] == [
            dict(work_id="OL1W", title="Updated", authors=["Lee, M.", "A. Roy"],
                 first_publish_year=1984)
        ]


def test_rollback(server, db):
    docs = [{"key":"OL1W","title":"First"}, {"key":"OL2W","title":"Second"}]
    with server(lambda r: httpx.Response(200,json={"docs":docs})) as api:
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("""
                CREATE TRIGGER forced BEFORE INSERT ON books
                WHEN NEW.work_id = 'OL2W' AND (SELECT count(*) FROM books) = 1
                BEGIN SELECT RAISE(ABORT, 'private failure'); END
            """)
        response = api.post("/books/import", json={"query":"x"})
        assert response.status_code == 500
        assert "private" not in response.text
        assert api.get("/books").json()["total"] == 0


def test_busy(server, db, sample):
    with server(lambda r: httpx.Response(200,json=sample)) as api:
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            response = api.post("/books/import", json={"query":"x"})
            assert response.status_code == 503
            assert response.json()["code"] == "busy"
