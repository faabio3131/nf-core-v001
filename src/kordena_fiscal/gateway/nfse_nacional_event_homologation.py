"""National NFS-e cancellation event: signed, audited, single POST (tpAmb=2).

Official SEFIN Nacional contract: POST /nfse/{chaveAcesso}/eventos receives
pedidoRegistroEventoXmlGZipB64 and returns eventoXmlGZipB64. This transport
never builds a fiscal event from browser input and never treats HTTP 201 alone
as an accepted cancellation. The caller must already hold the confirmed
original NFS-e, a durable human authorization and official event XSD/XMLDSig
validation. No retries after ambiguous timeout: reconcile with a separate GET.

Official source: https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual
"""
from __future__ import annotations

import base64
import binascii
import gzip
import io
import json
import os
import ssl
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, Request, build_opener
from zoneinfo import ZoneInfo

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from lxml import etree

from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    Cnpj,
    ExecutionScope,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalValidationError,
)
from kordena_fiscal.gateway.fiscal_tls import RejectFiscalRedirects, build_fiscal_tls_context
from kordena_fiscal.gateway.nfse_nacional_homologation import (
    NACIONAL_HOMOLOGATION_PROVIDER_ID,
)
from kordena_fiscal.gateway.nfse_national_environment import (
    require_national_production_grant,
    resolve_national_environment,
)
from kordena_fiscal.gateway.nfse_national_homologation import (
    SEFIN_HOMOLOGATION_NFSE_URL,
)
from kordena_fiscal.gateway.nfse_national_receipt import _verify_nfse_receipt_signature
from kordena_fiscal.gateway.production_activation import ProductionExecutionAuthority
from kordena_fiscal.gateway.provider import ProviderOperation, ProviderSelectionResolver
from kordena_fiscal.issuance.nfe_nfse import NfseAuthorizationRequest
from kordena_fiscal.signing.nfse_xmldsig import append_nfse_signature
from kordena_fiscal.vault import EphemeralCertificateMaterial
from kordena_fiscal.vault.a1_preflight import validate_a1_for_issuer
from kordena_fiscal.xml.nfse_nacional_schema import national_event_validator
from kordena_fiscal.xml.nfse_national_profiles import select_national_dps_profile

_NS = "http://www.sped.fazenda.gov.br/nfse"
_DS = "http://www.w3.org/2000/09/xmldsig#"
_CANCEL_TYPE = "101101"
_MAX_XML = 2_097_152
_URL = SEFIN_HOMOLOGATION_NFSE_URL
_NS_TAG = "{" + _NS + "}"
_EVENT_SIGNER_ENV = "NFCORE_NFSE_EVENT_SIGNER_SHA256"



class NationalNfseEventError(FiscalValidationError):
    """No secrets, full XML, certificates or upstream body in error messages."""


_EVENT_ENVIRONMENTS = {
    FiscalEnvironment.HOMOLOGATION: "2",
    FiscalEnvironment.PRODUCTION: "1",
}


def _event_tp_amb(environment: object) -> str:
    try:
        return _EVENT_ENVIRONMENTS[environment]  # type: ignore[index]
    except (KeyError, TypeError):
        raise NationalNfseEventError("Unsupported national event environment") from None



def require_national_event_signer_pins() -> frozenset[str]:
    """Operator-approved signer leaf fingerprints; not taxpayer A1 or TLS."""
    value = os.environ.get(_EVENT_SIGNER_ENV)
    if value is None or not value or len(value) > 519:
        raise NationalNfseEventError("Official NFS-e event signer pins unavailable")
    parts = value.split(",")
    allowed = frozenset("0123456789abcdefABCDEF")
    if (
        not 1 <= len(parts) <= 8
        or any(len(item) != 64 or not set(item) <= allowed for item in parts)
        or len({item.lower() for item in parts}) != len(parts)
    ):
        raise NationalNfseEventError("Invalid official NFS-e event signer pins")
    return frozenset(item.lower() for item in parts)


def _require_live_event_trust() -> None:
    """Fail before contacting SEFIN when ICP revocation evidence is missing."""
    pins = require_national_event_signer_pins()
    from kordena_fiscal.gateway.nfse_receipt_pki import (
        EVENT_SIGNER_BUNDLE,
        require_national_signer_pki_ready,
    )
    require_national_signer_pki_ready(pins, bundle_env=EVENT_SIGNER_BUNDLE)


