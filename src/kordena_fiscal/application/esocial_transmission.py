"""R1-FOLHA-026/039: eSocial transmission interface (mTLS with the employer's A1).

Real transmission is gated: nothing leaves the process unless every gate holds.

1. ``NFCORE_ESOCIAL_TRANSMISSION`` is exactly ``homologation`` (there is no
   production value: production needs its own reviewed release);
2. the execution scope is HOMOLOGATION and carries a host namespace;
3. the endpoint comes from configuration (``NFCORE_ESOCIAL_HOMOLOGATION_ENDPOINT``),
   is HTTPS and belongs to ``esocial.gov.br``; NFCore never defaults or guesses it;
4. the batch layout (namespace and the official ``envioLoteEventos`` XSD) is
   pinned by SHA-256 in configuration and every batch validates against it. The
   XSD package pinned for the events does not contain it, so this gate stays
   closed until the operator pins the official file (external pending);
5. every event in the batch is already signed and verified by
   ``signing.esocial_xmldsig`` with the same A1 the TLS session uses.

The transport is injected; tests use a fake one. The response is kept as bytes
with its digest and the status ``submitted_unverified``: reading the protocol
and the receipts needs the official return schema, pinned the same way.
"""

from __future__ import annotations

import hashlib
import os
import ssl
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, cast
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, Request, build_opener

from lxml import etree

from kordena_fiscal.application.payroll import Conflict
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment
from kordena_fiscal.gateway.fiscal_tls import RejectFiscalRedirects, build_fiscal_tls_context
from kordena_fiscal.vault import EphemeralCertificateMaterial

FLAG = "NFCORE_ESOCIAL_TRANSMISSION"
ENDPOINT = "NFCORE_ESOCIAL_HOMOLOGATION_ENDPOINT"
MAX_BATCH = 50
Transport = Callable[[bytes, ssl.SSLContext, str, float], bytes]


class TransmissionDisabled(Conflict):
    """A transmission gate is closed; nothing was sent."""


@dataclass(frozen=True)
class BatchLayout:
    """Official batch envelope, pinned by the operator from the eSocial manual."""

    namespace: str
    xsd: bytes
    sha256: str

    def schema(self) -> etree.XMLSchema:
        if hashlib.sha256(self.xsd).hexdigest() != self.sha256:
            raise TransmissionDisabled("ESOCIAL_BATCH_SCHEMA_DIGEST")
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        return etree.XMLSchema(etree.fromstring(self.xsd, parser))


@dataclass(frozen=True)
class TransmissionConfig:
    endpoint: str
    layout: BatchLayout
    timeout: float = 30.0


def configured(
    scope: ExecutionScope,
    layout: BatchLayout | None,
    environ: Mapping[str, str] | None = None,
) -> TransmissionConfig:
    """Open the gates or raise ``TransmissionDisabled`` naming the closed one."""
    env = os.environ if environ is None else environ
    if env.get(FLAG) != "homologation":
        raise TransmissionDisabled("ESOCIAL_TRANSMISSION_DISABLED")
    if scope.environment is not FiscalEnvironment.HOMOLOGATION or not scope.host_namespace:
        raise TransmissionDisabled("ESOCIAL_TRANSMISSION_HOMOLOGATION_ONLY")
    endpoint = env.get(ENDPOINT, "")
    parts = urlsplit(endpoint)
    host = parts.hostname or ""
    if (
        parts.scheme != "https"
        or not (host == "esocial.gov.br" or host.endswith(".esocial.gov.br"))
        or parts.username
        or parts.password
    ):
        raise TransmissionDisabled("ESOCIAL_ENDPOINT_NOT_CONFIGURED")
    if layout is None:
        raise TransmissionDisabled("ESOCIAL_BATCH_SCHEMA_NOT_PINNED")
    return TransmissionConfig(endpoint=endpoint, layout=layout)


