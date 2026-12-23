"""R1-FOLHA-057: IRRF of 10% on profits and dividends (Lei 15.270/2025).

Lei 9.250/1995, art. 6º-A, added by Lei 15.270/2025 (DOU 27/11/2025), in force
for payments from January 2026:

- caput: when the same legal entity pays, credits, uses or delivers to the same
  individual more than R$ 50.000,00 of profits or dividends in a month, 10% is
  withheld on the TOTAL amount (not only on the excess);
- §1º: no deduction from the base;
- §2º: with more than one payment in the month the withholding is recalculated
  on the month's total, and what was already withheld is credited;
- §3º: not subject: results up to the 2025 calendar year whose distribution was
  approved by 31/12/2025 and is paid on the terms of the approval act.

This is the payroll integration point (pró-labore and dividends share the same
recipient register); the amounts here are never paid or transmitted.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from kordena_fiscal.application.payroll import Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel

THRESHOLD = 5_000_000  # R$ 50.000,00
RATE_BPS = 1000
START = date(2026, 1, 1)
APPROVAL_CUTOFF = date(2025, 12, 31)

Cents = Annotated[int, Field(gt=0, le=10**14)]


class Distribution(ContractModel):
    payer_cnpj: Annotated[str, Field(pattern=r"^[0-9]{14}$")]
    beneficiary_cpf: Annotated[str, Field(pattern=r"^[0-9]{11}$")]
    paid_on: date
    amount: Cents
    kind: Literal["profit", "dividend"]
    # §3º: results up to 2025, approved by 31/12/2025, paid as the act set.
    results_year: Annotated[int, Field(ge=1990, le=2100)]
    approved_on: date
    approval_act: Ref
    paid_as_approved: bool = Field(strict=True)

    @model_validator(mode="after")
    def _dates(self) -> Self:
        if self.approved_on > self.paid_on:
            raise ValueError("payment before its approval")
        return self

    def grandfathered(self) -> bool:
        return (
            self.results_year <= 2025
            and self.approved_on <= APPROVAL_CUTOFF
            and self.paid_as_approved
        )


def monthly_withholding(payments: list[Distribution]) -> dict[str, object]:
    """Withholding of one month for one payer and one beneficiary (art. 6º-A §2º).

    ``payments`` are all the month's payments in order; the result gives the
    total due for the month and, per payment, the amount to withhold now (the
    month's due so far minus what earlier payments withheld).
    """
    if not payments:
        raise ValueError("no payment")
    first = payments[0]
    month = (first.paid_on.year, first.paid_on.month)
    if any(
        (p.payer_cnpj, p.beneficiary_cpf, (p.paid_on.year, p.paid_on.month))
        != (first.payer_cnpj, first.beneficiary_cpf, month)
        for p in payments
    ):
        raise ValueError("one payer, one beneficiary and one month at a time")
    if any(b.paid_on < a.paid_on for a, b in zip(payments, payments[1:], strict=False)):
        raise ValueError("payments in date order")
    if first.paid_on < START:
        raise ValueError("art. 6º-A applies from January 2026")
    total = withheld = 0
    steps = []
    for p in payments:
        if not p.grandfathered():
            total += p.amount
        due = total * RATE_BPS // 10000 if total > THRESHOLD else 0
        now = max(0, due - withheld)
        withheld += now
        steps.append(
            dict(
                paid_on=p.paid_on.isoformat(),
                amount=p.amount,
                exempt_section_3=p.grandfathered(),
                month_base=total,
                withhold_now=now,
            )
        )
    return dict(
        base=total,
        due=withheld,
        rate_bps=RATE_BPS,
        threshold=THRESHOLD,
        payments=steps,
        legal_basis="Lei 9.250/1995 art. 6º-A (Lei 15.270/2025)",
        payment_authorized=False,
        transmitted=False,
    )
