"""Pré-auditoria RTC de cada item de NF-e/NFC-e antes de montar o XML.

Confere, contra a tabela oficial cClassTrib pinada no acervo (IT 2025.002 v1.71),
o que o motor de cálculo não pode conferir sozinho porque não conhece a data nem o
modelo do documento:

* o cClassTrib existe, pertence ao CST IBS/CBS declarado e é aceito no modelo
  (indNFe/indNFCe) e na data de emissão (dIniVig/dFimVig);
* no CST 200, as reduções declaradas são exatamente pRedIBS (UF e município) e
  pRedCBS da linha oficial — a regra de venda não inventa percentual;
* no modo ``informational_2026`` as alíquotas são as de teste da LC 214
  (IBS 0,1% estadual, 0% municipal, CBS 0,9%), fonte única em
  :mod:`kordena_fiscal.tax.rtc_2026_reference`.

Não escolhe classificação, não calcula tributo e não arredonda nada: só recusa
(fail-closed) o que diverge da fonte oficial.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.rtc_2026_reference import (
    RTC_2026_CBS_RATE,
    RTC_2026_IBS_MUNICIPAL_RATE,
    RTC_2026_IBS_STATE_RATE,
    RTC_2026_SOURCE,
)
from kordena_fiscal.tax.rtc_official_tables import check_classification_metadata

CCLASSTRIB_PINNED_VERSION = "1.71"
_DOCUMENTS = {"nfe": "NFe", "nfce": "NFCe"}


def _official_percent(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)):
        raise FiscalValidationError(f"{label} oficial ausente na tabela cClassTrib")
    try:
        parsed = Decimal(str(value))
    except InvalidOperation as exc:
        raise FiscalValidationError(f"{label} oficial ilegível na tabela cClassTrib") from exc
    if not parsed.is_finite() or not Decimal("0") <= parsed <= Decimal("100"):
        raise FiscalValidationError(f"{label} oficial fora de [0, 100]")
    return parsed


def preaudit_nfe_rtc_line(
    *,
    cst: str | None,
    classification: str | None,
    operation_date: date,
    document_kind: str,
    financial_mode: str | None,
    base_mode: str | None,
    uf_rate: Decimal | None,
    municipal_rate: Decimal | None,
    cbs_rate: Decimal | None,
    uf_reduction: Decimal | None,
    municipal_reduction: Decimal | None,
    cbs_reduction: Decimal | None,
) -> None:
    """Recusa o item cujo grupo IBS/CBS diverge da tabela oficial ou da LC 214."""
    if cst is None:
        return
    document = _DOCUMENTS.get(document_kind)
    if document is None:
        raise FiscalValidationError("pré-auditoria RTC aceita só NF-e e NFC-e")
    if classification is None:
        raise FiscalValidationError("RTC exige cClassTrib")
    row = check_classification_metadata(
        cst=cst,
        classification=classification,
        version=CCLASSTRIB_PINNED_VERSION,
        operation_date=operation_date,
        document=document,
    )
    reductions = (uf_reduction, municipal_reduction, cbs_reduction)
    if cst == "200":
        if any(value is None for value in reductions):
            raise FiscalValidationError("CST 200 exige as três reduções declaradas")
        expected_ibs = _official_percent(row.get("pRedIBS"), "pRedIBS")
        expected_cbs = _official_percent(row.get("pRedCBS"), "pRedCBS")
        if (
            uf_reduction != expected_ibs
            or municipal_reduction != expected_ibs
            or cbs_reduction != expected_cbs
        ):
            raise FiscalValidationError(
                f"redução RTC diverge da tabela oficial cClassTrib {classification} "
                f"(pRedIBS {expected_ibs}%, pRedCBS {expected_cbs}%)"
            )
    if financial_mode == "informational_2026" and base_mode != "non_taxed":
        if (uf_rate, municipal_rate, cbs_rate) != (
            RTC_2026_IBS_STATE_RATE, RTC_2026_IBS_MUNICIPAL_RATE, RTC_2026_CBS_RATE,
        ):
            raise FiscalValidationError(
                "alíquotas RTC de 2026 divergem da LC 214 "
                f"(IBS UF {RTC_2026_IBS_STATE_RATE}%, IBS Mun {RTC_2026_IBS_MUNICIPAL_RATE}%, "
                f"CBS {RTC_2026_CBS_RATE}%; {RTC_2026_SOURCE})"
            )
