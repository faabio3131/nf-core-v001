"""Scoped eSocial preview of a reviewed T23 rubric; never a submission command."""

from __future__ import annotations

from calendar import monthrange
from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from lxml import etree
from pydantic import Field

from kordena_fiscal.application.monthly_payroll import digest, history
from kordena_fiscal.application.payroll import Conflict, Ref, Rubric
from kordena_fiscal.application.payroll_provisions import report
from kordena_fiscal.cognitive.economy_contract import ContractModel
from kordena_fiscal.domain.identifiers import Cnpj
from kordena_fiscal.domain.primitives import FiscalEnvironment
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.signing.esocial_xmldsig import sign_esocial_sandbox_xml
from kordena_fiscal.tax import rubric_incidences as incidences
from kordena_fiscal.vault.encrypted_a1 import EncryptedA1Vault
from kordena_fiscal.xml.esocial_schema import EVENTS, EsocialSandboxSchemas

_TABLE = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,8}$")]
_TWO = Annotated[str, Field(pattern=r"^[0-9]{2}$")]
_IR = Annotated[str, Field(pattern=r"^[0-9]{2,4}$")]


class RubricReview(ContractModel):
    code: Ref
    revision: Annotated[int, Field(gt=0, le=2147483646)]
    table: _TABLE
    kind: Literal[1, 2, 3, 4]
    social_security: _TWO
    income_tax: _IR
    fgts: _TWO
    review: Ref
    approved: Literal[True]


def payroll_readiness(store: Payroll) -> dict[str, object]:
    """Read the same scoped payroll history, not a second ledger or fiscal status."""
    store.lock()
    store.ensure_monthly()
    months = history(store)
    provisions = report(store)
    return {
        "catalogue": [
            {
                "code": code,
                "projection": (
                    "rubric_preview" if code == "S-1010" else
                    "reviewed_preview"
                ),
            }
            for code in EVENTS
            # S-3000 is built by ``esocial_exclusion`` from a ledger receipt; it has
            # no Portal review form yet, so it is not offered as a Portal preview.
            if code != "S-3000"
        ],
        "months": [
            {
                "competence": month,
                "revision": row["revision"],
                "payroll_digest": row["digest"],
                "provisions": provisions.get(month, {}).get("status", "missing"),
            }
            for month, row in months.items()
        ],
        "rubrics": [
            {"code": code, "revision": revision, "name": row["name"]}
            for (category, code), (revision, row) in store.latest().items()
            if category == "rubric" and row is not None
        ],
        "simulation_only": True,
        "transmission_enabled": False,
    }


def preview_node(
    parent: etree._Element, tag: str, value: str | None = None,
) -> etree._Element:
    namespace = etree.QName(parent).namespace
    if not namespace:
        raise ValueError("Missing event namespace")
    child = etree.SubElement(parent, f"{{{namespace}}}{tag}")
    child.text = value
    return child


def preview_envelope(
    code: str, issuer: Cnpj, source: str, now: datetime, period: str | None = None,
) -> tuple[etree._Element, etree._Element]:
    """Preview identity, never a reserved transmission identifier."""
    name = EVENTS[code]
    ns = f"http://www.esocial.gov.br/schema/evt/{name}/v_S_01_03_00"
    root = etree.Element(f"{{{ns}}}eSocial", nsmap={"e": ns})
    event = preview_node(root, name)
    timestamp = now.astimezone(ZoneInfo("America/Sao_Paulo")).strftime("%Y%m%d%H%M%S")
    event.set("Id", f"ID1{issuer.value}{timestamp}{int(source[:12], 16) % 100000:05d}")
    ide = preview_node(event, "ideEvento")
    if code.startswith("S-2") or code in ("S-1200", "S-1210"):
        preview_node(ide, "indRetif", "1")
    if code in ("S-1200", "S-1298", "S-1299"):
        preview_node(ide, "indApuracao", "2" if period and len(period)==4 else "1")
    if code in ("S-1200", "S-1210", "S-1298", "S-1299"):
        if not period:
            raise Conflict("ESOCIAL_PERIOD_REQUIRED")
        preview_node(ide, "perApur", period)
    for key, value in (("tpAmb", "2"), ("procEmi", "1"), ("verProc", "NFCore")):
        preview_node(ide, key, value)
    employer = preview_node(event, "ideEmpregador")
    preview_node(employer, "tpInsc", "1")
    preview_node(employer, "nrInsc", issuer.value[:8])
    return root, event


