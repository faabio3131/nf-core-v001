"""Commercial access guard: the active plan governs new fiscal work (Bloco Comercial 1).

The canonical commercial subscription of a tenant (``fm_commercial_subscriptions``,
fed by FM Command events) decides, inside the same database transaction that
creates the fiscal record:

* revocation: a subscription that is ``canceled`` or ``suspended``, or whose paid
  period is over, blocks every new fiscal document and every new CNPJ. Existing
  documents stay readable (fiscal retention), nothing is deleted;
* document limit: with a ``fiscal.documents`` quota, each new production document
  consumes one unit of the current monthly window (anchored on the period start,
  so annual contracts still renew the allowance monthly). The counter lives in the
  subscription's ``usage_json`` under ``fiscal.documents@<window start>`` and is
  incremented under ``SELECT ... FOR UPDATE``, so concurrent emissions of one
  tenant cannot overshoot the limit;
* CNPJ limit: with a ``fiscal.cnpjs`` quota, a fiscal profile with a CNPJ the
  tenant does not have yet is refused once the limit is reached.

Tenants with no commercial subscription at all (internal, partner or legacy
tenants provisioned outside the commercial path) are not governed here.
Homologation documents never consume the document allowance. The fiscal
production lock ("Aguardando aprovação humana") is a separate authority and is
never relaxed by anything in this module.
"""
from __future__ import annotations

import calendar
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment

FISCAL_DOCUMENTS_METRIC = "fiscal.documents"
FISCAL_CNPJS_METRIC = "fiscal.cnpjs"
ALLOWED_STATUSES = frozenset({"trial", "active", "grace"})

# What the customer reads when the plan refuses new work. The monthly document
# allowance is a hard cap: no overage is charged, the customer upgrades instead.
COMMERCIAL_ACCESS_MESSAGES: dict[str, str] = {
    "COMMERCIAL_DOCUMENT_LIMIT_REACHED": (
        "Sua empresa atingiu o limite de notas do plano neste mês. Para continuar "
        "emitindo agora, faça o upgrade para um plano maior com a equipe NFCore; "
        "sem upgrade, a emissão volta no início do próximo ciclo do plano."
    ),
    "COMMERCIAL_CNPJ_LIMIT_REACHED": (
        "Sua empresa atingiu o limite de CNPJs do plano. Para cadastrar outro CNPJ, "
        "faça o upgrade para um plano maior com a equipe NFCore."
    ),
    "COMMERCIAL_ACCESS_REVOKED": (
        "O plano do NFCore desta empresa está cancelado ou suspenso. As notas já "
        "emitidas continuam disponíveis para consulta. Para voltar a emitir, "
        "regularize a assinatura com a equipe NFCore."
    ),
    "COMMERCIAL_PERIOD_EXPIRED": (
        "O período pago do plano terminou. Para voltar a emitir, renove a "
        "assinatura com a equipe NFCore."
    ),
    "COMMERCIAL_SUBSCRIPTION_INVALID": (
        "Não foi possível confirmar o plano desta empresa. Fale com a equipe NFCore."
    ),
}


def customer_message(code: str) -> str:
    """Customer-facing text for a commercial denial code."""
    return COMMERCIAL_ACCESS_MESSAGES.get(
        code, "O plano do NFCore desta empresa não permite esta operação.",
    )


class CommercialAccessDenied(Exception):  # noqa: N818 - domain wording
    """The tenant's commercial plan does not allow this new fiscal work.

    Deliberately not a FiscalValidationError: it must reach the HTTP layer with
    its own code (402) instead of being reported as an invalid fiscal payload.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class _Connection(Protocol):
    def execute(self, statement: str, parameters: Sequence[object] = ()) -> Any: ...


@dataclass(frozen=True, slots=True)
class CommercialStanding:
    """Read model of the tenant's commercial plan for portal and diagnostics."""

    managed: bool
    allowed: bool
    code: str | None = None
    plan_id: str | None = None
    status: str | None = None
    documents_limit: int | None = None
    documents_used: int = 0
    window_start: str | None = None
    cnpj_limit: int | None = None
    cnpjs_used: int = 0

    def as_dict(self) -> dict[str, object]:
        return {
            "managed": self.managed, "allowed": self.allowed, "code": self.code,
            "plan_id": self.plan_id, "status": self.status,
            "documents_limit": self.documents_limit, "documents_used": self.documents_used,
            "window_start": self.window_start, "cnpj_limit": self.cnpj_limit,
            "cnpjs_used": self.cnpjs_used,
        }


