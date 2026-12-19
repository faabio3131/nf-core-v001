"""Bound archive and lifecycle evidence shared by RTC review use cases."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from lxml import etree

from kordena_fiscal.archive.records import FiscalArchiveKind, FiscalArchiveVerifier
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.lifecycle.state_machine import FiscalDocumentState
from kordena_fiscal.persistence.ports import FiscalUnitOfWork
from kordena_fiscal.xml.access_key import NfeAccessKey

_NS = "{http://www.portalfiscal.inf.br/nfe}"


def nfe_child(node: etree._Element, tag: str) -> etree._Element:
    matches = node.findall(_NS + tag)
    if len(matches) != 1:
        raise FiscalValidationError("elemento obrigatório ausente ou ambíguo na NF-e arquivada")
    return matches[0]


def nfe_text(node: etree._Element, tag: str) -> str:
    value = nfe_child(node, tag).text
    if value is None or not value.strip():
        raise FiscalValidationError("valor não comprovado na NF-e arquivada")
    return value.strip()


@dataclass(frozen=True, slots=True)
class ArchivedReviewItem:
    node: etree._Element
    document_sha256: str
    on: date
    issuer: Cnpj
    access_key: NfeAccessKey
    direction: str
    invoice_info: etree._Element


def load_archived_review_item(
    uow: FiscalUnitOfWork,
    scope: ExecutionScope,
    competence: date,
    document_id: str,
    item_number: int,
) -> ArchivedReviewItem:
    """Resolve exact authenticated NF-e 55 evidence without accepting buyer-supplied XML."""
    if (
        not document_id or len(document_id) > 128 or document_id != document_id.strip()
        or any(ord(char) < 32 or ord(char) == 127 for char in document_id)
        or type(item_number) is not int or not 1 <= item_number <= 990
    ):
        raise FiscalValidationError("seleção de documento ou item inválida")
    if scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise FiscalValidationError("revisão de crédito presumido disponível em homologação")
    uow.lifecycle.assert_scope(document_id, scope)
    state = uow.lifecycle.get(document_id)
    if state is None or state.state is not FiscalDocumentState.AUTHORIZED:
        raise FiscalValidationError("documento sem autorização vigente no escopo")
    entries = [
        entry for entry in uow.archive.list_for_document(scope, document_id)
        if entry.kind is FiscalArchiveKind.AUTHORIZED_XML
    ]
    if (
        len(entries) != 1
        or entries[0].scope.identity_partition_key != scope.identity_partition_key
        or entries[0].document_reference != document_id
        or entries[0].media_type not in {"application/xml", "text/xml"}
        or not 0 < len(entries[0].content) <= 2_097_152
    ):
        raise FiscalValidationError("NF-e autorizada sem evidência única no arquivo fiscal")
    archive = entries[0]
    FiscalArchiveVerifier().verify_entry(archive)
    parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
    xml = etree.fromstring(archive.content, parser)
    if getattr(xml.getroottree().docinfo, "doctype", "") or xml.tag != _NS + "nfeProc":
        raise FiscalValidationError("formato de evidência não suportado")
    info = nfe_child(nfe_child(xml, "NFe"), "infNFe")
    ide = nfe_child(info, "ide")
    protocol = nfe_child(nfe_child(xml, "protNFe"), "infProt")
    key = NfeAccessKey(nfe_text(protocol, "chNFe"))
    emitted_by = Cnpj(nfe_text(nfe_child(info, "emit"), "CNPJ"))
    if (
        info.get("Id") != "NFe" + key.value
        or key.issuer_identifier != emitted_by.value
        or nfe_text(ide, "mod") != str(key.model.value)
        or key.model.value != 55
        or nfe_text(ide, "finNFe") != "1"
        or nfe_text(ide, "tpAmb") != "2"
        or nfe_text(protocol, "tpAmb") != "2"
        or nfe_text(protocol, "cStat") not in {"100", "150"}
    ):
        raise FiscalValidationError("evidência não corresponde à NF-e 55 normal de homologação")
    protocol_number = nfe_text(protocol, "nProt")
    if (
        len(protocol_number) != 15 or not protocol_number.isascii()
        or not protocol_number.isdecimal() or int(protocol_number) == 0
    ):
        raise FiscalValidationError("protocolo de homologação inválido")
    issued = datetime.fromisoformat(nfe_text(ide, "dhEmi"))
    operation = issued.date()
    if (
        issued.utcoffset() is None
        or key.value[2:6] != issued.strftime("%y%m")
        or operation.replace(day=1) != competence
    ):
        raise FiscalValidationError("competência não corresponde à NF-e arquivada")
    matches = [
        item for item in info.findall(_NS + "det")
        if (item.get("nItem") or "").isdigit()
        and (item.get("nItem") or "").lstrip("0") == str(item_number)
    ]
    if len(matches) != 1:
        raise FiscalValidationError("item ausente ou ambíguo na operação comprovada")
    nfe_child(matches[0], "prod")
    return ArchivedReviewItem(
        node=matches[0], document_sha256=archive.content_sha256,
        on=operation, issuer=emitted_by, access_key=key,
        direction=nfe_text(ide, "tpNF"), invoice_info=info,
    )
