from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Observation(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    student_id: str = Field(min_length=1, max_length=32)
    score: float = Field(ge=0, le=100)

    @field_validator("student_id")
    @classmethod
    def printable(cls, value: str) -> str:
        if not value.isprintable() or not value.strip():
            raise ValueError("invalid identifier")
        return value.strip()


class Snapshot(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    items: list[Observation] = Field(max_length=30)

    @field_validator("items")
    @classmethod
    def unique(cls, items: list[Observation]) -> list[Observation]:
        if len({item.student_id for item in items}) != len(items):
            raise ValueError("duplicate identifier")
        return items


class Summary(Snapshot):
    model_config = ConfigDict(extra="forbid")
    count: int
    average: float | None = Field(ge=0, le=100)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.count != len(self.items) or (self.average is None) != (self.count == 0):
            raise ValueError("inconsistent summary")
        return self


class ErrorResponse(BaseModel):
    code: str
