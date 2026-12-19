"""Read-only payroll baseline. Local robust outlier detection, no model egress."""

from dataclasses import asdict
from statistics import median
from typing import Any

from .baseline import Baseline
from .contracts import AdviceSection, AdviceStatus, SectionKind


def overtime_limit(samples: list[int]) -> int:
    """Internal review threshold in minutes, never a legal ceiling."""
    if len(samples) < 3:
        return 2400
    center = median(samples)
    mad = median(abs(value - center) for value in samples)
    return min(2400, int(center + max(120, 3 * mad)))


def advise(
    lines: list[tuple[str, int, int, list[int]]],
    *,
    pending_days: int | None,
    below_threshold: bool | None,
    evidence: str,
    gaps: list[str],
) -> dict[str, Any]:
    sections: list[AdviceSection] = []
    codes: list[str] = []

    def flag(code: str, message: str, action: str) -> None:
        codes.append(code)
        sections.extend(
            (
                AdviceSection(SectionKind.FACT, message, (evidence,)),
                AdviceSection(SectionKind.ACTION, action, (evidence,)),
            )
        )

    for contract, gross, minutes, samples in lines:
        if gross == 0:
            flag(
                "ZERO_PAY",
                f"{contract} · Remuneração bruta zerada.",
                "Confira rubricas e afastamentos.",
            )
        limit = overtime_limit(samples)
        if minutes > limit:
            flag(
                "UNUSUAL_OVERTIME",
                f"{contract} · HE atípica de {minutes} min. "
                f"Referência interna de {limit} min ({len(samples)} meses).",
                "Confira ponto, horas extras e compensações.",
            )
    if pending_days is not None and pending_days <= 3:
        timing = f"há {-pending_days} dia(s)" if pending_days < 0 else f"em {pending_days} dia(s)"
        flag(
            "ESOCIAL_RISK",
            f"eSocial pendente com prazo informado {timing}.",
            "Revise prazo e recibo para prevenir multa. Sem confirmação de infração.",
        )
    if below_threshold:
        flag(
            "LOW_FACTOR_R",
            "Fator R abaixo de 28% na competência ou na projeção seguinte.",
            "Revise receitas e pagamentos antes da virada do mês.",
        )
    for gap in gaps:
        sections.append(AdviceSection(SectionKind.ACTION, gap, (evidence,)))
    baseline = Baseline(
        status=AdviceStatus.INSUFFICIENT_BASIS if gaps else AdviceStatus.BASELINE_ONLY,
        sections=tuple(sections),
        no_model_reason="local_payroll_only",
    )
    return dict(version="nfcore.audit/1", codes=codes, evidence=evidence, **asdict(baseline))
