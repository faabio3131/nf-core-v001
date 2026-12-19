"""ERP-06 adapters over the existing scoped T15 and T13 read authorities.

No second accounting review, historical import or fiscal issuance authority.
Unsupported artifact families stay disabled until a canonical reader exists.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace
from datetime import date

from kordena_fiscal.application.accounting_review import ReviewTarget, project_review
from kordena_fiscal.application.historical_audit import (
    record_id,
    source_bundle,
)
from kordena_fiscal.cognitive.accounting_review_api import _current_subject
from kordena_fiscal.cognitive.historical_audit_api import historical_issuer_context
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.integrations.erp_contract import ValidatedErpEnvelope, canonical_erp_json
from kordena_fiscal.integrations.erp_ingress import ErpHistoryGrant
from kordena_fiscal.integrations.erp_mirror import ErpMirrorAuthority, ErpMirrorGrant
from kordena_fiscal.integrations.erp_registry import ResolvedErpConnector
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.tax.historical_audit import SCHEMA, parse_document, source_bytes

EconomyReader = Callable[[ExecutionScope], AbstractContextManager[EconomyStore]]


class CanonicalT15HistoryAuthority:
    """Match reviewed monthly sources, not an ERP's assertion of authenticity.

    The archive referenced by the ERP must already contain the exact bytes
    admitted by T15; ErpDurableIngress additionally verifies its scoped hash,
    media type and size inside the existing inbox/outbox transaction.
    """

    def __init__(
        self, uow_factory: FiscalUnitOfWorkFactory, reader: EconomyReader,
    ) -> None:
        self._uow_factory = uow_factory
        self._reader = reader

    def current(
        self, resolved: ResolvedErpConnector, validated: ValidatedErpEnvelope,
    ) -> ErpHistoryGrant | None:
        scope = resolved.selection.binding.scope
        if scope.environment is not FiscalEnvironment.HOMOLOGATION:
            return None
        if validated.record_kind not in {"fiscal_document", "historical_artifact"}:
            return None
        try:
            wire = validated.payload()
            facts = wire["record"]["facts"]
            period = date.fromisoformat(wire["competence"] + "-01")
            issuer = Cnpj(facts["issuer_cnpj"])
            if validated.record_kind == "fiscal_document":
                kind, reference = facts["document_kind"] + "_xml", facts["xml"]
            else:
                kind, reference = facts["artifact_kind"], facts["evidence"]
            if kind not in {"nfe_xml", "nfce_xml", "financial_receipt"}:
                return None
            if not re.fullmatch(r"[a-f0-9]{64}", reference["reference"]):
                return None
            current_issuer, context = historical_issuer_context(self._uow_factory, scope, period)
            if current_issuer != issuer:
                return None
            with self._reader(scope) as store:
                if store.scope_identity != scope.identity_material:
                    return None
                row = store.unique_monthly_snapshot(issuer.value, period, SCHEMA)
                if (
                    row is None or row["record_id"] != record_id(issuer, period)
                    or row["issuer_cnpj"] != issuer.value
                    or row["competence"] != period.isoformat()
                    or row["content"]["issuer_context"] != context.model_dump()
                ):
                    return None
                bundle = source_bundle(store, issuer, period, row)
                if bundle.competence != period.isoformat():
                    return None
                matches = []
                if kind == "financial_receipt":
                    ids = {payment.evidence_reference for payment in bundle.payments}
                    for artifact in bundle.artifacts:
                        if (
                            artifact.kind == "payment" and artifact.reference in ids
                            and artifact.sha256 == reference["sha256"]
                        ):
                            matches.append(source_bytes(artifact.data_b64, artifact.sha256))
                else:
                    model = 55 if kind == "nfe_xml" else 65
                    if reference["media_type"] not in {"application/xml", "text/xml"}:
                        return None
                    for document in bundle.documents:
                        if document.xml_sha256 != reference["sha256"]:
                            continue
                        raw = source_bytes(document.xml_b64, document.xml_sha256)
                        parsed = parse_document(
                            raw, issuer, period, context.uf, context.crt, context.state_ibge_code,
                        )
                        if parsed["model"] != model:
                            return None
                        if "access_key" in facts and parsed["access_key"] != facts["access_key"]:
                            return None
                        matches.append(raw)
                if len(matches) != 1 or len(matches[0]) != reference["size_bytes"]:
                    return None
            return ErpHistoryGrant(
                reference["reference"], issuer.value, kind, wire["competence"],
                reference["reference"],
            )
        except (FiscalValidationError, KeyError, TypeError, ValueError):
            return None


@dataclass(frozen=True, slots=True)
class T13MirrorReviewLink:
    """Trusted Core link between the exact result and a current T13 decision."""

    document_id: str
    result_reference: str
    competence: date
    target: ReviewTarget
    event_digest: str


def current_t13_review_proof(
    uow_factory: FiscalUnitOfWorkFactory, reader: EconomyReader,
    scope: ExecutionScope, link: T13MirrorReviewLink,
) -> bytes | None:
    """Recompute the current subject and approval through T13, then redact.

    The proof is informational only; no accountant decision is created here.
    The archived proof for the fiscal result must contain these exact bytes.
    """
    if (
        scope.environment is not FiscalEnvironment.HOMOLOGATION
        or not re.fullmatch(r"[a-f0-9]{64}", link.event_digest)
    ):
        return None
    try:
        with reader(scope) as store:
            if store.scope_identity != scope.identity_material:
                return None
            issuer, subject = _current_subject(
                store, uow_factory, scope, link.competence, link.target,
            )
            review = project_review(store, issuer, link.competence, link.target, subject)
            if (
                review["status"] != "approved" or review["latest"] is None
                or review["latest"]["event_digest"] != link.event_digest
                or review["issuance_authorized"] is not False
            ):
                return None
            return canonical_erp_json({
                "schema": "nfcore.erp-t13-review-proof/v1",
                "scope": list(scope.identity_material),
                "issuer_cnpj": issuer.value,
                "document_id": link.document_id,
                "result_reference": link.result_reference,
                "competence": link.competence.isoformat(),
                "record_id": review["record_id"],
                "version": review["current_version"],
                "subject_digest": review["subject_digest"],
                "event_digest": link.event_digest,
                "issuance_authorized": False,
            })
    except (FiscalValidationError, KeyError, TypeError, ValueError):
        return None


ReviewLinkReader = Callable[
    [ResolvedErpConnector, ErpMirrorGrant], T13MirrorReviewLink | None,
]


class CanonicalT13MirrorAuthority:
    """Decorate the existing result grant with live canonical T13 proof.

    The link is selected by trusted Core composition, never by provider JSON.
    A new/revoked/stale approval cannot silently reuse a previously queued
    projection. No network transport or fiscal mutation is introduced.
    """

    def __init__(
        self, base: ErpMirrorAuthority, links: ReviewLinkReader,
        uow_factory: FiscalUnitOfWorkFactory, reader: EconomyReader,
    ) -> None:
        self._base = base
        self._links = links
        self._uow_factory = uow_factory
        self._reader = reader

    def current(
        self, resolved: ResolvedErpConnector, document_id: str,
    ) -> ErpMirrorGrant | None:
        grant = self._base.current(resolved, document_id)
        if (
            grant is None or grant.selection != resolved.selection
            or grant.document_id != document_id
            or grant.operation_id != resolved.operation.operation_id
        ):
            return None
        if not grant.allow_review_reference:
            return grant if grant.review_proof_sha256 is None else None
        link = self._links(resolved, grant)
        if (
            not isinstance(link, T13MirrorReviewLink)
            or link.document_id != document_id or link.result_reference != grant.result_reference
        ):
            return None
        proof = current_t13_review_proof(
            self._uow_factory, self._reader, resolved.selection.binding.scope, link,
        )
        if proof is None:
            return None
        digest = hashlib.sha256(proof).hexdigest()
        if grant.review_proof_sha256 not in {None, digest}:
            return None
        return replace(grant, review_proof_sha256=digest)
