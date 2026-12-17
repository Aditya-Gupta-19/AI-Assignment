import json
import sqlite3
from collections.abc import Iterable

from .schemas import Book, BookOut, BookPage

UPSERT = """
INSERT INTO books(work_id, title, authors_json, first_publish_year)
VALUES (?, ?, ?, ?)
ON CONFLICT(work_id) DO UPDATE SET
    title = excluded.title,
    authors_json = CASE WHEN excluded.authors_json = '[]'
                        THEN books.authors_json ELSE excluded.authors_json END,
    first_publish_year = coalesce(excluded.first_publish_year, books.first_publish_year)
"""


def save(db: sqlite3.Connection, books: Iterable[Book]) -> None:
    db.executemany(UPSERT, (
        (b.work_id, b.title, json.dumps(b.authors), b.first_publish_year) for b in books
    ))


def page(db: sqlite3.Connection, limit: int, offset: int) -> BookPage:
    total = db.execute("SELECT count(*) FROM books").fetchone()[0]
    rows = db.execute("""
        SELECT work_id, title, authors_json, first_publish_year FROM books
        ORDER BY title, work_id LIMIT ? OFFSET ?
    """, (limit, min(offset, total)))
    items = [
        BookOut(work_id=key, title=title, authors=json.loads(authors), first_publish_year=year)
        for key, title, authors, year in rows
    ]
    return BookPage(items=items, total=total, limit=limit, offset=offset)
