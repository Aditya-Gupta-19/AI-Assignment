import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 120),
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE
) STRICT
"""


class Busy(Exception):
    pass


@contextmanager
def transaction(path: Path) -> Iterator[sqlite3.Connection]:
    db = sqlite3.connect(path, timeout=3, isolation_level=None)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    except sqlite3.OperationalError as exc:
        if getattr(exc, "sqlite_errorcode", 0) & 255 in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise Busy from exc
        raise
    finally:
        db.close()


def initialize(path: Path) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with transaction(path) as db:
        db.execute(SCHEMA)
    path.chmod(0o600)
