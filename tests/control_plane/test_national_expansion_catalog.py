"""The national coverage snapshot is consultative and preserves negative gates."""

import hashlib
import json
from dataclasses import FrozenInstanceError
from importlib.resources import files

import pytest

from kordena_fiscal.control_plane.national_expansion_catalog import (
    CATALOG_RESOURCE,
    CATALOG_SHA256,
    EVIDENCE_RESOURCE,
    EVIDENCE_SHA256,
    DocumentaryStatus,
    _parse_catalog,
    _validate_municipal_evidence,
    national_expansion_catalog,
)
from kordena_fiscal.control_plane.national_priority_inventory import NAT_PRIORITY_PILOTS
from kordena_fiscal.runtime.ibge_municipality_catalog import municipality_catalog


def _raw() -> bytes:
    return files("kordena_fiscal.runtime").joinpath(CATALOG_RESOURCE).read_bytes()


def test_catalog_integrity_and_scope() -> None:
    assert hashlib.sha256(_raw()).hexdigest() == CATALOG_SHA256
    groups = national_expansion_catalog()
    codes = [code for group in groups for code in group.municipality_codes]
    assert len(groups) == 38
    assert len({group.uf for group in groups}) == 27
    assert len(codes) == len(set(codes)) == 298
    assert all(pilot.municipality_ibge in codes for pilot in NAT_PRIORITY_PILOTS)
    assert all(
        municipality_catalog()[code][0] == group.uf
        for group in groups for code in group.municipality_codes
    )
    assert all(not hasattr(group, "provider_binding_id") for group in groups)
    assert json.loads(_raw())["is_runtime_authority"] is False


def test_documentary_blocks_and_waves() -> None:
    groups = {(g.uf, g.wave): g for g in national_expansion_catalog()}
    assert groups["GO", 2].document_status is DocumentaryStatus.DOCS_READY_AUDIT_PENDING
    for uf in ("PI", "RO", "AC", "RR", "AP", "DF", "SP"):
        assert groups[uf, 1].document_status is DocumentaryStatus.REQUIRES_BR_NETWORK_CHECK
    for uf in ("BA", "CE", "ES", "GO", "MS", "MT", "PE", "PR", "RJ", "RS", "SC"):
        assert len(groups[uf, 1].municipality_codes) == 6
        assert len(groups[uf, 2].municipality_codes) == 10
    for uf in ("CE", "ES", "MS", "MT", "PE"):
        assert groups[uf, 2].document_status is DocumentaryStatus.DOCS_READY_AUDIT_PENDING
    assert len(groups["SP", 1].municipality_codes) == 23
    assert len(groups["MG", 1].municipality_codes) == 20
    assert groups["DF", 1].municipality_codes == ("5300108",)


def test_catalog_immutable() -> None:
    group = national_expansion_catalog()[0]
    with pytest.raises(FrozenInstanceError):
        group.uf = "SP"  # type: ignore[misc]


@pytest.mark.parametrize("case", ["authority", "duplicate", "wrong_uf", "status", "extra", "go"])
def test_reject_invalid_snapshot(case: str) -> None:
    data = json.loads(_raw())
    groups = data["groups"]
    if case == "authority":
        data["is_runtime_authority"] = True
    elif case == "duplicate":
        groups[0]["municipality_codes"].append(groups[0]["municipality_codes"][0])
    elif case == "wrong_uf":
        groups[0]["municipality_codes"][0] = "3550308"
    elif case == "status":
        groups[0]["document_status"] = "production_ready"
    elif case == "extra":
        groups[0]["provider_binding_id"] = "invalid"
    else:
        next(g for g in groups if g["uf"] == "GO" and g["wave"] == 2)[
            "document_status"
        ] = "docs_audited"
    with pytest.raises(ValueError):
        _parse_catalog(json.dumps(data).encode())


def _evidence_raw() -> bytes:
    return files("kordena_fiscal.runtime").joinpath(EVIDENCE_RESOURCE).read_bytes()