def _enforce_national_event_signer(root: etree._Element) -> None:
    """Bind only the outer official event signer to leaf pin and ICP/CRL."""
    from kordena_fiscal.gateway.nfse_receipt_pki import TRUST_MATERIAL_SETTINGS

    if _EVENT_SIGNER_ENV not in os.environ:
        if any(name in os.environ for name in TRUST_MATERIAL_SETTINGS):
            raise NationalNfseEventError("Official NFS-e event signer pins unavailable")
        # Offline synthetic tests do not establish operational trust. Both
        # default live POST and GET demand pins and PKI *before* HTTP.
        return
    pins = require_national_event_signer_pins()
    node = root.find(
        f"{{{_DS}}}Signature/{{{_DS}}}KeyInfo/{{{_DS}}}X509Data/"
        f"{{{_DS}}}X509Certificate"
    )
    if node is None or not node.text:
        raise NationalNfseEventError("Official event signer certificate missing")
    try:
        encoded = base64.b64decode("".join(node.text.split()), validate=True)
        certificate = x509.load_der_x509_certificate(encoded)
    except (ValueError, binascii.Error, TypeError):
        raise NationalNfseEventError("Official event signer certificate invalid") from None
    if certificate.fingerprint(hashes.SHA256()).hex() not in pins:
        raise NationalNfseEventError("Untrusted official NFS-e event signer")
    from kordena_fiscal.gateway.nfse_receipt_pki import (
        NationalReceiptPkiError,
        verify_national_receipt_pki,
    )
    try:
        verify_national_receipt_pki(certificate)
    except NationalReceiptPkiError:
        raise NationalNfseEventError("Official event ICP chain or CRL untrusted") from None


def _secure_parse(xml: bytes) -> etree._Element:
    if not isinstance(xml, bytes) or not 0 < len(xml) <= _MAX_XML:
        raise NationalNfseEventError("Invalid national event XML size")
    try:
        root: etree._Element = etree.fromstring(
            xml,
            parser=etree.XMLParser(
                resolve_entities=False, no_network=True, load_dtd=False,
                huge_tree=False,
            ),
        )
    except etree.XMLSyntaxError:
        raise NationalNfseEventError("Malformed national event XML") from None
    if bool(getattr(root.getroottree().docinfo, "doctype", "")):
        raise NationalNfseEventError("National event DTD is forbidden")
    return root


def _key(value: str) -> str:
    if (
        type(value) is not str
        or len(value) != 50
        or not value.isascii()
        or not value.isdecimal()
    ):
        raise NationalNfseEventError("NFS-e key must contain exactly 50 digits")
    return value


@dataclass(frozen=True, slots=True)
class NationalNfseCancellationIntent:
    """Original invoice and signed event bound to a single approved issuer."""

    scope: ExecutionScope
    issuer: Cnpj
    issuer_jurisdiction: BrazilianJurisdiction
    invoice_reference: str
    human_approval_reference: str
    signed_event_xml: bytes = field(repr=False)
    event_sequence: int | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.scope, ExecutionScope)
            or self.scope.environment not in _EVENT_ENVIRONMENTS
            or not self.scope.host_namespace
            or not isinstance(self.issuer, Cnpj)
            or not isinstance(self.issuer_jurisdiction, BrazilianJurisdiction)
            or self.issuer_jurisdiction.municipality_ibge_code is None
            or not isinstance(self.human_approval_reference, str)
            or not 8 <= len(self.human_approval_reference) <= 128
            or not self.human_approval_reference.isascii()
        ):
            raise NationalNfseEventError(
                "National cancellation requires governed issuer scope and human approval"
            )
        _key(self.invoice_reference)
        if (
            self.event_sequence is not None
            and (type(self.event_sequence) is not int or not 1 <= self.event_sequence <= 999)
        ):
            raise NationalNfseEventError("Invalid reviewed cancellation event sequence")
        event_id = "PRE" + self.invoice_reference + _CANCEL_TYPE
        if self.event_sequence is not None:
            event_id += f"{self.event_sequence:03d}"
        root = _secure_parse(self.signed_event_xml)
        if root.tag != f"{_NS_TAG}pedRegEvento":
            raise NationalNfseEventError("Cancellation requires pedRegEvento root")
        info = root.findall(f"{_NS_TAG}infPedReg")
        signature = root.findall(f"{{{_DS}}}Signature")
        if (
            len(info) != 1 or len(signature) != 1
            or signature[0].getparent() is not root
            or info[0].get("Id") != event_id
            or (
                self.event_sequence is None
                and info[0].find(f"{_NS_TAG}nPedRegEvento") is not None
            )
            or (
                self.event_sequence is not None
                and info[0].findtext(f"{_NS_TAG}nPedRegEvento")
                != str(self.event_sequence)
            )
            or sum(x.get("Id") == info[0].get("Id") for x in root.iter()) != 1
            or info[0].findtext(f"{_NS_TAG}tpAmb") != _event_tp_amb(self.scope.environment)
            or info[0].findtext(f"{_NS_TAG}CNPJAutor") != self.issuer.value
            or info[0].findtext(f"{_NS_TAG}chNFSe") != self.invoice_reference
            or info[0].find(f"{_NS_TAG}e{_CANCEL_TYPE}") is None
        ):
            raise NationalNfseEventError(
                "Signed cancellation event does not match original fiscal issuer"
            )
        references = signature[0].findall(
            f"{{{_DS}}}SignedInfo/{{{_DS}}}Reference"
        )
        if (
            len(references) != 1
            or references[0].get("URI") != "#" + info[0].get("Id", "")
        ):
            raise NationalNfseEventError("Cancellation XMLDSig reference differs from event")


