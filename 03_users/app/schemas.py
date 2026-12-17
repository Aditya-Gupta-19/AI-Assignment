from pydantic import BaseModel, ConfigDict, EmailStr, field_validator


class Model(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class User(Model):
    name: str
    email: EmailStr

    @field_validator("name")
    @classmethod
    def printable(cls, value: str) -> str:
        if not value.isprintable() or not 1 <= len(value.strip()) <= 120:
            raise ValueError("invalid_name")
        return value.strip()

    @property
    def email_key(self) -> str:
        return self.email.casefold()


class ImportSummary(Model):
    received: int
    inserted: int
    skipped: int


class Issue(Model):
    line: int
    code: str


class ErrorResponse(Model):
    code: str


class Rejected(ErrorResponse):
    total_errors: int
    errors: list[Issue]
