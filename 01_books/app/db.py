import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from .config import BUSY_SECONDS

Factory = Callable[[], sqlite3.Connection]

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    work_id TEXT PRIMARY KEY NOT NULL,
    title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 500),
    authors_json TEXT NOT NULL CHECK(json_valid(authors_json)
                                     AND json_type(authors_json) = 'array'),
    first_publish_year INTEGER CHECK(first_publish_year BETWEEN 1 AND 9999)
) STRICT
"""


def factory(path: Path) -> Factory:
    return lambda: sqlite3.connect(path, timeout=BUSY_SECONDS, isolation_level=None)


@contextmanager
def transaction(connect: Factory, *, write: bool = False) -> Iterator[sqlite3.Connection]:
    db = connect()
    try:
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
    finally:
        db.close()


def initialize(path: Path, connect: Factory) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with transaction(connect, write=True) as db:
        db.execute("CREATE TEMP TABLE capability (id INTEGER) STRICT")
        if db.execute("SELECT json_valid('[]'), json_type('[]')").fetchone() != (1, "array"):
            raise RuntimeError("SQLite JSON functions required")
        db.execute(SCHEMA)
    path.chmod(0o600)
