"""Ordinary CLT events, amounts in cents. No submission or payment side effects.

R1-FOLHA-002: the exercise is never assumed. INSS, IRRF and FGTS come from the
parameter version valid on the event competence (``payroll_parameters.select``)
and calendar limits (13º deadlines, December cut, next-year projection) derive
from the event year. A competence without official parameters fails closed.
"""

from calendar import monthrange
from collections.abc import Sequence
from datetime import date, timedelta
from fractions import Fraction
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, model_validator

from kordena_fiscal.application.payroll import Contract, Label, Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.payroll import EngagementKind
from kordena_fiscal.tax.monthly_payroll import (
    Amount,
    Person,
    employee_inss,
    fgts_due,
    withholding,
)
from kordena_fiscal.tax.payroll_parameters import PayrollParameters, select
from kordena_fiscal.tax.quarterly_simulation import rounded


def calendar_day(value: object) -> date:
    if type(value) is date:
        return value
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("ISO date required")
    return date.fromisoformat(value)


Day = Annotated[date, BeforeValidator(calendar_day)]
Days = Annotated[int, Field(ge=0, le=366)]
Months = Annotated[int, Field(ge=0, le=12)]
Positive = Annotated[int, Field(gt=0, le=10**12)]
ONE = timedelta(days=1)


class Vacation(ContractModel):
    kind: Literal["individual", "collective"]
    start: Day
    days: Annotated[int, Field(ge=1, le=30)]
    acquisition: Day
    absences: Days
    sell: Annotated[int, Field(ge=0, le=10)]
    agreement: Ref | None = None
    group: Ref | None = None
    notice: Day
    calendar_review: Ref
    rest_and_holidays: list[Day] = Field(max_length=366)
    social_base_before: Amount = 0


class Christmas(ContractModel):
    kind: Literal["first", "second"]
    start: Day
    excluded_months: list[Annotated[int, Field(ge=1, le=12)]] = Field(max_length=12)
    external_advance: Amount = 0
    advance_evidence: Ref | None = None
    # R1-FOLHA-050 (closure): see ``Termination.reinstatement_review``.
    reinstatement_review: Ref | None = None


class Leave(ContractModel):
    kind: Literal["illness", "accident"]
    start: Day
    days: Annotated[int, Field(ge=1, le=366)]
    episode: Ref
    medical_reference: Ref


PATERNITY_2027 = date(2027, 1, 1)
PATERNITY_2028 = date(2028, 1, 1)
PATERNITY_2029 = date(2029, 1, 1)


class FiscalTargetEvidence(ContractModel):
    """R1-FOLHA-048: official evidence that unlocks the 20-day paternity period.

    Lei 15.371/2026 art. 11 §§1º-2º ties the 20 days to the LDO fiscal target being
    met; when it is not, the 20 days start in the second exercise after it is met.
    ``start`` is the first day of the 20 days as the official act states it, never
    inferred. The registry below stays empty until such an act exists and has been
    reviewed; while it is empty a start date in 2029 or later is refused.
    """

    start: Day
    act: Ref
    review: Ref

    @model_validator(mode="after")
    def _not_before_2029(self) -> "FiscalTargetEvidence":
        if self.start < PATERNITY_2029:
            raise ValueError("the 20-day period never starts before 01/01/2029")
        return self


# Versioned and governed: filled only by a reviewed change that cites the official act.
PATERNITY_TWENTY_DAYS_FROM: FiscalTargetEvidence | None = None


def paternity_days(
    start: date, evidence: "FiscalTargetEvidence | None" = None
) -> tuple[int, int]:
    """R1-FOLHA-046: dias da licença-paternidade (legal, com Empresa Cidadã) pela data de início.

    - Até 31/12/2026: 5 dias (CF/88, ADCT art. 10 §1º) e +15 da Empresa Cidadã
      (Lei 11.770/2008, art. 1º, II).
    - Lei 15.371/2026 (DOU 01/04/2026, vigência 01/01/2027, art. 14), art. 11: 10 dias a
      partir de 01/01/2027 e 15 a partir de 01/01/2028; o art. 10 mantém +15 dias da
      Empresa Cidadã além do período obrigatório.
    - 20 dias a partir de 01/01/2029 só valem se a meta fiscal da LDO for cumprida
      (art. 11, §§ 1º e 2º): sem confirmação oficial, o motor recusa em vez de supor.
    """
    twenty = PATERNITY_TWENTY_DAYS_FROM or evidence
    if start >= PATERNITY_2029 and (twenty is None or start < twenty.start):
        raise ValueError(
            "paternity leave from 2029 depends on Lei 15.371/2026 art. 11 §§1º-2º (R1-FOLHA-046)"
        )
    legal = (
        20
        if twenty is not None and start >= twenty.start
        else 15
        if start >= PATERNITY_2028
        else 10
        if start >= PATERNITY_2027
        else 5
    )
    return legal, legal + 15


# R1-FOLHA-048: kinds created by Lei 15.371/2026 (vigência 01/01/2027, art. 14).
BENEFIT_2027 = ("paternity_inss", "paternity_equivalent")
# R1-FOLHA-033/048: kinds whose legal period the Previdência pays directly; the
# monthly close pays no salary for those days (no double payment).
PAID_BY_SOCIAL_SECURITY = ("adoption", "paternity_inss")


