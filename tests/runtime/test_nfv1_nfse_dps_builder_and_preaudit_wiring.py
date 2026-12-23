"""End-to-end wiring of the real DPS builder and Sentinela preaudit gate.

Unlike ``tests/runtime/test_nfv1_nfse_preparation_recovery.py`` (which proves
``_GovernedNationalNfseGateway`` enforces binding/preaudit ordering using
mocks), this test wires the *real* ``build_signed_dps`` and ``nfse_preaudit``
functions -- the ones ``runtime/api.py`` now passes instead of ``None`` --
through a real ``NfseNacionalHomologationGateway`` (network call replaced by
a fake, in-memory ``exchange``) to prove the full chain authorizes a
synthetic document end to end, and that the preaudit gate still blocks
before any certificate/XML work happens.
"""
from __future__ import annotations

import base64
import gzip
import importlib.util
import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID, ObjectIdentifier
from lxml import etree

from kordena_fiscal.compliance.nfse_preaudit import NfsePreauditRejection, nfse_preaudit
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    CnaeCode,
    Cnpj,
    ExecutionScope,
    FiscalAddress,
    FiscalEnvironment,
    FiscalProfile,
    FiscalValidationError,
    Money,
    SourceReference,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.gateway.authorization import AuthorizationStatus
from kordena_fiscal.gateway.nfse_nacional_homologation import (
    NACIONAL_HOMOLOGATION_PROVIDER_ID,
    NfseNacionalHomologationGateway,
    OfficialNfseTransportError,
    encode_signed_dps,
)
from kordena_fiscal.issuance.nfe_nfse import (
    NfseAuthorizationRequest,
    NfseCanonicalDocument,
    NfseNationalTaxTreatment,
    NfseServiceLine,
)
from kordena_fiscal.issuance.nfse_dps_builder import build_sefin_signed_dps
from kordena_fiscal.runtime.canonical_fiscal_composition import _GovernedNationalNfseGateway
from kordena_fiscal.vault import EphemeralCertificateMaterial
from kordena_fiscal.xml.nfse_nacional_schema import national_dps_validator
from kordena_fiscal.xml.nfse_national_profiles import NT009_RESTRICTED_PROFILE

_receipt_spec = importlib.util.spec_from_file_location(
    "national_receipt_fixture", Path(__file__).parents[1] / "support/national_receipt_fixture.py",
)
assert _receipt_spec and _receipt_spec.loader
_receipt_fixture = importlib.util.module_from_spec(_receipt_spec)
_receipt_spec.loader.exec_module(_receipt_fixture)

_NOW = datetime(2026, 11, 6, 12, 0, tzinfo=UTC)
_ISSUER_CNPJ = Cnpj("11222333000181")
_PASSWORD = b"synthetic-only-password"


