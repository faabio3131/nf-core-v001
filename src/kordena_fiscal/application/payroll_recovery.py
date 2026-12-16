"""T32: atomic T18 identification and T20 dossier for a reconciled T29 month."""

from datetime import date
from typing import Any

from kordena_fiscal.application.accounting_dossier import LOCAL, AccountingDossierService, _persist
from kordena_fiscal.application.credit_ledger import (
    SourceLot,
    _post_movement,
    _reconcile_verified,
    journal_id,
)
from kordena_fiscal.application.historical_audit import TABLE
from kordena_fiscal.application.monthly_payroll import history
from kordena_fiscal.application.payroll_obligations import Review, _book, process
from kordena_fiscal.application.recovery_lifecycle import _reviewed, _verified_scope
from kordena_fiscal.application.unused_credits import verify_credit_unit
from kordena_fiscal.archive.accounting_dossier import digest, json_bytes, render_package
from kordena_fiscal.domain import Cnpj, ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.persistence.economy_store import EconomyStore
from kordena_fiscal.persistence.payroll import Payroll
from kordena_fiscal.tax.credit_ledger import Amount, Command
from kordena_fiscal.tax.historical_audit import Digest, Id, IssuerContext, Strict
from kordena_fiscal.tax.payroll_recovery import Audit, evaluate

Row = dict[str, Any]


class Selection(Strict):
    finding_id: Digest
    review: Id


def _hash(value: object) -> str:
    return digest(json_bytes(value))


def historical_lot(store: EconomyStore, issuer: Cnpj, period: date, command: Command) -> SourceLot:
    row = store.record(TABLE, "payroll-recovery-" + command.finding_id, command.recovery_version)
    if (
        not row
        or row["digest"] != command.recovery_digest
        or row["issuer_cnpj"] != issuer.value
        or row["competence"] != period.isoformat()
    ):
        raise FiscalValidationError("invalid payroll recovery binding")
    basis = row["content"]
    finding = basis["finding"]
    proof = basis["facts"]["payment"]
    if (
        basis["scope"] != list(store.scope_identity)
        or basis["schema_version"] != "payroll/2026.1"
        or _hash(basis) != command.finding_id
        or finding["status"] != "potential"
        or finding["credit_recognized"] is not False
        or proof["cnpj"] != issuer.value
        or proof["competence"] != period.isoformat()
    ):
        raise FiscalValidationError("invalid payroll recovery evidence")
    return SourceLot(
        Amount(principal_cents=finding["principal_cents"], selic_cents=finding["adjustment_cents"]),
        basis["review_day"],
        "federal_undue_payment",
        proof["paid_on"],
        proof["receipt"],
        proof["proof_sha256"],
        finding["rate_memory"],
    )


def _source(pay: Payroll, issuer: Cnpj, audit: Audit, today: date, context: IssuerContext) -> Row:
    if audit.policy.cprb_review and context.regime == "simples_nacional":
        raise FiscalValidationError("unsupported substitution regime")
    pay.ensure_monthly()
    pay.lock()
    entry = _book(pay).get(audit.competence)
    if (
        not entry
        or not process(pay, Review.model_validate(entry["request"]), issuer.value, commit=False)[
            "closed"
        ]
    ):
        raise FiscalValidationError("closed current obligations required")
    month = history(pay)[audit.competence]
    kinds = {
        code: data["kind"]
        for (kind, code), (_, data) in pay.latest().items()
        if kind == "contract" and data
    }
    finding = evaluate(audit, issuer.value, month, entry, kinds, today)
    return dict(
        schema_version="payroll/2026.1",
        scope=list(pay.scope.identity_material),
        review_day=today.isoformat(),
        issuer_context=context.model_dump(),
        monthly_digest=month["digest"],
        obligations_digest=entry["digest"],
        facts=audit.model_dump(),
        finding=finding,
    )


def _archive(
    store: EconomyStore,
    issuer: Cnpj,
    period: date,
    actor: str,
    source: Row,
    command: Command,
    posted: Row,
) -> str:
    fid = command.finding_id
    basis = dict(
        scope=list(store.scope_identity),
        issuer=issuer.value,
        competence=period.isoformat(),
        actor_id=actor,
        finding_id=fid,
        origin="payroll/2026.1",
        t17=dict(record_id="payroll-recovery-" + fid, version=1, digest=fid),
        ledger=[
            dict(
                record_id=journal_id(issuer, fid),
                version=posted["version"],
                digest=posted["digest"],
            )
        ],
        cases=[],
        movement=command.movement,
        review=command.review_reference,
    )
    key = "t20-dossier-" + _hash(
        dict(
            scope=basis["scope"],
            issuer=issuer.value,
            period=period.isoformat(),
            finding_id=fid,
            actor=actor,
        )
    )
    old = store.record("fm_economy_dossiers", key)
    version = old["version"] + 1 if old else 1
    fingerprint = _hash(basis)
    finding = dict(source["finding"], finding_id=fid)
    payload = dict(
        basis=basis,
        identification=dict(
            issuer=issuer.value,
            competence=period.isoformat(),
            basis_digest=fingerprint,
            dossier_id=key,
            dossier_version=version,
        ),
        t16=source,
        t17=finding,
        legal=source["facts"]["policy"],
        ledger_summary=posted["balances"],
        cases=[],
        simulation_only=True,
        credit_recognized=False,
        opinion=dict(
            movement=command.movement,
            conclusion="Simulação previdenciária sujeita a conferência contábil.",
        ),
    )
    raw = render_package(payload, {"fontes/folha.json": json_bytes(source)})
    _persist(
        store,
        issuer,
        period,
        key,
        version,
        basis,
        fingerprint,
        raw,
        0 if command.movement == "reversed" else finding["estimated_cents"],
    )
    return key


