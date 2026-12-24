"""Homologation-only SEFIN signer trust modes and the 1.02 produção restrita path.

Synthetic certificates only: nothing here reaches SEFIN or proves its signer.
Production (tpAmb=1) keeps the strict pins + ICP chain/CRL gate in every mode.
"""

from __future__ import annotations

import base64
import gzip
import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.serialization import pkcs12

from kordena_fiscal.domain import FiscalEnvironment, FiscalValidationError
from kordena_fiscal.gateway.authorization import AuthorizationStatus
from kordena_fiscal.gateway.nfse_homologation_signer_trust import (
    ENV_HOMOLOGATION_SIGNER_TRUST,
    HomologationSignerTrust,
    effective_receipt_trust,
    homologation_signer_trust,
    provider_adapter_version,
    receipt_signer_fingerprint,
    require_homologation_signer_material,
    require_live_national_receipt_trust,
)
from kordena_fiscal.gateway.nfse_national_environment import ENV_HOMOLOGATION_DPS_VERSION
from kordena_fiscal.gateway.nfse_national_receipt import (
    NationalReceiptIdentity,
    NfseReceiptVerificationError,
    validate_official_nfse_receipt,
)
from kordena_fiscal.issuance.nfse_dps_builder import build_sefin_signed_dps
from kordena_fiscal.xml.nfse_national_profiles import NFSE_1_02_PROFILE

_spec = importlib.util.spec_from_file_location(
    "nfse_signer_trust_fixture",
    Path(__file__).parents[1] / "support/national_receipt_fixture.py",
)
assert _spec and _spec.loader
_fixture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fixture)

_PINS = "NFCORE_NFSE_RECEIPT_SIGNER_SHA256"
_PKI = (
    "NFCORE_NFSE_RECEIPT_CA_BUNDLE", "NFCORE_NFSE_RECEIPT_CRL_BUNDLE",
    "NFCORE_NFSE_RECEIPT_ROOT_SHA256", "NFCORE_NFSE_RECEIPT_SIGNER_BUNDLE",
    "NFCORE_NFSE_EVENT_SIGNER_BUNDLE", "NFCORE_NFSE_RECEIPT_OCSP_DIR",
)


@pytest.fixture(autouse=True)
def _clean_trust(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (_PINS, ENV_HOMOLOGATION_SIGNER_TRUST, ENV_HOMOLOGATION_DPS_VERSION, *_PKI):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="module")
def receipt():  # type: ignore[no-untyped-def]
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv(ENV_HOMOLOGATION_DPS_VERSION, raising=False)
        request, material = _fixture.sample()
        dps = build_sefin_signed_dps(request, material)
        xml = _fixture.complete_receipt(dps, material)
    _, cert, _ = pkcs12.load_key_and_certificates(material.pkcs12_bytes, material.password)
    assert cert is not None
    return {
        "request": request, "material": material, "dps": dps, "xml": xml,
        "key": _fixture.key_for(dps), "fingerprint": cert.fingerprint(hashes.SHA256()).hex(),
    }


def _envelope(xml: bytes, key: str | None = None) -> bytes:
    payload: dict[str, object] = {
        "nfseXmlGZipB64": base64.b64encode(gzip.compress(xml)).decode("ascii"),
    }
    if key is not None:
        payload["chaveAcesso"] = key
        payload["tipoAmbiente"] = 2
    return json.dumps(payload).encode("utf-8")


# -- mode resolution ----------------------------------------------------------

def test_default_mode_is_pinned_and_production_ignores_any_setting() -> None:
    assert homologation_signer_trust(FiscalEnvironment.HOMOLOGATION, {}) is (
        HomologationSignerTrust.PINNED
    )
    for value in ("first-contact", "icp-chain", "anything"):
        env = {ENV_HOMOLOGATION_SIGNER_TRUST: value}
        assert homologation_signer_trust(FiscalEnvironment.PRODUCTION, env) is (
            HomologationSignerTrust.PINNED
        )
        assert homologation_signer_trust("1", env) is HomologationSignerTrust.PINNED


