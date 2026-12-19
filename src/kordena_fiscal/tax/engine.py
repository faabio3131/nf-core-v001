"""Deterministic resolver for versioned fiscal tax rules."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from kordena_fiscal.domain import FiscalDomainError, FiscalValidationError

from .models import TaxDecision, TaxFactKind, TaxRule, TaxRuleContext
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

        # A return/reversal/adjustment is judged at the original fact's competence.
        enforce_legacy_tax_transition(winner, context.competence_instant)
        if context.fact_kind is TaxFactKind.NEW_FACT:
            return TaxDecision(
                rule_id=winner.rule_id,
                rule_version=winner.version,
                source_normative=winner.source_normative,
                outcome=winner.outcome,
                rank=winner.rank,
            )
        origin = context.competence_instant.astimezone(_BRASILIA).date()
        event = context.instant.astimezone(_BRASILIA).date()
        return TaxDecision(
            rule_id=winner.rule_id,
            rule_version=winner.version,
            source_normative=winner.source_normative,
            outcome=winner.outcome,
            rank=winner.rank,
            fact_kind=context.fact_kind,
            origin_competence=origin,
            event_competence=event,
            transition_crossings=transition_crossings(origin, event),
        )


def transition_crossings(origin: date, event: date) -> tuple[str, ...]:
    """Legacy taxes whose legal position changed between a fact and its event.

    Example: a 2026 sale returned in 2027 crosses PIS/Cofins (in force -> extinct,
    ADCT art. 126). No reviewed source here says how the difference is settled
    (reversal in the old regime, credit, or IBS/CBS), so the crossing is reported
    for accounting review instead of being resolved by inference.
    """
    crossings: list[str] = []
    for tax in ("PIS_COFINS", "ICMS", "ISS"):
        before = legacy_tax_position(tax, origin)
        after = legacy_tax_position(tax, event)
        if (before.status, before.factor) != (after.status, after.factor):
            crossings.append(
                f"{tax}:{before.competence.year}={before.status}"
                f"->{after.competence.year}={after.status}"
            )
    return tuple(crossings)


def enforce_legacy_tax_transition(rule: TaxRule, instant: datetime) -> None:
    """R1-RTC guard on explicit NF-e rates at the operation's Brasília date.

    - ICMS (and FCP, ST, DIFAL) above zero is refused from 2033 (ADCT art. 129);
    - in 2029-2032 a positive ICMS rate must declare that year's ADCT art. 128
      reduction and be exactly the rate fixed in law times the factor, so an
      unreduced or twice-reduced rate cannot be issued;
    - in 2029-2032 a positive ICMS-ST rate must declare the same reduction and be
      the ST rate fixed in law times the factor (A10);
    - in 2029-2032 positive FCP and DIFAL rates stay refused: no reviewed source
      says whether the FCP surcharge or the Senate's interstate rate is reduced,
      and the official layout only takes pICMSInter 4, 7 or 12 (fail closed);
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
    expected = adct128_tag(competence.year)
    fcp_family = (rates.fcp_rate, rates.fcp_st_rate, rates.fcp_destination_rate)
    if any(rate is not None and rate > zero for rate in fcp_family):
        raise FiscalValidationError(
            f"regra {identity}: em {competence.year} o FCP (ADCT art. 82) não tem "
            "redução definida no ADCT art. 128 por fonte revisada; ST, FCP ou DIFAL com "
            "FCP ficam bloqueados até a resposta normativa"
        )
    difal = (rates.difal_destination_rate, rates.difal_interstate_rate)
    if any(rate is not None and rate > zero for rate in difal):
        raise FiscalValidationError(
            f"regra {identity}: em {competence.year} o DIFAL fica bloqueado: o ADCT art. "
            "128 não diz se a alíquota interestadual (Resolução do Senado) é reduzida e o "
            "leiaute oficial só aceita pICMSInter 4, 7 ou 12; ST, FCP ou DIFAL aguardam norma"
        )
    if rates.st_rate is not None and rates.st_rate > zero:
        if rates.icms_rtc_transition != expected or rates.st_rtc_law_rate is None:
            raise FiscalValidationError(
                f"regra {identity}: em {competence.year} a alíquota de ICMS-ST deve declarar "
                f"a redução {expected} do ADCT art. 128 sobre a alíquota fixada em lei"
            )
        st_reduced = adct128_reduced_rate(rates.st_rtc_law_rate, "ICMS", competence)
        if rates.st_rate != st_reduced:
            raise FiscalValidationError(
                f"regra {identity}: alíquota de ICMS-ST {rates.st_rate} difere de "
                f"{st_reduced} (fixada em lei {rates.st_rtc_law_rate} × {expected}); "
                "possível ST sem redução ou com dupla redução"
            )
    elif rates.st_rtc_law_rate is not None:
        raise FiscalValidationError(
            f"regra {identity}: alíquota de ST fixada em lei sem alíquota de ST positiva"
        )
    if rates.icms_rate == zero and rates.icms_rtc_law_rate is None:
        return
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