def https_transport(payload: bytes, context: ssl.SSLContext, url: str, timeout: float) -> bytes:
    """POST over mTLS; redirects are refused so the A1 never follows them."""
    opener = build_opener(HTTPSHandler(context=context), RejectFiscalRedirects())
    request = Request(
        url, data=payload, method="POST", headers={"Content-Type": "text/xml; charset=utf-8"}
    )
    with opener.open(request, timeout=timeout) as response:
        body: bytes = response.read(4 * 1024 * 1024 + 1)
    if len(body) > 4 * 1024 * 1024:
        raise TransmissionDisabled("ESOCIAL_RESPONSE_TOO_LARGE")
    return body


@dataclass
class TransmissionReceipt:
    status: str
    batch_sha256: str
    response_sha256: str
    events: tuple[str, ...]
    response: bytes = field(repr=False)


def build_batch(
    layout: BatchLayout, employer: tuple[str, str], signed: Sequence[bytes], group: str
) -> bytes:
    """Wrap signed events in the pinned envelope and validate it.

    The element names follow the eSocial developer manual: ``eSocial/envioLoteEventos``
    with ``ideEmpregador``, ``ideTransmissor`` and ``eventos/evento[@Id]``; the
    pinned XSD is the authority and a mismatch fails closed.
    """
    if not 1 <= len(signed) <= MAX_BATCH or group not in ("1", "2", "3"):
        raise TransmissionDisabled("ESOCIAL_BATCH_SIZE")
    ns = layout.namespace
    root = etree.Element(f"{{{ns}}}eSocial", nsmap=cast(Any, {None: ns}))
    batch = etree.SubElement(root, f"{{{ns}}}envioLoteEventos", grupo=group)
    for tag in ("ideEmpregador", "ideTransmissor"):
        ide = etree.SubElement(batch, f"{{{ns}}}{tag}")
        etree.SubElement(ide, f"{{{ns}}}tpInsc").text = employer[0]
        etree.SubElement(ide, f"{{{ns}}}nrInsc").text = employer[1]
    events = etree.SubElement(batch, f"{{{ns}}}eventos")
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    for item in signed:
        document = etree.fromstring(item, parser)
        event = document[0]
        identifier = event.get("Id")
        if not identifier or document.find("{http://www.w3.org/2000/09/xmldsig#}Signature") is None:
            raise TransmissionDisabled("ESOCIAL_EVENT_NOT_SIGNED")
        holder = etree.SubElement(events, f"{{{ns}}}evento", Id=identifier)
        holder.append(document)
    payload = etree.tostring(root, encoding="utf-8", xml_declaration=True)
    if not layout.schema().validate(etree.fromstring(payload, parser)):
        raise TransmissionDisabled("ESOCIAL_BATCH_SCHEMA_INVALID")
    return payload


class EsocialHomologationGateway:
    """Sends one signed batch to the configured homologation endpoint."""

    def __init__(
        self,
        config: TransmissionConfig,
        material: Callable[[], EphemeralCertificateMaterial],
        *,
        transport: Transport = https_transport,
        tls: Callable[[EphemeralCertificateMaterial], ssl.SSLContext] = build_fiscal_tls_context,
    ) -> None:
        self._config = config
        self._material = material
        self._transport = transport
        self._tls = tls

    def send(
        self,
        employer: tuple[str, str],
        signed: Sequence[bytes],
        *,
        group: str,
        verify: Callable[[bytes], Any],
    ) -> TransmissionReceipt:
        """``verify`` re-checks each signature and XSD before anything is sent."""
        for item in signed:
            verify(item)
        payload = build_batch(self._config.layout, employer, signed, group)
        context = self._tls(self._material())
        response = self._transport(payload, context, self._config.endpoint, self._config.timeout)
        ids = tuple(etree.fromstring(item)[0].get("Id") or "" for item in signed)
        return TransmissionReceipt(
            status="submitted_unverified",
            batch_sha256=hashlib.sha256(payload).hexdigest(),
            response_sha256=hashlib.sha256(response).hexdigest(),
            events=ids,
            response=response,
        )
