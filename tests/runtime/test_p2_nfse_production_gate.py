"""P2: NFS-e Nacional production path is kill-switched and human-granted per exact cell."""
from __future__ import annotations

import base64
import gzip
import importlib.util
import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from lxml import etree

from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalValidationError,
)
from kordena_fiscal.gateway import nfse_nacional_homologation
from kordena_fiscal.gateway.authorization import AuthorizationStatus
from kordena_fiscal.gateway.nfse_nacional_homologation import (
    NACIONAL_HOMOLOGATION_PROVIDER_ID,
    NfseNacionalHomologationGateway,
    NfsePreDispatchError,
)
from kordena_fiscal.gateway.nfse_national_environment import (
    ENV_PRODUCTION_ENABLED,
    ENV_PRODUCTION_GRANTS_FILE,
    ENV_PRODUCTION_URL,
    SEFIN_HOMOLOGATION_NFSE_URL,
    load_nfse_production_authority,
    resolve_national_environment,
    validate_production_nfse_url,
)
from kordena_fiscal.gateway.production_activation import (
    ProductionActivationKey,
    ProductionActivationRecord,
    ProductionActivationState,
    ProductionExecutionAuthority,
)
from kordena_fiscal.gateway.provider import ProviderOperation
from kordena_fiscal.issuance import nfse_dps_builder
from kordena_fiscal.issuance.nfse_dps_builder import build_sefin_signed_dps
from kordena_fiscal.xml.nfse_national_profiles import (
    PRODUCTION_REVIEW_FROM,
    select_national_dps_profile,
)


def _load(name: str):
    path = Path(__file__).parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"p2_{name}", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_wiring = _load("test_nfv1_nfse_dps_builder_and_preaudit_wiring")
_PROD_URL = "https://sefin.nfse.gov.br/SefinNacional/nfse"
_ENV = {ENV_PRODUCTION_ENABLED: "true", ENV_PRODUCTION_URL: _PROD_URL}
_NOW = datetime(2026, 11, 19, tzinfo=UTC)


def _prod_request():
    request = _wiring._request()
    document = request.document
    scope = replace(document.scope, environment=FiscalEnvironment.PRODUCTION)
    issuer = replace(document.issuer, scope=scope)
    document = replace(document, scope=scope, issuer=issuer)
    return type(request).build(document)


def _grant(municipality: str = "3550308", unit: str = "unit-a") -> ProductionExecutionAuthority:
    return ProductionExecutionAuthority((ProductionActivationRecord(
        key=ProductionActivationKey(
            tenant_id="tenant-a", unit_id=unit,
            provider_id=NACIONAL_HOMOLOGATION_PROVIDER_ID,
            document_kind=FiscalDocumentKind.NFSE,
            jurisdiction=BrazilianJurisdiction("SP", municipality),
            operation=ProviderOperation.AUTHORIZE,
        ),
        state=ProductionActivationState.ACTIVE,
        approval_reference="chg-1", external_evidence_id="ev-1",
        changed_by="admin", changed_at=_NOW, correlation_id="c-1",
    ),))


def _exchange_factory(sent: list):
    def _exchange(payload: bytes, *args) -> bytes:
        sent.append(args)
        dps = gzip.decompress(base64.b64decode(json.loads(payload)["dpsXmlGZipB64"]))
        assert etree.fromstring(dps).findtext(".//{*}tpAmb") == "1"
        return json.dumps({"erros": [{"codigo": "E1", "descricao": "regra"}]}).encode()
    return _exchange


def _gateway(*, authority=None, environ=None, sent=None):
    return NfseNacionalHomologationGateway(
        resolve_certificate=lambda _s, _c: _wiring._certificate(),
        build_signed_dps=build_sefin_signed_dps,
        exchange=_exchange_factory(sent if sent is not None else []),
        production_authority=authority, environ=environ,
    )


def test_homologation_profile_is_fixed_and_ignores_env():
    profile = resolve_national_environment(FiscalEnvironment.HOMOLOGATION, env=_ENV)
    assert (profile.tp_amb, profile.nfse_url) == (2, SEFIN_HOMOLOGATION_NFSE_URL)


@pytest.mark.parametrize("env", [
    {},
    {ENV_PRODUCTION_ENABLED: "false", ENV_PRODUCTION_URL: _PROD_URL},
    {ENV_PRODUCTION_ENABLED: "true"},
])
def test_production_needs_kill_switch_and_url(env):
    with pytest.raises(FiscalValidationError):
        resolve_national_environment(FiscalEnvironment.PRODUCTION, env=env)


