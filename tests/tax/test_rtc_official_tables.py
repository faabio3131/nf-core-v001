"""Regressões consultivas, com os arquivos oficiais, sem efeito fiscal."""

from datetime import date, datetime
from typing import Any

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax.rtc_official_tables import (
    _require_period,
    check_classification_metadata,
    check_presumed_credit_metadata,
    load_official_rtc_table,
)


def test_catalog_has_all_codes_and_preserves_both_releases() -> None:
    credit = load_official_rtc_table("cCredPres", "1.70")
    classification = load_official_rtc_table("cClassTrib", "1.71")
    assert list(credit.sheets["cCredPres"]) == [f"{i:02d}" for i in range(1, 14)]
    assert len(credit.sheets["Planilha2"]) == 13
    assert len(classification.sheets["cClass 2026-09-01"]) == 173
    assert len(classification.sheets["CST 2026-09-01"]) == 18
    assert credit.sha256 != classification.sha256
    assert load_official_rtc_table("cCredPres", "1.70") is credit
    with pytest.raises(FiscalValidationError, match="versão"):
        load_official_rtc_table("cCredPres", "1.71")


def _credit(**overrides: Any) -> Any:
    kwargs = dict(code="02", version="1.70", tax="CBS", document="CTe",
                  appropriation="evento", operation_date=date(2027, 1, 1))
    return check_presumed_credit_metadata(**(kwargs | overrides))


def test_canonical_credit_boundary_and_payment_indicator() -> None:
    assert _credit()["indDecPag"] == 1
    assert _credit(code="03", document="NFe")["pAliqCredPresCBS"] == 0.07
    assert _credit(code="03", document="NFe", tax="IBS",
                   operation_date=date(2029, 1, 1))["ind_gIBSCredPres"] == 1
    assert _credit(code="04", document="NFe", appropriation="documento",
                   deduct=True)["indDeduzCredPres"] == 1


@pytest.mark.parametrize(("overrides", "error"), [
    ({"code": "00"}, "inexistente"),
    ({"operation_date": date(2026, 12, 31)}, "vigência"),
    ({"tax": "IPI"}, "tributo"),
    ({"code": "05", "tax": "IBS"}, "tributo"),
    ({"document": "NFe"}, "documento"),
    ({"document": "NFCe"}, "documento"),
    ({"appropriation": "documento"}, "modalidade"),
    ({"deduct": True}, "dedução"),
    ({"code": "03", "document": "NFe", "tax": "IBS",
      "operation_date": date(2028, 12, 31)}, "vigência"),
])
def test_catalog_refuses_incompatible_credit(overrides: dict[str, Any], error: str) -> None:
    with pytest.raises(FiscalValidationError, match=error):
        _credit(**overrides)


def test_known_cst_relation_requires_matching_document_and_vigency() -> None:
    context = dict(classification="550016", version="1.71", operation_date=date(2027, 1, 1),
                   document="NFe")
    row = check_classification_metadata(cst="550", **context)
    assert row["ind_gTribRegular"] == 1
    assert "Reidi" in str(row["Descrição cClassTrib"])
    with pytest.raises(FiscalValidationError, match="CST incompatível"):
        check_classification_metadata(cst="000", **context)


def test_abstract_interval_refuses_expired_or_missing_start() -> None:
    first, last = datetime(2027, 1, 1), datetime(2027, 1, 31)
    _require_period(first, last, date(2027, 1, 31))
    with pytest.raises(FiscalValidationError, match="vigência"):
        _require_period(first, last, date(2027, 2, 1))
    with pytest.raises(FiscalValidationError, match="vigência"):
        _require_period(None, last, date(2027, 1, 1))



def test_is_original_catalog_retains_cst_and_exact_ncm_extipi_identity() -> None:
    classes = load_official_rtc_table("ISClass", "1.00")
    ncms = load_official_rtc_table("NCMIS", "1.00")
    assert len(classes.sheets["cClassIS"]) == 39
    assert len(classes.sheets["CSTIS"]) == 5
    assert classes.sheets["cClassIS"]["000001"]["CST-IS"] == "000"
    assert classes.sheets["cClassIS"]["000001"]["dIniVig"] == datetime(2027, 2, 2)
    rows = ncms.sheets["NCM × EXTIPI"]
    assert len(rows) == 149
    assert rows["22021000"]["EXTIPI"] is None
    assert rows["22021000:01"]["EXTIPI"] == "01"
    assert rows["22021000"] is not rows["22021000:01"]
    with pytest.raises(FiscalValidationError, match="versão"):
        load_official_rtc_table("NCMIS", "99.99")
