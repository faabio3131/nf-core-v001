"""Prompt 2 (22/12/2026) — NFS-e Nacional 1.02 somente leitura, coexistindo com 1.01.

Recibo e evento 1.02 passam a ser validados offline (XSD 1.02 pinado + assinatura)
quando o chamador escolhe o perfil 1.02 de homologação. Continuam travados:
produção (1.02 e o próprio corte da 1.01), evidência de despacho, consulta legada
por data, envio de DPS 1.02 à SEFIN e a chave alfanumérica da 1.02.
"""

from __future__ import annotations

import base64
import gzip
import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.serialization import pkcs12
from lxml import etree

from kordena_fiscal.domain import FiscalEnvironment, FiscalValidationError
from kordena_fiscal.gateway.nfse_nacional_event_homologation import (
    build_signed_national_cancellation,
    validate_national_event_xml,
)
from kordena_fiscal.gateway.nfse_national_homologation import (
    NfseNationalHomologationTransport,
    OfficialNfseTransportError,
)
from kordena_fiscal.gateway.nfse_national_query import _parse_key
from kordena_fiscal.gateway.nfse_national_receipt import (
    NationalDispatchEvidence,
    NationalReceiptIdentity,
    NfseReceiptVerificationError,
    legacy_national_receipt_context,
    validate_official_nfse_receipt,
)
from kordena_fiscal.issuance.nfse_dps_builder import build_sefin_signed_dps, build_signed_dps
from kordena_fiscal.signing.nfse_xmldsig import append_nfse_signature
from kordena_fiscal.xml.nfse_national_profiles import (
    NFSE_1_02_PROFILE,
    NT009_RESTRICTED_PROFILE,
    PRODUCTION_PROFILE,
)
from kordena_fiscal.xml.schema import XmlSchemaValidationError

TESTS = Path(__file__).resolve().parents[1]
NS = "{http://www.sped.fazenda.gov.br/nfse}"
DS = "{http://www.w3.org/2000/09/xmldsig#}"


def _load(name: str, path: Path):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


receipts = _load("p2_national_receipt_fixture", TESTS / "support/national_receipt_fixture.py")
wiring = _load(
    "p2_nfse_wiring", TESTS / "runtime/test_nfv1_nfse_dps_builder_and_preaudit_wiring.py",
)


def _envelope(xml: bytes) -> bytes:
    return json.dumps({"nfseXmlGZipB64": base64.b64encode(gzip.compress(xml)).decode()}).encode()


@pytest.fixture(scope="module")
def chain():  # type: ignore[no-untyped-def]
    request, material = receipts.sample()
    private, cert, _ = pkcs12.load_key_and_certificates(material.pkcs12_bytes, material.password)
    dps101 = build_sefin_signed_dps(request, material)
    key = receipts.key_for(dps101)
    xml101 = receipts.complete_receipt(dps101, material)
    dps102 = build_signed_dps(request, material, schema_profile=NFSE_1_02_PROFILE)
    root = etree.fromstring(xml101)
    info = root.find(NS + "infNFSe")
    assert info is not None
    old = info.find(NS + "DPS")
    assert old is not None
    info.remove(old)
    info.append(etree.fromstring(dps102))
    root.set("versao", "1.02")
    signature = root.find(DS + "Signature")
    assert signature is not None
    root.remove(signature)
    append_nfse_signature(root, info, private, cert, legacy_abrasf=False)
    xml102 = etree.tostring(root, encoding="utf-8", xml_declaration=True)
    return {
        "request": request, "material": material, "key": key, "dps102": dps102,
        "xml101": xml101, "xml102": xml102,
        "expected101": NationalReceiptIdentity.from_request(request),
        "expected102": NationalReceiptIdentity.from_request(
            request, schema_profile=NFSE_1_02_PROFILE,
        ),
    }


def test_1_01_receipt_is_unchanged(chain) -> None:  # type: ignore[no-untyped-def]
    assert validate_official_nfse_receipt(
        _envelope(chain["xml101"]), chain["key"], expected=chain["expected101"],
        schema_profile=NT009_RESTRICTED_PROFILE,
    ) == chain["xml101"]


def test_1_02_receipt_is_read_only_with_the_1_02_profile(chain) -> None:  # type: ignore[no-untyped-def]
    assert validate_official_nfse_receipt(
        _envelope(chain["xml102"]), chain["key"], expected=chain["expected102"],
        schema_profile=NFSE_1_02_PROFILE,
    ) == chain["xml102"]


