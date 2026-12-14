"""Offline authorized archive return planning; no provider or fiscal side effects."""
from __future__ import annotations

import hashlib
import json
import os
import ssl
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from kordena_fiscal.archive import FiscalArchiveEntry, FiscalArchiveKind, RetentionPolicyMetadata
from kordena_fiscal.control_plane.webhook_policy import ApprovedWebhookConnection
from kordena_fiscal.domain import Cnpj, ElectronicInvoiceModel, ExecutionScope, FiscalEnvironment
from kordena_fiscal.gateway import webhook_transport
from kordena_fiscal.integrations.erp_contract import (
    ErpInstallationBinding,
    canonical_erp_json,
    erp_facts_digest,
)
from kordena_fiscal.integrations.erp_mirror import (
    PROJECTION_MEDIA_TYPE,
    ErpMirrorError,
    ErpMirrorGrant,
    ErpMirrorService,
)
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ErpRegistryError,
)
from kordena_fiscal.integrations.omie_fiscal_return import (
    OMIE_MIRROR_OPERATION,
    OmieFiscalReturnPlanner,
    observe_omie_import,
    obtain_omie_xml_parameters,
)
from kordena_fiscal.integrations.omie_v1 import (
    OMIE_SANDBOX_SHA256,
    OmieReviewRequired,
    omie_sandbox_registry,
)
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.xml.access_key import AccessKeyInput, build_access_key

NOW = datetime(2026, 12, 13, 18, tzinfo=UTC)
CNPJ = "11222333000181"
PROTO = "135260000000001"
KEY = build_access_key(AccessKeyInput(
    "35", NOW, Cnpj(CNPJ), ElectronicInvoiceModel(55), 1, 10, 1, 12345678,
)).value
ROOT = Path(__file__).resolve().parents[2] / "contracts" / "erp" / "v1"


@pytest.fixture(params=["sqlite", "postgres"])
def db(request, tmp_path):
    if request.param == "postgres":
        dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
        if not dsn:
            pytest.skip("real PostgreSQL CI DSN is required")
        database = PostgresFiscalDatabase(dsn)
    else:
        database = SqliteFiscalDatabase(tmp_path / "omie-return.sqlite3")
    database.initialize()
    try:
        yield database
    finally:
        if request.param == "postgres":
            database.close()


def _xml():
    # Deliberately synthetic archive. This is not an SEFAZ or signature certification.
    return (
        '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe>'
        f'<infNFe Id="NFe{KEY}"><ide><mod>55</mod><tpNF>1</tpNF><tpAmb>2</tpAmb>'
        '<dhEmi>2026-12-13T15:00:00-03:00</dhEmi></ide>'
        f'<emit><CNPJ>{CNPJ}</CNPJ></emit><infAdic><infCpl>A &amp; B | C</infCpl>'
        '</infAdic></infNFe><Signature xmlns="http://www.w3.org/2000/09/xmldsig#"/>'
        f'</NFe><protNFe><infProt><tpAmb>2</tpAmb><chNFe>{KEY}</chNFe>'
        f'<cStat>100</cStat><nProt>{PROTO}</nProt></infProt></protNFe></nfeProc>'
    ).encode()