@pytest.fixture(scope="module", autouse=True)
def _legacy_1_01_homologation_dispatch() -> Iterator[None]:
    """This module pins the 1.01 contract, still supported as a host rollback."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("NFCORE_NFSE_HOMOLOGATION_DPS_VERSION", "1.01")
        yield


def _pfx() -> bytes:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Synthetic A1 entity")])
    encoded = _ISSUER_CNPJ.value.encode("ascii")
    validity_now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(validity_now - timedelta(days=1))
        .not_valid_after(validity_now + timedelta(days=30))
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=False,
                crl_sign=False, encipher_only=False, decipher_only=False,
            ), critical=True,
        )
        .add_extension(
            x509.SubjectAlternativeName([
                x509.OtherName(ObjectIdentifier("2.16.76.1.3.3"),
                               bytes([0x04, len(encoded)]) + encoded)
            ]), critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    return pkcs12.serialize_key_and_certificates(
        name=b"test-a1", key=key, cert=cert, cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(_PASSWORD),
    )


def _certificate() -> EphemeralCertificateMaterial:
    return EphemeralCertificateMaterial(
        reference_id="ref:nfse-wiring-test", pkcs12_bytes=_pfx(), password=_PASSWORD,
    )


def _scope() -> ExecutionScope:
    return ExecutionScope(
        tenant_id="tenant-a", unit_id="unit-a",
        environment=FiscalEnvironment.HOMOLOGATION, correlation_id="corr-wiring-1",
        host_namespace="host-a",
    )


def _request(**service_overrides) -> NfseAuthorizationRequest:
    scope = _scope()
    issuer = FiscalProfile(
        profile_id="issuer-wiring-1",
        scope=scope,
        cnpj=_ISSUER_CNPJ,
        legal_name="Empresa Sintetica de Servicos Ltda",
        tax_regime=TaxRegimeCode.SIMPLES_NACIONAL,
        state_registration=StateRegistration("SP", "123456789"),
        primary_cnae=CnaeCode("6201501"),
        address=FiscalAddress(
            street="Rua Sintetica", number="100", district="Centro",
            municipality_name="Sao Paulo",
            jurisdiction=BrazilianJurisdiction("SP", "3550308"),
            postal_code="01001000",
        ),
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
    )
    service_fields = dict(
        line_number=1, municipal_service_code="0107", national_taxation_code="010701",
        description="Servico sintetico de tecnologia", gross_amount=Money(Decimal("100.00")),
        iss_amount=Money(Decimal("3.00")), iss_withheld=False,
    )
    service_fields.update(service_overrides)
    document = NfseCanonicalDocument(
        document_id="nfse-wiring-doc-1",
        scope=scope,
        source=SourceReference("service-order", "order-wiring-1"),
        issued_at=_NOW,
        competence_date=_NOW.date(),
        issuer=issuer,
        service_jurisdiction=BrazilianJurisdiction("SP", "3550308"),
        services=(NfseServiceLine(**service_fields),),
        service_taker_reference="taker-ref-1",
        # Synthetic fixture uses a reserved number; never hash-derived.
        dps_number=1,
    )
    return NfseAuthorizationRequest.build(document)


def _fake_exchange(payload: bytes, *_args) -> bytes:
    dps = gzip.decompress(base64.b64decode(json.loads(payload)["dpsXmlGZipB64"]))
    key = _receipt_fixture.key_for(dps)
    xml = _receipt_fixture.complete_receipt(dps, _certificate(), key=key)
    identifier = etree.fromstring(dps)[0].get("Id")
    return json.dumps({
        "tipoAmbiente": 2, "chaveAcesso": key, "idDps": identifier,
        "nfseXmlGZipB64": base64.b64encode(gzip.compress(xml, mtime=0)).decode("ascii"),
    }).encode()


def _governed_gateway(*, resolver_return: str = NACIONAL_HOMOLOGATION_PROVIDER_ID):
    transport = NfseNacionalHomologationGateway(
        resolve_certificate=lambda scope, cnpj: _certificate(),
        build_signed_dps=build_sefin_signed_dps,
        exchange=_fake_exchange,
    )
    application = Mock()
    application.resolve_configured_provider_id.return_value = resolver_return
    return _GovernedNationalNfseGateway(
        application=application, preaudit=nfse_preaudit, gateway=transport,
    )


@pytest.mark.parametrize(
    ("regime", "competence"),
    [
        (TaxRegimeCode.NORMAL, date(2026, 11, 6)),
        (TaxRegimeCode.SIMPLES_NACIONAL, date(2026, 10, 31)),
    ],
)
def test_guarulhos_direct_national_gateway_refuses_wrong_channel_before_a1(
    regime: TaxRegimeCode, competence: date,
) -> None:
    """Direct API/worker calls cannot bypass the Portal's issuer channel gate."""
    original = _request()
    city = BrazilianJurisdiction("SP", "3518800")
    issuer = replace(
        original.document.issuer,
        tax_regime=regime,
        address=replace(
            original.document.issuer.address,
            municipality_name="Guarulhos", jurisdiction=city,
        ),
    )
    request = NfseAuthorizationRequest.build(replace(
        original.document, issuer=issuer, service_jurisdiction=city,
        competence_date=competence,
    ))
    certificate = Mock(side_effect=AssertionError("A1 must not be touched"))
    signer = Mock(side_effect=AssertionError("DPS must not be signed"))
    exchange = Mock(side_effect=AssertionError("SEFIN must not be called"))
    gateway = NfseNacionalHomologationGateway(
        resolve_certificate=certificate,
        build_signed_dps=signer,
        exchange=exchange,
    )
    with pytest.raises(OfficialNfseTransportError, match="Guarulhos"):
        gateway.authorize(request)
    certificate.assert_not_called()
    signer.assert_not_called()
    exchange.assert_not_called()