def execute(
    service: AccountingDossierService,
    token: str,
    csrf: str,
    unit: str,
    period: date,
    operation: str,
    body: Row,
) -> Row:
    human = service._authority(token, csrf, unit, service.clock())
    actor = human.account.account_id
    scope = ExecutionScope(
        human.tenant_id, unit, FiscalEnvironment.HOMOLOGATION, "t32", "fm-nfcore"
    )
    # Read-only payroll transaction holds its scope lock through the economy commit.
    with service.db.payroll(scope, actor) as pay:
        pay.lock()
        with service._scoped(token, csrf, unit, period) as (store, issuer, context, current, now):
            if human.account != current.account or store.scope_identity != scope.identity_material:
                raise FiscalValidationError("authority changed")
            today = now.astimezone(LOCAL).date()
            verified = _verified_scope(store, issuer)
            reverse = operation == "reverse"
            if reverse:
                selection = Selection.model_validate(body)
                fid = selection.finding_id
                archived = store.record(TABLE, "payroll-recovery-" + fid, 1)
                if not archived or archived["competence"] != period.isoformat():
                    raise FiscalValidationError("unknown lot")
                source = archived["content"]
            else:
                fields = {"audit"} if operation == "preview" else {"audit", "selection"}
                if set(body) != fields or operation not in ("preview", "post"):
                    raise ValueError("unknown operation")
                audit = Audit.model_validate(body["audit"])
                if audit.competence != period.isoformat():
                    raise ValueError("period mismatch")
                source = _source(pay, issuer, audit, today, context)
                fid = _hash(source)
                if operation == "preview":
                    active = []
                    for (_, competence), (state, events) in verified.journals.items():
                        if (
                            competence != period.isoformat()
                            or state.original == state.balances["reversed"]
                        ):
                            continue
                        initial = Command.model_validate(
                            events[0]["content"]["reviewed"]["command"]
                        )
                        if initial.tax == "inss":
                            active.append(initial.finding_id)
                    return dict(source["finding"], finding_id=fid, active_lots=active)
                selection = Selection.model_validate(body["selection"])
                if selection.finding_id != fid or source["finding"]["status"] != "potential":
                    raise FiscalValidationError("stale or unavailable preview")
            key = journal_id(issuer, fid)
            existing = verified.journals.get((key, period.isoformat()))
            if reverse and not existing:
                raise FiscalValidationError("unknown journal")
            proof = source["facts"]["payment"]
            if not reverse and not existing:
                for (_, other_month), (state, events) in verified.journals.items():
                    if state.balances["reversed"] == state.original:
                        continue
                    first = Command.model_validate(events[0]["content"]["reviewed"]["command"])
                    if first.tax == "inss":
                        prior = historical_lot(
                            store, issuer, date.fromisoformat(other_month), first
                        )
                        if (
                            other_month == period.isoformat()
                            or prior.receipt_id == proof["receipt"]
                            or prior.payment_sha256 == proof["proof_sha256"]
                        ):
                            raise FiscalValidationError("reverse prior lot before reallocation")
                if (
                    store.append_snapshot(
                        record_id="payroll-recovery-" + fid,
                        version=1,
                        competence=period,
                        issuer=issuer,
                        content=source,
                    )
                    != fid
                ):
                    raise FiscalValidationError("source mismatch")
            finding = source["finding"]
            command = Command(
                competence=period.isoformat(),
                finding_id=fid,
                tax="inss",
                recovery_version=1,
                recovery_digest=fid,
                expected_version=1 if reverse else 0,
                request_id=("undo-" if reverse else "inss-") + fid,
                movement="reversed" if reverse else "identified",
                amount=Amount(
                    principal_cents=finding["principal_cents"],
                    selic_cents=finding["adjustment_cents"],
                ),
                review_reference=_hash([actor, selection.review]),
            )
            if not reverse and existing and len(existing[1]) > 1:
                raise FiscalValidationError("lot already reversed")
            posted = _post_movement(
                store,
                issuer,
                _reviewed(store.scope_identity, issuer, command),
                context=context,
                as_of=today,
                unit=verify_credit_unit(service.db, scope, issuer),
                payroll=True,
            )
            _reconcile_verified(store, issuer, _verified_scope(store, issuer))
            if not posted["replay"]:
                _archive(store, issuer, period, actor, source, command, posted)
            return dict(posted, finding_id=fid, credit_recognized=False)
