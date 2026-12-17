from pathlib import Path

DATABASE = Path(__file__).resolve().parents[1] / "var" / "users.sqlite3"
FILE_LIMIT = 1024 * 1024
BODY_LIMIT = FILE_LIMIT + 16 * 1024
ROW_LIMIT = 5000
ERROR_LIMIT = 20