def _aware(value: object) -> datetime:
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise CommercialAccessDenied(
            "COMMERCIAL_SUBSCRIPTION_INVALID", "canonical subscription period is invalid",
        )
    return parsed


def _add_months(start: datetime, months: int) -> datetime:
    index = start.month - 1 + months
    year, month = start.year + index // 12, index % 12 + 1
    return start.replace(
        year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1]),
    )


def monthly_window_start(period_start: datetime, now: datetime) -> datetime:
    """Start of the monthly allowance window that contains ``now``."""
    months = (now.year - period_start.year) * 12 + now.month - period_start.month
    start = _add_months(period_start, max(months, 0))
    if start > now:
        start = _add_months(period_start, max(months - 1, 0))
    return start


def _quotas(raw: object) -> dict[str, int]:
    try:
        decoded = json.loads(str(raw))
    except json.JSONDecodeError:
        return {}
    result: dict[str, int] = {}
    if isinstance(decoded, list):
        for item in decoded:
            if (
                isinstance(item, dict) and isinstance(item.get("metric_id"), str)
                and type(item.get("limit")) is int and item["limit"] >= 1
            ):
                result[str(item["metric_id"]).strip().lower()] = int(item["limit"])
    return result


def _usage(raw: object) -> dict[str, int]:
    try:
        decoded = json.loads(str(raw))
    except json.JSONDecodeError:
        decoded = {}
    if not isinstance(decoded, dict):
        return {}
    return {
        str(key): int(value) for key, value in decoded.items()
        if isinstance(key, str) and type(value) is int and value >= 0
    }


