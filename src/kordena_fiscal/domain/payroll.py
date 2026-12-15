"""Internal payroll identities and dates. No statutory codes or payroll calculations."""

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from .errors import FiscalValidationError
from .primitives import ExecutionScope, _required_text


class EngagementKind(StrEnum):
    CLT = "clt"
    PARTNER = "pro_labore"
    INDEPENDENT = "rpa"
    INTERMITTENT = "intermittent"
    APPRENTICE = "apprentice"
    INTERN = "intern"


class PayBasis(StrEnum):
    FIXED = "fixed"
    HOURLY = "hourly"
    COMMISSION = "commission"


def _identifier(value: str) -> str:
    if not isinstance(value, str):
        raise FiscalValidationError("Invalid payroll reference")
    return _required_text(value, "payroll reference")


@dataclass(frozen=True, slots=True)
class Engagement:
    scope: ExecutionScope
    worker_id: str = field(repr=False)
    contract_id: str = field(repr=False)
    kind: EngagementKind
    bases: frozenset[PayBasis]
    start: date
    end: date | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "worker_id", _identifier(self.worker_id))
        object.__setattr__(self, "contract_id", _identifier(self.contract_id))
        if not isinstance(self.scope, ExecutionScope) or not isinstance(self.kind, EngagementKind):
            raise FiscalValidationError("Invalid engagement")
        if (
            not isinstance(self.bases, frozenset)
            or not self.bases
            or not all(isinstance(item, PayBasis) for item in self.bases)
        ):
            raise FiscalValidationError("Invalid pay components")
        if type(self.start) is not date or (
            self.end is not None and (type(self.end) is not date or self.end < self.start)
        ):
            raise FiscalValidationError("Invalid engagement dates")


@dataclass(frozen=True, slots=True)
class WorkerLinks:
    """A worker can have overlapping engagements within one authoritative partition."""

    scope: ExecutionScope
    worker_id: str = field(repr=False)
    links: tuple[Engagement, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "worker_id", _identifier(self.worker_id))
        if not isinstance(self.scope, ExecutionScope) or not isinstance(self.links, tuple):
            raise FiscalValidationError("Invalid worker links")
        seen: set[str] = set()
        for link in self.links:
            if (
                not isinstance(link, Engagement)
                or link.scope.identity_material != self.scope.identity_material
                or link.worker_id != self.worker_id
                or link.contract_id in seen
            ):
                raise FiscalValidationError("Incompatible or duplicate engagement")
            seen.add(link.contract_id)

    def active_on(self, day: date) -> tuple[Engagement, ...]:
        if type(day) is not date:
            raise FiscalValidationError("Expected calendar date")
        return tuple(
            link
            for link in self.links
            if link.start <= day and (link.end is None or day <= link.end)
        )