def test_municipal_evidence_completeness_and_queues() -> None:
    raw = _evidence_raw()
    assert hashlib.sha256(raw).hexdigest() == EVIDENCE_SHA256
    groups = national_expansion_catalog()
    _validate_municipal_evidence(raw, groups)
    rows = json.loads(raw)["municipalities"]
    assert len(rows) == len({r["ibge"] for r in rows}) == 298
    network = [r for r in rows if r["document_status"] == "requires_br_network_check"]
    pending = [r for r in rows if r["document_status"] == "docs_ready_audit_pending"]
    assert len(network) == 54
    assert {r["uf"] for r in network} == {"AC", "AP", "DF", "PI", "RO", "RR", "SP"}
    assert len(pending) == 116
    assert {r["uf"] for r in pending} == {
        "AM", "CE", "ES", "GO", "MG", "MS", "MT", "PA", "PE",
    }
    assert all(r["is_runtime_authority"] is False for r in rows)
    assert all(r["rounding_rule"] is None for r in rows)
    assert all(
        r["rps_series"] is None and r["rps_type"] is None
        for r in rows if r["ibge"] != "3505708"
    )
    by_code = {r["ibge"]: r for r in rows}
    assert by_code["3545209"]["provider_nfse"] == "Emissor Nacional"
    assert by_code["3527306"]["dual_routing"] is None
    assert by_code["3548500"]["provider_nfse"] is None


@pytest.mark.parametrize("case", ["missing", "duplicate", "authority", "source", "value", "flag"])
def test_reject_invalid_municipal_evidence(case: str) -> None:
    data = json.loads(_evidence_raw())
    rows = data["municipalities"]
    if case == "missing":
        rows.pop()
    elif case == "duplicate":
        rows.append(rows[0])
    elif case == "authority":
        rows[0]["is_runtime_authority"] = True
    elif case == "source":
        rows[0]["source_documents"] = []
    elif case == "value":
        rows[0]["provider_nfse"] = "unverified"
    else:
        rows[0]["dual_routing"] = True
    with pytest.raises(ValueError):
        _validate_municipal_evidence(json.dumps(data).encode(), national_expansion_catalog())


def test_sp_mg_scoped_documentary_observations() -> None:
    rows = json.loads(_evidence_raw())["municipalities"]
    by_code = {r["ibge"]: r for r in rows}
    assert sum(r["uf"] == "MG" and bool(r["channel_hints"]) for r in rows) == 20
    assert by_code["3118007"]["provider_nfse"] == "Emissor Nacional"
    assert by_code["3118007"]["dual_routing"] is False
    assert by_code["3151800"]["provider_nfse"] == "NFe-cidades"
    assert by_code["3151800"]["dual_routing"] is None
    assert "Cidade360 ISS Digital" in by_code["3118601"]["provider_nfse"]
    assert by_code["3505708"]["rps_type"] == "RPS"
    assert "4 posições" in by_code["3505708"]["rps_series"]
    assert "leiaute textual" in by_code["3505708"]["verified_field_scope"]
    assert by_code["3534401"]["cancellation_window"] is None
    assert by_code["3551009"]["provider_nfse"] is None
    assert by_code["3127701"]["reported_dual_routing"] is None
    assert by_code["3125101"]["provider_nfse"] is None
    for code in ("3118007", "3151800", "3118601", "3505708", "3534401"):
        assert any("SHA-256 do PDF arquivado:" in s for s in by_code[code]["primary_evidence"])
    assert all(r["is_runtime_authority"] is False for r in rows)


def test_sp_mg_regulatory_reconciliation_is_consultative() -> None:
    rows = json.loads(_evidence_raw())["municipalities"]
    scope = [r for r in rows if r["uf"] in {"SP", "MG"}]
    assert len(scope) == 43
    assert sum(r["provider_nfse"] is not None for r in scope) == 26
    assert sum(r["cancellation_window"] is not None for r in scope) == 7
    assert sum(r["dual_routing"] is not None for r in scope) == 11
    assert all(r["is_runtime_authority"] is False for r in scope)
    assert all(
        "NFV1_SP_MG_REGULATORY_RECONCILIATION_2026-12-21.md" in r["source_documents"]
        for r in scope
    )
    by_code = {r["ibge"]: r for r in scope}
    for code, days in (
        ("3106200", 730), ("3106705", 90), ("3143302", 90), ("3122306", 30),
    ):
        window = by_code[code]["cancellation_window"]
        assert str(days) in window["value"]
        assert window["basis"] and window["scope"]
    assert "500 mil" in by_code["3106705"]["cancellation_window"]["scope"]
    assert "imposto ainda não recolhido" in by_code["3143302"]["cancellation_window"]["scope"]
    assert "31/11/2026" in by_code["3505708"]["verified_field_scope"]
    assert by_code["3509205"]["provider_nfse"] is None
    assert by_code["3525003"]["provider_nfse"] is None
    assert by_code["3509502"]["dual_routing"] is None
    assert by_code["3531803"]["dual_routing"] is False
    assert by_code["3548500"]["provider_nfse"] is None


