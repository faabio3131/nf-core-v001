"""Scoped A9 preview through session, Portal API, official table and real archive."""

import os
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from test_economy_schema_postgres import _scope, _t12_register_issuer
from test_icms_fund_portal_postgres import _Reader

from kordena_fiscal.archive.records import (
    FiscalArchiveEntry,
    FiscalArchiveKind,
    RetentionPolicyMetadata,
)
from kordena_fiscal.cognitive.composition import build_cognitive_router
from kordena_fiscal.cognitive.rtc_cbenef_api import build_cbenef_review_runner
from kordena_fiscal.cognitive.rtc_presumed_credit_api import build_presumed_credit_review_runner
from kordena_fiscal.control_plane import FiscalOrganization, FiscalUnitRegistration
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    CnaeCode,
    Cnpj,
    ElectronicInvoiceModel,
    FiscalAddress,
    FiscalProfile,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.lifecycle.state_machine import (
    FiscalDocumentState,
    FiscalStateMachine,
    FiscalStateSnapshot,
)
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.security.human_identity import (
    HumanAccount,
    HumanIdentityService,
    InMemoryHumanAccountRepository,
    InMemoryWebSessionRepository,
    PortalRole,
    ScryptPasswordHasher,
)
from kordena_fiscal.web import create_app
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER
from kordena_fiscal.xml.access_key import AccessKeyInput, build_access_key

_ROUTE = "/v1/portal/cognitive/economy/presumed-credit-review"
_TIME = datetime.fromisoformat("2027-01-04T11:00:00-03:00")
_ISSUER = "12345678000195"
def _archive(
    database, scope, document_id, *, mutate=lambda source: source, canceled=False,
    timestamp=_TIME, uf="SP", benefit_code=None, icms_cst="40",
):
    state_code = {"SP": "35", "ES": "32", "RS": "43"}[uf]
    key = build_access_key(AccessKeyInput(
        state_code, timestamp, Cnpj(_ISSUER), ElectronicInvoiceModel.NFE, 1, 1, 1, 7,
    )).value
    benefit = "" if benefit_code is None else f"<cBenef>{benefit_code}</cBenef>"
    xml = f"""<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
      <NFe><infNFe Id="NFe{key}" versao="4.00">
        <ide><mod>55</mod><finNFe>1</finNFe><tpNF>{'0' if benefit_code is None else '1'}</tpNF>
          <tpAmb>2</tpAmb><dhEmi>{timestamp.isoformat()}</dhEmi></ide>
        <emit><CNPJ>{_ISSUER}</CNPJ><enderEmit><UF>{uf}</UF></enderEmit></emit>
        <det nItem="1"><prod><cProd>S1</cProd>{benefit}</prod>
          <imposto><ICMS><ICMS40><CST>{icms_cst}</CST></ICMS40></ICMS></imposto></det>
      </infNFe></NFe><protNFe><infProt><tpAmb>2</tpAmb><chNFe>{key}</chNFe>
      <cStat>100</cStat><nProt>135270000000001</nProt></infProt></protNFe></nfeProc>"""
    entry = FiscalArchiveEntry.build(
        scope=scope, document_reference=document_id, kind=FiscalArchiveKind.AUTHORIZED_XML,
        content=mutate(xml).encode(), media_type="application/xml",
        archived_at=timestamp, retention=RetentionPolicyMetadata("a9-synthetic", 1),
    )
    with database() as uow:
        state = FiscalStateSnapshot.initial(document_id, timestamp)
        uow.lifecycle.add(state, scope=scope)
        path = [
            FiscalDocumentState.VALIDATING, FiscalDocumentState.READY_TO_SIGN,
            FiscalDocumentState.SIGNING, FiscalDocumentState.READY_TO_TRANSMIT,
            FiscalDocumentState.TRANSMITTING, FiscalDocumentState.AUTHORIZED,
        ]
        if canceled:
            path.extend((FiscalDocumentState.CANCEL_REQUESTED, FiscalDocumentState.CANCELLED))
        for target in path:
            new = FiscalStateMachine().transition(
                state, target, occurred_at=timestamp, reason="synthetic A9 test",
                correlation_id="synthetic-a9",
            )
            uow.lifecycle.save(new, expected_version=state.version)
            state = new
        uow.archive.append(entry)
        uow.commit()
    return entry.content_sha256