def _world(db, *, xml=None, company=CNPJ, status="authorized"):
    scope = ExecutionScope(
        tenant_id=f"omie-return-{uuid4().hex}", unit_id="unit", host_namespace="omie",
        environment=FiscalEnvironment.HOMOLOGATION, correlation_id="return-test",
    )
    binding = ErpInstallationBinding(
        scope=scope, provider="omie", product="Omie ERP", product_version="v1",
        installation_id="installation-omie", external_account_id="account-omie",
        external_company_id=company, external_branch_id="branch-omie",
    )
    selected = ErpInstallationSelection(
        binding=binding, manifest_sha256=OMIE_SANDBOX_SHA256,
        configuration_profile="omie.v1-internal-sandbox", configuration_reference="cfg.omie",
        configuration_revision=1, enabled_operations=frozenset({OMIE_MIRROR_OPERATION}),
        active=True,
    )
    wire = next(
        x for x in json.loads((ROOT / "examples" / "wire-fixtures.json").read_text())["envelopes"]
        if x["record"]["kind"] == "fiscal_result"
    )
    wire["scope"] = binding.scope_claims()
    wire["source"].update(binding.source_claims())
    wire["correlation_id"] = scope.correlation_id
    facts = wire["record"]["facts"]
    doc = facts["document_id"]

    def archive(kind, content, media):
        return FiscalArchiveEntry.build(
            scope=scope, document_reference=doc, kind=kind, content=content,
            media_type=media, archived_at=NOW, retention=RetentionPolicyMetadata("synthetic", 1),
        )

    entry = archive(
        FiscalArchiveKind.AUTHORIZED_XML, _xml() if xml is None else xml, "application/xml",
    )
    facts.update({
        "access_key": KEY, "protocol_reference": PROTO, "status": status, "tax_lines": [],
        "archive_reference": {
            "reference": entry.entry_id, "sha256": entry.content_sha256,
            "media_type": entry.media_type, "size_bytes": len(entry.content),
        },
    })
    facts.pop("review_reference")
    wire["facts_sha256"] = erp_facts_digest(wire["record"])
    projection = archive(
        FiscalArchiveKind.OTHER, canonical_erp_json(wire), PROJECTION_MEDIA_TYPE,
    )
    with db.unit_of_work() as uow:
        uow.archive.append(entry)
        uow.archive.append(projection)
        uow.commit()

    class Authority:
        selection = selected
        grant = ErpMirrorGrant(
            selected, OMIE_MIRROR_OPERATION, doc, facts["result_reference"],
            projection.entry_id, entry.entry_id, frozenset(), False,
        )

        def resolve_active(self, candidate):
            return self.selection if candidate == scope else None

        def current(self, resolved, document_id):
            return self.grant if document_id == doc else None

    authority = Authority()
    runtime = ErpConnectorRuntime(omie_sandbox_registry(), authority, sandbox_enabled=True)
    planner = OmieFiscalReturnPlanner(ErpMirrorService(runtime, db, authority))
    return planner, authority, binding, doc, entry


def _listing(plan, **change):
    row = {
        "cChaveNFe": plan.access_key, "cAppId": plan.application_id, "cExcluido": "N",
        "cStatus": "4", "cOperacao": "11", "cOrigem": "API",
        "dDataEmissao": plan.emission_date, "nIdImportacao": 7, "nIdNFe": 8,
    }
    row.update(change)
    return canonical_erp_json({
        "nPagina": 1, "nRegistros": 1, "nTotPaginas": 1, "nTotRegistros": 1,
        "listagemNfe": [row],
    })


def test_authorized_archive_plan_is_deterministic_and_observation_is_not_digest_proof(db):
    planner, authority, binding, doc, entry = _world(db)
    args = binding.scope, binding.installation_id, doc
    plan = planner.prepare(*args)
    assert plan == planner.prepare(*args)
    assert plan.archive_sha256 == entry.content_sha256
    params = json.loads(plan.import_parameters)
    assert params["cChaveNFe"] == KEY and params["cAppId"] == plan.application_id
    assert "&amp;amp;" in params["cXmlNFe"] and "&#124;" in params["cXmlNFe"]
    assert params["cMd5NFe"] == hashlib.md5(
        params["cXmlNFe"].encode(), usedforsecurity=False,
    ).hexdigest()
    assert all(params[k] is True for k in (
        "lNaoMovEstoque", "lNaoGerarTitulo", "lNaoIncluirCliente", "lNaoIncluirProduto",
    ))
    assert "app_key" not in params and "app_secret" not in params
    assert json.loads(plan.listing_parameters())["cChaveNFe"] == KEY
    observed = observe_omie_import(plan, _listing(plan))
    assert observed is not None and observed.import_id == 7 and observed.invoice_id == 8
    assert not hasattr(observed, "digest")
    assert observe_omie_import(plan, canonical_erp_json({
        "nPagina": 1, "nRegistros": 0, "nTotPaginas": 0, "nTotRegistros": 0,
        "listagemNfe": [],
    })) is None
    for change in (
        {"cStatus": "1"}, {"cStatus": "9"}, {"cExcluido": "S"}, {"cAppId": "foreign"},
        {"cChaveNFe": "1" * 44}, {"cOperacao": "21"},
    ):
        with pytest.raises(OmieReviewRequired):
            observe_omie_import(plan, _listing(plan, **change))
    authority.grant = None
    with pytest.raises(ErpMirrorError):
        planner.prepare(*args)


