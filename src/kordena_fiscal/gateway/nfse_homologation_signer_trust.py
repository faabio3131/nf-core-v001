"""Homologation-only trust modes for the SEFIN Nacional receipt signer.

Production (tpAmb=1) ALWAYS requires the operator-approved signer pins plus
the ICP-Brasil chain/CRL bundle (``nfse_receipt_pki``); nothing here can relax
it. Produção restrita (tpAmb=2) keeps that same default. An operator may opt in,
on the host only, to one weaker mode for test emissions:

* ``icp-chain``: no leaf pins. The CA bundle, CRL bundle and pinned root (public
  ITI material) must be installed and valid before any network I/O, and the
  receipt signer must chain to that root without revocation.
* ``first-contact``: no pins and no PKI. The receipt XMLDSig is still verified
  cryptographically and bound to the canonical DPS, but the signer identity is
  recorded as NOT VERIFIED ("nao conferido") with its SHA-256 fingerprint in
  the provider metadata of the result, for audit and later pinning.

Any other value fails closed. The setting is read at each use; it never reaches
production cells, municipal adapters or event (cancellation) trust.
"""
from __future__ import annotations

import base64
import os
from collections.abc import Mapping
from enum import Enum

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from lxml import etree

from kordena_fiscal.domain import FiscalEnvironment, FiscalValidationError

ENV_HOMOLOGATION_SIGNER_TRUST = "NFCORE_NFSE_HOMOLOGATION_SIGNER_TRUST"
_DS = "http://www.w3.org/2000/09/xmldsig#"


class HomologationSignerTrust(Enum):
    PINNED = "pinned"
    ICP_CHAIN = "icp-chain"
    FIRST_CONTACT = "first-contact"


def _is_homologation(environment: object) -> bool:
    return environment is FiscalEnvironment.HOMOLOGATION or environment == "2"


def homologation_signer_trust(
    environment: object, env: Mapping[str, str] | None = None,
) -> HomologationSignerTrust:
    """Effective mode; anything but produção restrita is always PINNED."""
    if not _is_homologation(environment):
        return HomologationSignerTrust.PINNED
    source = os.environ if env is None else env
    raw = source.get(ENV_HOMOLOGATION_SIGNER_TRUST)
    if raw is None or raw == "":
        return HomologationSignerTrust.PINNED
    try:
        return HomologationSignerTrust(raw)
    except ValueError:
        raise FiscalValidationError(
            "Invalid homologation NFS-e signer trust setting"
        ) from None


def _pins_configured(env: Mapping[str, str]) -> bool:
    from kordena_fiscal.gateway.nfse_national_receipt import _TRUST_PINS_ENV

    return _TRUST_PINS_ENV in env


def effective_receipt_trust(
    environment: object, env: Mapping[str, str] | None = None,
) -> HomologationSignerTrust:
    """Mode that actually governs a receipt: installed pins always win."""
    source = os.environ if env is None else env
    mode = homologation_signer_trust(environment, source)
    if _pins_configured(source):
        return HomologationSignerTrust.PINNED
    return mode


def require_live_national_receipt_trust(
    environment: object, env: Mapping[str, str] | None = None,
) -> HomologationSignerTrust:
    """Fail before A1 access or network I/O unless the receipt can be trusted.

    Configured pins always win: if the operator installed them, the strict
    path applies even when a weaker homologation mode is also set.
    """
    from kordena_fiscal.gateway.nfse_national_receipt import (
        require_national_receipt_signer_pins,
    )
    from kordena_fiscal.gateway.nfse_receipt_pki import (
        INVOICE_SIGNER_BUNDLE,
        require_national_signer_pki_ready,
    )

    mode = effective_receipt_trust(environment, env)
    if mode is HomologationSignerTrust.PINNED:
        pins = require_national_receipt_signer_pins()
        require_national_signer_pki_ready(pins, bundle_env=INVOICE_SIGNER_BUNDLE)
        return mode
    require_homologation_signer_material(mode)
    return mode


def require_homologation_signer_material(mode: HomologationSignerTrust) -> None:
    """Material check for a weaker homologation mode (PINNED is the caller's)."""
    from kordena_fiscal.gateway.nfse_receipt_pki import require_national_receipt_pki_ready

    if mode is HomologationSignerTrust.ICP_CHAIN:
        require_national_receipt_pki_ready()
    elif mode is not HomologationSignerTrust.FIRST_CONTACT:
        raise FiscalValidationError("Unsupported homologation NFS-e signer trust mode")


def receipt_signer_certificate(root: etree._Element) -> x509.Certificate:
    """Outer XMLDSig certificate of an already cryptographically verified receipt."""
    node = root.find(
        f"{{{_DS}}}Signature/{{{_DS}}}KeyInfo/{{{_DS}}}X509Data/{{{_DS}}}X509Certificate"
    )
    if node is None or not node.text:
        raise FiscalValidationError("National NFS-e signer certificate absent")
    try:
        data = base64.b64decode("".join(node.text.split()), validate=True)
        return x509.load_der_x509_certificate(data)
    except (ValueError, TypeError):
        raise FiscalValidationError("Invalid national NFS-e signer certificate") from None


def receipt_signer_fingerprint(xml: bytes) -> str:
    """SHA-256 of the receipt signer, for audit only (never a trust decision)."""
    try:
        root = etree.fromstring(xml, etree.XMLParser(
            resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False,
        ))
    except (etree.XMLSyntaxError, TypeError, ValueError):
        raise FiscalValidationError("Invalid national NFS-e receipt XML") from None
    return receipt_signer_certificate(root).fingerprint(hashes.SHA256()).hex()


def provider_adapter_version(
    mode: HomologationSignerTrust, authorized_xml: bytes | None,
) -> str:
    """Audit marker recorded with the fiscal result (max 64 characters)."""
    if mode is HomologationSignerTrust.ICP_CHAIN:
        return "1.0+signer-icp-chain"
    if mode is HomologationSignerTrust.FIRST_CONTACT:
        if authorized_xml is None:
            return "1.0+signer-nao-conferido"
        fingerprint = receipt_signer_fingerprint(authorized_xml)
        return "1.0+signer-nao-conferido:" + fingerprint[:32]
    return "1.0"
