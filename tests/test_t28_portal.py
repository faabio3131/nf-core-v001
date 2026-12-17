"""T28 scoped portal integration; official ZIP is mandatory in the dedicated gate."""

import os
from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID, ObjectIdentifier
from lxml import etree
from test_bling_b03_http import login_client
from test_t23_department import ITEM, Units, send
from test_t23_department import database as db_fixture

from kordena_fiscal.application.esocial_projection import RubricReview, rubric_xml
from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault

database = db_fixture
ISSUER = "12345678000195"
URL = "/v1/portal/payroll/esocial?unit_id=unit"
PREVIEW = "/v1/portal/payroll/esocial/rubric-preview?unit_id=unit"
REVIEW = dict(
    code="R", revision=1, table="DP", kind=1, social_security="11",
    income_tax="11", fgts="11", review="review-1", approved=True,
)


def scope(tenant="tenant"):
    return ExecutionScope(tenant, "unit", FiscalEnvironment.HOMOLOGATION, "t28", "fm-nfcore")


def synthetic_a1():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.now(UTC)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Synthetic T28")])
    cert = (
        x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.OtherName(
                    ObjectIdentifier("2.16.76.1.3.3"),
                    bytes.fromhex("0c0e") + ISSUER.encode("ascii"),
                ),
            ]), critical=False,
        )
        .add_extension(x509.KeyUsage(
            digital_signature=True, content_commitment=True, key_encipherment=True,
            data_encipherment=False, key_agreement=False, key_cert_sign=False,
            crl_sign=False, encipher_only=False, decipher_only=False,
        ), critical=True)
        .sign(key, hashes.SHA256())
    )
    password = b"synthetic-only"
    return pkcs12.serialize_key_and_certificates(
        b"synthetic", key, cert, None, serialization.BestAvailableEncryption(password),
    ), password


def client_for(tmp_path, database, vault=None, **kw):
    return login_client(
        tmp_path, portal_executor=Units(), payroll_database=database,
        certificate_vault=vault, **kw,
    )[0]


def test_esocial_portal_scope_and_fail_closed(tmp_path, database, monkeypatch):
    monkeypatch.delenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE", raising=False)
    c = client_for(tmp_path / "owner", database)
    assert send(c, ITEM).status_code == 200
    data = c.get(URL)
    assert data.status_code == 200, data.text
    assert data.headers["Cache-Control"] == "no-store"
    assert data.json()["rubrics"] == [{"code": "R", "revision": 1, "name": "Base"}]
    # T28 catalogue (10) plus the six R1-FOLHA-020 DP events.
    assert len(data.json()["catalogue"]) == 16
    assert data.json()["official_schemas"] == "blocked"
    assert data.json()["transmission_enabled"] is False
    assert c.get(URL + "2").status_code == 403
    assert c.post(PREVIEW, json=REVIEW).status_code == 403
    assert client_for(tmp_path / "operator", database, role="operator").get(URL).status_code == 403
    foreign = client_for(tmp_path / "foreign", database, tenant="foreign")
    assert foreign.get(URL).json()["rubrics"] == []
    c.cookies.clear()
    assert c.get(URL).status_code == 401


def test_rubric_source_projection(tmp_path, database):
    c = client_for(tmp_path / "owner", database)
    assert send(c, ITEM).status_code == 200
    with database.payroll(scope(), "operator") as store:
        request = RubricReview.model_validate(REVIEW)
        data, source = rubric_xml(store, request, issuer=Cnpj(ISSUER), now=datetime.now(UTC))
        root = etree.fromstring(data)
        assert root.xpath("string(//*[local-name()='natRubr'])") == "1000"
        assert root.xpath("string(//*[local-name()='dscRubr'])") == "Base"
        assert root.xpath("string(//*[local-name()='nrInsc'])") == ISSUER[:8]
        assert len(source) == 64
        assert len(root[0].get("Id")) == 36
    assert send(c, dict(ITEM, name="Revisada"), 1).status_code == 200
    with database.payroll(scope(), "operator") as store:
        with pytest.raises(Conflict, match="STALE_PAYROLL_REFERENCE"):
            rubric_xml(store, request, issuer=Cnpj(ISSUER), now=datetime.now(UTC))
    with database.payroll(scope("foreign"), "operator") as store:
        with pytest.raises(Conflict, match="STALE_PAYROLL_REFERENCE"):
            rubric_xml(store, request, issuer=Cnpj(ISSUER), now=datetime.now(UTC))


def test_actual_vault_and_official_xsd_when_configured(tmp_path, database, monkeypatch):
    # Ordinary CI proves the missing-package block. The dedicated gate sets the
    # actual pinned ZIP and requires the successful end-to-end branch below.
    archive = os.getenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE")
    vault = EncryptedA1Vault(directory=tmp_path / "vault", master_key=b"q" * 32)
    pfx, password = synthetic_a1()
    vault.provision(scope=scope(), issuer_cnpj=ISSUER, pkcs12_bytes=pfx, password=password)
    c = client_for(tmp_path / "owner", database, vault)
    assert send(c, ITEM).status_code == 200
    headers = {"X-CSRF-Token": c.cookies.get("nfcore_csrf")}
    blocked = c.post(PREVIEW, json={**REVIEW, "tenant_id": "foreign"}, headers=headers)
    assert blocked.status_code == 422
    if not archive:
        monkeypatch.delenv("NFCORE_ESOCIAL_SCHEMA_ARCHIVE", raising=False)
        assert c.post(PREVIEW, json=REVIEW, headers=headers).status_code == 503
        return
    assert c.get(URL).json()["official_schemas"] == "available"
    assert c.get(URL).json()["certificate"] == "available"
    signed = c.post(PREVIEW, json=REVIEW, headers=headers)
    assert signed.status_code == 200, signed.text
    assert signed.headers["X-NFCore-Mode"] == "simulation-preview-no-dispatch"
    assert signed.headers["Cache-Control"] == "no-store"
    from kordena_fiscal.xml.esocial_schema import configured_esocial_schemas

    assert configured_esocial_schemas().validate(
        "S-1010", signed.content, employer=("1", ISSUER[:8]),
    ).xml_sha256
    assert b"synthetic-only" not in signed.content
    other = client_for(tmp_path / "foreign", database, vault, tenant="foreign")
    assert send(other, ITEM).status_code == 200
    assert other.post(PREVIEW, json=REVIEW, headers={
        "X-CSRF-Token": other.cookies.get("nfcore_csrf"),
    }).status_code == 503
