"""T31 pre-close advice from a scoped monthly snapshot and reviewed supporting facts."""

from datetime import date, datetime
from fractions import Fraction
from typing import Any
from zoneinfo import ZoneInfo

from kordena_fiscal.application.monthly_payroll import Factor, Month, digest, factor, history
from kordena_fiscal.application.payroll import Ref
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.cognitive.payroll_advice import advise
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.simples_nacional import FACTOR_R_THRESHOLD


class SocialReview(ContractModel):
    competence: Month
    deadline: str
    review: Ref
    receipt: Ref | None = None


class Review(ContractModel):
    esocial: SocialReview | None = None
    factor_r: Factor | None = None


def _minutes(row: dict[str, Any]) -> dict[tuple[str, int], int]:
    return {
        (p["contract"], p["revision"]): row["result"]["lines"][p["contract"]].get(
            "overtime_minutes", p.get("overtime_minutes", 0)
        )
        for p in row["request"]["pay"]
    }


def audit(store: Payroll, preview: dict[str, Any], review: Review) -> dict[str, Any]:
    month = preview["request"]["competence"]
    rows = {m: r for m, r in history(store).items() if m < month}
    past = [_minutes(rows[m]) for m in sorted(rows)]
    lines = [
        (
            key[0],
            preview["result"]["lines"][key[0]]["gross"],
            minutes,
            [sample[key] for sample in past if key in sample][-6:],
        )
        for key, minutes in sorted(_minutes(preview).items())
    ]
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    gaps = []
    days = None
    social = review.esocial
    if social is None:
        gaps.append("eSocial não avaliado. Informe prazo revisado e situação do recibo.")
    else:
        deadline = date.fromisoformat(social.deadline)
        if social.competence != month or deadline.isoformat() != social.deadline:
            raise ValueError("invalid eSocial review")
        if not social.receipt:
            days = (deadline - today).days
    below = None
    ratio: dict[str, Any] | None = None
    if review.factor_r:
        if review.factor_r.months[-1].competence != month:
            raise ValueError("invalid projection period")
        ratio = factor({**rows, month: preview}, review.factor_r, project=True)
        below = any(
            Fraction(value) < FACTOR_R_THRESHOLD for value in ratio.values() if value is not None
        )
        if ratio["following"] is None:
            gaps.append("Sem histórico para projetar o Fator R do próximo mês.")
    if below is None:
        gaps.append("Fator R não avaliado. Confira histórico, receitas e pagamentos revisados.")
    evidence = digest(
        [
            "audit/1",
            preview["digest"],
            sorted((m, r["digest"]) for m, r in rows.items()),
            review.model_dump(),
            today.isoformat(),
            ratio,
        ]
    )
    report = advise(lines, pending_days=days, below_threshold=below, evidence=evidence, gaps=gaps)
    return dict(preview, audit=dict(report, as_of=today.isoformat(), factor_r=ratio))