@dataclass(frozen=True, slots=True)
class NationalNfseCancellationReceipt:
    """Provider-issued event XML, never a locally synthesized tax authority."""

    invoice_reference: str
    event_xml: bytes = field(repr=False)
    confirmed: bool = True

    def __post_init__(self) -> None:
        _key(self.invoice_reference)
        if self.confirmed is not True or not isinstance(self.event_xml, bytes):
            raise NationalNfseEventError("Only verified official cancellation can be confirmed")


def _validated_response(payload: bytes, intent: NationalNfseCancellationIntent) -> bytes:
    if not isinstance(payload, bytes) or not 0 < len(payload) <= _MAX_XML:
        raise NationalNfseEventError("Invalid SEFIN event reply")
    try:
        response = json.loads(payload)
        expected_amb = int(_event_tp_amb(intent.scope.environment))
        if not isinstance(response, dict) or response.get("tipoAmbiente") != expected_amb:
            raise ValueError
        encoded = response.get("eventoXmlGZipB64")
        if not isinstance(encoded, str) or len(encoded) > _MAX_XML * 2:
            raise ValueError
        compressed = base64.b64decode(encoded, validate=True)
        if len(compressed) > _MAX_XML:
            raise ValueError
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
            xml = stream.read(_MAX_XML + 1)
    except (ValueError, binascii.Error, UnicodeDecodeError, OSError):
        raise NationalNfseEventError("SEFIN returned invalid event envelope") from None
    event = _secure_parse(xml)
    if event.tag != f"{_NS_TAG}evento":
        raise NationalNfseEventError("SEFIN event must use official root")
    nodes = event.findall(f"{_NS_TAG}infEvento")
    if len(nodes) != 1:
        raise NationalNfseEventError("SEFIN event identity is ambiguous")
    request = nodes[0].find(f"{_NS_TAG}pedRegEvento/{_NS_TAG}infPedReg")
    if (
        request is None
        or request.findtext(f"{_NS_TAG}chNFSe") != intent.invoice_reference
        or request.findtext(f"{_NS_TAG}CNPJAutor") != intent.issuer.value
        or request.find(f"{_NS_TAG}e{_CANCEL_TYPE}") is None
        or request.findtext(f"{_NS_TAG}tpAmb") != _event_tp_amb(intent.scope.environment)
    ):
        raise NationalNfseEventError(
            "SEFIN cancellation receipt does not confirm the original invoice"
        )
    return xml