@pytest.mark.parametrize("url", [
    "http://sefin.nfse.gov.br/SefinNacional/nfse",
    "https://evil.example/SefinNacional/nfse",
    "https://sefin.nfse.gov.br.evil.example/nfse",
    "https://user@sefin.nfse.gov.br/nfse",
    "https://sefin.nfse.gov.br:8443/nfse",
    "https://sefin.nfse.gov.br/nfse?x=1",
    "https://sefin.nfse.gov.br/../nfse",
    "https://sefin.nfse.gov.br/a//nfse",
    "https://sefin.nfse.gov.br/other",
    "", None,
])
def test_production_url_validation_rejects_non_official(url):
    with pytest.raises(FiscalValidationError):
        validate_production_nfse_url(url)


def test_production_profile_when_enabled():
    profile = resolve_national_environment(FiscalEnvironment.PRODUCTION, env=_ENV)
    assert (profile.tp_amb, profile.nfse_url) == (1, _PROD_URL)


def test_production_without_kill_switch_is_refused_before_send():
    sent: list = []
    with pytest.raises(NfsePreDispatchError):
        _gateway(authority=_grant(), environ={}, sent=sent).authorize(_prod_request())
    assert sent == []


def test_production_without_human_grant_is_refused_before_send():
    sent: list = []
    with pytest.raises(FiscalValidationError, match="human production grant"):
        _gateway(authority=None, environ=_ENV, sent=sent).authorize(_prod_request())
    assert sent == []


@pytest.mark.parametrize(("municipality", "unit"), [("3518800", "unit-a"), ("3550308", "unit-b")])
def test_grant_for_another_cell_is_refused(municipality, unit):
    sent: list = []
    authority = _grant(municipality=municipality, unit=unit)
    with pytest.raises(FiscalValidationError, match="not active"):
        _gateway(authority=authority, environ=_ENV, sent=sent).authorize(_prod_request())
    assert sent == []


def _schema_selector_on(day: date):
    # Exercise the real selector with a controlled endpoint release date.
    # In particular, leave the gateway's real A1 validity clock untouched.
    def select(*, environment, schema_version, effective_on):
        return select_national_dps_profile(
            environment=environment, schema_version=schema_version, effective_on=day,
        )

    return select


@pytest.fixture
def pre_cutover_schema_clock(monkeypatch):
    previous = PRODUCTION_REVIEW_FROM - timedelta(days=1)
    for module in (nfse_dps_builder, nfse_nacional_homologation):
        monkeypatch.setattr(module, "select_national_dps_profile", _schema_selector_on(previous))


def test_granted_production_sends_tpamb1_to_production_url(pre_cutover_schema_clock):
    sent: list = []
    result = _gateway(authority=_grant(), environ=_ENV, sent=sent).authorize(_prod_request())
    assert result.status is AuthorizationStatus.REJECTED
    assert sent  # exchange was reached with tpAmb=1 DPS (asserted in the fake)


@pytest.mark.parametrize("cutover_at", ["builder", "gateway"])
@pytest.mark.parametrize("days_after_cutover", [0, 1])
def test_production_cutover_blocks_even_with_exact_grant(
    monkeypatch, pre_cutover_schema_clock, cutover_at, days_after_cutover,
):
    # If the release changes between signing and dispatch, the gateway must
    # independently reject the obsolete layout, even with an exact grant.
    module = nfse_dps_builder if cutover_at == "builder" else nfse_nacional_homologation
    day = PRODUCTION_REVIEW_FROM + timedelta(days=days_after_cutover)
    calls = []

    def select(*, environment, schema_version, effective_on):
        calls.append((environment, schema_version))
        return _schema_selector_on(day)(
            environment=environment, schema_version=schema_version, effective_on=effective_on,
        )

    monkeypatch.setattr(module, "select_national_dps_profile", select)
    sent: list = []
    error = FiscalValidationError if cutover_at == "builder" else NfsePreDispatchError
    with pytest.raises(error, match="National production schema cutover requires review"):
        _gateway(authority=_grant(), environ=_ENV, sent=sent).authorize(_prod_request())
    assert calls == [(FiscalEnvironment.PRODUCTION, "1.01")]
    assert sent == []