def test_real_builder_and_preaudit_authorize_a_valid_document_end_to_end() -> None:
    """Preaudit passes, build_signed_dps produces a schema-valid unsigned DPS,
    sign_nfse_dps_xml() signs the 1.01 layout with RSA-SHA256, and the
    governed gateway's own downstream
    re-validation of the SIGNED document against the full pinned XSD now
    passes -- so the fake homologation exchange authorizes the document.
    """
    gateway = _governed_gateway()
    result = gateway.authorize(_request())
    assert result.status is AuthorizationStatus.AUTHORIZED
    assert result.invoice_reference == "3550308" + "22" + "11222333000181" + "3" * 27


def test_real_preaudit_blocks_before_any_signing_on_rate_divergence() -> None:
    gateway = _governed_gateway()
    request = _request(gross_amount=Money(Decimal("100.00")), iss_amount=Money(Decimal("90.00")))
    with pytest.raises(NfsePreauditRejection):
        gateway.authorize(request)


def test_real_preaudit_blocks_before_any_signing_on_missing_c_trib_nac() -> None:
    gateway = _governed_gateway()
    request = _request(national_taxation_code=None)
    with pytest.raises(FiscalValidationError):
        gateway.authorize(request)


def _mg_request(
    municipality_ibge: str,
    name: str,
    *,
    tax_regime: TaxRegimeCode = TaxRegimeCode.SIMPLES_NACIONAL,
    competence_date: date | None = None,
) -> NfseAuthorizationRequest:
    """Only synthetic contract cases; not municipal emitter certification."""
    base = _request()
    municipality = BrazilianJurisdiction("MG", municipality_ibge)
    issuer = replace(
        base.document.issuer,
        tax_regime=tax_regime,
        state_registration=StateRegistration("MG", "123456789"),
        address=replace(
            base.document.issuer.address,
            municipality_name=name,
            jurisdiction=municipality,
        ),
    )
    treatment = (
        NfseNationalTaxTreatment(
            iss_taxation_code="1",
            special_regime_code="0",
            simples_assessment_code="2",
            normative_reference="Synthetic reviewed sublimit case: test-only",
            rule_version=1,
            effective_from=date(2026, 1, 1),
        )
        if tax_regime is TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT
        else None
    )
    # The MEI synthetic case must model fixed DAS-SIMEI, never per-invoice ISS.
    # Keep the channel-routing assertion unchanged; only correct its fiscal fact.
    services = (
        tuple(
            replace(line, iss_amount=Money.zero(), iss_withheld=False)
            for line in base.document.services
        )
        if tax_regime is TaxRegimeCode.MEI else base.document.services
    )
    document = replace(
        base.document,
        issuer=issuer,
        service_jurisdiction=municipality,
        competence_date=competence_date or base.document.competence_date,
        services=services,
        national_tax_treatment=treatment,
    )
    return NfseAuthorizationRequest.build(document)


@pytest.mark.parametrize(
    ("ibge", "municipality"),
    [
        ("3106200", "Belo Horizonte"),
        ("3106705", "Betim"),
        ("3170206", "Uberlandia"),
    ],
)
def test_mg_national_channel_generates_signed_schema_valid_dps_envelope(
    ibge: str, municipality: str,
) -> None:
    """Offline synthetic DPS envelope tests: no official transmission claimed."""
    request = _mg_request(ibge, municipality)
    signed = build_sefin_signed_dps(request, _certificate())
    national_dps_validator(
        "1.01", profile=NT009_RESTRICTED_PROFILE,
    ).validate_document(signed)
    payload = encode_signed_dps(
        signed,
        issuer_cnpj=request.document.issuer.cnpj.value,
        issuer_municipality_ibge=ibge,
        schema_profile=NT009_RESTRICTED_PROFILE,
    )
    restored = gzip.decompress(base64.b64decode(json.loads(payload)["dpsXmlGZipB64"]))
    assert restored == signed
    info = etree.fromstring(restored).find("{http://www.sped.fazenda.gov.br/nfse}infDPS")
    assert info is not None
    assert info.findtext("{http://www.sped.fazenda.gov.br/nfse}cLocEmi") == ibge
    assert info.findtext("{http://www.sped.fazenda.gov.br/nfse}tpAmb") == "2"
    assert info.get("Id", "").startswith("DPS" + ibge)


