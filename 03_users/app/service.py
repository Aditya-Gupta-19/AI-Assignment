from pathlib import Path
from typing import BinaryIO

from . import db, repository
from .parser import parse
from .schemas import ImportSummary


class Importer:
    def __init__(self, path: Path):
        self.path = path
        db.initialize(path)

    def import_users(self, stream: BinaryIO) -> ImportSummary:
        users = parse(stream)
        with db.transaction(self.path) as connection:
            inserted = repository.insert(connection, users)
        return ImportSummary(received=len(users), inserted=inserted, skipped=len(users) - inserted)
