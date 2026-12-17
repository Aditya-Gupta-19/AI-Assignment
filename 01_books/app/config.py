from pathlib import Path

DATABASE = Path(__file__).resolve().parents[1] / "var" / "books.sqlite3"
SOURCE = "https://openlibrary.org/search.json"
LOCAL = "http://127.0.0.1:8001"
MAX_BYTES = 1024 * 1024
BUDGET = 12.0
BUSY_SECONDS = 3
IMPORT_LIMIT = 25
PAGE_LIMIT = 100