class CommercialAccessGuard:
    """Per-transaction guard bound to the unit of work's own connection."""

    def __init__(
        self,
        connection: _Connection,
        *,
        clock: Callable[[], datetime] | None = None,
        row_locks: bool = True,
    ) -> None:
        self._connection = connection
        self._clock = clock or (lambda: datetime.now(UTC))
        # PostgreSQL serializes a tenant's emissions on its subscription row.
        self._row_locks = row_locks

    def _row(self, tenant_id: str, *, lock: bool) -> Sequence[object] | None:
        statement = (
            "SELECT subscription_id, plan_id, quotas_json, status, period_start, "
            "period_end, usage_json, purchase_id FROM fm_commercial_subscriptions "
            "WHERE tenant_id = ? ORDER BY last_event_at DESC, subscription_id DESC LIMIT 1"
        )
        if lock and self._row_locks:
            statement += " FOR UPDATE"
        row = self._connection.execute(statement, (tenant_id.strip().lower(),)).fetchone()
        return None if row is None else tuple(row)

    def _cnpjs(self, tenant_id: str) -> set[str]:
        rows = self._connection.execute(
            "SELECT DISTINCT cnpj FROM fm_control_plane_fiscal_profiles WHERE tenant_id = ?",
            (tenant_id.strip().lower(),),
        ).fetchall()
        return {str(row[0]) for row in rows}

    def _grace_days(self, purchase_id: object) -> int:
        """Contracted grace days (canonical contract); 0 when none is recorded."""
        row = self._connection.execute(
            "SELECT contract_json FROM fm_commercial_contracts WHERE purchase_id = ?",
            (str(purchase_id),),
        ).fetchone()
        if row is None:
            return 0
        try:
            value = json.loads(str(row[0])).get("grace_days", 0)
        except (json.JSONDecodeError, AttributeError):
            return 0
        return value if type(value) is int and value > 0 else 0

    @staticmethod
    def _denial(
        status: str, period_end: datetime, now: datetime, grace_days: int = 0,
    ) -> str | None:
        """Same bounded decision as CommercialSubscription._usage_period_at:
        ``grace`` extends the paid period only until ``period_end + grace_days``."""
        if status not in ALLOWED_STATUSES:
            return "COMMERCIAL_ACCESS_REVOKED"
        if now < period_end:
            return None
        if status == "grace" and grace_days > 0:
            try:
                grace_end = period_end + timedelta(days=grace_days)
            except OverflowError:
                return None
            if now < grace_end:
                return None
        return "COMMERCIAL_PERIOD_EXPIRED"

    def standing(self, tenant_id: str, *, at: datetime | None = None) -> CommercialStanding:
        row = self._row(tenant_id, lock=False)
        if row is None:
            return CommercialStanding(managed=False, allowed=True)
        now = at if at is not None else self._clock()
        _sid, plan_id, quotas_raw, status, start_raw, end_raw, usage_raw, purchase_id = row
        status_text = str(status).strip().lower()
        start, end = _aware(start_raw), _aware(end_raw)
        quotas, usage = _quotas(quotas_raw), _usage(usage_raw)
        window = monthly_window_start(start, now)
        key = f"{FISCAL_DOCUMENTS_METRIC}@{window.date().isoformat()}"
        denial = self._denial(status_text, end, now, self._grace_days(purchase_id))
        return CommercialStanding(
            managed=True, allowed=denial is None, code=denial, plan_id=str(plan_id),
            status=status_text, documents_limit=quotas.get(FISCAL_DOCUMENTS_METRIC),
            documents_used=usage.get(key, 0), window_start=window.isoformat(),
            cnpj_limit=quotas.get(FISCAL_CNPJS_METRIC), cnpjs_used=len(self._cnpjs(tenant_id)),
        )

    def assert_new_document(self, scope: ExecutionScope, *, at: datetime | None = None) -> None:
        """Call inside the transaction that creates a new fiscal document.

        ``at`` is the document's own creation time (the injected clock of the
        fiscal service); the wall clock is used only when it is not given.
        """
        row = self._row(scope.tenant_id, lock=True)
        if row is None:
            return
        now = at if at is not None else self._clock()
        subscription_id, _plan, quotas_raw, status, start_raw, end_raw, usage_raw, purchase_id = row
        start, end = _aware(start_raw), _aware(end_raw)
        denial = self._denial(
            str(status).strip().lower(), end, now, self._grace_days(purchase_id),
        )
        if denial is not None:
            raise CommercialAccessDenied(
                denial, "commercial plan does not allow new fiscal documents",
            )
        if scope.environment is not FiscalEnvironment.PRODUCTION:
            return
        limit = _quotas(quotas_raw).get(FISCAL_DOCUMENTS_METRIC)
        if limit is None:
            return
        usage = _usage(usage_raw)
        key = f"{FISCAL_DOCUMENTS_METRIC}@{monthly_window_start(start, now).date().isoformat()}"
        used = usage.get(key, 0)
        if used + 1 > limit:
            raise CommercialAccessDenied(
                "COMMERCIAL_DOCUMENT_LIMIT_REACHED",
                "monthly fiscal document limit of the plan was reached",
            )
        usage[key] = used + 1
        self._connection.execute(
            "UPDATE fm_commercial_subscriptions SET usage_json = ? WHERE subscription_id = ?",
            (json.dumps(usage, separators=(",", ":"), sort_keys=True), subscription_id),
        )

    def assert_cnpj(self, tenant_id: str, cnpj: str, *, at: datetime | None = None) -> None:
        """Call before storing a fiscal profile; only a new CNPJ consumes the limit."""
        row = self._row(tenant_id, lock=True)
        if row is None:
            return
        now = at if at is not None else self._clock()
        _sid, _plan, quotas_raw, status, _start_raw, end_raw, _usage_raw, purchase_id = row
        denial = self._denial(
            str(status).strip().lower(), _aware(end_raw), now, self._grace_days(purchase_id),
        )
        if denial is not None:
            raise CommercialAccessDenied(denial, "commercial plan does not allow new CNPJs")
        limit = _quotas(quotas_raw).get(FISCAL_CNPJS_METRIC)
        if limit is None:
            return
        existing = self._cnpjs(tenant_id)
        if cnpj in existing:
            return
        if len(existing) + 1 > limit:
            raise CommercialAccessDenied(
                "COMMERCIAL_CNPJ_LIMIT_REACHED", "CNPJ limit of the plan was reached",
            )


__all__ = [
    "ALLOWED_STATUSES",
    "COMMERCIAL_ACCESS_MESSAGES",
    "FISCAL_CNPJS_METRIC",
    "FISCAL_DOCUMENTS_METRIC",
    "CommercialAccessDenied",
    "CommercialAccessGuard",
    "CommercialStanding",
    "customer_message",
    "monthly_window_start",
]