class Absence(ContractModel):
    """R1-FOLHA-012: maternity, paternity and unpaid leave (separate from ``Leave``).

    Kept apart so the facts and digests of the certified illness/accident events
    stay byte-for-byte. ``extension`` is the evidence of the employer's adhesion
    to the Programa Empresa Cidadã (Lei 11.770/2008) and is only accepted for the
    extended periods.
    """

    kind: Literal[
        "maternity",
        "miscarriage",
        "paternity",
        "unpaid",
        "adoption",
        "paternity_inss",
        "paternity_equivalent",
    ]
    start: Day
    days: Annotated[int, Field(ge=1, le=366)]
    evidence: Ref
    extension: Ref | None = None
    # R1-FOLHA-048 (closure): the official act confirming the LDO target (Lei
    # 15.371/2026 art. 11 §§1º-2º) attached by the employer; never inferred.
    fiscal_target: FiscalTargetEvidence | None = None
    # R1-FOLHA-058: maternity facts. ``birth`` and ``discharge`` (the later of the
    # mother's and the newborn's hospital discharge) apply Lei 15.222/2025 (CLT art.
    # 392 §7º; Lei 8.213 art. 71 §3º): with more than two weeks of hospitalization
    # after the birth the benefit covers it and 120 more days after the discharge,
    # minus the days taken before the birth. ``medical_extension_days`` is the CLT
    # art. 392 §2º extension (two weeks before and/or after) on a medical
    # certificate (``medical_evidence``).
    birth: Day | None = None
    discharge: Day | None = None
    medical_extension_days: Literal[0, 14, 28] | None = None
    medical_evidence: Ref | None = None

    def legal_days(self) -> int:
        """Days of the legal period (without Empresa Cidadã) for this absence."""
        if self.kind != "maternity":
            return {
                "adoption": 120,
                "paternity_equivalent": 120,
                "miscarriage": 14,
            }.get(self.kind) or paternity_days(self.start, self.fiscal_target)[0]
        days = 120 + (self.medical_extension_days or 0)
        if self.birth is not None and self.discharge is not None:
            hospital = (self.discharge - self.birth).days
            if hospital > 14:
                days += hospital
        return days

    @model_validator(mode="after")
    def _maternity(self) -> "Absence":
        maternity_only = (self.birth, self.discharge, self.medical_extension_days)
        if self.kind != "maternity" and any(x is not None for x in maternity_only):
            raise ValueError("birth, discharge and medical extension only for maternity")
        if self.fiscal_target is not None and self.kind not in ("paternity", "paternity_inss"):
            raise ValueError("the fiscal target evidence only for the paternity leave")
        if bool(self.medical_extension_days) != (self.medical_evidence is not None):
            raise ValueError("the CLT art. 392 §2º extension requires the medical certificate")
        if self.discharge is not None and (self.birth is None or self.discharge < self.birth):
            raise ValueError("the discharge needs the birth and cannot precede it")
        if self.birth is not None and not 0 <= (self.birth - self.start).days <= 28:
            # Lei 8.213 art. 71: the benefit starts up to 28 days before the birth.
            raise ValueError("maternity starts between 28 days before the birth and the birth")
        return self

    @model_validator(mode="after")
    def _period(self) -> "Absence":
        if self.kind in BENEFIT_2027 and self.start < PATERNITY_2027:
            raise ValueError(f"{self.kind} leave exists from 01/01/2027 (Lei 15.371/2026)")
        if self.kind in ("paternity_inss", "paternity_equivalent") and self.extension:
            raise ValueError(f"{self.kind} leave has no Empresa Cidadã extension (R1-FOLHA-048)")
        legal = self.legal_days() if self.kind == "maternity" else 120
        allowed = {
            "maternity": (legal, legal + 60),
            "adoption": (120, 180),
            "paternity": paternity_days(self.start, self.fiscal_target),
            "paternity_inss": paternity_days(self.start, self.fiscal_target),
            "paternity_equivalent": (120, 0),
            "miscarriage": (14, 0),
        }.get(self.kind)
        if allowed is None:
            if self.extension is not None:
                raise ValueError("unpaid leave has no Empresa Cidadã extension")
        elif self.days != allowed[bool(self.extension)]:
            raise ValueError(
                f"{self.kind} leave lasts {allowed[0]} days, or {allowed[1]} with Empresa Cidadã"
            )
        return self


class Convocation(ContractModel):
    """R1-FOLHA-013: one service period of an intermittent employee (CLT art. 452-A).

    ``method_review`` is the DP/accountant validation of the proportional method
    (1/12 of the period's pay for vacation and 13º), which neither the CLT nor
    Portaria MTP 671/2021 spells out; without it nothing is calculated.
    """

    kind: Literal["convocation"]
    start: Day
    end: Day
    remuneration: Positive
    weekly_rest: Amount = 0
    additions: Amount = 0
    method_review: Ref
    notice: Ref

    @model_validator(mode="after")
    def _period(self) -> "Convocation":
        # Portaria MTP 671/2021, art. 32: no parcel is stipulated beyond one month.
        if not self.start <= self.end or (self.end - self.start).days > 30:
            raise ValueError("a convocation period lasts at most one month")
        return self


class Rest(ContractModel):
    """R1-FOLHA-013: férias do intermitente (CLT art. 452-A §9º).

    After each 12 months the employee may rest one month in the following 12,
    without being convoked; the pay was settled with each convocation (§6º, II).
    Splitting in up to three periods needs prior agreement (Portaria MTP
    671/2021, art. 31; CLT art. 134 §1º).
    """

    kind: Literal["intermittent_vacation"]
    start: Day
    days: Annotated[int, Field(ge=5, le=30)]
    acquisition: Day
    notice: Ref
    agreement: Ref | None = None


class Recess(ContractModel):
    """R1-FOLHA-018: recesso do estagiário (Lei 11.788/2008, art. 13).

    ``cycle`` opens the 12-month period; under one year the recess is
    proportional (§2º), a method the law leaves open, so ``method_review``
    records the DP validation of 2,5 days per completed month.
    """

    kind: Literal["recess"]
    start: Day
    days: Annotated[int, Field(ge=1, le=30)]
    cycle: Day
    method_review: Ref
    commitment: Ref


class CessionStart(ContractModel):
    """R1-FOLHA-042: start of the cession of a CLT employee to another employer.

    ``payer`` records who pays the remuneration during the cession, the fact the
    eSocial S-2231 reports as respRemun (S = this employer, N = the cessionary).
    With ``cessionary`` this employer pays no salary for the ceded days, so the
    monthly close (T24) refuses pay lines for them; leaves, vacation and
    termination wait until the end of the cession is recorded.
    """

    kind: Literal["cession"]
    start: Day
    cessionary_cnpj: Annotated[str, Field(pattern=r"^[0-9]{14}$")]
    payer: Literal["employer", "cessionary"]
    agreement: Ref


class CessionEnd(ContractModel):
    """R1-FOLHA-042: last day of the open cession (dtTermCessao of S-2231)."""

    kind: Literal["cession_end"]
    start: Day
    agreement: Ref


class Pregnancy(ContractModel):
    """R1-FOLHA-058: confirmation of pregnancy (ADCT art. 10, II, "b").

    Opens the job stability that lasts until five months after the birth; the
    birth comes with the maternity leave. Only the date and the evidence are
    kept: no health data.
    """

    kind: Literal["pregnancy"]
    start: Day
    evidence: Ref


class AccidentAllowance(ContractModel):
    """R1-FOLHA-059: auxílio-acidente granted by the INSS (Lei 8.213/1991 art. 86).

    It is an indemnity the Previdência pays every month, from the day after the
    end of the auxílio-doença, without leave and together with the salary (§§2º
    e 3º). The employer pays nothing and the contract is not suspended: the
    receipt records it so the DP knows the benefit and the art. 118 stability.
    """

    kind: Literal["accident_allowance"]
    start: Day
    inss_benefit: Ref
    evidence: Ref


