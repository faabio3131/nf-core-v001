"""Deterministic resolver for versioned fiscal tax rules."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from kordena_fiscal.domain import FiscalDomainError, FiscalValidationError

from .models import TaxDecision, TaxRule, TaxRuleContext
from .rtc_transition import adct128_reduced_rate, adct128_tag, legacy_tax_position

_BRASILIA = ZoneInfo("America/Sao_Paulo")


class TaxRuleNotFoundError(FiscalDomainError):
    """Raised when no effective rule matches a tax context."""


class TaxRuleAmbiguityError(FiscalDomainError):
    """Raised when multiple matching rules have the same winning rank."""


class TaxRuleEngine:
    """Resolve one explainable decision from effective versioned rules."""

    def resolve(
        self,
        context: TaxRuleContext,
        rules: Iterable[TaxRule],
    ) -> TaxDecision:
        matches = [rule for rule in rules if rule.matches(context)]
        if not matches:
            raise TaxRuleNotFoundError("no effective tax rule matched the supplied context")

        ordered = sorted(matches, key=lambda rule: rule.rank, reverse=True)
        winner = ordered[0]
        tied = [rule for rule in ordered if rule.rank == winner.rank]
        if len(tied) > 1:
            identities = ", ".join(
                sorted(f"{rule.rule_id}@v{rule.version}" for rule in tied)
            )
            raise TaxRuleAmbiguityError(
                f"ambiguous tax rules at rank {winner.rank}: {identities}"
            )

        enforce_legacy_tax_transition(winner, context.instant)
        return TaxDecision(
            rule_id=winner.rule_id,
            rule_version=winner.version,
            source_normative=winner.source_normative,
            outcome=winner.outcome,
            rank=winner.rank,
        )


def enforce_legacy_tax_transition(rule: TaxRule, instant: datetime) -> None:
    """R1-RTC guard on explicit NF-e rates at the operation's Brasília date.

    - ICMS (and FCP, ST, DIFAL) above zero is refused from 2033 (ADCT art. 129);
    - in 2029-2032 a positive ICMS rate must declare that year's ADCT art. 128
      reduction and be exactly the rate fixed in law times the factor, so an
      unreduced or twice-reduced rate cannot be issued;
    - in 2029-2032 positive ST, FCP or DIFAL rates are refused, because their
      reduction is not modelled yet (fail closed);
    - the declaration is refused before 2029.
    Rules without explicit rates are untouched (no ICMS amount is computed).
    """
    rates = rule.outcome.nfe_rates
    if rates is None:
        return
    competence = instant.astimezone(_BRASILIA).date()
    position = legacy_tax_position("ICMS", competence)
    identity = f"{rule.rule_id}@v{rule.version}"
    zero = Decimal("0")
    if position.status == "extinct":
        icms_family = (
            rates.icms_rate, rates.fcp_rate, rates.st_rate, rates.fcp_st_rate,
            rates.difal_destination_rate, rates.difal_interstate_rate,
            rates.fcp_destination_rate,
        )
        if any(rate is not None and rate > zero for rate in icms_family) or (
            rates.icms_rtc_transition is not None
        ):
            raise FiscalValidationError(
                f"ICMS extinto a partir de 2033 (EC 132/2023, ADCT art. 129); a regra "
                f"{identity} ainda traz alíquota de ICMS"
            )
        return
    if position.status == "full":
        if rates.icms_rtc_transition is not None:
            raise FiscalValidationError(
                f"regra {identity} declara redução do ADCT art. 128 antes de 2029"
            )
        return
    st_fcp_difal = (
        rates.fcp_rate, rates.st_rate, rates.fcp_st_rate, rates.difal_destination_rate,
        rates.difal_interstate_rate, rates.fcp_destination_rate,
    )
    if any(rate is not None and rate > zero for rate in st_fcp_difal):
        raise FiscalValidationError(
            f"regra {identity}: em {competence.year} a redução do ADCT art. 128 sobre "
            "ST, FCP ou DIFAL ainda não está modelada; regra bloqueada até revisão "
            "para evitar alíquota cheia ou dupla redução"
        )
    if rates.icms_rate == zero and rates.icms_rtc_transition is None:
        return
    expected = adct128_tag(competence.year)
    if rates.icms_rtc_transition != expected or rates.icms_rtc_law_rate is None:
        raise FiscalValidationError(
            f"em {competence.year} a alíquota de ICMS da regra {identity} deve declarar "
            f"a redução {expected} do ADCT art. 128 sobre a alíquota fixada em lei"
        )
    reduced = adct128_reduced_rate(rates.icms_rtc_law_rate, "ICMS", competence)
    if rates.icms_rate != reduced:
        raise FiscalValidationError(
            f"regra {identity}: alíquota de ICMS {rates.icms_rate} difere de {reduced} "
            f"(fixada em lei {rates.icms_rtc_law_rate} × {expected}); possível dupla "
            "redução ou base diferente da alíquota fixada em lei"
        )
