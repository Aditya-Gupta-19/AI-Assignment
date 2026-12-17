from datetime import date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from .config import IMPORT_LIMIT


def clean(value: str) -> str:
    if not value.isprintable() or not value.strip():
        raise ValueError("Expected printable text")
    return value.strip()


Text = Annotated[str, AfterValidator(clean)]
Title = Annotated[Text, Field(max_length=500)]
WorkID = Annotated[str, Field(pattern=r"^OL[0-9]+W$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class ImportRequest(StrictModel):
    query: Annotated[Text, Field(max_length=100)]
    limit: int = Field(default=10, ge=1, le=IMPORT_LIMIT)


class SearchEnvelope(BaseModel):
    model_config = ConfigDict(strict=True)
    docs: list[object]


def bare_id(value: object) -> object:
    return value.removeprefix("/works/") if isinstance(value, str) else value


class SourceWork(BaseModel):
    model_config = ConfigDict(strict=True)
    key: Annotated[WorkID, BeforeValidator(bare_id)]
    title: Title
    author_name: list[Text] | None = None
    first_publish_year: int | None = None

    @field_validator("first_publish_year")
    @classmethod
    def check_year(cls, year: int | None) -> int | None:
        if year is not None and not 1 <= year <= date.today().year:
            raise ValueError("Year outside sample")
        return year


class Book(StrictModel):
    work_id: WorkID
    title: Title
    authors: list[Text]
    first_publish_year: int | None


class BookOut(StrictModel):
    work_id: WorkID
    title: Title
    authors: list[Text]
    first_publish_year: int | None


class ImportSummary(StrictModel):
    received: int
    accepted: int
    invalid: int
    duplicate_in_batch: int


class BookPage(StrictModel):
    items: list[BookOut]
    total: int
    limit: int
    offset: int


class ErrorResponse(StrictModel):
    code: str
    message: str
