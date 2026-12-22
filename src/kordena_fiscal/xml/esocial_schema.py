"""T28: offline eSocial schema catalogue; no signing or external transport here."""

from __future__ import annotations

import os
import posixpath
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from types import MappingProxyType
from typing import Protocol, cast
from zipfile import BadZipFile, ZipFile

from lxml import etree

from kordena_fiscal.xml.schema import (
    SchemaIntegrityError,
    SchemaResource,
    SchemaSet,
    XmlSchemaValidationError,
    XmlSchemaValidator,
    XmlValidationResult,
)

VERSION = "S-1.3-NT08-20261214"
OFFICIAL_ARCHIVE_SHA256 = "5629b7086ba2f59f482fda1aa5a7c4400e09d4456725f7f3ff5a429729f8fd8d"
SOURCE = (
    "https://www.gov.br/esocial/pt-br/documentacao-tecnica/manuais/"
    "2026-12-14_esquemas_xsd_v_s_01_03_00-2.zip"
)
EVENTS = MappingProxyType({
    "S-1000": "evtInfoEmpregador",
    "S-1010": "evtTabRubrica",
    "S-1020": "evtTabLotacao",
    "S-2200": "evtAdmissao",
    "S-2206": "evtAltContratual",
    "S-2230": "evtAfastTemp",
    "S-2299": "evtDeslig",
    "S-1200": "evtRemun",
    "S-1210": "evtPgtos",
    "S-1299": "evtFechaEvPer",
    # R1-FOLHA-020: same pinned package, no new download or fallback.
    "S-1005": "evtTabEstab",
    "S-2190": "evtAdmPrelim",
    "S-2205": "evtAltCadastral",
    "S-2300": "evtTSVInicio",
    "S-2399": "evtTSVTermino",
    "S-1298": "evtReabreEvPer",
    # R1-FOLHA-036: same pinned package.
    "S-2231": "evtCessao",
    "S-2298": "evtReintegr",
    "S-2306": "evtTSVAltContr",
    # R1-FOLHA-037: same pinned package.
    "S-2210": "evtCAT",
    "S-2220": "evtMonit",
    "S-2240": "evtExpRisco",
    # R1-FOLHA-039: same pinned package.
    "S-3000": "evtExclusao",
})
# R1-FOLHA-038: totalizers returned by eSocial. They are read and reconciled,
# never emitted, signed or transmitted by NFCore, so they stay out of EVENTS.
TOTALIZERS = MappingProxyType({
    "S-5001": "evtBasesTrab",
    "S-5002": "evtIrrfBenef",
    "S-5003": "evtBasesFGTS",
    "S-5011": "evtCS",
    "S-5013": "evtFGTS",
})
_XS = "http://www.w3.org/2001/XMLSchema"
_DS = "http://www.w3.org/2000/09/xmldsig#"
_MAX_ARCHIVE = 32 * 1024 * 1024
_MAX_XSD = 4 * 1024 * 1024


class _DocumentInfo(Protocol):
    """Runtime lxml DocInfo attribute omitted by the installed stubs."""

    @property
    def doctype(self) -> str: ...


def _parse(content: bytes, *, schema: bool = False) -> etree._Element:
    # The official XMLDSig XSD contains a historical DOCTYPE inside a comment.
    # Keep the byte-level rejection for event XML; for schemas, inspect the
    # parsed document metadata with DTD, network and entity resolution disabled.
    if not schema and b"<!DOCTYPE" in content.upper():
        raise XmlSchemaValidationError("DOCTYPE forbidden in eSocial XML")
    try:
        root = etree.fromstring(
            content,
            parser=etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True),
        )
    except etree.XMLSyntaxError:
        raise XmlSchemaValidationError("Invalid eSocial XML") from None
    if cast(_DocumentInfo, root.getroottree().docinfo).doctype:
        raise XmlSchemaValidationError("DOCTYPE forbidden in eSocial XML")
    return root


def _namespace(name: str) -> str:
    return f"http://www.esocial.gov.br/schema/evt/{name}/v_S_01_03_00"