class Termination(ContractModel):
    kind: Literal[
        "dismissal",
        "resignation",
        "cause",
        "agreement",
        "expiry",
        # R1-FOLHA-022: CLT art. 433, I and III (eSocial Tabela 19, motivos 41 e 42).
        "apprentice_performance",
        "apprentice_school",
    ]
    start: Day
    notice: Literal["worked", "indemnified", "waived", "unserved", "none"]
    notice_date: Day
    balance_days: Annotated[int, Field(ge=0, le=30)]
    vacation_cycle: Day
    earned_days: Days
    overdue_days: Days
    absences: Days
    fgts_termination_base: Amount
    fund_statement: Ref
    excluded_months: list[Annotated[int, Field(ge=1, le=12)]] = Field(max_length=12)
    advances: Amount = 0
    social_base_before: Amount = 0
    prior_taxable: Amount = 0
    prior_irrf: Amount = 0
    prior_inss: Amount = 0
    external_advance: Amount = 0
    advance_evidence: Ref | None = None
    category_code: Ref
    union: Label
    cause_code: Ref
    # R1-FOLHA-022: original term of an apprenticeship ended early by the employer
    # without cause (CLT art. 479, half of the pay up to the term).
    contract_term: Day | None = None
    # R1-FOLHA-050 (closure): DP review that nets the 13º settled by the reverted
    # termination; without it the event stays blocked (REINSTATEMENT_BONUS_REVIEW).
    reinstatement_review: Ref | None = None


class Reintegration(ContractModel):
    """R1-FOLHA-043: reintegração (eSocial S-2298) of the same contract after a termination.

    The termination receipt and its S-2299 stay as they are (history is never
    erased); this event reopens the same matrícula. ``start`` is the effective
    return (dtEfetRetorno) and ``effective`` the start of the financial effects
    (dtEfeito). The decision, the court case (type 1) or the amnesty law (type 2)
    are recorded, never inferred. Back pay and any offset come only from the
    decision or agreement with their own evidence: nothing is offset automatically,
    and the amounts are not spread over past competences here (S-1200 infoPerAnt
    or S-2500 depend on the decision, R1-FOLHA-043 residual).
    """

    kind: Literal["reinstatement"]
    start: Day
    effective: Day
    type: Literal["1", "2", "9"]
    court_case: Annotated[str, Field(pattern=r"^[0-9]{20}$")] | None = None
    amnesty_law: Annotated[str, Field(min_length=1, max_length=13)] | None = None
    decision: Ref
    termination: Ref
    back_pay: Amount = 0
    back_pay_evidence: Ref | None = None
    offsets: Amount = 0
    offset_evidence: Ref | None = None

    @model_validator(mode="after")
    def _facts(self) -> "Reintegration":
        if self.effective > self.start:
            raise ValueError("financial effects start on or before the effective return")
        if (self.type == "1") != (self.court_case is not None):
            raise ValueError("type 1 (judicial) requires the court case and only then")
        if (self.type == "2") != (self.amnesty_law is not None):
            raise ValueError("type 2 (amnesty) requires the law and only then")
        if bool(self.back_pay) != (self.back_pay_evidence is not None):
            raise ValueError("back pay requires its evidence")
        if bool(self.offsets) != (self.offset_evidence is not None):
            raise ValueError("an offset requires its own legal basis; none is automatic")
        if self.offsets > self.back_pay:
            raise ValueError("offsets cannot exceed the back pay of the decision")
        return self


class AveragePolicy(ContractModel):
    """R1-FOLHA-034: one reviewed version of the intermittent average (art. 37)."""

    version: Annotated[str, Field(min_length=1, max_length=40)]
    parcels: list[Literal["remuneration", "weekly_rest", "additions"]] = Field(
        min_length=1, max_length=3
    )
    divisor: Literal["months_with_pay", "contract_months"]
    basis: Ref
    review: Ref
    # R1-FOLHA-049: the length of the indemnified notice (and so the S-2299
    # {dtProjFimAPI}) is part of the reviewed policy, because neither art. 37 nor
    # the MOS says whether Lei 12.506/2011 applies to the intermittent contract.
    # Without it an indemnified notice is refused; the engine never picks one.
    notice_length: Literal["proportional_12506", "thirty_days"] | None = None


class IntermittentTermination(ContractModel):
    """R1-FOLHA-034: rescisão do contrato intermitente (Portaria MTP 671/2021, art. 37).

    Art. 37 bases the rescission amounts and the notice on the average of the
    amounts received during the intermittent contract, without fixing which
    parcels or which divisor. The 12-month formula of MP 808/2017 (expired) and
    Portaria 349/2018 (revoked) is not reused. ``policy`` names a version of
    ``INTERMITTENT_AVERAGE_POLICIES``; while the registry has no professionally
    reviewed version the event is refused, and the user never picks a formula.
    """

    kind: Literal["intermittent_termination"]
    reason: Literal["dismissal", "resignation", "cause", "agreement", "expiry"]
    start: Day
    notice: Literal["indemnified", "worked", "waived", "none"]
    policy: Annotated[str, Field(min_length=1, max_length=40)]
    fgts_termination_base: Amount = 0
    fund_statement: Ref | None = None
    cause_code: Annotated[str, Field(pattern=r"^[0-9]{2}$")]
    # R1-FOLHA-034 (closure): the employer's own reviewed policy travels with the
    # event and is sealed in the receipt (``basis`` and ``review`` are mandatory),
    # so each client configures its accountant's method without a code change.
    reviewed_policy: AveragePolicy | None = None

    @model_validator(mode="after")
    def _notice(self) -> "IntermittentTermination":
        if self.reviewed_policy is not None and self.reviewed_policy.version != self.policy:
            raise ValueError("the reviewed policy must carry the version the event names")
        allowed = {
            "dismissal": {"indemnified", "worked"},
            "agreement": {"indemnified", "worked"},
            "resignation": {"worked", "waived"},
            "cause": {"none"},
            "expiry": {"none"},
        }
        if self.notice not in allowed[self.reason]:
            raise ValueError("notice does not fit the termination reason")
        if bool(self.fgts_termination_base) != (self.fund_statement is not None):
            raise ValueError("the FGTS fine base comes from the fund statement")
        return self


# Versioned and governed: empty until a professional review approves a version.
INTERMITTENT_AVERAGE_POLICIES: dict[str, AveragePolicy] = {}


def average_policy(e: IntermittentTermination) -> AveragePolicy | None:
    """The event's reviewed policy, or a governed registry version of that name."""
    return e.reviewed_policy or INTERMITTENT_AVERAGE_POLICIES.get(e.policy)


class Event(ContractModel):
    contract: Ref
    contract_revision: Annotated[int, Field(gt=0)]
    person: Person
    review: Ref
    salary: Positive
    variable_average: Amount
    event: (
        Vacation
        | Christmas
        | Leave
        | Absence
        | Convocation
        | Rest
        | Recess
        | Termination
        | CessionStart
        | CessionEnd
        | Reintegration
        | IntermittentTermination
        | Pregnancy
        | AccidentAllowance
    ) = Field(discriminator="kind")


# Optional fields added after T25 certification. A None value is left out of the
# stored facts so every receipt issued before them keeps its digest.
LATER_OPTIONAL = frozenset(
    {
        "reviewed_policy",
        "contract_term",
        "reinstatement_review",
        "fiscal_target",
        "birth",
        "discharge",
        "medical_extension_days",
        "medical_evidence",
        "benefit_from",
        "benefit_until",
        "inss_benefit",
    }
)


