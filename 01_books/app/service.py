from pydantic import ValidationError

from . import repository
from .client import Library, ProviderError
from .db import Factory, transaction
from .schemas import Book, BookPage, ImportRequest, ImportSummary, SourceWork


def normalize(docs: list[object]) -> tuple[list[Book], ImportSummary]:
    unique: dict[str, Book] = {}
    invalid = duplicates = 0
    for raw in docs:
        try:
            work = SourceWork.model_validate(raw)
        except ValidationError:
            invalid += 1
            continue
        if work.key in unique:
            duplicates += 1
            continue
        unique[work.key] = Book(work_id=work.key, title=work.title,
                                authors=list(dict.fromkeys(work.author_name or [])),
                                first_publish_year=work.first_publish_year)
    return list(unique.values()), ImportSummary(
        received=len(docs), accepted=len(unique), invalid=invalid, duplicate_in_batch=duplicates
    )


class Books:
    def __init__(self, connect: Factory, library: Library):
        self.connect = connect
        self.library = library

    def import_books(self, request: ImportRequest) -> ImportSummary:
        books, summary = normalize(self.library.search(request))
        if summary.received and not books:
            raise ProviderError
        if books:
            with transaction(self.connect, write=True) as db:
                repository.save(db, books)
        return summary

    def list_books(self, limit: int, offset: int) -> BookPage:
        with transaction(self.connect) as db:
            return repository.page(db, limit, offset)
