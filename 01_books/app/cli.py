import argparse
import sys

import httpx
from pydantic import ValidationError

from .config import BUDGET, BUSY_SECONDS, IMPORT_LIMIT, LOCAL, PAGE_LIMIT
from .schemas import BookPage, ErrorResponse, ImportRequest, ImportSummary


def display(page: BookPage) -> None:
    if not page.items:
        print("No books on this page.")
        return
    rows = [("ID", "Title", "Authors", "First published")]
    for item in page.items:
        rows.append((item.work_id, item.title, ", ".join(item.authors) or "Unknown",
                     str(item.first_publish_year or "Unknown")))
    widths = [max(map(len, column)) for column in zip(*rows)]
    for row in rows:
        print("  ".join(value.ljust(width) for value, width in zip(row, widths)).rstrip())


def main(argv: list[str] | None = None, transport: httpx.BaseTransport | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import or list local books")
    commands = parser.add_subparsers(required=True, dest="command")
    imp = commands.add_parser("import")
    imp.add_argument("--query", required=True)
    imp.add_argument("--limit", type=int, default=10)
    listing = commands.add_parser("list")
    listing.add_argument("--limit", type=int, default=25)
    listing.add_argument("--offset", type=int, default=0)
    args = parser.parse_args(argv)
    importing = args.command == "import"
    if importing:
        try:
            body = ImportRequest(query=args.query, limit=args.limit)
        except ValidationError:
            parser.error(f"Use a printable query of 1-100 characters and limit 1-{IMPORT_LIMIT}.")
    elif not 1 <= args.limit <= PAGE_LIMIT or args.offset < 0:
        parser.error(f"Use limit 1-{PAGE_LIMIT} and a nonnegative offset.")
    try:
        with httpx.Client(base_url=LOCAL, transport=transport, trust_env=False,
                          timeout=BUDGET + BUSY_SECONDS + 2) as client:
            if importing:
                response = client.post("/books/import", json=body.model_dump())
            else:
                response = client.get("/books", params=dict(limit=args.limit, offset=args.offset))
            if response.status_code != 200:
                failure = ErrorResponse.model_validate_json(response.content)
                print(failure.message if failure.message.isprintable() else "Service error.",
                      file=sys.stderr)
                return 1
            if importing:
                summary = ImportSummary.model_validate_json(response.content)
                print("  ".join(f"{k}={v}" for k, v in summary.model_dump().items()))
            else:
                display(BookPage.model_validate_json(response.content))
    except (httpx.HTTPError, ValidationError, UnicodeError):
        print("Check the local books server and terminal encoding.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