def compact_facts(facts: dict[str, Any]) -> dict[str, Any]:
    event = facts.get("event")
    if isinstance(event, dict):
        facts = {
            **facts,
            "event": {
                k: v for k, v in event.items() if not (k in LATER_OPTIONAL and v is None)
            },
        }
    return facts


def ensure(ok: bool) -> None:
    if not ok:
        raise ValueError("Unsupported or inconsistent employment event")


def shifted(day: date, n: int) -> date:
    y, m = divmod(day.year * 12 + day.month - 1 + n, 12)
    return date(y, m + 1, min(day.day, monthrange(y, m + 1)[1]))


def twelfths(first: date, last: date) -> int:
    ensure(first <= last)
    n = (last.year - first.year) * 12 + last.month - first.month
    if shifted(first, n) > last:
        n -= 1
    return n + int((last - shifted(first, n)).days >= 14)


def annual_months(first: date, last: date, excluded: list[int]) -> int:
    months = set()
    for m in range(1, 13):
        start = date(last.year, m, 1)
        if (min(last, shifted(start, 1) - ONE) - max(start, first)).days >= 14:
            months.add(m)
    ensure(len(set(excluded)) == len(excluded) and set(excluded) <= months)
    return len(months) - len(excluded)


def ratio(base: int, num: int, den: int) -> int:
    return rounded(Fraction(base * num, den))


def entitlement(absences: int) -> int:
    return next(
        days
        for limit, days in ((5, 30), (14, 24), (23, 18), (32, 12), (366, 0))
        if absences <= limit
    )


class Statement:
    def __init__(self) -> None:
        self.credits: dict[str, int] = {}
        self.debits: dict[str, int] = {}
        self.info: dict[str, int | str] = {}
        self.fund = 0
        self.fine = 0

    def finish(self) -> dict[str, Any]:
        gross = sum(self.credits.values())
        deductions = sum(self.debits.values())
        ensure(gross >= deductions and min([0, *self.credits.values(), *self.debits.values()]) >= 0)
        return dict(
            credits=self.credits,
            deductions=self.debits,
            gross=gross,
            withheld=deductions,
            net=gross - deductions,
            fgts=self.fund,
            fgts_fine=self.fine,
            details=self.info,
            payment_authorized=False,
            transmitted=False,
        )


# R1-FOLHA-022: CLT art. 433 (term or 24 years, I performance, II grave fault,
# III school absence losing the year, IV the apprentice's request) and the early
# dismissal by the employer, which pays art. 479 because §2º excludes it only for
# the art. 433 hypotheses. Agreement (art. 484-A) has no rule for apprentices and
# stays refused.
APPRENTICE_TERMINATIONS = frozenset(
    {"expiry", "resignation", "cause", "apprentice_performance", "apprentice_school", "dismissal"}
)
APPRENTICE_CAUSES = {"apprentice_performance": "41", "apprentice_school": "42"}


def fund_rate(p: PayrollParameters, kind: EngagementKind) -> int:
    """R1-FOLHA-007: FGTS 2% for apprentices (Lei 8.036, art. 15 §7), 8% otherwise."""
    return p.apprentice_fgts_bps if kind == EngagementKind.APPRENTICE else p.fgts_bps


def vacation(
    e: Vacation, base: int, c: Contract, person: Person, prior: list[Vacation]
) -> Statement:
    s = Statement()
    end = e.start + ONE * (e.days - 1)
    collective = e.kind == "collective"
    ensure(c.start <= e.acquisition <= e.start and (not c.end or end <= c.end))
    ensure((e.start - e.notice).days >= (15 if collective else 30))
    ensure(not any(e.start + ONE * i in e.rest_and_holidays for i in (0, 1, 2)))
    ensure(not e.sell or e.agreement is not None)
    ensure(bool(e.group) == collective)
    acquired = shifted(e.acquisition, 12)
    short = acquired > e.start
    ensure(not short or (collective and c.start == e.acquisition and not e.sell and not prior))
    quota = entitlement(e.absences)
    if short:
        quota = ratio(quota, twelfths(c.start, e.start - ONE), 12) if e.start > c.start else 0
    used = sum(p.days + p.sell for p in prior)
    ensure(all(p.absences == e.absences and p.kind == e.kind for p in prior))
    ensure(not e.sell or (not any(p.sell for p in prior) and e.sell * 3 == quota))
    ensure(e.days >= (10 if collective else 5) and len(prior) < (2 if collective else 3))
    paid_leave = max(0, e.days - quota) if short else 0
    leave_days = e.days - paid_leave
    left = quota - used - leave_days - e.sell
    ensure(left >= 0)
    if left:
        ensure(left >= (10 if collective else 5) and len(prior) + 1 < (2 if collective else 3))
    if not collective and (prior or left):
        ensure(max([e.days, left] + [p.days for p in prior]) >= 14)
    if short:
        ensure(not left)
    normal = max(0, min(leave_days, (shifted(e.acquisition, 24) - e.start).days))
    overdue = leave_days - normal
    earnings = ratio(base, leave_days, 30)
    cash = ratio(base, e.sell, 30)
    double = ratio(base, overdue, 30)
    third = ratio(earnings, 1, 3)
    s.credits = {
        "Férias": earnings,
        "Terço de férias": third,
        "Abono pecuniário": cash,
        "Terço sobre abono": ratio(cash, 1, 3),
        "Dobra de férias": double,
        "Terço da dobra": ratio(double, 1, 3),
        "Licença remunerada": ratio(base, paid_leave, 30),
    }
    taxable = earnings + third
    # R1-FOLHA-047: the dobra (CLT art. 137) and its third, paid while the contract
    # runs, are income for IRRF (SD Cosit nº 1/2009, DOU 06/01/2009: férias "integrais,
    # proporcionais ou em dobro" e o adicional compõem a base; only rescission,
    # retirement and exoneration payments are spared). They stay out of INSS and
    # FGTS (Lei 8.212/1991 art. 28 §9º "d"; Lei 8.036/1990 art. 15 §6º).
    doubled = double + ratio(double, 1, 3)
    p = select(e.start)
    social = employee_inss(e.social_base_before + taxable, p) - employee_inss(
        e.social_base_before, p
    )
    s.debits = {
        "INSS provisório": social,
        "IRRF férias": withholding(taxable + doubled + ratio(cash, 1, 3), social, person, p)[
            "irrf"
        ],
    }
    s.fund = fgts_due(taxable + s.credits["Licença remunerada"], fund_rate(p, c.kind))
    s.info = {
        "Fim": end.isoformat(),
        "Limite para pagamento": (e.start - 2 * ONE).isoformat(),
        "Direito em dias": quota,
        "Saldo em dias": left,
        "Dias em dobro": overdue,
        **({"IRRF da dobra": "Incide (SD Cosit nº 1/2009)"} if overdue else {}),
        "Período aquisitivo": e.acquisition.isoformat(),
        "Dias em abono": e.sell,
    }
    if short:
        s.info["Novo período aquisitivo"] = e.start.isoformat()
    if e.group:
        s.info["Grupo coletivo"] = e.group
    return s