@pytest.mark.parametrize(
    ("regime", "competence"),
    [
        (TaxRegimeCode.NORMAL, date(2026, 11, 6)),
        (TaxRegimeCode.SIMPLES_NACIONAL, date(2026, 10, 31)),
    ],
)
def test_contagem_municipal_issuer_denies_national_for_ineligible_competences(
    regime: TaxRegimeCode, competence: date,
) -> None:
    """Prevent wrong endpoint before vault/signing/HTTP, preserving old competence."""
    request = _mg_request(
        "3118601", "Contagem", tax_regime=regime, competence_date=competence,
    )
    resolve_certificate = Mock(side_effect=AssertionError("Vault accessed"))
    prepare_dps = Mock(side_effect=AssertionError("DPS signed"))
    exchange = Mock(side_effect=AssertionError("HTTP dispatched"))
    gateway = NfseNacionalHomologationGateway(
        resolve_certificate=resolve_certificate,
        build_signed_dps=prepare_dps,
        exchange=exchange,
    )
    with pytest.raises(OfficialNfseTransportError, match="Contagem"):
        gateway.authorize(request)
    resolve_certificate.assert_not_called()
    prepare_dps.assert_not_called()
    exchange.assert_not_called()


def test_nfse_national_access_key_without_official_xml_is_not_authorization() -> None:
    """Never treat a single response field as a fiscal authorization receipt."""
    gateway = NfseNacionalHomologationGateway(
        resolve_certificate=lambda _scope, _cnpj: _certificate(),
        build_signed_dps=build_sefin_signed_dps,
        exchange=lambda *_args: json.dumps({
            "tipoAmbiente": 2, "chaveAcesso": "35" + "0" * 42,
        }).encode(),
    )
    with pytest.raises(FiscalValidationError, match="NFS-e Nacional"):
        gateway.authorize(_request())


@pytest.mark.parametrize("tp_amb", [None, 1, "2"])
def test_nfse_national_reply_requires_explicit_numeric_tpamb2(tp_amb: object) -> None:
    """Never infer the environment from an omitted or string-valued field."""
    xml = b'<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse"/>'
    body: dict[str, object] = {
        "chaveAcesso": "35" + "0" * 42,
        "nfseXmlGZipB64": base64.b64encode(gzip.compress(xml, mtime=0)).decode("ascii"),
    }
    if tp_amb is not None:
        body["tipoAmbiente"] = tp_amb
    gateway = NfseNacionalHomologationGateway(
        resolve_certificate=lambda _scope, _cnpj: _certificate(),
        build_signed_dps=build_sefin_signed_dps,
        exchange=lambda *_args: json.dumps(body).encode(),
    )
    with pytest.raises(FiscalValidationError, match="homologação"):
        gateway.authorize(_request())


@pytest.mark.parametrize(
    ("regime", "competence"),
    [
        (TaxRegimeCode.SIMPLES_NACIONAL, date(2026, 11, 1)),
        (TaxRegimeCode.SIMPLES_NACIONAL_EXCESS_SUBLIMIT, date(2026, 11, 6)),
        (TaxRegimeCode.MEI, date(2026, 11, 6)),
    ],
)
def test_contagem_requires_federal_national_channel_for_eligible_simples(
    regime: TaxRegimeCode, competence: date,
) -> None:
    """Federal guidance 29/10/2026 overrides municipal emitter for new competence.

    Still requires scoped A1, signed DPS, approved binding at runtime and response
    XML; this synthetic test does not certify the taxpayer or municipality.
    """
    request = _mg_request(
        "3118601", "Contagem", tax_regime=regime, competence_date=competence,
    )
    gateway = NfseNacionalHomologationGateway(
        resolve_certificate=lambda _scope, _cnpj: _certificate(),
        build_signed_dps=build_sefin_signed_dps,
        exchange=_fake_exchange,
    )
    result = gateway.authorize(request)
    assert result.status is AuthorizationStatus.AUTHORIZED


def test_canonical_gateway_refuses_signature_from_different_a1_before_network():
    authorized, unrelated = _certificate(), _certificate()
    exchange = Mock(side_effect=AssertionError("HTTP dispatched"))
    record = Mock()
    gateway = NfseNacionalHomologationGateway(
        resolve_certificate=lambda *_: authorized,
        build_signed_dps=lambda req, _: build_sefin_signed_dps(req, unrelated),
        exchange=exchange, record_dispatch=record,
    )
    with pytest.raises(FiscalValidationError, match="scoped Vault A1"):
        gateway.authorize(_request())
    record.assert_not_called()
    exchange.assert_not_called()
