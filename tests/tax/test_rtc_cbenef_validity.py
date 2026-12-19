"""Conferência do cBenef com originais estaduais, sem atestar direito ao benefício."""

from datetime import date, datetime
from pathlib import Path

import pytest

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.tax import rtc_cbenef_catalog as catalog


@pytest.mark.parametrize(
    ("uf", "version", "codes", "rows"),
    [("ES", "2026-11-12", 248, 249), ("RS", "2026-12-14", 537, 541)],
)
def test_import_all_codes_and_keep_history(
    uf: str, version: str, codes: int, rows: int,
) -> None:
    table = catalog.load_official_cbenef_workbook(uf, version)
    assert len(table.rows) == codes
    assert sum(map(len, table.rows.values())) == rows
    assert all(k.startswith(uf) for k in table.rows)
    assert len(table.source_sha256) == 64
    assert table.source_url.startswith("https://")


def test_rs_keeps_distinct_history_and_boundary_dates() -> None:
    def check(day: date) -> catalog.OfficialCbenefCompatibility:
        return catalog.verify_cbenef_cst_validity(
            uf="RS", code="RS051019", version="2026-12-14", icms_cst="40",
            operation_date=day,
        )

    first = check(date(2019, 12, 31))
    second = check(date(2020, 1, 1))
    assert first.starts_on == date(2016, 10, 1)
    assert first.ends_on == date(2019, 12, 31)
    assert second.starts_on == date(2020, 1, 1)
    assert second.ends_on == date(2024, 4, 30)
    assert first.row_number != second.row_number
    assert check(date(2024, 4, 30)) == check(date(2024, 4, 30))
    assert first.transmission_authorized is False
    assert second.transmission_authorized is False


def test_es_with_explicit_bounds_and_exact_source() -> None:
    proof = catalog.verify_cbenef_cst_validity(
        uf="ES", code="ES100088", version="2026-11-12", icms_cst="40",
        operation_date=date(2026, 4, 30),
    )
    assert proof.starts_on == date(2022, 3, 7)
    assert proof.ends_on == date(2026, 4, 30)
    assert proof.sheet == "CBENEF"
    assert proof.source_statement
    assert proof.source_sha256 == (
        "a4571e74f324b6afa8081f0090fc2195e702839e5f28972286633bedacd78f10"
    )
    assert proof.transmission_authorized is False


@pytest.mark.parametrize(
    ("uf", "version", "code", "icms_cst", "day", "message"),
    [
        ("RS", "2026-12-14", "RS051019", "40", date(2016, 9, 30), "vigência"),
        ("RS", "2026-12-14", "RS051019", "40", date(2024, 5, 1), "vigência"),
        ("RS", "2026-12-14", "RS051019", "00", date(2020, 1, 1), "incompatível"),
        ("RS", "2026-12-14", "RS999998", "40", date(2026, 12, 19), "inexistente"),
        ("RS", "2026-12-14", "ES100001", "40", date(2026, 12, 19), "inexistente"),
        ("RS", "2026-12-14", "RS051001", "40", date(2026, 12, 20), "posterior"),
        ("RS", "2026-12-14", "SEM CBENEF", "40", date(2026, 12, 19), "omissão"),
        ("RS", "2026-12-14", "RS051001", "000", date(2026, 12, 19), "dois dígitos"),
        ("RS", "2026-12-14", "RS051001", "40", datetime(2026, 12, 19), "data"),
        ("ES", "2026-11-12", "ES100088", "40", date(2026, 5, 1), "vigência"),
        ("ES", "2026-11-12", "ES100044", "40", date(2026, 12, 19), "ambígua"),
        ("ES", "2026-11-12", "ES999999", "40", date(2026, 12, 19), "não comprovado"),
        ("ES", "2026-10-11", "ES100001", "40", date(2026, 12, 19), "não verificada"),
        ("GO", "2026-12-19", "GO800001", "40", date(2026, 12, 19), "não verificada"),
        ("SP", "2026-09-01", "SP010030", "40", date(2026, 12, 19), "não verificada"),
    ],
)
def test_cbenef_fail_closed(
    uf: str, version: str, code: str, icms_cst: str, day: date, message: str,
) -> None:
    with pytest.raises(FiscalValidationError, match=message):
        catalog.verify_cbenef_cst_validity(
            uf=uf, code=code, version=version, icms_cst=icms_cst, operation_date=day,
        )


def test_open_end_does_not_invent_expiry() -> None:
    proof = catalog.verify_cbenef_cst_validity(
        uf="RS", version="2026-12-14", code="RS051001", icms_cst="40",
        operation_date=date(2026, 12, 19),
    )
    assert proof.ends_on is None
    assert proof.verified_on == date(2026, 12, 19)


def test_changed_original_is_rejected_before_xlsx_load(monkeypatch: pytest.MonkeyPatch) -> None:
    read_bytes = Path.read_bytes

    def altered(path: Path) -> bytes:
        result = read_bytes(path)
        return result + b"\x00" if path.name == "cBenef_RS_20261214.xlsx" else result

    monkeypatch.setattr(Path, "read_bytes", altered)
    with pytest.raises(FiscalValidationError, match="SHA-256"):
        catalog.load_official_cbenef_workbook("RS", "2026-12-14")
