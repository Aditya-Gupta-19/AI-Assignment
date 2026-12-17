import sqlite3

from .schemas import User


def insert(db: sqlite3.Connection, users: list[User]) -> int:
    result = db.executemany("""
        INSERT INTO users(name, email, email_key) VALUES (?, ?, ?)
        ON CONFLICT(email_key) DO NOTHING
    """, ((u.name, u.email, u.email_key) for u in users))
    return result.rowcount