def bonus(
    s: Statement,
    base: int,
    months: int,
    advance: int,
    person: Person,
    p: PayrollParameters,
    rate: int,
) -> None:
    due = ratio(base, months, 12)
    social = employee_inss(person.prior_social_base + due, p) - employee_inss(
        person.prior_social_base, p
    )
    s.credits["13º salário"] = due
    s.debits.update(
        {
            "Adiantamento 13º": advance,
            "INSS 13º": social,
            "IRRF 13º": withholding(due, social, person, p)["irrf"],
        }
    )
    s.info["Avos de 13º"] = months
    s.fund += max(0, fgts_due(due, rate) - fgts_due(advance, rate))


def christmas(e: Christmas, base: int, c: Contract, person: Person, advance: int) -> Statement:
    s = Statement()
    p = select(e.start)
    year = e.start.year
    if e.kind == "first":
        ensure(2 <= e.start.month <= 11 and not advance)
        until = date(year, 12, 31) if c.start.year < year else e.start
        count = annual_months(c.start, until, e.excluded_months)
        ensure(count > 0)
        s.credits["1ª parcela 13º"] = ratio(base, count, 24)
        s.fund = fgts_due(sum(s.credits.values()), fund_rate(p, c.kind))
        s.info["Avos considerados"] = count
        s.info["Prazo"] = f"{year}-11-30"
    else:
        ensure(
            e.start.month == 12 and (advance > 0 or c.start.month == 12 and c.start.year == year)
        )
        count = annual_months(
            c.start, min(c.end or date.max, date(year, 12, 31)), e.excluded_months
        )
        bonus(s, base, count, advance, person, p, fund_rate(p, c.kind))
        s.info["Prazo"] = f"{year}-12-20"
    return s


def leave(
    e: Leave, base: int, previous: int, kind: EngagementKind = EngagementKind.CLT
) -> Statement:
    s = Statement()
    p = select(e.start)
    paid = min(e.days, max(0, 15 - previous))
    s.credits["Dias a cargo do empregador"] = ratio(base, paid, 30)
    s.info = {
        "Fim": (e.start + ONE * (e.days - 1)).isoformat(),
        "Dias do empregador": paid,
        "Dias a encaminhar ao INSS": e.days - paid,
        "Dias prévios vinculados": previous,
        "Benefício": "Depende da decisão do INSS",
    }
    end = e.start + ONE * (e.days - 1)
    if e.days >= RETURN_EXAM_DAYS:
        # R1-FOLHA-058: NR-7 item 7.5.9, before the employee resumes the duties.
        s.info["Exame de retorno (ASO)"] = (
            f"Obrigatório antes do retorno em {(end + ONE).isoformat()} (NR-7, item 7.5.9)"
        )
    if e.kind == "accident" and e.days > paid:
        # Lei 8.213/1991 art. 118: 12 months after the auxílio-doença acidentário ends.
        s.info["Estabilidade acidentária até"] = months_after(end + ONE, 12).isoformat()
    s.fund = fgts_due(
        ratio(base, e.days if e.kind == "accident" else paid, 30), fund_rate(p, kind)
    )
    return s


# R1-FOLHA-048: Parecer SEI nº 4140/2026/MF (PGFN, aprovado em 21/10/2026), fatos
# geradores a partir de 01/01/2027 (item 102).
PARECER_4140 = {
    "Contribuição patronal": "Não incide (Parecer SEI 4140/2026/MF, itens 97-98)",
    "Contribuição de terceiros": "Não incide (Parecer SEI 4140/2026/MF, item 98)",
    "Contribuição do segurado": "Incide (Parecer SEI 4140/2026/MF, item 100)",
}
PARECER_4140_EXTENSION = (
    "Sem contribuição patronal e de terceiros, salvo substituição por jornada reduzida "
    "(Parecer SEI 4140/2026/MF, itens 85 e 101)"
)


