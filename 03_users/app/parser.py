import csv
import io
from typing import BinaryIO

from pydantic import ValidationError

from .config import ERROR_LIMIT, FILE_LIMIT, ROW_LIMIT
from .schemas import Issue, Rejected, User


class InvalidCSV(Exception):
    def __init__(self, report: Rejected, status: int = 422):
        super().__init__(report.code)
        self.report = report
        self.status = status


def failure(code: str, line: int, status: int = 422) -> InvalidCSV:
    return InvalidCSV(Rejected(code=code, total_errors=1,
                               errors=[Issue(line=line, code=code)]), status)


def check_quotes(text: str) -> None:
    # csv.reader(strict=True) still accepts a quote inside an unquoted field.
    quoted = False
    start = True
    for line, physical in enumerate(io.StringIO(text, newline=""), 1):
        for char in physical:
            if char == '"':
                if not quoted and not start:
                    raise failure("malformed_csv", line)
                quoted = not quoted
                # Two adjacent quotes inside a field cancel each other.
                start = not quoted
            elif not quoted:
                start = char in ",\r\n"


def parse(stream: BinaryIO) -> list[User]:
    raw = stream.read(FILE_LIMIT + 1)
    if len(raw) > FILE_LIMIT:
        raise failure("file_too_large", 0, 413)
    try:
        text = raw.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        prefix = raw[:exc.start].replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        raise failure("invalid_encoding", prefix.count(b"\n") + 1) from exc

    check_quotes(text)
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    users: list[User] = []
    keys: set[str] = set()
    errors: list[Issue] = []
    total = rows = 0
    header = False

    def record(code: str) -> None:
        nonlocal total
        total += 1
        if len(errors) < ERROR_LIMIT:
            errors.append(Issue(line=reader.line_num, code=code))

    try:
        for row in reader:
            if not row:
                continue
            if not header:
                if [cell.strip() for cell in row] != ["name", "email"]:
                    raise failure("invalid_header", reader.line_num)
                header = True
                continue
            rows += 1
            if rows > ROW_LIMIT:
                raise failure("too_many_rows", reader.line_num, 413)
            if len(row) != 2:
                record("column_count")
                continue
            if [cell.strip() for cell in row] == ["name", "email"]:
                record("repeated_header")
                continue
            try:
                user = User(name=row[0], email=row[1])
            except ValidationError as exc:
                for detail in exc.errors(include_input=False):
                    record("invalid_" + str(detail["loc"][0]))
                continue
            if user.email_key in keys:
                record("duplicate_email")
                continue
            keys.add(user.email_key)
            users.append(user)
    except csv.Error:
        # A broken quote can consume subsequent lines. Do not guess where to resume.
        record("malformed_csv")

    if total:
        raise InvalidCSV(Rejected(code="invalid_csv", total_errors=total, errors=errors))
    if not header or not rows:
        raise failure("no_data" if header else "invalid_header", reader.line_num or 1)
    return users
