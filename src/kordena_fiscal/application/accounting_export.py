"""ERP-16: accountant-reviewed, scoped file release. No posting or network client."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from kordena_fiscal.application.accounting_dossier import AccountingDossierService
from kordena_fiscal.application.accounting_review import ReviewTarget, project_review
from kordena_fiscal.application.annual_regime_comparison import PERIOD
from kordena_fiscal.archive.accounting_dossier import digest
from kordena_fiscal.cognitive.accounting_review_api import _current_subject
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment
from kordena_fiscal.integrations.accounting_export import (
    SCHEMA,
    Entry,
    ExportError,
    Layout,
    prepare,
    reconcile,
)
from kordena_fiscal.integrations.erp_contract import ErpInstallationBinding


@dataclass(frozen=True, slots=True)
class Model:
    """Trusted installation mapping, pinned by the server, not submitted with a batch."""

    profile: Layout
    pinned_layout: str
    example_period: date
    example_entries: tuple[Entry, ...]
    example_file: bytes
    nli: bytes = b""
    branch: str = "1"

    def verify(self) -> None:
        if (
            self.profile.fingerprint() != self.pinned_layout
            or digest(self.example_file) != self.profile.model_sha256
            or (digest(self.nli) if self.nli else "") != self.profile.nli_sha256
        ):
            raise ExportError("Changed layout, model or NLI")
        reconcile(self.profile, self.example_entries, self.example_period, self.example_file)


@dataclass(frozen=True, slots=True)
class MappingAuthority:
    # Resolve current server binding on every use, including before release.
    active: Callable[[ExecutionScope, str], ErpInstallationBinding | None]
    profiles: tuple[tuple[ErpInstallationBinding, Model], ...]

    def resolve(self, scope: ExecutionScope, issuer: str, installation: str) -> Model | None:
        current = self.active(scope, installation)
        if (
            current is None
            or current.scope.identity_material != scope.identity_material
            or current.installation_id != installation
            or current.external_company_id != issuer
            or scope.environment is not FiscalEnvironment.HOMOLOGATION
        ):
            return None
        matches = [
            model
            for binding, model in self.profiles
            if binding.scope.identity_material == scope.identity_material
            and binding.source_claims() == current.source_claims()
            and model.profile.product == current.product
            and model.profile.release == current.product_version
            and model.branch == current.external_branch_id
            and model.profile.company == current.external_account_id
        ]
        return matches[0] if len(matches) == 1 else None


@dataclass(frozen=True, slots=True)
class DossierReference:
    finding_id: str
    source_version: int
    source_digest: str
    archive_sha256: str


@dataclass(frozen=True, slots=True)
class Batch:
    installation: str
    period: date
    entries: tuple[Entry, ...]
    dossier: DossierReference | None = None


@dataclass(frozen=True, slots=True)
class Result:
    manifest: bytes
    approval_digest: str
    filename: str | None = None
    content: bytes | None = None


class AccountingExport:
    def __init__(self, dossiers: AccountingDossierService, mappings: MappingAuthority):
        self.dossiers = dossiers
        self.mappings = mappings

    def review(
        self,
        token: str,
        csrf: str,
        unit_id: str,
        batch: Batch,
        *,
        approve_digest: str | None = None,
        returned_file: bytes | None = None,
    ) -> Result:
        """Preview first. Explicit digest approves. Reconcile only a prior approved batch."""
        period = batch.period
        if type(period) is not date or period.day != 1 or not batch.installation.strip():
            raise ExportError("Invalid request")
        with self.dossiers._scoped(token, csrf, unit_id, period) as state:
            store, issuer, context, human, now = state
            scope = ExecutionScope(
                human.tenant_id,
                unit_id,
                FiscalEnvironment.HOMOLOGATION,
                "erp16-export",
                "fm-nfcore",
            )
            model = self.mappings.resolve(scope, issuer.value, batch.installation)
            if model is None or tuple(scope.identity_material) != tuple(store.scope_identity):
                raise ExportError("No approved mapping for this installation")
            model.verify()
            evidence: dict[str, object] = dict(
                scope=list(store.scope_identity),
                issuer=issuer.value,
                actor=human.account.account_id,
                installation=batch.installation,
                branch=model.branch,
            )
            if batch.dossier is not None:
                ref = batch.dossier
                if type(ref.source_version) is not int or ref.source_version < 1:
                    raise ExportError("Invalid source version")
                archive = self.dossiers._export_locked(
                    store,
                    issuer,
                    context,
                    human,
                    now,
                    period,
                    ref.finding_id,
                    ref.source_version,
                    ref.source_digest,
                    existing_only=True,
                )
                if digest(archive) != ref.archive_sha256:
                    raise ExportError("Dossier changed")
                evidence.update(
                    t20=ref.archive_sha256,
                    finding=ref.finding_id,
                    t17=ref.source_digest,
                    source_version=ref.source_version,
                )
            else:
                if period.year != PERIOD.year:
                    raise ExportError("No annual evidence for this year")
                target = ReviewTarget(kind="annual_comparison")
                owner, subject = _current_subject(store, self.dossiers.db, scope, PERIOD, target)
                review = project_review(store, issuer, PERIOD, target, subject)
                if owner != issuer or review["status"] != "approved":
                    raise ExportError("Current T13 approval required")
                evidence.update(
                    t12=subject["snapshot"],
                    result=subject["result_digest"],
                    t13=review["latest"]["event_digest"],
                    subject=review["subject_digest"],
                    version=review["current_version"],
                )
            candidate = prepare(model.profile, batch.entries, period, evidence)
            if len(candidate.manifest) > 1_040_000:
                raise ExportError("Split batch before approval")
            key = "erp16-" + candidate.approval_digest
            if approve_digest is None and returned_file is None:
                return Result(candidate.manifest, candidate.approval_digest)
            if approve_digest != candidate.approval_digest:
                raise ExportError("Review changed")
            approved = store.record("fm_economy_snapshots", key)
            receipt = dict(
                schema_version=SCHEMA + "/approval", manifest=json.loads(candidate.manifest)
            )
            if approved is None:
                if returned_file is not None:
                    raise ExportError("Unapproved return")
                store.append_snapshot(
                    record_id=key,
                    version=1,
                    issuer=issuer,
                    competence=period,
                    content={**receipt, "approved_at": now.isoformat()},
                )
            elif (
                approved["version"] != 1
                or approved["issuer_cnpj"] != issuer.value
                or approved["competence"] != period.isoformat()
                or any(approved["content"].get(k) != v for k, v in receipt.items())
            ):
                raise ExportError("Receipt mismatch")
            if returned_file is not None:
                reconcile(model.profile, batch.entries, period, returned_file)
                record_id = key + "-verified"
                if store.record("fm_economy_snapshots", record_id) is None:
                    store.append_snapshot(
                        record_id=record_id,
                        version=1,
                        issuer=issuer,
                        competence=period,
                        content=dict(
                            schema_version=SCHEMA + "/reconciliation",
                            approval=candidate.approval_digest,
                            sha256=digest(returned_file),
                            checked_at=now.isoformat(),
                            posted=False,
                        ),
                    )
            if self.mappings.resolve(scope, issuer.value, batch.installation) != model:
                raise ExportError("Mapping changed")
            return Result(
                candidate.manifest,
                candidate.approval_digest,
                model.profile.filename(candidate.approval_digest),
                candidate.content,
            )
