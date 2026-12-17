import json
import sqlite3
from contextlib import closing

from app.cli import main
from app.config import BODY_LIMIT, FILE_LIMIT


def upload(api, data):
    return api.post("/users/import", files={"file": ("../../ignored.csv", data)})


def rows(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT name,email FROM users ORDER BY id").fetchall()


def test_repeat(sample, path, capsys):
    args = ["import", str(sample)]
    for inserted in (3,0):
        assert main(args, path) == 0
        assert json.loads(capsys.readouterr().out) == dict(received=3, inserted=inserted,
                                                           skipped=3-inserted)
    assert rows(path)[:2] == [("Roy, Mira","mira@example.org"), ("Sam O'Brien","sam+demo@example.org")]
    assert main(["import", "missing.csv"], path) == 1


def test_refresh(api, path, sample):
    assert upload(api, sample.read_bytes()).json()["inserted"] == 3
    data = b"name,email\nOther,MIRA@example.org\nSam,sam@example.org"
    assert upload(api, data).json() == dict(received=2, inserted=1, skipped=1)
    assert rows(path)[0][0] == "Roy, Mira"
    assert len(rows(path)) == 4


def test_rejection(api, path, sample, tmp_path, capsys):
    data = sample.read_bytes().rstrip() + b"\nPrivate,invalid"
    response = upload(api, data)
    assert response.status_code == 422
    assert response.json()["errors"] == [{"line":5,"code":"invalid_email"}]
    assert "Private" not in response.text
    bad = tmp_path / "bad.csv"
    bad.write_bytes(data)
    assert main(["import", str(bad)], path) == 1
    assert "Private" not in capsys.readouterr().err
    assert rows(path) == []


def test_rollback(api, path, sample):
    with closing(sqlite3.connect(path)) as db:
        db.execute("""
            CREATE TRIGGER fail_second BEFORE INSERT ON users
            WHEN (SELECT count(*) FROM users) = 1
            BEGIN SELECT RAISE(ABORT, 'private failure'); END
        """)
    result = upload(api, sample.read_bytes())
    assert result.status_code == 500
    assert result.json() == {"code":"internal"}
    assert rows(path) == []


def test_busy(api, path, sample):
    with closing(sqlite3.connect(path)) as db:
        db.execute("BEGIN IMMEDIATE")
        assert upload(api, sample.read_bytes()).status_code == 503


def test_boundaries(api, path):
    url = "/users/import"
    assert api.post(url, headers={"Origin":"null"}).status_code == 403
    assert api.post(url, headers={"Host":"bad"}).status_code == 400
    assert api.post(url, json={"path":"private"}).status_code == 422
    assert api.post(url, files=[("file",("a",b"x"))]*2).status_code == 422
    assert upload(api, b"x"*(FILE_LIMIT+1)).json()["code"] == "file_too_large"
    result = api.post(url, content=iter([b"x"*BODY_LIMIT,b"x"]),
                      headers={"Content-Type":"multipart/form-data"})
    assert result.status_code == 413
    assert result.json()["code"] == "body_too_large"
    assert rows(path) == []
