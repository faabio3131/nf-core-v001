"""Offline Omie authorized NF-e import planning and observation; no write transport.

ListarNFe does not return a digest of the stored XML. A matching listing is
not an atomic publish-once contract and cannot satisfy ERP-06 mirror delivery.
Never turn a lost acknowledgement into an automatic re-import.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime

from lxml import etree

from kordena_fiscal.archive import FiscalArchiveKind
from kordena_fiscal.connectors.omie_v1_api import decode_omie_object, product_id
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.integrations.erp_contract import canonical_erp_json
from kordena_fiscal.integrations.erp_mirror import ErpMirrorService
from kordena_fiscal.integrations.omie_v1 import OMIE_KEY, OMIE_SANDBOX_SHA256, OmieReviewRequired
from kordena_fiscal.xml.access_key import NfeAccessKey

OMIE_NFE_URL = "https://app.omie.com.br/api/v1/produtos/nfe/"
OMIE_MIRROR_OPERATION = "mirror-nfe-sandbox"
_NS = "{http://www.portalfiscal.inf.br/nfe}"
_DS = "{http://www.w3.org/2000/09/xmldsig#}"
_XML_LIMIT = 1_000_000
_ESCAPE = str.maketrans({
    "&": "&amp;", ">": "&gt;", "<": "&lt;", '"': "&quot;", "'": "&apos;", "|": "&#124;",
})


@dataclass(frozen=True, slots=True, repr=False)
class OmieFiscalReturnPlan:
    access_key: str
    application_id: str
    archive_sha256: str
    projection_sha256: str
    emission_date: str
    import_parameters: bytes

    def listing_parameters(self) -> bytes:
        return canonical_erp_json({
            "cChaveNFe": self.access_key, "nPagina": 1, "nRegPorPagina": 2,
        })


@dataclass(frozen=True, slots=True)
class OmieImportObservation:
    """Provider metadata only. No content digest or certified delivery status."""

    import_id: int
    invoice_id: int


class OmieFiscalReturnPlanner:
    """Use the existing approved archive/grant; never accept XML from a caller."""

    def __init__(self, mirror: ErpMirrorService) -> None:
        self._mirror = mirror

    def prepare(
        self, scope: ExecutionScope, installation_id: str, document_id: str,
    ) -> OmieFiscalReturnPlan:
        resolved, grant, projection, archive = self._mirror.approved_projection(
            scope, installation_id, OMIE_MIRROR_OPERATION, document_id,
        )
        binding = resolved.selection.binding
        facts = projection.payload()["record"]["facts"]
        if (
            resolved.descriptor.key != OMIE_KEY
            or resolved.descriptor.manifest_sha256 != OMIE_SANDBOX_SHA256
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
            or archive.kind is not FiscalArchiveKind.AUTHORIZED_XML
            or archive.media_type not in {"application/xml", "text/xml"}
            or facts.get("document_kind") != "nfe" or facts.get("status") != "authorized"
            or not 0 < len(archive.content) <= _XML_LIMIT
        ):
            raise OmieReviewRequired("Omie return requires approved authorized NF-e XML")
        try:
            key = NfeAccessKey(facts["access_key"])
            if (
                not re.fullmatch(r"[0-9]{44}", key.value) or key.model.value != 55
                or key.issuer_identifier != binding.external_company_id
            ):
                raise OmieReviewRequired("Omie return issuer/model differs")
            text = archive.content.decode("utf-8")
            if "\\" in text:
                raise OmieReviewRequired("Omie XML escaping requires manual review")
            root = etree.fromstring(
                archive.content,
                parser=etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False),
            )
            invoice = root.find(f"{_NS}NFe/{_NS}infNFe")
            protocol = root.find(f"{_NS}protNFe/{_NS}infProt")
            if (
                root.tag != f"{_NS}nfeProc"
                or bool(getattr(root.getroottree().docinfo, "doctype", ""))
                or len(root.findall(f".//{_NS}infNFe")) != 1
                or len(root.findall(f".//{_NS}infProt")) != 1
                or invoice is None or protocol is None
                or root.find(f"{_NS}NFe/{_DS}Signature") is None
                or invoice.get("Id") != "NFe" + key.value
                or invoice.findtext(f"{_NS}emit/{_NS}CNPJ") != key.issuer_identifier
                or invoice.findtext(f"{_NS}ide/{_NS}mod") != "55"
                or invoice.findtext(f"{_NS}ide/{_NS}tpNF") != "1"
                or invoice.findtext(f"{_NS}ide/{_NS}tpAmb") != "2"
                or protocol.findtext(f"{_NS}tpAmb") != "2"
                or protocol.findtext(f"{_NS}chNFe") != key.value
                or protocol.findtext(f"{_NS}cStat") not in {"100", "150"}
                or protocol.findtext(f"{_NS}nProt") != facts.get("protocol_reference")
                or not re.fullmatch(r"[0-9]{15}", facts.get("protocol_reference", ""))
            ):
                raise OmieReviewRequired("Omie return XML authorization identity differs")
            issued = datetime.fromisoformat(invoice.findtext(f"{_NS}ide/{_NS}dhEmi") or "")
            if issued.tzinfo is None or issued.utcoffset() is None:
                raise OmieReviewRequired("Omie issue date invalid")
            if key.value[2:6] != issued.strftime("%y%m"):
                raise OmieReviewRequired("Omie issue month differs from access key")
        except OmieReviewRequired:
            raise
        except (ValueError, TypeError, KeyError, FiscalValidationError, etree.XMLSyntaxError):
            raise OmieReviewRequired("Omie return XML requires review") from None
        # MD5 is the provider wire checksum only; canonical integrity is SHA-256.
        escaped = text.translate(_ESCAPE)
        application_id = "nfcore-" + hashlib.sha256(canonical_erp_json(
            list(binding.identity_material),
        )).hexdigest()
        params = canonical_erp_json({
            "cAppNome": "NFCore", "cAppVersao": "1.0", "cAppId": application_id,
            "cChaveNFe": key.value, "cXmlNFe": escaped,
            "cMd5NFe": hashlib.md5(escaped.encode("utf-8"), usedforsecurity=False).hexdigest(),
            "cOperacao": "11", "cOrigem": "API",
            "lNaoMovEstoque": True, "lNaoGerarTitulo": True,
            "lNaoIncluirCliente": True, "lNaoIncluirProduto": True,
        })
        if self._mirror.current(
            scope, installation_id, OMIE_MIRROR_OPERATION, document_id,
        ) != (resolved, grant):
            raise OmieReviewRequired("Omie return approval changed during planning")
        return OmieFiscalReturnPlan(
            key.value, application_id, archive.content_sha256,
            hashlib.sha256(projection.canonical_bytes).hexdigest(),
            issued.strftime("%d/%m/%Y"), params,
        )


def observe_omie_import(
    plan: OmieFiscalReturnPlan, raw: bytes,
) -> OmieImportObservation | None:
    """Only a unique matching, non-deleted successful import is observable.

    None means no matching listed record, not permission to issue a write.
    A matching record does not establish exact XML equivalence.
    """
    value = decode_omie_object(raw)
    rows = value.get("listagemNfe")
    if (
        not isinstance(rows, list)
        or any(type(value.get(k)) is not int for k in (
            "nPagina", "nRegistros", "nTotPaginas", "nTotRegistros",
        ))
        or value["nPagina"] != 1 or value["nRegistros"] != len(rows)
        or value["nTotRegistros"] != len(rows)
    ):
        raise OmieReviewRequired("Omie import listing metadata differs")
    if not rows and value["nTotPaginas"] in {0, 1}:
        return None
    if len(rows) != 1 or value["nTotPaginas"] != 1 or not isinstance(rows[0], dict):
        raise OmieReviewRequired("Omie import identity ambiguous")
    row = rows[0]
    if (
        row.get("cChaveNFe") != plan.access_key or row.get("cAppId") != plan.application_id
        or row.get("cExcluido") != "N" or row.get("cStatus") != "4"
        or row.get("cOperacao") != "11" or row.get("cOrigem") != "API"
        or row.get("dDataEmissao") != plan.emission_date
    ):
        raise OmieReviewRequired("Omie import requires reconciliation")
    return OmieImportObservation(
        product_id(row.get("nIdImportacao")), product_id(row.get("nIdNFe")),
    )