def _web(database, scope, *, role=PortalRole.OWNER):
    reader = _Reader(database)
    hasher = ScryptPasswordHasher()
    password = "synthetic-a9-preview-test-password"
    account = HumanAccount(
        account_id="preview-owner", email="preview@example.com",
        password_hash=hasher.hash(password), tenant_id=scope.tenant_id,
        role=role, unit_ids=frozenset({scope.unit_id}),
    )
    identity = HumanIdentityService(
        accounts=InMemoryHumanAccountRepository((account,)),
        sessions=InMemoryWebSessionRepository(), password_hasher=hasher,
        session_ttl=timedelta(hours=8),
    )
    router = build_cognitive_router(
        identity, reader, {"NFCORE_COGNITIVE_ENABLED": "true"},
        presumed_credit_review_runner=build_presumed_credit_review_runner(reader, database),
        cbenef_review_runner=build_cbenef_review_runner(reader, database),
    )
    web = TestClient(
        create_app(human_identity=identity, portal_executor=reader, cognitive_router=router),
        base_url="https://nfcore.test",
    )
    assert web.post("/v1/auth/login", json={"email": account.email, "password": password}
                    ).status_code == 200
    return web


def test_a9_portal_proves_archived_item_without_posting_credit(monkeypatch):
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("real PostgreSQL required for A9 Portal preview")
    schema = "a9_preview_" + uuid4().hex
    role = "a9_role_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        admin.execute(sql.SQL("CREATE ROLE {} NOLOGIN NOSUPERUSER NOBYPASSRLS").format(
            sql.Identifier(role)))
        try:
            uri = urlsplit(dsn)
            query = dict(parse_qsl(uri.query, keep_blank_values=True))
            query["options"] = f"-c search_path={schema}"
            db = PostgresFiscalDatabase(
                urlunsplit(uri._replace(query=urlencode(query, quote_via=quote))),
            )
            db.initialize(enable_economy=True, economy_runtime_role=role)
            monkeypatch.setenv("NFCORE_ECONOMY_ENABLED", "true")
            monkeypatch.setenv("NFCORE_ECONOMY_RUNTIME_ROLE", role)
            first, other = _scope(tenant="a9-target"), _scope(tenant="a9-other")
            _t12_register_issuer(db, first)
            _t12_register_issuer(db, other)
            digest = _archive(db, first, "a9-local")
            _archive(db, other, "a9-private")
            _archive(db, first, "a9-cancelled", canceled=True)
            _archive(db, first, "a9-not-buying", mutate=lambda x: x.replace("<tpNF>0", "<tpNF>1"))
            _archive(db, first, "a9-ambiguous", mutate=lambda x: x.replace(
                "</infNFe>", '<det nItem="01"/></infNFe>',
            ))
            _archive(db, first, "a9-bad-protocol", mutate=lambda x: x.replace(
                "<cStat>100", "<cStat>101",
            ))
            _archive(db, first, "a9-dtd", mutate=lambda x: "<!DOCTYPE nfeProc>" + x)
            with _web(db, first) as web:
                body = {"unit_id": first.unit_id, "environment": "homologation",
                        "competence": "2027-01-01", "document_id": "a9-local", "item_number": 1,
                        "code": "01", "tax": "CBS", "appropriation": "evento"}
                headers = {CSRF_HEADER: web.cookies.get(CSRF_COOKIE)}

                def post(**overrides):
                    return web.post(_ROUTE, json=body | overrides, headers=headers)

                assert TestClient(web.app, base_url="https://nfcore.test").post(
                    _ROUTE, json=body
                ).status_code == 401
                assert web.post(_ROUTE, json=body).status_code == 403
                assert post(unit_id="other-unit").status_code == 403
                assert post(environment="production").status_code == 403
                for forbidden in (
                    {"tax_rate": 5}, {"payment_evidence": True}, {"issuer": _ISSUER},
                    {"tenant_id": "a9-other"}, {"item_number": True}, {"code": "999"},
                    {"operation_date": "2027-01-04"},
                ):
                    assert post(**forbidden).status_code == 400
                absent = post(document_id="a9-unknown")
                assert absent.status_code == 422
                for invalid in (
                    {"document_id": "a9-private"}, {"document_id": "a9-cancelled"},
                    {"document_id": "a9-not-buying"}, {"document_id": "a9-ambiguous"},
                    {"document_id": "a9-bad-protocol"}, {"document_id": "a9-dtd"},
                    {"item_number": 2}, {"competence": "2027-02-01"},
                    {"code": "02"}, {"appropriation": "documento"}, {"tax": "IPI"},
                ):
                    rejected = post(**invalid)
                    assert rejected.status_code in (400, 422)
                    if rejected.status_code == 422:
                        assert rejected.json() == absent.json()
                response = post()
                assert response.status_code == 200, response.text
                assert response.headers["cache-control"] == "no-store"
                result = response.json()
                assert result["document_sha256"] == digest
                assert result["review_required"] is True
                assert result["appropriation_authorized"] is False
                assert result["transmission_authorized"] is False
                assert result["payment_declaration_required"] is True
                assert "approved_tax_base_and_rate" in result["missing_evidence"]
                assert result["operation_date"] == "2027-01-04"
                assert result["table_version"] == "1.70"
                assert _ISSUER not in response.text
                assert "chNFe" not in response.text
            _check_cbenef_journeys(db)
            assert admin.execute(
                sql.SQL("SELECT count(*) FROM {}.fm_economy_snapshots").format(
                    sql.Identifier(schema))
            ).fetchone() == (0,)
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
            admin.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(role)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))