def _resources(archive: bytes, expected_sha256: str) -> tuple[SchemaResource, ...]:
    if not archive or len(archive) > _MAX_ARCHIVE or sha256(archive).hexdigest() != expected_sha256:
        raise SchemaIntegrityError("eSocial archive missing, oversized or digest mismatch")
    resources: dict[str, SchemaResource] = {}
    total = 0
    try:
        with ZipFile(BytesIO(archive)) as package:
            if len(package.infolist()) > 512:
                raise SchemaIntegrityError("eSocial archive member limit exceeded")
            for entry in package.infolist():
                name = entry.filename
                if entry.is_dir() or not name.lower().endswith(".xsd"):
                    continue
                if (
                    name.startswith("/")
                    or "\\" in name
                    or ":" in name
                    or any(part in ("", ".", "..") for part in name.split("/"))
                    or name in resources
                    or entry.file_size > _MAX_XSD
                ):
                    raise SchemaIntegrityError("Invalid eSocial XSD archive member")
                total += entry.file_size
                if total > _MAX_ARCHIVE:
                    raise SchemaIntegrityError("eSocial XSD expansion limit exceeded")
                content = package.read(entry)
                resources[name] = SchemaResource.from_bytes(name, content)
    except (BadZipFile, OSError, RuntimeError, ValueError):
        raise SchemaIntegrityError("Invalid eSocial XSD archive") from None
    # Do not permit the shared resolver to fall back to local or remote resources.
    for resource in resources.values():
        root = _parse(resource.content, schema=True)
        if root.tag != f"{{{_XS}}}schema":
            raise SchemaIntegrityError("Invalid eSocial schema resource")
        for tag in ("include", "import", "redefine", "override"):
            for node in root.iter(f"{{{_XS}}}{tag}"):
                location = node.get("schemaLocation")
                if (
                    not location
                    or ":" in location
                    or "\\" in location
                    or location.startswith("/")
                    or posixpath.normpath(
                        posixpath.join(posixpath.dirname(resource.name), location)
                    ) not in resources
                ):
                    raise SchemaIntegrityError("Unpinned eSocial schema dependency")
    return tuple(resources.values())


def inspect_sandbox_event(
    code: str, xml: bytes, *, employer: tuple[str, str], returned: bool = False,
) -> etree._Element:
    """Inspect the trusted employer binding before any cryptographic operation."""
    names = TOTALIZERS if returned else EVENTS
    if code not in names or not xml or len(xml) > 2_097_152:
        raise XmlSchemaValidationError("Unsupported or oversized eSocial event")
    namespace = _namespace(names[code])
    root = _parse(xml)
    ns = {"e": namespace}
    events = root.findall(f"e:{names[code]}", ns)
    if root.tag != f"{{{namespace}}}eSocial" or len(events) != 1:
        raise XmlSchemaValidationError("Unexpected eSocial event root")
    event = events[0]
    children = list(root)
    if (
        children[0] is not event
        or len(children) > 2
        or (len(children) == 2 and children[1].tag != f"{{{_DS}}}Signature")
    ):
        raise XmlSchemaValidationError("Unexpected eSocial envelope")
    identifier = event.get("Id", "")
    if (
        len(identifier) != 36
        or not identifier.startswith("ID")
        or sum(node.get("Id") == identifier for node in root.iter()) != 1
    ):
        raise XmlSchemaValidationError("Invalid eSocial event identity")
    # Totalizers carry no tpAmb: they are the government's answer, not a submission.
    if not returned and [node.text for node in event.findall("e:ideEvento/e:tpAmb", ns)] != ["2"]:
        raise XmlSchemaValidationError("eSocial sandbox requires tpAmb=2")
    types = [node.text for node in event.findall("e:ideEmpregador/e:tpInsc", ns)]
    numbers = [node.text for node in event.findall("e:ideEmpregador/e:nrInsc", ns)]
    if types != [employer[0]] or numbers != [employer[1]]:
        raise XmlSchemaValidationError("eSocial employer mismatch")
    if root.getprevious() is not None or root.getnext() is not None:
        raise XmlSchemaValidationError("Unexpected nodes outside eSocial document")
    signatures = root.findall(f".//{{{_DS}}}Signature")
    if len(signatures) != len(children) - 1:
        raise XmlSchemaValidationError("Unexpected nested eSocial signature")
    return root


