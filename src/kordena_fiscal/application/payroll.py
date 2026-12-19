"""T23. Scoped department records, without calculations or transmission."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from kordena_fiscal.domain.payroll import Engagement, EngagementKind, PayBasis, WorkerLinks
from kordena_fiscal.domain.primitives import ExecutionScope

Ref = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
Label = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$")]
Kind = Literal["worker", "contract", "rubric"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)
    code: Ref
    name: Label


class Worker(Record):
    category: Literal["worker"]


class Dated(Record):
    start: date
    end: date | None = None

    @field_validator("start", "end", mode="before")
    @classmethod
    def calendar_only(cls, value: object) -> object:
        if value is None or type(value) is date:
            return value
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError("Expected YYYY-MM-DD")
        return value

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.end and self.end < self.start:
            raise ValueError("Invalid interval")
        return self


class Contract(Dated):
    category: Literal["contract"]
    worker: Ref
    kind: EngagementKind
    bases: tuple[PayBasis, ...] = Field(min_length=1, max_length=3)

    def engagement(self, scope: ExecutionScope) -> Engagement:
        return Engagement(
            scope, self.worker, self.code, self.kind, frozenset(self.bases), self.start, self.end
        )


class Rubric(Dated):
    category: Literal["rubric"]
    nature: Annotated[str, Field(pattern=r"^[0-9]{4}$")]


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0, strict=True, le=2147483646)
    record: Worker | Contract | Rubric = Field(discriminator="category")


class Conflict(Exception):
    pass


def check_links(scope: ExecutionScope, record: Contract, existing: list[Contract]) -> None:
    if len(set(record.bases)) != len(record.bases):
        raise Conflict("DUPLICATE_PAY_BASIS")
    links = tuple(c.engagement(scope) for c in existing if c.code != record.code)
    WorkerLinks(scope, record.worker, (*links, record.engagement(scope)))


class Archive(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(gt=0, strict=True, le=2147483646)
    category: Kind
    code: Ref