@pytest.mark.parametrize("after_claim", [False, True], ids=["preview", "after-claim"])
def test_schema_cutover_is_a_certain_local_refusal_without_a1_or_send(
    tmp_path, monkeypatch, pre_cutover_schema_clock, after_claim,
):
    """A schema rollover after the preview must not strand a durable attempt."""
    from kordena_fiscal.application.service import FiscalApplicationService
    from kordena_fiscal.issuance import NfseGatewayClient
    from kordena_fiscal.lifecycle import FiscalDocumentState, IssuanceAttemptStatus
    from kordena_fiscal.persistence import SqliteFiscalDatabase

    db = SqliteFiscalDatabase(tmp_path / "cutover.sqlite")
    db.initialize()
    app = FiscalApplicationService(db)
    request = _prod_request()
    doc = request.document
    app.reserve_issuance(
        scope=doc.scope,
        key=request.idempotency_key,
        request_fingerprint=request.request_fingerprint,
        document_id=doc.document_id,
        created_at=_NOW,
    )
    for state in (
        FiscalDocumentState.VALIDATING,
        FiscalDocumentState.READY_TO_SIGN,
        FiscalDocumentState.SIGNING,
        FiscalDocumentState.READY_TO_TRANSMIT,
    ):
        app.transition_lifecycle(
            doc.document_id, state, occurred_at=_NOW,
            reason="synthetic preparation", correlation_id=doc.scope.correlation_id,
        )

    calls = []
    certificate_calls = []
    sent = []

    def select(*, environment, schema_version, effective_on):
        with db() as uow:
            state = uow.lifecycle.get(doc.document_id).state
        calls.append(state)
        day = (
            PRODUCTION_REVIEW_FROM - timedelta(days=1)
            if after_claim and state is FiscalDocumentState.READY_TO_TRANSMIT
            else PRODUCTION_REVIEW_FROM
        )
        return _schema_selector_on(day)(
            environment=environment, schema_version=schema_version, effective_on=effective_on,
        )

    def certificate(_scope, _cnpj):
        certificate_calls.append(True)
        raise AssertionError("schema refusal must precede certificate access")

    monkeypatch.setattr(nfse_dps_builder, "select_national_dps_profile", select)
    gateway = NfseGatewayClient(NfseNacionalHomologationGateway(
        resolve_certificate=certificate,
        build_signed_dps=build_sefin_signed_dps,
        exchange=_exchange_factory(sent),
        production_authority=_grant(), environ=_ENV,
    ))

    def dispatch(application):
        return application.authorize_prepared_document(
            document_id=doc.document_id, request=request, gateway=gateway, occurred_at=_NOW,
        )

    if after_claim:
        outcome = dispatch(app)
        assert outcome.lifecycle.state is FiscalDocumentState.REJECTED
        assert outcome.attempt.status is IssuanceAttemptStatus.REJECTED
        assert not outcome.recovery_required and not outcome.replay
        replay = dispatch(FiscalApplicationService(SqliteFiscalDatabase(db.path)))
        assert replay.replay and not replay.recovery_required
        assert replay.lifecycle.state is FiscalDocumentState.REJECTED
        assert replay.attempt.status is IssuanceAttemptStatus.REJECTED
        assert calls == [
            FiscalDocumentState.READY_TO_TRANSMIT, FiscalDocumentState.TRANSMITTING,
        ]
    else:
        with pytest.raises(NfsePreDispatchError, match="schema cutover requires review"):
            dispatch(app)
        with db() as uow:
            assert uow.lifecycle.get(doc.document_id).state is FiscalDocumentState.READY_TO_TRANSMIT
            assert (
                uow.idempotency.attempts(request.idempotency_key)[-1].status
                is IssuanceAttemptStatus.RESERVED
            )
        assert calls == [FiscalDocumentState.READY_TO_TRANSMIT]
    assert not certificate_calls
    assert not sent


def test_scope_type_is_unchanged():
    assert isinstance(_prod_request().document.scope, ExecutionScope)


def _grants_file(tmp_path, entries):
    path = tmp_path / "grants.json"
    path.write_text(json.dumps({"grants": entries}), encoding="utf-8")
    return {ENV_PRODUCTION_GRANTS_FILE: str(path)}


_ENTRY = {
    "tenant_id": "tenant-a", "unit_id": "unit-a", "uf": "SP",
    "municipality_ibge_code": "3550308", "approved_by": "fabio",
    "approval_reference": "chg-9", "external_evidence_id": "ev-9",
    "approved_at": "2026-11-19T12:00:00+00:00",
}


def test_grants_file_absent_means_no_authority():
    assert load_nfse_production_authority({}) is None


def test_grants_file_loads_exact_cells_only(tmp_path, pre_cutover_schema_clock):
    authority = load_nfse_production_authority(_grants_file(tmp_path, [_ENTRY]))
    result = _gateway(authority=authority, environ=_ENV).authorize(_prod_request())
    assert result.status is AuthorizationStatus.REJECTED  # reached SEFIN stub
    other = load_nfse_production_authority(
        _grants_file(tmp_path, [{**_ENTRY, "municipality_ibge_code": "3518800"}])
    )
    with pytest.raises(FiscalValidationError, match="not active"):
        _gateway(authority=other, environ=_ENV).authorize(_prod_request())


@pytest.mark.parametrize("bad", [{"grants": "x"}, {"grants": [{"tenant_id": "t"}]}, [], "oops"])
def test_malformed_grants_file_fails_closed(tmp_path, bad):
    path = tmp_path / "g.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(FiscalValidationError, match="grants file is invalid"):
        load_nfse_production_authority({ENV_PRODUCTION_GRANTS_FILE: str(path)})
    with pytest.raises(FiscalValidationError):
        load_nfse_production_authority({ENV_PRODUCTION_GRANTS_FILE: str(tmp_path / "nope.json")})
