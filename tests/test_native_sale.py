"""Manual sales use authenticated HTTP, real signatures, XSD and durable preparation."""
# ruff: noqa: F811 -- imported pytest fixtures are requested by name.
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from lxml import etree
from test_bling_canonical import mapping, preparation_database, signing_material  # noqa: F401

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.archive.danfe_pdf import render_authorized_nfe_danfe
from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.control_plane.commercial import ConfiguredFiscalOperation, ProviderBinding
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalValidationError,
    Gtin,
    StateRegistration,
)
from kordena_fiscal.runtime.native_sale_policy import sale_policy_key
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    HumanIdentityService,
    InMemoryHumanAccountRepository,
    InMemoryWebSessionRepository,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.signing.nfe_xmldsig import verify_official_nfe4_signature
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault
from kordena_fiscal.web import create_app
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER
from kordena_fiscal.web.portal_runtime import DurableHumanPortalExecutor
from kordena_fiscal.xml.official_nfe_schema import OfficialNfeEnvelopeValidator


def client(db, *, tenant="tenant", role=PortalRole.OWNER, operation_executor=None):
    hasher = ScryptPasswordHasher()
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository((HumanAccount(
            account_id="manual-" + tenant, email="manual@example.com",
            password_hash=hasher.hash("synthetic-password-only"), tenant_id=tenant,
            role=role, unit_ids=frozenset({"unit"}),
        ),)), sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
    )
    web = TestClient(create_app(
        human_identity=identity, portal_executor=DurableHumanPortalExecutor(
            db, operation_executor=operation_executor,
            danfe_renderer=render_authorized_nfe_danfe),
    ), base_url="https://nfcore.test")
    assert web.post("/v1/auth/login", json={
        "email": "manual@example.com", "password": "synthetic-password-only",
    }).status_code == 200
    return web


def post(web, payload, key="manual-attempt", *, operation="prepareNativeSale"):
    return web.post("/v1/portal/operations/" + operation, json=payload, headers={
        CSRF_HEADER: web.cookies.get(CSRF_COOKIE), "Idempotency-Key": key,
    })


def _make_sale_setup(
    preparation_database, mapping, signing_material, tmp_path, monkeypatch,
    *, state: str, host_namespace: str = "fm-nfcore",
):
    db = preparation_database
    now = datetime.now(UTC) - timedelta(minutes=1)
    scope = replace(mapping["issuer"].scope, host_namespace=host_namespace)
    issuer = replace(
        mapping["issuer"], scope=scope, effective_from=now - timedelta(days=1),
        address=replace(
            mapping["issuer"].address,
            jurisdiction=BrazilianJurisdiction(
                state, "3550308" if state == "SP" else "3106200",
            ),
            municipality_name="Sao Paulo" if state == "SP" else "Belo Horizonte",
        ),
        state_registration=StateRegistration(state, "123456789"),
    )
    product = replace(mapping["products_by_code"]["SKU"], scope=scope,
        gtin=Gtin("SEM GTIN"), effective_from=now - timedelta(days=1))
    with db() as uow:
        uow.control_plane.add_organization(FiscalOrganization("tenant", "Synthetic"))
        uow.control_plane.add_unit(FiscalUnitRegistration(
            "tenant", "unit", "Synthetic", frozenset({FiscalEnvironment.HOMOLOGATION})))
        uow.control_plane.add_profile(issuer)
        uow.commercial.add_product_profile(product)
        for kind in (FiscalDocumentKind.NFE, FiscalDocumentKind.NFCE):
            uow.commercial.put_provider_binding(ProviderBinding(
                binding_id="manual-" + kind.value, tenant_id="tenant", unit_id="unit",
                environment=FiscalEnvironment.HOMOLOGATION, document_kind=kind,
                jurisdiction=issuer.address.jurisdiction,
                operation=ConfiguredFiscalOperation.AUTHORIZE,
                provider_id="sefaz-" + state.lower() + "-homologacao-" + kind.value + "4"))
        uow.commit()
    root = tmp_path / "policies"
    root.mkdir()
    monkeypatch.setenv("NFCORE_SALE_FISCAL_POLICY_ROOT", str(root))
    policies = {}
    for kind in (FiscalDocumentKind.NFE, FiscalDocumentKind.NFCE):
        policy = {
            "schema_version": 1, "policy_id": "synthetic-manual", "version": 1,
            "host_namespace": host_namespace, "tenant_id": "tenant", "unit_id": "unit",
            "environment": "homologation", "document_kind": kind.value,
            "issuer_profile_id": issuer.profile_id, "issuer_profile_version": issuer.version,
            "products": {"p1": {"version": product.version}}, "series": 1,
            "sale_options": {"nature": "VENDA", "presence": 1, "freight_mode": 9},
            "rules": [{
                "rule_id": "synthetic-sale", "version": 1, "priority": 1,
                "effective_from": (now - timedelta(days=1)).isoformat(),
                "source_normative": "urn:synthetic:manual-test-only",
                "selector": {"state_code": state, "tax_regime": 1,
                    "recipient_profile": "consumer_final", "ncm_prefix": "21"},
                "outcome": {"cfop": "5102", "icms_code": "102", "pis_cst": "07",
                    "cofins_cst": "07", "nfe_rates": {"icms_rate": "0",
                        "pis_rate": "0", "cofins_rate": "0",
                        "pis_base": "net", "cofins_base": "net"}},
            }],
        }
        raw = json.dumps(policy).encode()
        digest = hashlib.sha256(raw).hexdigest()
        name = sale_policy_key(scope, kind)
        (root / (name + ".json")).write_bytes(raw)
        (root / (name + ".sha256")).write_text(digest)
        policies[kind.value] = digest
    calls = []

    class Vault:
        def resolve(self, **kwargs):
            calls.append(kwargs)
            assert kwargs["issuer_cnpj"] == issuer.cnpj.value
            return signing_material

    monkeypatch.setattr(EncryptedA1Vault, "from_environ", staticmethod(lambda: Vault()))
    payload = {
        "unit_id": "unit", "environment": "homologation", "document_kind": "nfce",
        "source_id": "sale-1", "issued_at": now.isoformat(),
        "policy_sha256": policies["nfce"], "recipient": None,
        "items": [{"product_id": "p1", "quantity": "2", "unit_price": "5.00",
            "discount": "0.00", "freight": "0.00", "other": "0.00"}],
        "payments": [{"method": "cash", "amount": "20.00"}], "change_amount": "10.00",
    }
    return db, scope, payload, policies, calls, root


