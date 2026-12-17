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
from kordena_fiscal.tax.monthly_payroll import Amount, Person, employee_inss, withholding
from kordena_fiscal.tax.payroll_parameters import PayrollParameters, select
from kordena_fiscal.tax.quarterly_simulation import percentage, rounded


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


class Leave(ContractModel):
    kind: Literal["illness", "accident"]
    start: Day
    days: Annotated[int, Field(ge=1, le=366)]
    episode: Ref
    medical_reference: Ref


PATERNITY_2027 = date(2027, 1, 1)
PATERNITY_2028 = date(2028, 1, 1)
PATERNITY_2029 = date(2029, 1, 1)


def paternity_days(start: date) -> tuple[int, int]:
    """R1-FOLHA-046: dias da licença-paternidade (legal, com Empresa Cidadã) pela data de início.

    - Até 31/12/2026: 5 dias (CF/88, ADCT art. 10 §1º) e +15 da Empresa Cidadã
      (Lei 11.770/2008, art. 1º, II).
    - Lei 15.371/2026 (DOU 01/04/2026, vigência 01/01/2027, art. 14), art. 11: 10 dias a
      partir de 01/01/2027 e 15 a partir de 01/01/2028; o art. 10 mantém +15 dias da
      Empresa Cidadã além do período obrigatório.
    - 20 dias a partir de 01/01/2029 só valem se a meta fiscal da LDO for cumprida
      (art. 11, §§ 1º e 2º): sem confirmação oficial, o motor recusa em vez de supor.
    """
    if start >= PATERNITY_2029:
        raise ValueError(
            "paternity leave from 2029 depends on Lei 15.371/2026 art. 11 §§1º-2º (R1-FOLHA-046)"
        )
    legal = 15 if start >= PATERNITY_2028 else 10 if start >= PATERNITY_2027 else 5
    return legal, legal + 15


class Absence(ContractModel):
    """R1-FOLHA-012: maternity, paternity and unpaid leave (separate from ``Leave``).

    Kept apart so the facts and digests of the certified illness/accident events
    stay byte-for-byte. ``extension`` is the evidence of the employer's adhesion
    to the Programa Empresa Cidadã (Lei 11.770/2008) and is only accepted for the
    extended periods.
    """

    kind: Literal["maternity", "miscarriage", "paternity", "unpaid"]
    start: Day
    days: Annotated[int, Field(ge=1, le=366)]
    evidence: Ref
    extension: Ref | None = None

    @model_validator(mode="after")
    def _period(self) -> "Absence":
        allowed = {
            "maternity": (120, 180),
            "paternity": paternity_days(self.start),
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


class Termination(ContractModel):
    kind: Literal["dismissal", "resignation", "cause", "agreement", "expiry"]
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
    ) = Field(discriminator="kind")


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


APPRENTICE_TERMINATIONS = frozenset({"expiry", "resignation", "cause"})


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
        "Dobra e terço": double + ratio(double, 1, 3),
        "Licença remunerada": ratio(base, paid_leave, 30),
    }
    taxable = earnings + third
    p = select(e.start)
    social = employee_inss(e.social_base_before + taxable, p) - employee_inss(
        e.social_base_before, p
    )
    s.debits = {
        "INSS provisório": social,
        "IRRF férias": withholding(taxable + ratio(cash, 1, 3), social, person, p)["irrf"],
    }
    s.fund = percentage(taxable + s.credits["Licença remunerada"], fund_rate(p, c.kind))
    s.info = {
        "Fim": end.isoformat(),
        "Limite para pagamento": (e.start - 2 * ONE).isoformat(),
        "Direito em dias": quota,
        "Saldo em dias": left,
        "Dias em dobro": overdue,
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
    s.fund += max(0, percentage(due, rate) - percentage(advance, rate))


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
        s.fund = percentage(sum(s.credits.values()), fund_rate(p, c.kind))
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
    s.fund = percentage(
        ratio(base, e.days if e.kind == "accident" else paid, 30), fund_rate(p, kind)
    )
    return s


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
    """
    s = Statement()
    p = select(e.start)
    s.info = {"Fim": (e.start + ONE * (e.days - 1)).isoformat(), "Dias": e.days}
    if e.kind == "unpaid":
        s.info["Contrato"] = "Suspenso, sem salário e sem depósito de FGTS no período"
        return s
    legal = {"maternity": 120, "miscarriage": 14}.get(e.kind) or paternity_days(e.start)[0]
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
    elif e.start >= PATERNITY_2027:
        s.credits["Salário-paternidade (reembolsável)"] = ratio(base, legal, 30)
        s.info["Reembolso"] = (
            "Lei 8.213/1991, art. 73-D, §1º (Lei 15.371/2026), nos termos de regulamento"
        )
        s.info["Contribuição patronal"] = "Pendente de parecer (R1-FOLHA-046)"
    else:
        s.credits["Licença-paternidade"] = ratio(base, legal, 30)
    if e.extension is not None:
        s.credits["Prorrogação Empresa Cidadã (não compensável)"] = ratio(base, e.days - legal, 30)
        s.info["Empresa Cidadã"] = "Lei 11.770/2008"
    s.fund = percentage(sum(s.credits.values()), fund_rate(p, kind))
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


def recess(e: Recess, c: Contract) -> Statement:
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
    ensure(e.days <= entitled)
    s.info = {
        "Fim": (e.start + (e.days - 1) * ONE).isoformat(),
        "Base legal": "Lei 11.788/2008, art. 13",
        "Meses completos no ciclo": str(months),
        "Dias de direito": str(entitled),
        "Remuneração": "Bolsa mantida no fechamento mensal (art. 13, §1º)",
        "Método proporcional": "2,5 dias por mês completo, validado pelo DP",
    }
    return s


def termination(e: Termination, base: int, c: Contract, person: Person, advance: int) -> Statement:
    s = Statement()
    ensure(c.start <= e.notice_date <= e.start and c.start <= e.vacation_cycle <= e.start)
    ensure(e.balance_days <= min(30, (e.start - max(c.start, e.start.replace(day=1))).days + 1))
    allowed = {
        "dismissal": {"worked", "indemnified"},
        "agreement": {"worked", "indemnified"},
        "resignation": {"worked", "waived", "unserved"},
        "cause": {"none"},
        "expiry": {"none"},
    }
    ensure(e.notice in allowed[e.kind])
    # Apprentice early termination (CLT art. 433) and agreement need a reviewed legal
    # basis that the engine does not infer; only term, resignation and cause run here.
    ensure(c.kind != EngagementKind.APPRENTICE or e.kind in APPRENTICE_TERMINATIONS)
    years = (
        e.start.year
        - c.start.year
        - int((e.start.month, e.start.day) < (c.start.month, c.start.day))
    )
    days = min(90, 30 + 3 * years) if e.notice == "indemnified" else 0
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
    rate = fund_rate(p, c.kind)
    s.fund = percentage(balance + notice, rate)
    if e.kind != "cause":
        count = annual_months(c.start, min(projected, date(year, 12, 31)), e.excluded_months)
        bonus(s, base, count, advance, person, p, rate)
        if projected.year > year:
            next_count = annual_months(date(year + 1, 1, 1), projected, [])
            if next_count:
                extra = ratio(base, next_count, 12)
                s.credits["13º projetado no ano seguinte"] = extra
                s.fund += percentage(extra, rate)
    elif advance:
        s.debits["Adiantamento 13º"] = advance
    s.fine = percentage(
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