def rubric_xml(
    store: Payroll, request: RubricReview, *, issuer: Cnpj, now: datetime,
) -> tuple[bytes, str]:
    """Derive identity, validity, nature and description from the scoped T23 record.

    The remaining incidence fields are explicitly supplied by a human review.
    Only initial, month-aligned rubric previews are supported, not rectification.
    """
    if store.scope.environment is not FiscalEnvironment.HOMOLOGATION:
        raise Conflict("ESOCIAL_SANDBOX_REQUIRED")
    if not issuer.value.isascii() or not issuer.value.isdigit():
        raise Conflict("ESOCIAL_ISSUER_UNSUPPORTED")
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone required")
    store.lock()
    revision, raw = store.latest().get(("rubric", request.code), (0, None))
    if raw is None or revision != request.revision:
        raise Conflict("STALE_PAYROLL_REFERENCE")
    rubric = Rubric.model_validate(raw)
    if (
        len(rubric.code) > 30 or len(rubric.name) > 100
        or rubric.code[:7].casefold() == "esocial"
        or request.table[:7].casefold() == "esocial"
        or rubric.start.day != 1
        or (rubric.end and rubric.end.day != monthrange(rubric.end.year, rubric.end.month)[1])
    ):
        raise Conflict("ESOCIAL_RUBRIC_REVIEW_REQUIRED")
    if not incidences.check(
        rubric.nature, rubric.start, request.social_security, request.income_tax, request.fgts
    ):
        # R1-FOLHA-033/047/048: governed natures only take their official incidences.
        raise Conflict("ESOCIAL_RUBRIC_INCIDENCE")
    source = digest([
        store.scope.identity_material, issuer.value, revision, raw,
        request.model_dump(mode="json"),
    ])
    root, event = preview_envelope("S-1010", issuer, source, now)
    node = preview_node
    inclusion = node(node(event, "infoRubrica"), "inclusao")
    identity = node(inclusion, "ideRubrica")
    node(identity, "codRubr", rubric.code)
    node(identity, "ideTabRubr", request.table)
    node(identity, "iniValid", rubric.start.strftime("%Y-%m"))
    if rubric.end:
        node(identity, "fimValid", rubric.end.strftime("%Y-%m"))
    data = node(inclusion, "dadosRubrica")
    for key, value in (
        ("dscRubr", rubric.name), ("natRubr", rubric.nature), ("tpRubr", str(request.kind)),
        ("codIncCP", request.social_security), ("codIncIRRF", request.income_tax),
        ("codIncFGTS", request.fgts),
    ):
        node(data, key, value)
    return etree.tostring(root, encoding="utf-8", xml_declaration=True), source


def sign_rubric_preview(
    store: Payroll,
    request: RubricReview,
    *,
    issuer: Cnpj,
    now: datetime,
    vault: EncryptedA1Vault,
    schemas: EsocialSandboxSchemas,
) -> tuple[bytes, str]:
    unsigned, source = rubric_xml(store, request, issuer=issuer, now=now)
    # Resolve the certificate for the same authenticated employer and partition.
    # The encrypted vault validates the CNPJ, validity and signing capability.
    material = vault.resolve(scope=store.scope, issuer_cnpj=issuer.value)
    return sign_esocial_sandbox_xml(
        "S-1010", unsigned, scope=store.scope, employer=("1", issuer.value[:8]),
        material=material, schemas=schemas,
    ), source