@pytest.fixture
def sale_setup(preparation_database, mapping, signing_material, tmp_path, monkeypatch):
    return _make_sale_setup(
        preparation_database, mapping, signing_material, tmp_path, monkeypatch,
        state="MG",
    )


@pytest.fixture
def sp_sale_setup(preparation_database, mapping, signing_material, tmp_path, monkeypatch):
    return _make_sale_setup(
        preparation_database, mapping, signing_material, tmp_path, monkeypatch,
        state="SP",
    )


def test_sp_nfce_exact_city_binding_cannot_be_reused_across_scope(
    sp_sale_setup,
) -> None:
    """Control Plane issuer CNPJ and city, not a statewide placeholder, grant 65."""
    from kordena_fiscal.runtime.canonical_fiscal_composition import (
        _require_sp_nfce_binding,
    )

    db, scope, payload, _, _, _ = sp_sale_setup
    web = client(db)
    response = post(web, payload)
    assert response.status_code == 200, response.text
    app = FiscalApplicationService(db)
    access_key = app.load_prepared_document_authorization(
        scope, response.json()["document_id"],
    ).access_key
    city = app.resolve_scoped_issuer_jurisdiction(
        scope=scope, issuer_cnpj=access_key.issuer_identifier,
        instant=datetime.now(UTC),
    )
    assert city.state_code == "SP"
    assert city.municipality_ibge_code == "3550308"
    _require_sp_nfce_binding(
        app, scope, access_key, ConfiguredFiscalOperation.AUTHORIZE,
    )
    with pytest.raises(FiscalValidationError, match="scoped fiscal issuer"):
        app.resolve_scoped_issuer_jurisdiction(
            scope=replace(scope, tenant_id="other"),
            issuer_cnpj=access_key.issuer_identifier, instant=datetime.now(UTC),
        )
    with pytest.raises(FiscalValidationError, match="scoped fiscal issuer"):
        app.resolve_scoped_issuer_jurisdiction(
            scope=scope, issuer_cnpj="11222333000181",
            instant=datetime.now(UTC),
        )
    with pytest.raises(FiscalValidationError):
        _require_sp_nfce_binding(
            app, replace(scope, unit_id="other"), access_key,
            ConfiguredFiscalOperation.AUTHORIZE,
        )
    with pytest.raises(FiscalValidationError):
        _require_sp_nfce_binding(
            app, scope, access_key, ConfiguredFiscalOperation.QUERY,
        )