class EsocialSandboxSchemas:
    """Compile Master events and returned totalizers from a hash-pinned ZIP.

    The release composition owns the archive and expected digest, never the browser.
    Schema validation alone does not certify business rules, signatures or submission.
    """

    def __init__(self, archive: bytes, *, expected_sha256: str) -> None:
        resources = _resources(archive, expected_sha256)
        roots: dict[str, list[str]] = {}
        for resource in resources:
            node = _parse(resource.content, schema=True)
            namespace = node.get("targetNamespace")
            if namespace and any(
                child.get("name") == "eSocial" for child in node.findall(f"{{{_XS}}}element")
            ):
                roots.setdefault(namespace, []).append(resource.name)
        self._validators: dict[str, XmlSchemaValidator] = {}
        for code, name in (*EVENTS.items(), *TOTALIZERS.items()):
            candidates = roots.get(_namespace(name), [])
            if len(candidates) != 1:
                raise SchemaIntegrityError("Missing or ambiguous eSocial event schema")
            self._validators[code] = XmlSchemaValidator(SchemaSet(
                version=VERSION,
                root_schema=candidates[0],
                resources=resources,
                source_uri=SOURCE,
            ))

    @classmethod
    def from_official_archive(cls, archive: bytes) -> EsocialSandboxSchemas:
        """Use the reviewed public release only, not a caller-selected trust anchor."""
        return cls(archive, expected_sha256=OFFICIAL_ARCHIVE_SHA256)

    def validate(
        self, code: str, xml: bytes, *, employer: tuple[str, str],
    ) -> XmlValidationResult:
        """Validate XML for the employer resolved by the existing scoped authority."""
        validator = self._validators.get(code) if code in EVENTS else None
        if validator is None or not xml or len(xml) > 2_097_152:
            raise XmlSchemaValidationError("Unsupported or oversized eSocial event")
        inspect_sandbox_event(code, xml, employer=employer)
        try:
            return validator.validate_document(xml)
        except XmlSchemaValidationError:
            # Validation diagnostics may contain personal or payroll information.
            raise XmlSchemaValidationError("eSocial XML does not satisfy the pinned XSD") from None


    def validate_totalizer(
        self, code: str, xml: bytes, *, employer: tuple[str, str],
    ) -> XmlValidationResult:
        """R1-FOLHA-038: XSD check of a totalizer returned by eSocial.

        The government's signature is only checked for presence and shape by the
        XSD; its trust chain is an external validation and is not claimed here.
        """
        validator = self._validators.get(code) if code in TOTALIZERS else None
        if validator is None or not xml or len(xml) > 2_097_152:
            raise XmlSchemaValidationError("Unsupported or oversized eSocial totalizer")
        inspect_sandbox_event(code, xml, employer=employer, returned=True)
        try:
            return validator.validate_document(xml)
        except XmlSchemaValidationError:
            raise XmlSchemaValidationError("eSocial XML does not satisfy the pinned XSD") from None

@lru_cache(maxsize=2)
def _load_pinned_archive(path: str) -> EsocialSandboxSchemas:
    try:
        with Path(path).open("rb") as stream:
            archive = stream.read(_MAX_ARCHIVE + 1)
    except OSError:
        raise SchemaIntegrityError("Official eSocial archive unavailable") from None
    return EsocialSandboxSchemas.from_official_archive(archive)


def configured_esocial_schemas() -> EsocialSandboxSchemas:
    """Explicit opt-in; no download, no alternate archive and no fallback at runtime."""
    path = os.environ.get("NFCORE_ESOCIAL_SCHEMA_ARCHIVE")
    if not path:
        raise SchemaIntegrityError("Official eSocial archive not configured")
    return _load_pinned_archive(path)