def test_sp_mg_contract_delta_preserves_historical_scope() -> None:
    rows = json.loads(_evidence_raw())["municipalities"]
    by_code = {r["ibge"]: r for r in rows}
    assert "01/11/2026" in by_code["3118601"]["verified_field_scope"]
    assert by_code["3118601"]["dual_routing"] is None
    gv = by_code["3127701"]
    assert "NOBE" in gv["provider_nfse"]
    assert "E&L Cloud" in gv["verified_field_scope"]
    assert "análise fiscal" in gv["cancellation_window"]["scope"]
    assert gv["rps_type"] is None and gv["rps_series"] is None
    assert "SIGCORP" in by_code["3131307"]["provider_nfse"]
    assert "municipal referido" in by_code["3552205"]["provider_nfse"]
    for code in ("3152501", "3131703", "3170107"):
        assert by_code[code]["provider_nfse"] is None
        assert by_code[code]["primary_evidence"]
    for code in ("3118601", "3127701", "3131307", "3552205",
                 "3152501", "3131703", "3170107"):
        assert by_code[code]["is_runtime_authority"] is False
        assert by_code[code]["dual_routing"] is None
        assert (
            "NFV1_SP_MG_CONTRACT_EVIDENCE_DELTA_2026-12-21.md"
            in by_code[code]["source_documents"]
        )


def test_effective_municipal_documentary_promotions() -> None:
    groups = national_expansion_catalog()
    statuses = {
        code: group.status_for(code) for group in groups for code in group.municipality_codes
    }
    assert len(statuses) == 298
    assert sum(s is DocumentaryStatus.DOCS_AUDITED for s in statuses.values()) == 159
    assert sum(s is DocumentaryStatus.DOCS_READY_AUDIT_PENDING for s in statuses.values()) == 85
    assert sum(s is DocumentaryStatus.REQUIRES_BR_NETWORK_CHECK for s in statuses.values()) == 54
    assert statuses["1302603"] is DocumentaryStatus.DOCS_AUDITED
    for code in ("5108402", "1506807", "5102504", "3200607", "5107602", "5007208"):
        assert statuses[code] is DocumentaryStatus.DOCS_AUDITED
    for code in ("3152501", "2616407", "5006200", "1303403"):
        assert statuses[code] is DocumentaryStatus.DOCS_READY_AUDIT_PENDING
    assert statuses["2304400"] is DocumentaryStatus.DOCS_READY_AUDIT_PENDING
    assert statuses["5218805"] is DocumentaryStatus.DOCS_READY_AUDIT_PENDING
    assert statuses["3550308"] is DocumentaryStatus.REQUIRES_BR_NETWORK_CHECK
    with pytest.raises(ValueError):
        groups[0].status_for("9999999")


@pytest.mark.parametrize(
    "case", ["network", "duplicate", "future", "authority", "source", "unknown"],
)
def test_reject_invalid_documentary_promotions(case: str) -> None:
    data = json.loads(_raw())
    rows = data["municipal_documentary_promotions"]["municipalities"]
    if case == "network":
        rows[0]["ibge"] = "3550308"
    elif case == "duplicate":
        rows.append(rows[0])
    elif case == "future":
        rows[0]["effective_from"] = "2027-01-01"
    elif case == "authority":
        rows[0]["is_runtime_authority"] = True
    elif case == "source":
        rows[0]["sources"] = []
    else:
        rows[0]["ibge"] = "9999999"
    with pytest.raises(ValueError):
        _parse_catalog(json.dumps(data).encode())