def test_sp_nfce_same_authenticated_portal_qr_v3_signature_replay_and_isolation(
    sp_sale_setup, signing_material,
) -> None:
    db, scope, payload, policies, calls, root = sp_sale_setup
    web = client(db)
    reviewed = post(
        web, {"unit_id": "unit", "environment": "homologation", "document_kind": "nfce"},
        operation="reviewNativeSale",
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["policy_sha256"] == policies["nfce"]
    first = post(web, payload)
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "ready_to_transmit"
    assert first.json()["transmitted"] is False
    document_id = first.json()["document_id"]
    prepared = FiscalApplicationService(db).load_prepared_document_authorization(
        scope, document_id,
    )
    assert prepared.access_key.value[:2] == "35"
    assert prepared.access_key.value[20:22] == "65"
    OfficialNfeEnvelopeValidator()(prepared.signed_xml)
    root_xml = etree.fromstring(prepared.signed_xml)
    verify_official_nfe4_signature(root_xml, signing_material)
    ns = {"n": "http://www.portalfiscal.inf.br/nfe"}
    qr = root_xml.xpath("string(//n:qrCode)", namespaces=ns)
    assert qr == (
        "https://www.homologacao.nfce.fazenda.sp.gov.br/qrcode?p="
        + prepared.access_key.value + "|3|2"
    )
    assert root_xml.xpath("string(//n:urlChave)", namespaces=ns) == (
        "https://www.homologacao.nfce.fazenda.sp.gov.br/consulta"
    )
    replay = post(client(db), payload)
    assert replay.status_code == 200, replay.text
    assert replay.json()["replay"] is True
    assert replay.json()["document_id"] == document_id
    assert len(calls) == 1
    cross_tenant = client(db, tenant="other")
    assert cross_tenant.get(
        f"/v1/portal/documents/{document_id}/artifacts/authorized_xml",
        params={"unit_id": "unit", "environment": "homologation"},
    ).status_code == 404


def test_nfce_http_preparation_signature_schema_replay_restart_and_numbering(
    sale_setup, signing_material,
):
    db, scope, payload, policies, calls, root = sale_setup
    web = client(db)
    review = post(web, {k: payload[k] for k in ("unit_id", "environment", "document_kind")},
        operation="reviewNativeSale")
    assert review.status_code == 200, review.text
    assert review.json()["policy_sha256"] == policies["nfce"]
    assert calls == []
    first = post(web, payload)
    assert first.status_code == 200, first.text
    identifier = first.json()["document_id"]
    assert first.json()["transmitted"] is False
    assert first.json()["status"] == "ready_to_transmit"
    app = FiscalApplicationService(db)
    prepared = app.load_prepared_document_authorization(scope, identifier)
    assert prepared.access_key.value[20:22] == "65"
    assert prepared.access_key.value[25:34] == "000000001"
    OfficialNfeEnvelopeValidator()(prepared.signed_xml)
    xml = etree.fromstring(prepared.signed_xml)
    verify_official_nfe4_signature(xml, signing_material)
    ns = {"n": "http://www.portalfiscal.inf.br/nfe"}
    assert xml.xpath("string(//n:vTroco)", namespaces=ns) == "10.00"
    assert xml.xpath("string(//n:qrCode)", namespaces=ns).endswith(
        prepared.access_key.value + "|3|2")
    assert not xml.xpath("//n:dest", namespaces=ns)
    # Recreate HTTP executor; persisted replay must not open or sign with A1 again.
    again = post(client(db), payload)
    assert again.status_code == 200, again.text
    assert again.json()["replay"] is True and len(calls) == 1
    assert post(web, payload | {"change_amount": "9.00"}, "another").status_code == 409
    # Policy is archived exactly once; both replay and conflict preserve fiscal number.
    with db() as uow:
        assert len(uow.archive.list_for_document(scope, identifier)) == 2
        assert len([a for a in uow.archive.list_for_scope(scope)
            if a.media_type == "application/vnd.nfcore.sale-fiscal-policy.v1+json"]) == 1
    next_sale = post(web, payload | {"source_id": "sale-2"}, "second")
    assert next_sale.status_code == 200, next_sale.text
    second = app.load_prepared_document_authorization(scope, next_sale.json()["document_id"])
    assert second.access_key.value[25:34] == "000000002"
    recipient = {"document": "12345678000195", "name": "Synthetic recipient",
        "street": "Rua Sintetica", "number": "1", "district": "Centro",
        "municipality_name": "Belo Horizonte", "municipality_ibge_code": "3106200",
        "state": "MG", "postal_code": "30110000", "ie_indicator": 9, "final_consumer": True}
    nfe = post(web, payload | {"document_kind": "nfe", "policy_sha256": policies["nfe"],
        "recipient": recipient, "payments": [{"method": "pix", "amount": "10.00"}],
        "change_amount": "0.00"}, "nfe-attempt")
    assert nfe.status_code == 200, nfe.text
    prepared55 = app.load_prepared_document_authorization(scope, nfe.json()["document_id"])
    assert prepared55.access_key.value[20:22] == "55"
    assert prepared55.access_key.value[25:34] == "000000001"


@pytest.mark.parametrize("mutation", [
    {"tenant_id": "foreign"}, {"unit_id": "foreign"}, {"environment": "production"},
    {"provider_id": "arbitrary"}, {"policy_sha256": "0" * 64},
    {"items": []}, {"payments": []}, {"document_kind": "nfse"},
])
def test_sale_rejects_spoofing_and_invalid_facts_without_preparation(sale_setup, mutation):
    db, scope, payload, policies, calls, root = sale_setup
    response = post(client(db), payload | mutation)
    assert response.status_code in {400, 403, 409}, response.text
    with db() as uow:
        assert not uow.lifecycle.list_for_scope(scope)
    assert calls == []


def test_manual_sale_csrf_permission_and_foreign_tenant(sale_setup):
    db, scope, payload, policies, calls, root = sale_setup
    web = client(db)
    assert web.post("/v1/portal/operations/prepareNativeSale", json=payload).status_code == 403
    assert post(client(db, role=PortalRole.AUDITOR), payload).status_code == 403
    assert post(client(db, tenant="foreign"), payload).status_code in {400, 403}
    assert calls == []


def test_invalid_payment_rolls_back_allocation_and_can_be_corrected(sale_setup):
    db, scope, payload, policies, calls, root = sale_setup
    web = client(db)
    invalid = copy.deepcopy(payload)
    invalid["payments"][0]["amount"] = "15.00"
    assert post(web, invalid).status_code == 400
    with db() as uow:
        assert not uow.lifecycle.list_for_scope(scope)
    valid = post(web, payload)
    assert valid.status_code == 200, valid.text
    prepared = FiscalApplicationService(db).load_prepared_document_authorization(scope,
        valid.json()["document_id"])
    assert prepared.access_key.value[25:34] == "000000001"


def test_policy_digest_tampering_is_rejected_before_a1(sale_setup):
    db, scope, payload, policies, calls, root = sale_setup
    path = root / (sale_policy_key(scope, FiscalDocumentKind.NFCE) + ".json")
    path.write_bytes(path.read_bytes() + b" ")
    assert post(client(db), payload).status_code == 400
    assert calls == []


def test_replay_survives_policy_removal_and_claims_new_command_key(sale_setup):
    db, scope, payload, policies, calls, root = sale_setup
    web = client(db)
    first = post(web, payload)
    assert first.status_code == 200, first.text
    for path in root.iterdir():
        path.unlink()
    again = post(web, payload, "retry-after-rotation")
    assert again.status_code == 200 and again.json()["document_id"] == first.json()["document_id"]
    assert len(calls) == 1
    conflict = post(web, payload | {"source_id": "different"}, "retry-after-rotation")
    assert conflict.status_code == 409


def test_no_matching_tax_rule_is_controlled_without_preparation(sale_setup):
    db, scope, payload, policies, calls, root = sale_setup
    name = sale_policy_key(scope, FiscalDocumentKind.NFCE)
    path = root / (name + ".json")
    policy = json.loads(path.read_bytes())
    policy["rules"][0]["selector"]["ncm_prefix"] = "99"
    raw = json.dumps(policy).encode()
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    (root / (name + ".sha256")).write_text(digest)
    result = post(client(db), payload | {"policy_sha256": digest})
    assert result.status_code == 400, result.text
    assert calls == []


def test_legal_counter_converges_hosts_units_and_rejects_other_tenant(sale_setup):
    from concurrent.futures import ThreadPoolExecutor

    from kordena_fiscal.domain import ElectronicInvoiceModel
    from kordena_fiscal.numbering import FiscalSequenceKey, SequenceStateError

    db, scope, *_ = sale_setup
    app = FiscalApplicationService(db)
    key = FiscalSequenceKey.from_scope(scope, model=ElectronicInvoiceModel.NFE,
        series=7, issuer_cnpj="12345678000195")
    other_channel = replace(key, host_namespace="bling", unit_id="unit-other")
    # Concurrent transactions must share one legal stream, not merely count
    # sequential calls in one host partition. Runs on SQLite and PostgreSQL.
    with ThreadPoolExecutor(max_workers=4) as pool:
        numbers = list(pool.map(lambda i: app.reserve_number(
            key if i % 2 else other_channel).number, range(8)))
    assert sorted(numbers) == list(range(1, 9))
    with db() as uow:
        assert uow.sequences.last_reserved(key) == uow.sequences.last_reserved(other_channel) == 8
    with pytest.raises(SequenceStateError, match="tenant"):
        app.reserve_number(replace(other_channel, tenant_id="foreign"))
    # Model 65 is an independent legal sequence.
    assert app.reserve_number(replace(key, model=ElectronicInvoiceModel.NFCE)).number == 1


def test_legal_numbering_adopts_legacy_high_water_and_rollback(sale_setup):
    from kordena_fiscal.domain import ElectronicInvoiceModel
    from kordena_fiscal.numbering import FiscalSequenceKey, FiscalSequencePolicy

    db, scope, *_ = sale_setup
    key = FiscalSequenceKey.from_scope(scope, model=ElectronicInvoiceModel.NFE,
        series=9, issuer_cnpj="12345678000195")
    with db() as uow:
        # Pre-upgrade row; the new code must never start this issuer at one.
        uow.sequences._connection.execute("""INSERT INTO fm_fiscal_sequences
            (host_namespace,tenant_id,unit_id,environment,model,series,
             first_number,max_number,last_reserved) VALUES (?,?,?,?,?,?,?,?,?)""",
            (scope.host_namespace, scope.tenant_id, scope.unit_id, "homologation",55,9,1,None,42))
        uow.commit()
    with db() as uow:
        assert uow.sequences.reserve_next(key, FiscalSequencePolicy()).number == 43
        # rollback the first adoption and reservation together
    app = FiscalApplicationService(db)
    assert app.reserve_number(key).number == 43
    # Legacy callers resolve the unique persisted issuer; no parallel writer.
    assert app.reserve_number(replace(key, issuer_cnpj=None)).number == 44


def test_legal_numbering_rejects_unbound_durable_writer(sale_setup):
    from kordena_fiscal.domain import ElectronicInvoiceModel
    from kordena_fiscal.numbering import FiscalSequenceKey, SequenceStateError

    db, scope, *_ = sale_setup
    key = FiscalSequenceKey.from_scope(replace(scope, unit_id="unconfigured"),
        model=ElectronicInvoiceModel.NFE, series=1)
    with pytest.raises(SequenceStateError, match="issuer"):
        FiscalApplicationService(db).reserve_number(key)


def test_policy_installer_uses_same_validator_and_scope(sale_setup, tmp_path):
    from kordena_fiscal.runtime.native_sale_policy import install_reviewed_policy, load_sale_policy

    db, scope, payload, policies, calls, root = sale_setup
    name = sale_policy_key(scope, FiscalDocumentKind.NFCE)
    destination = tmp_path / "installed-policies"
    assert install_reviewed_policy(root / (name + ".json"), destination) == name
    _, digest, _ = load_sale_policy({"NFCORE_SALE_FISCAL_POLICY_ROOT": str(destination)},
        scope, FiscalDocumentKind.NFCE)
    assert digest == policies["nfce"]


def test_sp_nfce_full_canonical_portal_issue_replay_query_xml_and_pdf(
    sp_sale_setup, signing_material, monkeypatch,
) -> None:
    """Same auth/tenant, Control Plane, A1, XML signature, archive and Portal."""
    from unittest.mock import Mock

    from kordena_fiscal.gateway.nfe_sp_homologation import (
        SefazHomologationAuthorizationGateway,
    )
    from kordena_fiscal.operations import FakeFiscalOperationsGateway
    from kordena_fiscal.runtime.canonical_fiscal_composition import (
        build_runtime_fiscal_handler_factory,
    )
    from kordena_fiscal.runtime.fiscal_runtime import (
        CanonicalFiscalOperationPath,
        CanonicalPortalOperationExecutor,
    )

    db, scope, payload, policies, calls, root = sp_sale_setup
    exchange = Mock()
    ns = "http://www.portalfiscal.inf.br/nfe"

    def synthetic_sp_sefaz(self, soap, context, timeout):
        exchange(soap)
        envelope = etree.fromstring(soap)
        signed = envelope.find(f".//{{{ns}}}enviNFe")
        assert signed is not None
        verify_official_nfe4_signature(signed, signing_material)
        key = signed.find(f".//{{{ns}}}infNFe").get("Id")[3:]
        assert key[20:22] == "65" and key[:2] == "35"
        digest = signed.findtext(".//{http://www.w3.org/2000/09/xmldsig#}DigestValue")
        return (
            '<Envelope xmlns="http://www.w3.org/2003/05/soap-envelope"><Body>'
            f'<retEnviNFe xmlns="{ns}" versao="4.00"><tpAmb>2</tpAmb>'
            '<verAplic>synthetic</verAplic><cUF>35</cUF><cStat>104</cStat>'
            '<xMotivo>Lote sintetico</xMotivo>'
            '<protNFe versao="4.00"><infProt><tpAmb>2</tpAmb>'
            f'<chNFe>{key}</chNFe><nProt>135000000000001</nProt>'
            f'<digVal>{digest}</digVal><cStat>100</cStat>'
            '<xMotivo>Autorizacao sintetica interna</xMotivo>'
            '</infProt></protNFe></retEnviNFe></Body></Envelope>'
        ).encode()

    monkeypatch.setattr(
        SefazHomologationAuthorizationGateway,
        "_https_exchange", synthetic_sp_sefaz,
    )

    class ScopedVault:
        def resolve(self, *, scope, issuer_cnpj):
            assert scope.tenant_id == "tenant" and scope.unit_id == "unit"
            assert scope.environment is FiscalEnvironment.HOMOLOGATION
            assert issuer_cnpj == "12345678000195"
            return signing_material

    application = FiscalApplicationService(db)
    query_gateway = FakeFiscalOperationsGateway()
    handlers = build_runtime_fiscal_handler_factory(
        operations_gateway=query_gateway,
        certificate_vault=ScopedVault(),
    )(application)
    web = client(db, operation_executor=CanonicalPortalOperationExecutor(
        unit_of_work_factory=db,
        path=CanonicalFiscalOperationPath(application, handlers=handlers),
    ))
    prepared = post(web, payload)
    assert prepared.status_code == 200, prepared.text
    doc_id = prepared.json()["document_id"]
    params = {"unit_id": "unit", "environment": "homologation"}
    url = f"/v1/portal/documents/{doc_id}/artifacts/"
    assert web.get(url + "authorized_xml", params=params).status_code == 404
    issued = post(
        web, params | {"document_id": doc_id},
        "sp-nfce-issue", operation="issueFiscalDocument",
    )
    assert issued.status_code == 200, issued.text
    assert issued.json()["status"] == "authorized"
    replay = post(
        web, params | {"document_id": doc_id},
        "sp-nfce-retry", operation="issueFiscalDocument",
    )
    assert replay.status_code == 200, replay.text
    assert exchange.call_count == 1
    archived = web.get(url + "authorized_xml", params=params)
    assert archived.status_code == 200 and b"nfeProc" in archived.content
    verify_official_nfe4_signature(etree.fromstring(archived.content), signing_material)
    pdf = web.get(url + "auxiliary_pdf", params=params)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    key = application.load_prepared_document_authorization(scope, doc_id).access_key.value
    queried = post(
        web, params | {"access_key": key},
        "sp-nfce-query", operation="queryFiscalDocument",
    )
    assert queried.status_code == 200, queried.text
    assert queried.json()["status"] == "authorized"
    assert len(query_gateway.query_calls) == 1 and exchange.call_count == 1


@pytest.mark.parametrize("kind", ["nfe", "nfce"])
def test_http_sale_prepare_emit_query_xml_and_pdf(sale_setup, signing_material, kind):
    from kordena_fiscal.gateway.nfe_sp_homologation import (
        build_mg_nfce_homologation_gateway,
        build_mg_nfe_homologation_gateway,
    )
    from kordena_fiscal.operations import FakeFiscalOperationsGateway
    from kordena_fiscal.runtime.canonical_fiscal_composition import (
        build_runtime_fiscal_handler_factory,
    )
    from kordena_fiscal.runtime.fiscal_runtime import (
        CanonicalFiscalOperationPath,
        CanonicalPortalOperationExecutor,
    )

    db, scope, payload, policies, calls, root = sale_setup
    if kind == "nfe":
        payload = payload | {
            "document_kind": kind, "policy_sha256": policies[kind], "change_amount": "0.00",
            "payments": [{"method": "pix", "amount": "10.00"}],
            "recipient": {"document": "12345678000195", "name": "Synthetic recipient",
                "street": "Rua Sintetica", "number": "1", "district": "Centro",
                "municipality_name": "Belo Horizonte", "municipality_ibge_code": "3106200",
                "state": "MG", "postal_code": "30110000", "ie_indicator": 9,
                "final_consumer": True},
        }
    exchange_calls = []
    ns = "http://www.portalfiscal.inf.br/nfe"

    def exchange(soap, *_args):
        exchange_calls.append(soap)
        xml = etree.fromstring(soap)
        verify_official_nfe4_signature(xml.find(f".//{{{ns}}}enviNFe"), signing_material)
        key = xml.find(f".//{{{ns}}}infNFe").get("Id")[3:]
        digest = xml.findtext(".//{http://www.w3.org/2000/09/xmldsig#}DigestValue")
        return (
            '<Envelope xmlns="http://www.w3.org/2003/05/soap-envelope"><Body>'
            f'<retEnviNFe xmlns="{ns}" versao="4.00"><tpAmb>2</tpAmb>'
            '<verAplic>synthetic</verAplic><cStat>104</cStat><xMotivo>Lote processado</xMotivo>'
            '<cUF>31</cUF><dhRecbto>2026-11-16T12:00:00-03:00</dhRecbto>'
            '<protNFe versao="4.00"><infProt><tpAmb>2</tpAmb><verAplic>synthetic</verAplic>'
            f'<chNFe>{key}</chNFe><dhRecbto>2026-11-16T12:00:00-03:00</dhRecbto>'
            f'<nProt>131000000000001</nProt><digVal>{digest}</digVal>'
            '<cStat>100</cStat><xMotivo>Autorizado teste sintetico</xMotivo>'
            '</infProt></protNFe></retEnviNFe></Body></Envelope>'
        ).encode()

    builder = (
        build_mg_nfce_homologation_gateway if kind == "nfce"
        else build_mg_nfe_homologation_gateway
    )
    gateway = builder(
        resolve_certificate=lambda *_args: signing_material, exchange=exchange)
    app = FiscalApplicationService(db)
    query_gateway = FakeFiscalOperationsGateway()
    handlers = build_runtime_fiscal_handler_factory(
        operations_gateway=query_gateway, authorization_gateway=gateway)(app)
    web = client(db, operation_executor=CanonicalPortalOperationExecutor(
        unit_of_work_factory=db, path=CanonicalFiscalOperationPath(app, handlers=handlers)))
    prepared = post(web, payload)
    assert prepared.status_code == 200, prepared.text
    identifier = prepared.json()["document_id"]
    params = {"unit_id": "unit", "environment": "homologation"}
    url = f"/v1/portal/documents/{identifier}/artifacts/"
    assert web.get(url + "authorized_xml", params=params).status_code == 404
    body = params | {"document_id": identifier}
    issued = post(web, body, "emit-manual", operation="issueFiscalDocument")
    assert issued.status_code == 200, issued.text
    assert issued.json()["status"] == "authorized"
    replay = post(web, body, "emit-retry", operation="issueFiscalDocument")
    assert replay.status_code == 200 and len(exchange_calls) == 1
    archived = web.get(url + "authorized_xml", params=params)
    assert archived.status_code == 200 and b"nfeProc" in archived.content
    assert b"SignatureValue" in archived.content
    verify_official_nfe4_signature(etree.fromstring(archived.content), signing_material)
    pdf = web.get(url + "auxiliary_pdf", params=params)
    assert pdf.status_code == 200, pdf.text
    assert pdf.content.startswith(b"%PDF")
    key = app.load_prepared_document_authorization(scope, identifier).access_key.value
    queried = post(web, params | {"access_key": key}, "query", operation="queryFiscalDocument")
    assert queried.status_code == 200, queried.text
    assert queried.json()["status"] == "authorized"
    assert len(query_gateway.query_calls) == 1 and len(exchange_calls) == 1
    forbidden = client(db, tenant="other")
    assert forbidden.get(url + "authorized_xml", params=params).status_code == 404



def _reviewed_recipient(state: str) -> dict:
    city, ibge, cep = {
        "SP": ("Sao Paulo", "3550308", "01001000"),
        "MG": ("Belo Horizonte", "3106200", "30110000"),
    }[state]
    return {
        "document": "52998224725", "name": "Synthetic recipient",
        "street": "Rua Sintetica", "number": "1", "district": "Centro",
        "municipality_name": city, "municipality_ibge_code": ibge,
        "state": state, "postal_code": cep, "ie_indicator": 9, "final_consumer": True,
    }


def test_sp_nfce_identified_consumer_same_state_and_denies_cross_state(
    sp_sale_setup, signing_material,
) -> None:
    db, scope, payload, _, calls, _ = sp_sale_setup
    web = client(db)
    denied = post(web, payload | {"recipient": _reviewed_recipient("MG")}, "wrong-uf")
    assert denied.status_code == 400, denied.text
    assert calls == []
    accepted = post(web, payload | {"recipient": _reviewed_recipient("SP")}, "right-uf")
    assert accepted.status_code == 200, accepted.text
    prepared = FiscalApplicationService(db).load_prepared_document_authorization(
        scope, accepted.json()["document_id"],
    )
    OfficialNfeEnvelopeValidator()(prepared.signed_xml)
    xml = etree.fromstring(prepared.signed_xml)
    verify_official_nfe4_signature(xml, signing_material)
    ns = {"n": "http://www.portalfiscal.inf.br/nfe"}
    assert xml.xpath("string(//n:dest/n:CPF)", namespaces=ns) == "52998224725"
    assert xml.xpath("string(//n:dest/n:enderDest/n:UF)", namespaces=ns) == "SP"
    assert xml.xpath("string(//n:idDest)", namespaces=ns) == "1"
    assert prepared.access_key.value[25:34] == "000000001"
    assert len(calls) == 1


def test_sale_policy_version_is_monotonic_and_previous_sale_replays(
    sp_sale_setup, tmp_path,
) -> None:
    from kordena_fiscal.runtime.native_sale_policy import install_reviewed_policy, load_sale_policy

    db, scope, payload, policies, calls, root = sp_sale_setup
    web = client(db)
    first = post(web, payload)
    assert first.status_code == 200, first.text
    name = sale_policy_key(scope, FiscalDocumentKind.NFCE)
    source = tmp_path / "reviewed.json"
    original = (root / (name + ".json")).read_bytes()
    source.write_bytes(original)
    assert install_reviewed_policy(source, root) == name
    policy = json.loads(original)
    policy["series"] = 2
    source.write_bytes(json.dumps(policy).encode())
    with pytest.raises(FiscalValidationError, match="higher reviewed version"):
        install_reviewed_policy(source, root)
    assert (root / (name + ".json")).read_bytes() == original
    policy["version"] = 2
    source.write_bytes(json.dumps(policy).encode())
    install_reviewed_policy(source, root)
    _, updated, _ = load_sale_policy(
        {"NFCORE_SALE_FISCAL_POLICY_ROOT": str(root)}, scope, FiscalDocumentKind.NFCE,
    )
    assert updated != policies["nfce"]
    source.write_bytes(original)
    with pytest.raises(FiscalValidationError, match="higher reviewed version"):
        install_reviewed_policy(source, root)
    replay = post(web, payload, "original-sale-replay")
    assert replay.status_code == 200 and replay.json()["replay"] is True
    assert replay.json()["document_id"] == first.json()["document_id"]
    stale = post(web, payload | {"source_id": "stale-review"}, "stale-review")
    assert stale.status_code == 409
    assert len(calls) == 1
    fresh = post(web, payload | {"source_id": "new-sale", "policy_sha256": updated}, "new-sale")
    assert fresh.status_code == 200, fresh.text
    prepared = FiscalApplicationService(db).load_prepared_document_authorization(
        scope, fresh.json()["document_id"],
    )
    assert prepared.access_key.value[22:25] == "002"


def test_sale_policy_installer_rejects_incomplete_pair(sp_sale_setup, tmp_path):
    from kordena_fiscal.runtime.native_sale_policy import install_reviewed_policy

    _, scope, _, _, _, root = sp_sale_setup
    name = sale_policy_key(scope, FiscalDocumentKind.NFCE)
    source = tmp_path / "reviewed.json"
    source.write_bytes((root / (name + ".json")).read_bytes())
    (root / (name + ".sha256")).unlink()
    with pytest.raises(FiscalValidationError, match="incomplete"):
        install_reviewed_policy(source, root)
    assert not (root / (name + ".sha256")).exists()


def test_manual_nfe_requires_reviewed_exact_interstate_destination(
    sp_sale_setup, tmp_path, signing_material,
):
    from kordena_fiscal.runtime.native_sale_policy import install_reviewed_policy, load_sale_policy

    db, scope, payload, _, calls, root = sp_sale_setup
    web = client(db)
    name = sale_policy_key(scope, FiscalDocumentKind.NFE)
    path = root / (name + ".json")
    policy = json.loads(path.read_bytes())
    recipient = _reviewed_recipient("MG")
    sale = payload | {
        "document_kind": "nfe", "recipient": recipient,
        "payments": [{"method": "pix", "amount": "10.00"}], "change_amount": "0.00",
        "policy_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    denied = post(web, sale)
    assert denied.status_code == 400
    assert calls == []
    policy["version"] = 2
    rule = copy.deepcopy(policy["rules"][0])
    rule["rule_id"] = "synthetic-interstate-only"
    rule["outcome"]["cfop"] = "6102"
    policy["rules"].append(rule)
    source = tmp_path / "reviewed.json"
    source.write_bytes(json.dumps(policy).encode())
    with pytest.raises(FiscalValidationError):
        install_reviewed_policy(source, root)
    rule["selector"]["destination_state_code"] = "MG"
    source.write_bytes(json.dumps(policy).encode())
    install_reviewed_policy(source, root)
    loaded, digest, _ = load_sale_policy(
        {"NFCORE_SALE_FISCAL_POLICY_ROOT": str(root)}, scope, FiscalDocumentKind.NFE,
    )
    assert loaded["rules"][1]["selector"]["destination_state_code"] == "MG"
    # Do not invent DIFAL values; even an exact destination rule is not enough
    # for this final-consumer scenario without a complete approved calculation.
    assert digest != sale["policy_sha256"]
    denied_difal = post(web, sale | {"policy_sha256": digest}, "missing-difal")
    assert denied_difal.status_code == 400, denied_difal.text
    with db() as uow:
        assert not uow.lifecycle.list_for_scope(scope)
    # An explicitly reviewed taxpayer/resale scenario uses a different rule.
    taxpayer_rule = copy.deepcopy(rule)
    taxpayer_rule["rule_id"] = "synthetic-interstate-taxpayer-only"
    taxpayer_rule["selector"]["recipient_profile"] = "taxpayer"
    policy["rules"].append(taxpayer_rule)
    policy["version"] = 3
    source.write_bytes(json.dumps(policy).encode())
    install_reviewed_policy(source, root)
    _, current, _ = load_sale_policy(
        {"NFCORE_SALE_FISCAL_POLICY_ROOT": str(root)}, scope, FiscalDocumentKind.NFE,
    )
    taxpayer = recipient | {
        "document": "11222333000181", "ie_indicator": 1,
        "final_consumer": False, "state_registration": "123456789",
    }
    prepared_response = post(web, sale | {
        "recipient": taxpayer, "policy_sha256": current,
    }, "reviewed-taxpayer-sale")
    assert prepared_response.status_code == 200, prepared_response.text
    prepared = FiscalApplicationService(db).load_prepared_document_authorization(
        scope, prepared_response.json()["document_id"],
    )
    OfficialNfeEnvelopeValidator()(prepared.signed_xml)
    xml = etree.fromstring(prepared.signed_xml)
    verify_official_nfe4_signature(xml, signing_material)
    ns = {"n": "http://www.portalfiscal.inf.br/nfe"}
    assert xml.xpath("string(//n:idDest)", namespaces=ns) == "2"
    assert xml.xpath("string(//n:CFOP)", namespaces=ns) == "6102"
    assert xml.xpath("string(//n:dest/n:enderDest/n:UF)", namespaces=ns) == "MG"
    assert prepared.access_key.value[25:34] == "000000001"



def test_legacy_interstate_policy_can_only_be_replaced_by_reviewed_successor(
    sp_sale_setup, tmp_path,
):
    from kordena_fiscal.runtime.native_sale_policy import install_reviewed_policy, load_sale_policy

    _, scope, _, _, _, root = sp_sale_setup
    kind = FiscalDocumentKind.NFE
    name = sale_policy_key(scope, kind)
    path = root / (name + ".json")
    legacy = json.loads(path.read_bytes())
    legacy["rules"][0]["outcome"]["cfop"] = "6102"
    raw = json.dumps(legacy).encode()
    path.write_bytes(raw)
    (root / (name + ".sha256")).write_text(hashlib.sha256(raw).hexdigest())
    env = {"NFCORE_SALE_FISCAL_POLICY_ROOT": str(root)}
    with pytest.raises(FiscalValidationError):
        load_sale_policy(env, scope, kind)
    candidate = copy.deepcopy(legacy)
    candidate["rules"][0]["selector"]["destination_state_code"] = "MG"
    source = tmp_path / "reviewed-successor.json"
    source.write_bytes(json.dumps(candidate).encode())
    with pytest.raises(FiscalValidationError, match="higher reviewed version"):
        install_reviewed_policy(source, root)
    candidate["version"] = 2
    source.write_bytes(json.dumps(candidate).encode())
    assert install_reviewed_policy(source, root) == name
    loaded, _, _ = load_sale_policy(env, scope, kind)
    assert loaded["version"] == 2