def test_homologation_modes_and_invalid_values_fail_closed() -> None:
    assert homologation_signer_trust(
        FiscalEnvironment.HOMOLOGATION, {ENV_HOMOLOGATION_SIGNER_TRUST: "first-contact"},
    ) is HomologationSignerTrust.FIRST_CONTACT
    assert homologation_signer_trust(
        "2", {ENV_HOMOLOGATION_SIGNER_TRUST: "icp-chain"},
    ) is HomologationSignerTrust.ICP_CHAIN
    for value in ("FIRST-CONTACT", "first_contact", " icp-chain", "off"):
        with pytest.raises(FiscalValidationError, match="signer trust setting"):
            homologation_signer_trust(
                FiscalEnvironment.HOMOLOGATION, {ENV_HOMOLOGATION_SIGNER_TRUST: value},
            )


def test_installed_pins_always_win_over_a_weaker_mode() -> None:
    env = {ENV_HOMOLOGATION_SIGNER_TRUST: "first-contact", _PINS: "0" * 64}
    assert effective_receipt_trust(FiscalEnvironment.HOMOLOGATION, env) is (
        HomologationSignerTrust.PINNED
    )


def test_live_trust_gate_production_still_requires_pins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    with pytest.raises(NfseReceiptVerificationError, match="signer trust pins unavailable"):
        require_live_national_receipt_trust(FiscalEnvironment.PRODUCTION)
    assert require_live_national_receipt_trust(FiscalEnvironment.HOMOLOGATION) is (
        HomologationSignerTrust.FIRST_CONTACT
    )


def test_icp_chain_mode_requires_public_chain_material_before_io(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from kordena_fiscal.gateway.nfse_receipt_pki import NationalReceiptPkiError

    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "icp-chain")
    with pytest.raises(NationalReceiptPkiError):
        require_live_national_receipt_trust(FiscalEnvironment.HOMOLOGATION)
    with pytest.raises(FiscalValidationError, match="Unsupported"):
        require_homologation_signer_material(HomologationSignerTrust.PINNED)


# -- receipt validation -------------------------------------------------------