def absence(e: Absence, base: int, kind: EngagementKind = EngagementKind.CLT) -> Statement:
    """R1-FOLHA-012: statement for maternity, paternity or unpaid leave.

    - Salário-maternidade (CLT art. 392; Lei 8.213/1991 arts. 71-72): 120 days of
      full remuneration paid by the employer and offset against the contributions
      due (art. 72 §1º). The employer contribution does not apply to it (STF,
      RE 576.967, Tema 72); FGTS is due (Decreto 99.684/1990, art. 28, IV).
    - Aborto não criminoso (CLT art. 395; Decreto 3.048/1999 art. 93 §5º): two
      weeks of salário-maternidade, paid and offset as above.
    - Licença-paternidade (CF/88 ADCT art. 10 §1º): 5 days paid by the employer.
      From 01/01/2027 (Lei 15.371/2026): salário-paternidade of 10 days (15 from
      2028) paid by the employer and reimbursed by the Previdência (Lei 8.213/1991,
      art. 73-D, §1º); see ``paternity_days``.
    - Empresa Cidadã (Lei 11.770/2008): +60 / +15 days paid by the employer and
      never offset against contributions.
    - Unpaid leave suspends the contract: no salary and no FGTS deposit.
    - R1-FOLHA-033 licença-adotante (CLT art. 392-A; Lei 8.213/1991 art. 71-A):
      120 days of salário-maternidade paid directly by the Previdência (eSocial
      natureza 9930, codIncCP 25), so the employer pays no salary for those days and
      the monthly close refuses them; FGTS stays due on the remuneration (Decreto
      99.684/1990 art. 28, IV). Empresa Cidadã adds 60 days paid by the employer.
    - R1-FOLHA-048 from 01/01/2027 (Lei 15.371/2026; Parecer SEI 4140/2026/MF):
      salário-paternidade is a RGPS benefit, outside the employer and third-party
      contributions (itens 97-98) and inside the segurado's (item 100); the Empresa
      Cidadã extension also stays out of them (item 101). ``paternity_inss`` is the
      employee of a MEI, paid directly by the Previdência (art. 73-D §3º);
      ``paternity_equivalent`` is the period equal to the maternity leave when the
      mother is absent from the registry or the father adopts alone (art. 73-B;
      CLT art. 392-D), paid by the employer and reimbursed (art. 73-D §1º).
    """
    s = Statement()
    p = select(e.start)
    s.info = {"Fim": (e.start + ONE * (e.days - 1)).isoformat(), "Dias": e.days}
    if e.kind == "unpaid":
        s.info["Contrato"] = "Suspenso, sem salário e sem depósito de FGTS no período"
        return s
    legal = e.legal_days()
    rate = fund_rate(p, kind)
    if e.kind in PAID_BY_SOCIAL_SECURITY:
        # Benefit paid by the Previdência: not a credit of this employer; FGTS is
        # deposited on the remuneration of the period (codIncFGTS 11).
        benefit = ratio(base, legal, 30)
        s.info["Benefício pago pela Previdência"] = benefit
        s.info["Pagamento"] = (
            "Lei 8.213/1991, art. 71-A (salário-maternidade do adotante)"
            if e.kind == "adoption"
            else "Lei 8.213/1991, art. 73-D, §3º (Lei 15.371/2026)"
        )
        s.info["Folha mensal"] = "Dias do benefício não são pagos pela empresa"
        s.info["Natureza eSocial"] = "9930" if e.kind == "adoption" else "9928"
        if e.extension is not None:
            s.credits["Prorrogação Empresa Cidadã (não compensável)"] = ratio(
                base, e.days - legal, 30
            )
            s.info["Empresa Cidadã"] = "Lei 11.770/2008"
            if e.kind == "adoption":
                s.info["Incidências da prorrogação"] = MATERNITY_EXTENSION_INCIDENCES
        s.fund = fgts_due(benefit + sum(s.credits.values()), rate)
        if e.kind == "paternity_inss":
            s.info.update(PARECER_4140)
        return s
    if e.kind == "miscarriage":
        s.credits["Salário-maternidade por aborto não criminoso (compensável)"] = ratio(
            base, legal, 30
        )
        s.info["Compensação"] = "Lei 8.213/1991, art. 72, §1º; Decreto 3.048/1999, art. 93, §5º"
        s.info["Contribuição patronal"] = "Não incide (STF, Tema 72)"
    elif e.kind == "maternity":
        s.credits["Salário-maternidade (compensável)"] = ratio(base, legal, 30)
        s.info["Compensação"] = "Lei 8.213/1991, art. 72, §1º"
        s.info["Contribuição patronal"] = "Não incide (STF, Tema 72)"
        if legal > 120 + (e.medical_extension_days or 0):
            s.info["Internação após o parto"] = (
                "Lei 15.222/2025: CLT art. 392 §7º e Lei 8.213/1991 art. 71 §3º"
            )
        if e.medical_extension_days:
            s.info["Atestado médico"] = "CLT art. 392 §2º (+2 semanas antes e/ou depois)"
        if e.birth is not None:
            s.info["Estabilidade gestante até"] = months_after(e.birth, 5).isoformat()
    elif e.start >= PATERNITY_2027:
        s.credits["Salário-paternidade (reembolsável)"] = ratio(base, legal, 30)
        s.info["Reembolso"] = (
            "Lei 8.213/1991, art. 73-D, §1º (Lei 15.371/2026), nos termos de regulamento"
        )
        s.info["Mecanismo de reembolso"] = (
            "Bloqueado: regulamento ainda não publicado (R1-FOLHA-048)"
        )
        s.info.update(PARECER_4140)
        if e.kind == "paternity_equivalent":
            s.info["Equiparação"] = "Lei 8.213/1991, art. 73-B; CLT art. 392-D"
    else:
        s.credits["Licença-paternidade"] = ratio(base, legal, 30)
    if e.extension is not None:
        s.credits["Prorrogação Empresa Cidadã (não compensável)"] = ratio(base, e.days - legal, 30)
        s.info["Empresa Cidadã"] = "Lei 11.770/2008"
        if e.kind == "maternity":
            s.info["Incidências da prorrogação"] = MATERNITY_EXTENSION_INCIDENCES
    if e.extension is not None and e.start >= PATERNITY_2027 and e.kind == "paternity":
        s.info["Prorrogação"] = PARECER_4140_EXTENSION
    s.fund = fgts_due(sum(s.credits.values()), rate)
    return s


def convocation(e: Convocation) -> Statement:
    """CLT art. 452-A §6º: parcels paid at the end of each service period.

    INSS and FGTS are settled on the monthly payroll over the month's payments
    (Portaria MTP 671/2021, art. 38), so this statement carries no withholding.
    """
    s = Statement()
    select(e.start)  # fail closed for an exercise without official parameters
    base = e.remuneration + e.weekly_rest + e.additions
    vacation = ratio(base, 1, 12)
    s.credits = {
        "Remuneração do período": e.remuneration,
        "Repouso semanal remunerado": e.weekly_rest,
        "Adicionais legais": e.additions,
        "Férias proporcionais": vacation,
        "Terço constitucional": ratio(vacation, 1, 3),
        "13º proporcional": ratio(base, 1, 12),
    }
    s.credits = {k: v for k, v in s.credits.items() if v}
    s.info = {
        "Fim": e.end.isoformat(),
        "Base legal": "CLT art. 452-A, §6º",
        "Prazo": (
            "Ao final do período"
            if e.end.month == e.start.month
            else "Até o 5º dia útil do mês seguinte (Portaria MTP 671/2021, art. 32)"
        ),
        "INSS e FGTS": "No fechamento mensal (Portaria MTP 671/2021, art. 38)",
        "Método proporcional": "1/12 por período, validado pelo DP",
    }
    return s


def rest(e: Rest, c: Contract, prior: list[Rest]) -> Statement:
    """CLT art. 452-A §9º with the splitting rule of art. 134 §1º."""
    s = Statement()
    select(e.start)
    end = e.start + (e.days - 1) * ONE
    ensure(c.start <= e.acquisition and (not c.end or end <= c.end))
    ensure(shifted(e.acquisition, 12) <= e.start and end < shifted(e.acquisition, 24))
    ensure(len(prior) < 3 and (e.days == 30 or e.agreement is not None))
    left = 30 - e.days - sum(p.days for p in prior)
    ensure(left >= 0)
    if left:
        ensure(left >= 5 and len(prior) + 1 < 3)
    ensure(max([e.days, left] + [p.days for p in prior]) >= 14)
    s.info = {
        "Fim": end.isoformat(),
        "Base legal": "CLT art. 452-A, §9º; art. 134, §1º; Portaria MTP 671/2021, art. 31",
        "Período aquisitivo": e.acquisition.isoformat(),
        "Dias restantes": str(left),
        "Remuneração": "Já paga em cada convocação (CLT art. 452-A, §6º, II)",
        "Convocação": "Vedada pelo mesmo empregador durante o período",
    }
    return s


