"""Scoped table and leave previews, based on existing T25 and official XSD gate."""

import os
from datetime import UTC, datetime

import pytest
from lxml import etree
from test_t23_department import LINK, WORKER, send
from test_t23_department import database as db_fixture
from test_t25_events import ILL, call, issue
from test_t28_portal import ISSUER, URL, client_for, scope, synthetic_a1

from kordena_fiscal.application.esocial_reviewed import (
    REVIEW_ADAPTER,
    profile_reference,
    reviewed_xml,
)
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

database = db_fixture
EMPLOYER = (ISSUER, "Empresa de teste", "1234567")
PREVIEW = "/v1/portal/payroll/esocial/reviewed-preview?unit_id=unit"
NOW = datetime(2026, 12, 16, 12, tzinfo=UTC)


def body(profile, event, **fields):
    return dict(profile_sha256=profile, review="review-1", approved=True, event=event, **fields)


def table_requests(profile):
    return [
        body(
            profile, "S-1000", valid_from="2026-02", classification="99",
            non_cooperative_private_company=True, construction=0, payroll_relief=0,
            small_business=False,
        ),
        body(
            profile, "S-1020", valid_from="2026-02", classification="99",
            lotation="L1", fpas="515", third_parties="0115",
            ordinary_establishment_without_suspension=True,
        ),
    ]


def test_reviewed_table_source_and_constraints(database, tmp_path):
    c = client_for(tmp_path / "owner", database)
    profile = c.get(URL).json()["profile_sha256"]
    with database.payroll(scope(), "operator") as store:
        assert profile == profile_reference(store, EMPLOYER)
        for data in table_requests(profile):
            request = REVIEW_ADAPTER.validate_python(data)
            xml, proof = reviewed_xml(store, request, employer=EMPLOYER, now=NOW)
            root = etree.fromstring(xml)
            assert root.xpath("string(//*[local-name()='nrInsc'])") == ISSUER[:8]
            assert len(proof) == 64
        bad = table_requests(profile)[1] | {"classification": "01"}
        with pytest.raises(Conflict, match="ESOCIAL_LOTATION_REVIEW_REQUIRED"):
            reviewed_xml(store, REVIEW_ADAPTER.validate_python(bad), employer=EMPLOYER, now=NOW)
    with database.payroll(scope("foreign"), "operator") as store:
        with pytest.raises(Conflict, match="STALE_PAYROLL_REFERENCE"):
            reviewed_xml(
                store, REVIEW_ADAPTER.validate_python(table_requests(profile)[0]),
                employer=EMPLOYER, now=NOW,
            )


def test_leave_uses_issued_receipt_and_identity(database, tmp_path):
    c = client_for(tmp_path / "owner", database)
    assert send(c, WORKER).status_code == 200
    assert send(c, LINK).status_code == 200
    assert call(c, issue(ILL, key="leave")).status_code == 200
    data = c.get(URL).json()
    row, = data["leave_sources"]
    assert "cpf" not in row and "name" not in row
    review = body(
        data["profile_sha256"], "S-2230", event_key=row["key"], receipt_sha256=row["digest"],
        cpf="52998224725", reason="03", last_day="2026-03-20", return_evidence="return-1",
    )
    with database.payroll(scope(), "operator") as store:
        request = REVIEW_ADAPTER.validate_python(review)
        xml, _ = reviewed_xml(store, request, employer=EMPLOYER, now=NOW)
        root = etree.fromstring(xml)
        assert root.xpath("string(//*[local-name()='dtIniAfast'])") == "2026-03-01"
        assert root.xpath("string(//*[local-name()='dtTermAfast'])") == "2026-03-20"
        assert root.xpath("string(//*[local-name()='matricula'])") == "C"
        for changed in (
            {"cpf": "11144477735"}, {"receipt_sha256": "0" * 64}, {"event_key": "missing"},
            {"last_day": "2026-03-21"}, {"reason": "01"},
        ):
            with pytest.raises(Conflict):
                reviewed_xml(
                    store, REVIEW_ADAPTER.validate_python(review | changed),
                    employer=EMPLOYER, now=NOW,
                )


def test_reviewed_previews_official_gate(database, tmp_path, monkeypatch):
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    assert send(c, WORKER).status_code == 200
    assert send(c, LINK).status_code == 200
    assert call(c, issue(ILL, key="leave")).status_code == 200
    view = c.get(URL).json()
    row, = view["leave_sources"]
    requests = table_requests(view["profile_sha256"]) + [
        body(
            view["profile_sha256"], "S-2230", event_key=row["key"],
            receipt_sha256=row["digest"], cpf="52998224725", reason="03",
        ),
    ]
    headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
    assert c.post(PREVIEW, json=requests[0]).status_code == 403
    assert c.post(
        PREVIEW, json=requests[0] | {"tenant_id": "other"}, headers=headers,
    ).status_code == 422
    if not os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE"):
        monkeypatch.delenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE", raising=False)
        assert c.post(PREVIEW, json=requests[0], headers=headers).status_code == 503
        return
    from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas

    for request in requests:
        response = c.post(PREVIEW, json=request, headers=headers)
        assert response.status_code == 200, response.text
        assert response.headers["X-NFCore-Mode"] == "simulation-preview-no-dispatch"
        assert response.headers["Cache-Control"] == "no-store"
        assert configured_esocial_schemas().validate(
            request["event"], response.content, employer=("1", ISSUER[:8]),
        ).xml_sha256