def test_first_contact_accepts_crypto_valid_1_02_receipt_and_marks_signer(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    # Even with partial PKI settings present, first contact keeps working
    # only in produção restrita, while the signer is recorded as unverified.
    monkeypatch.setenv("NFCORE_NFSE_RECEIPT_ROOT_SHA256", "0" * 64)
    expected = NationalReceiptIdentity.from_request(
        receipt["request"], schema_profile=NFSE_1_02_PROFILE,
    )
    assert validate_official_nfse_receipt(
        _envelope(receipt["xml"]), receipt["key"], expected=expected,
        schema_profile=NFSE_1_02_PROFILE,
    ) == receipt["xml"]
    assert receipt_signer_fingerprint(receipt["xml"]) == receipt["fingerprint"]
    marker = provider_adapter_version(HomologationSignerTrust.FIRST_CONTACT, receipt["xml"])
    assert marker == "1.0+signer-nao-conferido:" + receipt["fingerprint"][:32]
    assert len(marker) <= 64


def test_first_contact_never_relaxes_a_production_receipt(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    monkeypatch.setenv("NFCORE_NFSE_RECEIPT_ROOT_SHA256", "0" * 64)
    expected = NationalReceiptIdentity.from_request(
        receipt["request"], schema_profile=NFSE_1_02_PROFILE,
    )
    production = replace(expected, environment="1")
    with pytest.raises(NfseReceiptVerificationError):
        validate_official_nfse_receipt(
            _envelope(receipt["xml"]), receipt["key"], expected=production,
            schema_profile=NFSE_1_02_PROFILE,
        )


def test_icp_chain_mode_rejects_a_signer_outside_the_public_chain(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "icp-chain")
    expected = NationalReceiptIdentity.from_request(
        receipt["request"], schema_profile=NFSE_1_02_PROFILE,
    )
    with pytest.raises(NfseReceiptVerificationError, match="ICP path"):
        validate_official_nfse_receipt(
            _envelope(receipt["xml"]), receipt["key"], expected=expected,
            schema_profile=NFSE_1_02_PROFILE,
        )


# -- canonical gateway, produção restrita 1.02 --------------------------------

def _gateway(receipt, monkeypatch, response: bytes):  # type: ignore[no-untyped-def]
    from kordena_fiscal.gateway import nfse_nacional_homologation as gate

    monkeypatch.setattr(gate, "validate_a1_for_issuer", Mock(
        return_value=Mock(certificate_fingerprint_sha256=receipt["fingerprint"]),
    ))
    monkeypatch.setattr(gate, "require_mg_national_channel_eligibility", Mock())
    monkeypatch.setattr(gate, "build_fiscal_tls_context", Mock())
    exchange = Mock(return_value=response)
    record = Mock()
    return gate.NfseNacionalHomologationGateway(
        resolve_certificate=lambda *_: receipt["material"],
        build_signed_dps=build_sefin_signed_dps,
        exchange=exchange, record_dispatch=record, environ={},
    ), exchange, record


def test_canonical_gateway_sends_1_02_and_records_unverified_signer(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    gateway, exchange, record = _gateway(
        receipt, monkeypatch, _envelope(receipt["xml"], receipt["key"]),
    )
    result = gateway.authorize(receipt["request"])
    assert result.status is AuthorizationStatus.AUTHORIZED
    assert result.invoice_reference == receipt["key"]
    assert result.provider.adapter_version == (
        "1.0+signer-nao-conferido:" + receipt["fingerprint"][:32]
    )
    assert record.call_args.args[1] == NFSE_1_02_PROFILE
    body = json.loads(exchange.call_args.args[0])
    sent = gzip.decompress(base64.b64decode(body["dpsXmlGZipB64"]))
    assert b'versao="1.02"' in sent[:200]


def test_canonical_gateway_keeps_plain_marker_when_pins_govern(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    monkeypatch.setenv(_PINS, receipt["fingerprint"])
    gateway, _, _ = _gateway(receipt, monkeypatch, _envelope(receipt["xml"], receipt["key"]))
    result = gateway.authorize(receipt["request"])
    assert result.status is AuthorizationStatus.AUTHORIZED
    assert result.provider.adapter_version == "1.0"


def test_live_canonical_post_in_first_contact_skips_pins_but_not_policy(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    from kordena_fiscal.gateway import nfse_nacional_homologation as gate

    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    monkeypatch.delenv("NFCORE_NFSE_FISCAL_POLICY_ROOT", raising=False)
    exchange = Mock()
    monkeypatch.setattr(gate, "_LIVE_EXCHANGE", exchange)
    resolver = Mock(return_value=receipt["material"])
    gateway = gate.NfseNacionalHomologationGateway(
        resolve_certificate=resolver, build_signed_dps=build_sefin_signed_dps,
        exchange=exchange,
    )
    # No signer pins needed in first contact; the reviewed tax policy still is.
    with pytest.raises(FiscalValidationError, match="pinned, reviewed"):
        gateway.validate_pre_dispatch(receipt["request"])
    resolver.assert_not_called()
    exchange.assert_not_called()


def test_live_production_post_ignores_first_contact(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    from kordena_fiscal.gateway import nfse_nacional_homologation as gate

    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    exchange = Mock()
    monkeypatch.setattr(gate, "_LIVE_EXCHANGE", exchange)
    resolver = Mock(return_value=receipt["material"])
    gateway = gate.NfseNacionalHomologationGateway(
        resolve_certificate=resolver, build_signed_dps=build_sefin_signed_dps,
        exchange=exchange,
    )
    document = receipt["request"].document
    scope = replace(document.scope, environment=FiscalEnvironment.PRODUCTION)
    monkeypatch.setattr(gate, "resolve_national_environment", Mock(
        return_value=Mock(environment=FiscalEnvironment.HOMOLOGATION),
    ))
    monkeypatch.setattr(gate, "validate_sefin_dps_input", Mock())
    production_request = Mock(document=replace(document, scope=scope, issuer=replace(
        document.issuer, scope=scope,
    )))
    monkeypatch.setattr(gate, "NfseAuthorizationRequest", Mock)
    with pytest.raises(NfseReceiptVerificationError, match="signer trust pins unavailable"):
        gateway.validate_pre_dispatch(production_request)
    resolver.assert_not_called()
    exchange.assert_not_called()


def test_live_low_level_post_in_first_contact_reaches_tls_only_in_homologation(
    receipt, monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    from kordena_fiscal.gateway import nfse_national_homologation as transport

    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    tls = Mock(side_effect=RuntimeError("tls reached"))
    monkeypatch.setattr(transport, "build_fiscal_tls_context", tls)
    gateway = transport.NfseNationalHomologationTransport(certificate=receipt["material"])
    with pytest.raises(RuntimeError, match="tls reached"):
        gateway.submit_signed_dps(receipt["dps"])
    tls.assert_called_once()


# -- read-only recovery (query) keeps the same audit marker ---------------------

def _query_case(monkeypatch):  # type: ignore[no-untyped-def]
    from kordena_fiscal.gateway import nfse_national_query as query
    from kordena_fiscal.gateway.nfse_national_receipt import NationalDispatchEvidence
    from kordena_fiscal.issuance.nfe_nfse import NfseAuthorizationRequest

    request, material = _fixture.sample()
    scope = replace(request.document.scope, host_namespace="synthetic-query-host")
    request = NfseAuthorizationRequest.build(replace(
        request.document, scope=scope,
        issuer=replace(request.document.issuer, scope=scope),
    ))
    dps = build_sefin_signed_dps(request, material)
    xml = _fixture.complete_receipt(dps, material)
    key = _fixture.key_for(dps)
    evidence = NationalDispatchEvidence.capture(request, NFSE_1_02_PROFILE, dps)
    monkeypatch.setattr(query, "validate_a1_for_issuer", Mock())
    monkeypatch.setattr(query, "build_fiscal_tls_context", Mock())
    exchange = Mock(side_effect=[json.dumps({"chaveAcesso": key}).encode(), _envelope(xml)])
    resolver = Mock()
    resolver.resolve_provider_id.return_value = "nfse-nacional-producao-restrita"
    gateway = query.NfseNationalHomologationQueryGateway(
        provider_resolver=resolver, resolve_certificate=lambda *_: material,
        exchange_get=exchange, load_dispatch=lambda _request: evidence,
    )
    _, cert, _ = pkcs12.load_key_and_certificates(material.pkcs12_bytes, material.password)
    assert cert is not None
    return gateway, request, xml, cert.fingerprint(hashes.SHA256()).hex()


def test_query_recovered_note_keeps_unverified_signer_marker_in_first_contact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    gateway, request, xml, fingerprint = _query_case(monkeypatch)
    result = gateway.query(request)
    assert result.status is AuthorizationStatus.AUTHORIZED
    assert result.authorized_xml == xml
    assert result.provider.provider_name == "nfse-nacional-producao-restrita"
    assert result.provider.adapter_version == "1.0+signer-nao-conferido:" + fingerprint[:32]


def test_query_recovered_note_keeps_plain_marker_when_pins_govern(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(ENV_HOMOLOGATION_SIGNER_TRUST, "first-contact")
    gateway, request, _xml, fingerprint = _query_case(monkeypatch)
    monkeypatch.setenv(_PINS, fingerprint)
    result = gateway.query(request)
    assert result.status is AuthorizationStatus.AUTHORIZED
    assert result.provider.adapter_version == "1.0"