@pytest.mark.parametrize("profile", [NT009_RESTRICTED_PROFILE, PRODUCTION_PROFILE])
def test_1_02_receipt_is_refused_by_1_01_profiles(chain, profile: str) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NfseReceiptVerificationError, match="Non-official"):
        validate_official_nfse_receipt(
            _envelope(chain["xml102"]), chain["key"], expected=chain["expected102"],
            schema_profile=profile,
        )


def test_1_01_receipt_is_refused_by_the_1_02_profile(chain) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NfseReceiptVerificationError, match="Non-official"):
        validate_official_nfse_receipt(
            _envelope(chain["xml101"]), chain["key"], expected=chain["expected101"],
            schema_profile=NFSE_1_02_PROFILE,
        )


def test_unknown_profile_fails_before_reading(chain) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NfseReceiptVerificationError):
        validate_official_nfse_receipt(
            _envelope(chain["xml102"]), chain["key"], expected=chain["expected102"],
            schema_profile="nfse-nacional-1.03",
        )


def test_dispatch_evidence_and_dated_query_stay_on_1_01(chain) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NfseReceiptVerificationError, match="Unsupported archived DPS profile"):
        NationalDispatchEvidence.capture(chain["request"], NFSE_1_02_PROFILE, chain["dps102"])
    with pytest.raises(NfseReceiptVerificationError):
        legacy_national_receipt_context(chain["xml102"], chain["key"], chain["request"])


def test_1_02_alphanumeric_key_is_still_refused(chain) -> None:  # type: ignore[no-untyped-def]
    # TSChaveNFSe 1.02 allows letters in positions 46-49; supporting it crosses
    # persistence and query layers and stays for external homologation.
    key = chain["key"][:45] + "AB1C" + chain["key"][49]
    with pytest.raises(NfseReceiptVerificationError, match="access key"):
        validate_official_nfse_receipt(
            _envelope(chain["xml102"]), key, expected=chain["expected102"],
            schema_profile=NFSE_1_02_PROFILE,
        )
    with pytest.raises(OfficialNfseTransportError, match="access key"):
        _parse_key(json.dumps({"chaveAcesso": key}).encode(), key[:7])


@pytest.fixture(scope="module")
def events():  # type: ignore[no-untyped-def]
    request, material = wiring._request(), wiring._certificate()
    municipality = request.document.issuer.address.jurisdiction.municipality_ibge_code
    key = municipality + "22" + request.document.issuer.cnpj.value + "0" * 27
    intent = build_signed_national_cancellation(
        request=request, key=key, reason_code="1",
        reason_description="Erro na emissao do documento fiscal",
        approval_reference="approval-12345", occurred_at=datetime.now(UTC), material=material,
    )
    private, cert, _ = pkcs12.load_key_and_certificates(material.pkcs12_bytes, material.password)
    root = etree.fromstring(intent.signed_event_xml)
    root.set("versao", "1.02")
    signature = root.find(DS + "Signature")
    assert signature is not None
    root.remove(signature)
    info = root.find(NS + "infPedReg")
    assert info is not None
    append_nfse_signature(root, info, private, cert, legacy_abrasf=False)
    return {"v101": intent.signed_event_xml,
            "v102": etree.tostring(root, encoding="utf-8", xml_declaration=True)}


def test_event_1_01_default_is_unchanged(events) -> None:  # type: ignore[no-untyped-def]
    validate_national_event_xml(events["v101"], kind="request")
    with pytest.raises(XmlSchemaValidationError):
        validate_national_event_xml(events["v102"], kind="request")


def test_event_1_02_is_read_in_homologation_only(events) -> None:  # type: ignore[no-untyped-def]
    validate_national_event_xml(events["v102"], kind="request", schema_version="1.02")
    with pytest.raises(XmlSchemaValidationError):
        validate_national_event_xml(events["v101"], kind="request", schema_version="1.02")
    with pytest.raises(FiscalValidationError, match="1.02 production requires external"):
        validate_national_event_xml(
            events["v102"], kind="request", schema_version="1.02",
            environment=FiscalEnvironment.PRODUCTION,
        )


def test_legacy_transport_never_sends_a_1_02_dps(chain) -> None:  # type: ignore[no-untyped-def]
    calls: list[bytes] = []

    def exchange(body: bytes, context: object, timeout: float) -> bytes:
        calls.append(body)
        return b"{}"

    transport = NfseNationalHomologationTransport(
        certificate=chain["material"], exchange=exchange,  # type: ignore[arg-type]
    )
    with pytest.raises(OfficialNfseTransportError, match="Leiaute da DPS"):
        transport.submit_signed_dps(chain["dps102"])
    assert calls == []