@pytest.mark.parametrize("change", ["status", "issuer", "amb", "protocol", "doctype", "scope"])
def test_return_denials(db, change):
    kwargs = {}
    if change == "status":
        kwargs["status"] = "cancelled"
    elif change == "issuer":
        kwargs["company"] = "foreign-company"
    elif change == "amb":
        kwargs["xml"] = _xml().replace(b"<tpAmb>2", b"<tpAmb>1")
    elif change == "protocol":
        kwargs["xml"] = _xml().replace(b"<cStat>100", b"<cStat>101")
    elif change == "doctype":
        kwargs["xml"] = b"<!DOCTYPE nfeProc>" + _xml()
    planner, _, binding, doc, _ = _world(db, **kwargs)
    scope = binding.scope
    if change == "scope":
        scope = replace(scope, tenant_id="foreign")
    with pytest.raises((OmieReviewRequired, ErpRegistryError)):
        planner.prepare(scope, binding.installation_id, doc)


def test_pinned_https_factory_uses_numeric_address_and_verified_hostname(monkeypatch):
    target = ApprovedWebhookConnection(
        "https://app.omie.com.br/api/v1/geral/produtos/", "app.omie.com.br",
        "/api/v1/geral/produtos/", "93.184.216.34", 1,
    )
    connection = webhook_transport.build_pinned_https_connection(target, 10)
    raw = Mock()
    tls = Mock()
    wrap = Mock(return_value=tls)
    monkeypatch.setattr(webhook_transport.socket, "socket", Mock(return_value=raw))
    monkeypatch.setattr(ssl.SSLContext, "wrap_socket", wrap)
    connection.connect()
    raw.connect.assert_called_once_with(("93.184.216.34", 443))
    wrap.assert_called_once_with(raw, server_hostname="app.omie.com.br")
    assert connection._context.check_hostname
    assert connection._context.verify_mode == ssl.CERT_REQUIRED
    connection.close()


@pytest.mark.parametrize("scenario", [
    "same", "changed", "absent", "revoked", "wrong-key", "new-revision",
])
def test_read_only_return_reconciliation_uses_exact_xml_and_current_grant(db, scenario):
    planner, authority, binding, doc, archive = _world(db)
    scope, installation = binding.scope, binding.installation_id

    class Reader:
        def __init__(self):
            self.read_count = 0

        def list_import(self, supplied_scope, supplied_installation, plan):
            assert (supplied_scope, supplied_installation) == (scope, installation)
            if scenario == "absent":
                return canonical_erp_json({
                    "nPagina": 1, "nRegistros": 0, "nTotPaginas": 0,
                    "nTotRegistros": 0, "listagemNfe": [],
                })
            return _listing(plan)

        def obtain_xml(self, supplied_scope, supplied_installation, plan, invoice_id):
            assert (supplied_scope, supplied_installation) == (scope, installation)
            assert invoice_id == 8
            observation = observe_omie_import(plan, _listing(plan))
            assert observation is not None
            assert json.loads(obtain_omie_xml_parameters(observation)) == {"nIdNfe": 8}
            self.read_count += 1
            xml = archive.content.decode()
            if scenario == "changed":
                xml = xml.replace("><NFe>", "> <NFe>", 1)
            if scenario == "revoked":
                authority.grant = None
            if scenario == "new-revision":
                authority.selection = replace(authority.selection, configuration_revision=2)
                authority.grant = replace(authority.grant, selection=authority.selection)
            return canonical_erp_json({
                "cCodStatus": "0", "nChaveNfe": "1" * 44 if scenario == "wrong-key" else KEY,
                "dDataEmisNfe": plan.emission_date, "cXmlNfe": xml,
            })

    reader = Reader()
    if scenario == "same":
        result = planner.reconcile(scope, installation, doc, reader)
        assert result is not None and result.archive_sha256 == archive.content_sha256
    elif scenario == "absent":
        assert planner.reconcile(scope, installation, doc, reader) is None
    elif scenario == "changed":
        with pytest.raises(OmieReviewRequired, match="XML differs from canonical archive"):
            planner.reconcile(scope, installation, doc, reader)
    else:
        with pytest.raises((OmieReviewRequired, ErpMirrorError)):
            planner.reconcile(scope, installation, doc, reader)
    assert reader.read_count == (0 if scenario == "absent" else 1)
