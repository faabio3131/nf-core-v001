"""Reviewed daytime attendance for fixed monthly contracts, in local minutes."""

from typing import Annotated

from pydantic import Field

from kordena_fiscal.application.payroll import Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel

Minute = Annotated[int, Field(ge=0, le=1440)]
Cents = Annotated[int, Field(ge=0, le=10**12)]


class WorkDay(ContractModel):
    day: Annotated[int, Field(ge=1, le=31)]
    scheduled: Minute
    punches: list[Minute] = Field(max_length=32)
    bank: Minute = 0
    compensate: Minute = 0
    excused: Minute = 0


class Attendance(ContractModel):
    review: Ref
    rate: Annotated[int, Field(gt=0, le=10**12)]
    days: list[WorkDay] = Field(min_length=1, max_length=31)

    def events(self, opening: int = 0) -> dict[str, int]:
        balance = opening
        extra = missed = worked = 0
        for day in self.days:
            marks = day.punches
            if len(marks) % 2 or any(a >= b for a, b in zip(marks, marks[1:], strict=False)):
                raise ValueError("unpaired or unordered punches")
            duration = sum(b - a for a, b in zip(marks[::2], marks[1::2], strict=True))
            delta = duration - day.scheduled
            if (
                day.bank > max(delta, 0)
                or day.compensate > balance
                or day.compensate + day.excused > max(-delta, 0)
            ):
                raise ValueError("invalid allocation of attendance")
            worked += duration
            balance += day.bank - day.compensate
            extra += max(delta, 0) - day.bank
            missed += max(-delta, 0) - day.compensate - day.excused
        return dict(
            worked_minutes=worked,
            bank_balance=balance,
            absence_minutes=missed,
            overtime_minutes=extra,
        )


class Benefits(ContractModel):
    review: Ref
    vt: Cents
    vr: Cents
    va: Cents
