import argparse
import sqlite3
import sys
from pathlib import Path

from .config import DATABASE
from .db import Busy
from .parser import InvalidCSV
from .service import Importer


def main(argv: list[str] | None = None, database: Path = DATABASE) -> int:
    parser = argparse.ArgumentParser(description="Import a UTF-8 users CSV")
    parser.add_argument("command", choices=["import"])
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        with args.path.open("rb") as stream:
            summary = Importer(database).import_users(stream)
    except InvalidCSV as exc:
        print(exc.report.model_dump_json(), file=sys.stderr)
    except Busy:
        print("busy", file=sys.stderr)
    except (OSError, sqlite3.Error):
        print("file_or_storage_error", file=sys.stderr)
    else:
        print(summary.model_dump_json())
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
