"""Sandbox eSocial XMLDSig profile, reusing the existing A1 XML signing primitive."""

from __future__ import annotations

from base64 import b64decode
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import Encoding, pkcs12
from lxml import etree

from kordena_fiscal.domain import FiscalValidationError
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.signing.nfse_xmldsig import append_nfse_signature
from kordena_fiscal.vault import EphemeralCertificateMaterial
from kordena_fiscal.xml.esocial_schema import EsocialSandboxSchemas, inspect_sandbox_event
from kordena_fiscal.xml.schema import XmlValidationResult

_DS = "http://www.w3.org/2000/09/xmldsig#"
_C14N = "http://www.w3.org/TR/2001/REC-xml-c14n-20010315"
_RSA = "http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"
_SHA = "http://www.w3.org/2001/04/xmlenc#sha256"
_NS = {"ds": _DS}


def _scope(scope: ExecutionScope) -> None:
    if not scope.host_namespace or scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise FiscalValidationError("eSocial signature requires scoped homologation")


def _material(
    material: EphemeralCertificateMaterial,
) -> tuple[rsa.RSAPrivateKey, x509.Certificate]:
    try:
        key, cert, _ = pkcs12.load_key_and_certificates(
            material.pkcs12_bytes, material.password,
        )
    except ValueError:
        raise FiscalValidationError("Invalid eSocial A1 material") from None
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < 2048 or cert is None:
        raise FiscalValidationError("eSocial requires an RSA A1 certificate of at least 2048 bits")
    now = datetime.now(UTC)
    if not cert.not_valid_before_utc <= now <= cert.not_valid_after_utc:
        raise FiscalValidationError("eSocial certificate outside validity")
    return key, cert


def _canonical(element: etree._Element) -> bytes:
    return etree.tostring(element, method="c14n", exclusive=False, with_comments=False)


def _value(element: etree._Element, path: str) -> bytes:
    return b64decode("".join((element.findtext(path, "", _NS) or "").split()), validate=True)


def _children(element: etree._Element, names: tuple[str, ...]) -> bool:
    return [child.tag for child in element] == [f"{{{_DS}}}{name}" for name in names]


def verify_esocial_sandbox_xml(
    code: str,
    signed_xml: bytes,
    *,
    scope: ExecutionScope,
    employer: tuple[str, str],
    certificate: x509.Certificate,
    schemas: EsocialSandboxSchemas,
) -> XmlValidationResult:
    """Verify the whole-document signature against the already-authorized A1 identity.

    Trust-chain, revocation and employer authorization belong to the existing Vault
    composition, not the XML's embedded certificate. No dispatch is performed here.
    """
    _scope(scope)
    root = inspect_sandbox_event(code, signed_xml, employer=employer)
    signature = root.find("ds:Signature", _NS)
    if signature is None or signature.tail:
        raise FiscalValidationError("Missing or noncanonical eSocial signature")
    public_key = certificate.public_key()
    now = datetime.now(UTC)
    if (
        not isinstance(public_key, rsa.RSAPublicKey)
        or public_key.key_size < 2048
        or not certificate.not_valid_before_utc <= now <= certificate.not_valid_after_utc
    ):
        raise FiscalValidationError("Invalid eSocial certificate")
    try:
        signed_info = signature.find("ds:SignedInfo", _NS)
        reference = signature.find("ds:SignedInfo/ds:Reference", _NS)
        key_info = signature.find("ds:KeyInfo", _NS)
        x509_data = signature.find("ds:KeyInfo/ds:X509Data", _NS)
        if (
            signed_info is None or reference is None or key_info is None or x509_data is None
            or not _children(signature, ("SignedInfo", "SignatureValue", "KeyInfo"))
            or not _children(signed_info, (
                "CanonicalizationMethod", "SignatureMethod", "Reference",
            ))
            or not _children(reference, ("Transforms", "DigestMethod", "DigestValue"))
            or not _children(key_info, ("X509Data",))
            or not _children(x509_data, ("X509Certificate",))
            or reference.get("URI") != ""
            or signed_info.xpath("ds:CanonicalizationMethod/@Algorithm", namespaces=_NS)
            != [_C14N]
            or signed_info.xpath("ds:SignatureMethod/@Algorithm", namespaces=_NS) != [_RSA]
            or reference.xpath("ds:DigestMethod/@Algorithm", namespaces=_NS) != [_SHA]
            or reference.xpath("ds:Transforms/ds:Transform/@Algorithm", namespaces=_NS)
            != [_DS + "enveloped-signature", _C14N]
            or not compare_digest(
                _value(x509_data, "ds:X509Certificate"), certificate.public_bytes(Encoding.DER),
            )
        ):
            raise ValueError
        canonical_signed_info = _canonical(signed_info)
        signature_bytes = _value(signature, "ds:SignatureValue")
        digest = _value(reference, "ds:DigestValue")
        root.remove(signature)
        if not compare_digest(digest, sha256(_canonical(root)).digest()):
            raise ValueError
        public_key.verify(
            signature_bytes, canonical_signed_info, padding.PKCS1v15(), hashes.SHA256(),
        )
    except (ValueError, InvalidSignature, etree.C14NError):
        raise FiscalValidationError("Invalid eSocial whole-document signature") from None
    return schemas.validate(code, signed_xml, employer=employer)


def sign_esocial_sandbox_xml(
    code: str,
    unsigned_xml: bytes,
    *,
    scope: ExecutionScope,
    employer: tuple[str, str],
    material: EphemeralCertificateMaterial,
    schemas: EsocialSandboxSchemas,
) -> bytes:
    """Use material resolved by the existing Vault; sign, verify and XSD-check.

    This is an internal adapter, not an endpoint or an authority to issue events.
    The caller must supply the employer and certificate from the same authorized scope.
    """
    _scope(scope)
    root = inspect_sandbox_event(code, unsigned_xml, employer=employer)
    if root.find("ds:Signature", _NS) is not None:
        raise FiscalValidationError("eSocial document already signed")
    key, cert = _material(material)
    # Official developer manual v1.16 sections 6.7 and 8.4: empty URI,
    # whole document, enveloped RSA-SHA256. Do not use the NF-e Id reference.
    append_nfse_signature(root, root, key, cert, legacy_abrasf=False, whole_document=True)
    signed = etree.tostring(root, encoding="utf-8", xml_declaration=True)
    verify_esocial_sandbox_xml(
        code, signed, scope=scope, employer=employer, certificate=cert, schemas=schemas,
    )
    return signed