def _check_cbenef_journeys(db):
    route = "/v1/portal/cognitive/economy/cbenef-review"
    for uf, municipality, code, on in (
        ("ES", "3205309", "ES100088", "2026-04-30"),
        ("RS", "4314902", "RS051001", "2026-12-19"),
    ):
        scope = _scope(tenant="cbenef-" + uf.lower())
        with db() as uow:
            uow.control_plane.add_organization(FiscalOrganization(
                tenant_id=scope.tenant_id, legal_name="cBenef synthetic issuer",
            ))
            uow.control_plane.add_unit(FiscalUnitRegistration(
                tenant_id=scope.tenant_id, unit_id=scope.unit_id, display_name=uf,
                enabled_environments=frozenset({scope.environment}),
            ))
            uow.control_plane.add_profile(FiscalProfile(
                profile_id="cbenef-profile-" + uf, scope=scope,
                cnpj=Cnpj(_ISSUER), legal_name="cBenef synthetic issuer",
                tax_regime=TaxRegimeCode.NORMAL, primary_cnae=CnaeCode("6201501"),
                state_registration=StateRegistration(uf, "123456789"),
                address=FiscalAddress(
                    street="Rua Sintetica", number="1", district="Centro",
                    municipality_name="Municipio do teste",
                    jurisdiction=BrazilianJurisdiction(uf, municipality), postal_code="01001000",
                ),
                effective_from=datetime.fromisoformat("2025-01-01T00:00:00-03:00"),
            ))
            uow.commit()
        timestamp = datetime.fromisoformat(on + "T12:00:00-03:00")
        doc = "cbenef-" + uf
        kwargs = {"timestamp": timestamp, "uf": uf, "benefit_code": code}
        digest = _archive(db, scope, doc, **kwargs)
        _archive(db, scope, doc + "-cst-00", icms_cst="00", **kwargs)
        with _web(db, scope) as web:
            request = {"unit_id": scope.unit_id, "environment": "homologation",
                       "competence": on[:7] + "-01", "document_id": doc, "item_number": 1}
            headers = {CSRF_HEADER: web.cookies.get(CSRF_COOKIE)}
            response = web.post(route, json=request, headers=headers)
            assert response.status_code == 200, response.text
            proof = response.json()
            assert proof["document_sha256"] == digest
            assert proof["code"] == code and proof["icms_cst"] == "40"
            assert proof["operation_date"] == on
            assert proof["transmission_authorized"] is False
            assert proof["review_required"] is True
            assert web.post(route, json=request | {"code": "fake"},
                            headers=headers).status_code == 400
            assert web.post(route, json=request | {"environment": "production"},
                            headers=headers).status_code == 403
            assert web.post(route, json=request | {"document_id": doc + "-cst-00"},
                            headers=headers).status_code == 422