def completed_months(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month - int(end.day < start.day)


def recess(e: Recess, c: Contract, used: int = 0) -> Statement:
    """Lei 11.788/2008, art. 13: 30 days after one year, proportional before it.

    The bolsa keeps running during a paid recess (§1º); it is paid and taxed in
    the monthly close, so this statement carries no credit of its own.
    """
    s = Statement()
    select(e.start)
    ensure(c.start <= e.cycle <= e.start)
    months = completed_months(e.cycle, e.start)
    ensure(months <= 23)  # one cycle at a time
    entitled = 30 if months >= 12 else 30 * months // 12
    # Codex review of PR #707 (P2): recesses already taken in the same cycle count.
    ensure(used + e.days <= entitled)
    s.info = {
        "Fim": (e.start + (e.days - 1) * ONE).isoformat(),
        "Base legal": "Lei 11.788/2008, art. 13",
        "Meses completos no ciclo": str(months),
        "Dias de direito": str(entitled),
        "Dias já usufruídos no ciclo": str(used),
        "Remuneração": "Bolsa mantida no fechamento mensal (art. 13, §1º)",
        "Método proporcional": "2,5 dias por mês completo, validado pelo DP",
    }
    return s


def termination(e: Termination, base: int, c: Contract, person: Person, advance: int) -> Statement:
    s = Statement()
    ensure(c.start <= e.notice_date <= e.start and c.start <= e.vacation_cycle <= e.start)
    ensure(e.balance_days <= min(30, (e.start - max(c.start, e.start.replace(day=1))).days + 1))
    apprentice = c.kind == EngagementKind.APPRENTICE
    allowed = {
        "dismissal": {"none"} if apprentice else {"worked", "indemnified"},
        "agreement": {"worked", "indemnified"},
        "resignation": {"worked", "waived", "unserved"},
        "cause": {"none"},
        "expiry": {"none"},
        "apprentice_performance": {"none"},
        "apprentice_school": {"none"},
    }
    ensure(e.notice in allowed[e.kind])
    ensure(not apprentice or e.kind in APPRENTICE_TERMINATIONS)
    ensure(apprentice or e.kind not in APPRENTICE_CAUSES)
    ensure(e.kind not in APPRENTICE_CAUSES or e.cause_code == APPRENTICE_CAUSES[e.kind])
    early = apprentice and e.kind == "dismissal"
    # CLT art. 479 needs the original term; it is never inferred.
    ensure(early == (e.contract_term is not None))
    ensure(e.contract_term is None or e.contract_term > e.start)
    days = notice_days(c.start, e.start) if e.notice == "indemnified" else 0
    projected = e.start + days * ONE
    balance = ratio(base, e.balance_days, 30)
    notice = ratio(base, days, 60 if e.kind == "agreement" else 30)
    months = twelfths(e.vacation_cycle, projected)
    ensure(months <= 15)
    proportional = 0 if e.kind == "cause" else ratio(base, entitlement(e.absences) * months, 360)
    earned = ratio(base, e.earned_days + 2 * e.overdue_days, 30)
    s.credits = {
        "50 Saldo salarial": balance,
        "69 Aviso indenizado": notice,
        "65 Férias proporcionais": proportional,
        "66 Férias adquiridas e dobra": earned,
        "68 Terço constitucional": ratio(earned + proportional, 1, 3),
    }
    p = select(e.start)
    year = e.start.year
    social = employee_inss(e.social_base_before + balance, p) - employee_inss(
        e.social_base_before, p
    )
    income = withholding(e.prior_taxable + balance, social + e.prior_inss, person, p)["irrf"]
    s.debits = {
        "112.1 INSS": social,
        "114.1 IRRF": max(0, income - e.prior_irrf),
        "Aviso não cumprido": base if e.notice == "unserved" else 0,
        "Adiantamentos": e.advances,
    }
    if early:
        assert e.contract_term is not None
        # Half of the pay the apprentice would receive up to the term (art. 479),
        # Tabela 03 natureza 6104: indemnity, no INSS, IRRF or FGTS.
        remaining = (e.contract_term - e.start).days
        s.credits["Indenização art. 479 CLT"] = ratio(base, remaining, 60)
        s.info["Termo original"] = e.contract_term.isoformat()
    rate = fund_rate(p, c.kind)
    s.fund = fgts_due(balance + notice, rate)
    if e.kind != "cause":
        count = annual_months(c.start, min(projected, date(year, 12, 31)), e.excluded_months)
        bonus(s, base, count, advance, person, p, rate)
        if projected.year > year:
            next_count = annual_months(date(year + 1, 1, 1), projected, [])
            if next_count:
                extra = ratio(base, next_count, 12)
                s.credits["13º projetado no ano seguinte"] = extra
                s.fund += fgts_due(extra, rate)
    elif advance:
        s.debits["Adiantamento 13º"] = advance
    s.fine = fgts_due(
        e.fgts_termination_base, {"dismissal": 4000, "agreement": 2000}.get(e.kind, 0)
    )
    s.info = {
        "Motivo": e.cause_code,
        "Aviso": e.notice_date.isoformat(),
        "Dias projetados": days,
        "Projeção": projected.isoformat(),
        "Prazo rescisório": (e.start + 10 * ONE).isoformat(),
        "Base rescisória FGTS": e.fgts_termination_base,
        "Avos de férias": 0 if e.kind == "cause" else months,
        "Categoria": e.category_code,
        "Sindicato": e.union,
        **s.info,
    }
    return s


def cession(e: CessionStart | CessionEnd) -> Statement:
    """R1-FOLHA-042: statement of a cession boundary; it carries no amount.

    Who pays during the cession is recorded, never calculated: the monthly close
    reads it to refuse this employer's pay lines for the ceded days.
    """
    s = Statement()
    if isinstance(e, CessionStart):
        s.info = {
            "Início da cessão": e.start.isoformat(),
            "CNPJ do cessionário": e.cessionary_cnpj,
            "Remuneração durante a cessão": (
                "Paga pelo cessionário: a folha mensal da empresa não paga os dias cedidos"
                if e.payer == "cessionary"
                else "Mantida pela empresa (cedente) na folha mensal"
            ),
        }
    else:
        s.info = {"Último dia da cessão": e.start.isoformat()}
    return s


def cession_periods(events: Sequence[object]) -> list[tuple[CessionStart, date | None]]:
    """R1-FOLHA-042: cession periods of one contract, in receipt order.

    Each start is paired with the last ceded day of the following end, or None
    while the cession is open.
    """
    periods: list[tuple[CessionStart, date | None]] = []
    for e in events:
        if isinstance(e, CessionStart):
            ensure(not periods or periods[-1][1] is not None)
            periods.append((e, None))
        elif isinstance(e, CessionEnd):
            ensure(bool(periods) and periods[-1][1] is None and periods[-1][0].start <= e.start)
            periods[-1] = (periods[-1][0], e.start)
    return periods


# MOS S-1.3 (cons. NO 13/2026), S-1010 item 7.2: motivo 18 (Empresa Cidadã, Lei
# 11.770/2008) of the maternity or adoption leave. Shown on the receipt; the S-1010
# rubric is still reviewed by the accountant.
MATERNITY_EXTENSION_INCIDENCES = (
    "codIncCP 15 (exclusiva do segurado), codIncIRRF 11, codIncFGTS 11 "
    "(MOS S-1010, item 7.2, motivo 18)"
)


def reintegration(e: Reintegration) -> Statement:
    """R1-FOLHA-043: statement of a reinstatement; amounts are recorded, not settled."""
    s = Statement()
    s.info = {
        "Retorno efetivo": e.start.isoformat(),
        "Efeitos financeiros": e.effective.isoformat(),
        "Tipo de reintegração": {"1": "Decisão judicial", "2": "Anistia legal", "9": "Outros"}[
            e.type
        ],
        "Desligamento revertido": e.termination,
        "Decisão ou acordo": e.decision,
        "Matrícula": "Mantida (mesmo contrato reaberto)",
        "Diferenças salariais (decisão)": e.back_pay,
        "Compensações (com fundamento próprio)": e.offsets,
        "Competências retroativas": (
            "Revisão profissional: S-1200 infoPerAnt ou S-2500, conforme a decisão"
        ),
        "FGTS Digital": "Histórico do desligamento preservado; recolhimentos por revisão",
        # R1-FOLHA-050: guidance read in the MOS S-1.3 (cons. NO 13/2026), S-2298 item 4,
        # and the FGTS Digital manual v1.70 §4.1.1.3.3. Shown, never applied by itself.
        "S-2299 revertido": (
            "Só a extinção perde efeito; a remuneração informada continua válida "
            "(MOS S-2298, item 4.1)"
        ),
        "Mês do desligamento": (
            "Se os efeitos retroagem a esse mês, S-1200 só com o complemento do que o "
            "S-2299 informou (MOS S-2298, item 4.2)"
        ),
        "Descontos em salários posteriores": (
            "Aviso prévio indenizado e 13º proporcional descontados depois usam "
            "codIncFGTS 11, não 21 nem 12 (MOS S-2298, itens 4.3 e 4.4)"
        ),
        "Férias indenizadas não restituídas": (
            "Rubricas informativas com FGTS nos meses de gozo (MOS S-2298, item 4.5)"
        ),
        "Novo desligamento": (
            "Se gerar multa do FGTS, as remunerações de todo o período entram nas "
            "remunerações para fins rescisórios (Manual FGTS Digital v1.70, 4.1.1.3.3)"
        ),
    }
    if e.court_case:
        s.info["Processo"] = e.court_case
    if e.amnesty_law:
        s.info["Lei de anistia"] = e.amnesty_law
    return s


def months_after(day: date, months: int) -> date:
    """Same day ``months`` later (last day of a shorter month)."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def inss_days(e: Leave, employer_days: int) -> tuple[date, date] | None:
    """Interval the INSS pays (from the 16th day of the episode), or None."""
    if e.days <= employer_days:
        return None
    return e.start + employer_days * ONE, e.start + (e.days - 1) * ONE


def overlap(first: date, last: date, a: date, b: date) -> int:
    return max(0, (min(last, b) - max(first, a)).days + 1)


# CLT art. 133, IV: more than six months of INSS benefit in the acquisition period.
FORFEITURE_DAYS = 180
# NR-7 item 7.5.9: return exam after 30 days or more away for illness or accident.
RETURN_EXAM_DAYS = 30


def benefit_months(year: int, spans: list[tuple[date, date]]) -> list[int]:
    """Months of ``year`` the employer does not count for the 13º.

    A month counts when the employer paid at least 15 days of it (Lei 4.090/1962
    art. 1º §2º); the INSS pays the abono anual for the benefit months (Lei
    8.213/1991 art. 40), so a month with fewer than 15 non-benefit days is left out.
    """
    out = []
    for month in range(1, 13):
        first = date(year, month, 1)
        last = date(year, month, monthrange(year, month)[1])
        covered = sum(overlap(first, last, a, b) for a, b in spans)
        if covered and last.day - covered < 15:
            out.append(month)
    return out


def accident_allowance(e: AccidentAllowance) -> Statement:
    s = Statement()
    s.info = {
        "Início do auxílio-acidente": e.start.isoformat(),
        "Benefício": e.inss_benefit,
        "Pagamento": "Pelo INSS, todo mês, como indenização (Lei 8.213/1991, art. 86)",
        "Folha": "Sem valor na folha: o salário continua normal (art. 86, §3º)",
        "Afastamento": "Não há: o empregado trabalha normalmente",
    }
    return s


def pregnancy(e: Pregnancy) -> Statement:
    s = Statement()
    s.info = {
        "Confirmação da gravidez": e.start.isoformat(),
        "Estabilidade": "Até 5 meses após o parto (ADCT art. 10, II, b)",
        "Dispensa": "Bloqueada sem justa causa e por acordo durante a estabilidade",
    }
    return s


def notice_days(first: date, last: date) -> int:
    """Aviso prévio proporcional (Lei 12.506/2011): 30 days plus 3 per full year, up to 90."""
    years = last.year - first.year - int((last.month, last.day) < (first.month, first.day))
    return min(90, 30 + 3 * years)


def intermittent_termination(
    e: IntermittentTermination,
    received: list[tuple[date, int]],
    c: Contract,
) -> Statement:
    """R1-FOLHA-034: aviso prévio and FGTS fine on the reviewed art. 37 average.

    ``received`` holds, per convocation receipt, its start and the parcels the
    policy names. Vacation and 13º were paid with each convocation (CLT art.
    452-A §6º), so nothing proportional is paid again here.
    """
    policy = average_policy(e)
    if policy is None:
        raise ValueError("intermittent average policy not reviewed (R1-FOLHA-034)")
    ensure(bool(received))
    months = {(d.year, d.month) for d, _ in received}
    if policy.divisor == "months_with_pay":
        divisor = len(months)
    else:
        divisor = max(1, (e.start.year - c.start.year) * 12 + e.start.month - c.start.month + 1)
    average = rounded(Fraction(sum(v for _, v in received), divisor))
    s = Statement()
    notice = days = 0
    if e.notice == "indemnified":
        if policy.notice_length is None:
            raise ValueError("the reviewed policy does not fix the notice length (R1-FOLHA-049)")
        days = 30 if policy.notice_length == "thirty_days" else notice_days(c.start, e.start)
        notice = ratio(average, days, 30 if e.reason == "dismissal" else 60)
    s.credits = {"Aviso prévio indenizado (média do art. 37)": notice}
    p = select(e.start)
    s.fund = fgts_due(notice, fund_rate(p, c.kind))
    s.fine = fgts_due(
        e.fgts_termination_base, {"dismissal": 4000, "agreement": 2000}.get(e.reason, 0)
    )
    s.info = {
        "Motivo": e.cause_code,
        "Política da média": policy.version,
        "Revisão da política": policy.review,
        "Fundamento da política": policy.basis,
        "Fundamento": "Portaria MTP 671/2021, art. 37",
        "Média apurada": average,
        "Divisor": divisor,
        "Convocações consideradas": len(received),
        "Férias e 13º": "Pagos a cada convocação (CLT art. 452-A, §6º)",
        "Prazo rescisório": (e.start + 10 * ONE).isoformat(),
    }
    if days:
        # Same projection as the CLT termination; it feeds S-2299 {dtProjFimAPI}.
        s.info["Dias projetados"] = days
        s.info["Projeção"] = (e.start + days * ONE).isoformat()
    return s