def _exchange(
    key: str, body: bytes, tls: ssl.SSLContext, timeout: float, *, url: str = _URL,
) -> bytes:
    req = Request(
        url + "/" + _key(key) + "/eventos",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with build_opener(HTTPSHandler(context=tls), RejectFiscalRedirects()).open(
            req, timeout=timeout,
        ) as result:
            raw = result.read(_MAX_XML + 1)
    except (HTTPError, URLError, OSError, TimeoutError, ssl.SSLError):
        raise NationalNfseEventError(
            "SEFIN event status unknown; query before any new attempt"
        ) from None
    if len(raw) > _MAX_XML:
        raise NationalNfseEventError("SEFIN event response exceeds limit")
    return bytes(raw)


def _exchange_event_get(
    key: str, tls: ssl.SSLContext, timeout: float, *, url: str = _URL,
) -> bytes | None:
    """Read-only official event 101101, seq=1. HTTP 404 means still pending."""
    req = Request(
        url + "/" + _key(key) + "/eventos/" + _CANCEL_TYPE + "/1",
        method="GET", headers={"Accept": "application/json"},
    )
    try:
        with build_opener(HTTPSHandler(context=tls), RejectFiscalRedirects()).open(
            req, timeout=timeout,
        ) as result:
            body = result.read(_MAX_XML + 1)
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise NationalNfseEventError("SEFIN event GET could not be verified") from None
    except (URLError, OSError, TimeoutError, ssl.SSLError):
        raise NationalNfseEventError("SEFIN event GET status unknown") from None
    if len(body) > _MAX_XML:
        raise NationalNfseEventError("SEFIN event GET response exceeds limit")
    return bytes(body)


# Stable references distinguish real SEFIN traffic from explicitly injected
# synthetic transports, without inferring network trust from a test mock.
_LIVE_EVENT_POST = _exchange
_LIVE_EVENT_GET = _exchange_event_get


class NationalNfseCancellationHomologationTransport:
    """A1 + human-approved signed XML + fiscal binding, no automatic retry."""

    def __init__(
        self,
        *,
        provider_resolver: ProviderSelectionResolver,
        resolve_certificate: Callable[[ExecutionScope, str], EphemeralCertificateMaterial],
        validate_signed_event: Callable[[bytes], None],
        approve_cancellation: Callable[[NationalNfseCancellationIntent], None],
        validate_official_event: Callable[[bytes], None],
        exchange: Callable[[str, bytes, ssl.SSLContext, float], bytes] | None = None,
        exchange_get: Callable[[str, ssl.SSLContext, float], bytes | None] | None = None,
        timeout_seconds: float = 15,
        production_authority: ProductionExecutionAuthority | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        if (
            not callable(getattr(provider_resolver, "resolve_provider_id", None))
            or not callable(resolve_certificate)
            or not callable(validate_signed_event)
            or not callable(approve_cancellation)
            or not callable(validate_official_event)
            or not 0 < timeout_seconds <= 30
        ):
            raise NationalNfseEventError("Incomplete national cancellation authority")
        self._resolver = provider_resolver
        self._certificate = resolve_certificate
        self._validate = validate_signed_event
        self._approve = approve_cancellation
        self._validate_response = validate_official_event
        self._exchange = exchange or _exchange
        self._exchange_get = exchange_get or _exchange_event_get
        self._timeout = timeout_seconds
        self._production_authority = production_authority
        self._environ = environ

    def _event_url(
        self, intent: NationalNfseCancellationIntent, operation: ProviderOperation,
    ) -> str:
        """Environment endpoint; production needs kill switch + exact human grant."""
        try:
            profile = resolve_national_environment(
                intent.scope.environment, env=self._environ,
            )
            if profile.environment is FiscalEnvironment.PRODUCTION:
                require_national_production_grant(
                    self._production_authority,
                    tenant_id=intent.scope.tenant_id, unit_id=intent.scope.unit_id,
                    jurisdiction=intent.issuer_jurisdiction, operation=operation,
                )
        except NationalNfseEventError:
            raise
        except FiscalValidationError as exc:
            raise NationalNfseEventError(str(exc)) from None
        return profile.nfse_url

    def query_cancellation(
        self, intent: NationalNfseCancellationIntent,
    ) -> NationalNfseCancellationReceipt | None:
        """Recover an uncertain event solely through official GET; never POST again."""
        if not isinstance(intent, NationalNfseCancellationIntent):
            raise NationalNfseEventError("Canonical national cancellation intent required")
        provider = self._resolver.resolve_provider_id(
            scope=intent.scope,
            document_kind=FiscalDocumentKind.NFSE,
            jurisdiction=intent.issuer_jurisdiction,
            operation="query",
        )
        if provider != NACIONAL_HOMOLOGATION_PROVIDER_ID:
            raise NationalNfseEventError("National event query provider binding mismatch")
        url = self._event_url(intent, ProviderOperation.QUERY)
        if self._exchange_get is _LIVE_EVENT_GET:
            _require_live_event_trust()
        self._approve(intent)
        self._validate(intent.signed_event_xml)
        material = self._certificate(intent.scope, intent.issuer.value)
        validate_a1_for_issuer(
            material.pkcs12_bytes, material.password,
            issuer_cnpj=intent.issuer, at=datetime.now(UTC),
        )
        tls = build_fiscal_tls_context(material)
        response = (
            _exchange_event_get(intent.invoice_reference, tls, self._timeout, url=url)
            if self._exchange_get is _LIVE_EVENT_GET
            else self._exchange_get(intent.invoice_reference, tls, self._timeout)
        )
        if response is None:
            return None
        xml = _validated_response(response, intent)
        if self._exchange_get is _LIVE_EVENT_GET:
            validate_national_event_xml(
                xml, kind="response", environment=intent.scope.environment,
            )
        self._validate_response(xml)
        return NationalNfseCancellationReceipt(
            invoice_reference=intent.invoice_reference,
            event_xml=xml,
        )

    def cancel(
        self, intent: NationalNfseCancellationIntent,
    ) -> NationalNfseCancellationReceipt:
        if not isinstance(intent, NationalNfseCancellationIntent):
            raise NationalNfseEventError("Canonical national cancellation intent required")
        provider = self._resolver.resolve_provider_id(
            scope=intent.scope,
            document_kind=FiscalDocumentKind.NFSE,
            jurisdiction=intent.issuer_jurisdiction,
            operation="cancel",
        )
        if provider != NACIONAL_HOMOLOGATION_PROVIDER_ID:
            raise NationalNfseEventError("National cancellation provider binding mismatch")
        # Production cancellation is a real fiscal effect: kill switch plus an
        # explicit "cancel" grant for this exact cell, checked before A1/HTTP.
        url = self._event_url(intent, ProviderOperation.CANCEL)
        if self._exchange is _LIVE_EVENT_POST:
            _require_live_event_trust()
        self._approve(intent)
        # Must verify official XSD AND XMLDSig against issuer and signed bytes.
        self._validate(intent.signed_event_xml)
        material = self._certificate(intent.scope, intent.issuer.value)
        validate_a1_for_issuer(
            material.pkcs12_bytes, material.password, issuer_cnpj=intent.issuer,
            at=datetime.now(UTC),
        )
        payload = json.dumps(
            {
                "pedidoRegistroEventoXmlGZipB64": base64.b64encode(
                    gzip.compress(intent.signed_event_xml, mtime=0)
                ).decode("ascii"),
            }, separators=(",", ":"),
        ).encode("ascii")
        tls = build_fiscal_tls_context(material)
        reply = (
            _exchange(intent.invoice_reference, payload, tls, self._timeout, url=url)
            if self._exchange is _LIVE_EVENT_POST
            else self._exchange(intent.invoice_reference, payload, tls, self._timeout)
        )
        event_xml = _validated_response(reply, intent)
        if self._exchange is _LIVE_EVENT_POST:
            validate_national_event_xml(
                event_xml, kind="response", environment=intent.scope.environment,
            )
        # A structurally correlated XML is not proof it was signed by SEFIN.
        # Require separately pinned official event schema and signature checks.
        self._validate_response(event_xml)
        return NationalNfseCancellationReceipt(
            invoice_reference=intent.invoice_reference,
            event_xml=event_xml,
        )


def validate_national_event_xml(
    xml: bytes, *, kind: str,
    environment: FiscalEnvironment = FiscalEnvironment.HOMOLOGATION,
    schema_version: str = "1.01",
) -> None:
    """Pinned national event schema and RSA-SHA256 signed-ID integrity.

    ``schema_version`` 1.02 is read-only and homologation-only: the profile
    selection refuses 1.02 in PRODUCTION before any schema is loaded, and the
    cancellation builder keeps emitting 1.01.
    """
    if kind not in ("request", "response"):
        raise NationalNfseEventError("Unsupported national fiscal event")
    _event_tp_amb(environment)
    # Match the endpoint operational date of the selected environment;
    # event/competence dates may be retroactive.
    profile = select_national_dps_profile(
        environment=environment, schema_version=schema_version,
        effective_on=datetime.now(UTC).date(),
    )
    national_event_validator(kind, profile=profile).validate_document(xml)
    root = _secure_parse(xml)
    tag = "pedRegEvento" if kind == "request" else "evento"
    info_name = "infPedReg" if kind == "request" else "infEvento"
    info = root.find(_NS_TAG + info_name)
    if root.tag != _NS_TAG + tag or info is None or not info.get("Id"):
        raise NationalNfseEventError("National fiscal event signed identity is missing")
    _verify_nfse_receipt_signature(
        root, info, info.get("Id", ""),
        allow_nested_event_signature=(kind == "response"),
    )
    if kind == "response":
        _enforce_national_event_signer(root)
        nested = info.find(_NS_TAG + "pedRegEvento")
        if nested is None:
            raise NationalNfseEventError("Official event lacks signed original request")
        nested_info = nested.find(_NS_TAG + "infPedReg")
        if nested_info is None or not nested_info.get("Id"):
            raise NationalNfseEventError("Official event original identity is invalid")
        if nested.find("{" + _DS + "}Signature") is not None:
            _verify_nfse_receipt_signature(
                nested, nested_info, nested_info.get("Id", ""),
            )


def build_signed_national_cancellation(
    *, request: NfseAuthorizationRequest, key: str,
    reason_code: str, reason_description: str,
    approval_reference: str, occurred_at: datetime,
    material: EphemeralCertificateMaterial,
) -> NationalNfseCancellationIntent:
    """Generate the national 101101 event from a reviewed, durably authorized invoice."""
    if not isinstance(request, NfseAuthorizationRequest):
        raise NationalNfseEventError("Canonical NFS-e request required")
    document = request.document
    _key(key)
    if (
        document.scope.environment not in _EVENT_ENVIRONMENTS
        or not document.scope.host_namespace
        or document.issuer.address.jurisdiction.municipality_ibge_code is None
        # The national access key starts with the issuer's IBGE UF code.
        or not key.startswith(document.issuer.address.jurisdiction.municipality_ibge_code[:2])
        or reason_code not in ("1", "2", "9")
        or not isinstance(reason_description, str)
        or not 15 <= len(reason_description.strip()) <= 255
        or any(ord(char) < 32 for char in reason_description)
        or not isinstance(occurred_at, datetime) or occurred_at.tzinfo is None
        or not isinstance(approval_reference, str)
        or not 8 <= len(approval_reference.strip()) <= 128
        or not approval_reference.isascii()
    ):
        raise NationalNfseEventError("National cancellation requires approved fiscal facts")
    validate_a1_for_issuer(
        material.pkcs12_bytes, material.password,
        issuer_cnpj=document.issuer.cnpj, at=datetime.now(UTC),
    )
    private, certificate, _ = pkcs12.load_key_and_certificates(
        material.pkcs12_bytes, material.password,
    )
    if not isinstance(private, rsa.RSAPrivateKey) or certificate is None:
        raise NationalNfseEventError("National event requires valid A1 RSA identity")
    root = etree.Element(_NS_TAG + "pedRegEvento", nsmap={None: _NS})  # type: ignore[dict-item]
    root.set("versao", "1.01")
    info = etree.SubElement(root, _NS_TAG + "infPedReg")
    info.set("Id", "PRE" + key + _CANCEL_TYPE)
    etree.SubElement(info, _NS_TAG + "tpAmb").text = _event_tp_amb(document.scope.environment)
    etree.SubElement(info, _NS_TAG + "verAplic").text = "nfcore-event-v1"
    etree.SubElement(info, _NS_TAG + "dhEvento").text = occurred_at.astimezone(
        ZoneInfo("America/Sao_Paulo")
    ).isoformat(timespec="seconds")
    etree.SubElement(info, _NS_TAG + "CNPJAutor").text = document.issuer.cnpj.value
    etree.SubElement(info, _NS_TAG + "chNFSe").text = key
    cancel = etree.SubElement(info, _NS_TAG + "e101101")
    etree.SubElement(cancel, _NS_TAG + "xDesc").text = "Cancelamento de NFS-e"
    etree.SubElement(cancel, _NS_TAG + "cMotivo").text = reason_code
    etree.SubElement(cancel, _NS_TAG + "xMotivo").text = reason_description.strip()
    append_nfse_signature(root, info, private, certificate, legacy_abrasf=False)
    signed = etree.tostring(root, encoding="utf-8", xml_declaration=True)
    validate_national_event_xml(
        signed, kind="request", environment=document.scope.environment,
    )
    return NationalNfseCancellationIntent(
        scope=document.scope, issuer=document.issuer.cnpj,
        issuer_jurisdiction=document.issuer.address.jurisdiction,
        invoice_reference=key, human_approval_reference=approval_reference,
        signed_event_xml=signed,
    )
