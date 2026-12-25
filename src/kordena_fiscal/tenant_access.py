"""Who a PostgreSQL connection acts for when tenant RLS v27 is enforced.

With ``NFCORE_TENANT_RLS_ENABLED=true`` every connection lent by
``PostgresFiscalDatabase`` acts either for exactly one tenant (restricted runtime
role + ``app.tenant_id``) or for a named system purpose (dedicated system role,
for inherently cross-tenant work such as login by e-mail, the outbox worker,
provider webhooks and platform administration). A connection requested without
either fails closed: there is no implicit owner fallback.

Two layers keep this explicit and thread-safe:

* ``request_access()`` opens a per-request (or per-job) holder. Authentication
  code binds the resolved principal into it with ``bind_tenant`` /
  ``bind_system``; the holder object is shared by the request's copied contexts,
  so FastAPI dependencies running in worker threads bind for the endpoint too.
* ``tenant_access()`` / ``system_access()`` temporarily override the holder for a
  narrow block (e.g. resolving a fiscal binding before the tenant is known).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

# Closed set: every cross-tenant path is named and reviewable.
SYSTEM_PURPOSES = frozenset({
    "auth",                 # login by e-mail, session/reset/MFA lookups by token
    "binding_resolution",   # host tenant -> fiscal tenant before the tenant is known
    "platform_admin",       # authenticated platform administrators
    "public_commercial",    # anonymous trial, checkout, claim and acquisition flows
    "webhook",              # signed provider/Command ingress before tenant resolution
    "worker",               # outbox/inbox workers across tenants
    "readiness",            # health/readiness probes
    "bootstrap",            # process start-up composition, before any request
    "control_plane",        # signed FM Command snapshot reads across tenants
    "a1_delegation",        # one-time A1 upload token lookup before its tenant is known
    "fiscal_production_grants",  # FM-owned governed production grants (v29), all tenants
})

# Routes with no human or bridge principal, each mapped to one named purpose.
# Everything else must bind a tenant (or ``platform_admin``) during
# authentication, or its database access fails closed. Exact path or a "/"-
# delimited prefix only; a new unauthenticated route has to be added here
# explicitly to reach the database at all.
SYSTEM_ROUTES: tuple[tuple[str, str], ...] = (
    ("/health", "readiness"),
    ("/runtime/profile", "readiness"),
    ("/internal/metrics", "readiness"),
    ("/v1/public", "public_commercial"),
    ("/v1/commercial/offer", "public_commercial"),
    ("/v1/commercial/pricing", "public_commercial"),
    ("/v1/commercial/trials", "public_commercial"),
    ("/v1/commercial/acquisitions", "public_commercial"),
    ("/v1/commercial/claim", "public_commercial"),
    ("/webhooks", "webhook"),
    ("/v1/commercial/command/events", "webhook"),
    ("/internal/erp-sync", "webhook"),
    ("/v1/command", "control_plane"),
    ("/internal/production", "platform_admin"),
    ("/internal/staging", "platform_admin"),
)


def route_purpose(path: str) -> str | None:
    """Named system purpose of an unauthenticated route, or ``None``."""
    for prefix, purpose in SYSTEM_ROUTES:
        if path == prefix or path.startswith(prefix + "/"):
            return purpose
    return None

_TENANT = re.compile(r"\S(?:.{0,126}\S)?", re.DOTALL)


class TenantAccessError(RuntimeError):
    """Database access requested without a tenant or a named system purpose."""


@dataclass(frozen=True, slots=True)
class DatabaseAccess:
    tenant_id: str | None = None
    purpose: str | None = None

    def __post_init__(self) -> None:
        if (self.tenant_id is None) == (self.purpose is None):
            raise TenantAccessError("database access is either one tenant or one system purpose")
        if self.tenant_id is not None and (
            not isinstance(self.tenant_id, str) or _TENANT.fullmatch(self.tenant_id) is None
        ):
            raise TenantAccessError("invalid tenant identifier for database access")
        if self.purpose is not None and self.purpose not in SYSTEM_PURPOSES:
            raise TenantAccessError("unknown system purpose for database access")

    @property
    def is_system(self) -> bool:
        return self.purpose is not None


class _Holder:
    __slots__ = ("access",)

    def __init__(self) -> None:
        self.access: DatabaseAccess | None = None


_HOLDER: ContextVar[_Holder | None] = ContextVar("nfcore_db_access_holder", default=None)
_OVERRIDE: ContextVar[DatabaseAccess | None] = ContextVar(
    "nfcore_db_access_override", default=None,
)


def current_access() -> DatabaseAccess | None:
    override = _OVERRIDE.get()
    if override is not None:
        return override
    holder = _HOLDER.get()
    return None if holder is None else holder.access


@contextmanager
def request_access(path: str | None = None) -> Iterator[None]:
    """Fresh holder for one request or job; nothing leaks across them.

    A ``path`` listed in ``SYSTEM_ROUTES`` starts bound to its named purpose;
    any other request starts unbound until authentication binds its principal.
    """
    holder = _Holder()
    purpose = None if path is None else route_purpose(path)
    if purpose is not None:
        holder.access = DatabaseAccess(purpose=purpose)
    token = _HOLDER.set(holder)
    override = _OVERRIDE.set(None)
    try:
        yield
    finally:
        _OVERRIDE.reset(override)
        _HOLDER.reset(token)


def _bind(access: DatabaseAccess) -> None:
    holder = _HOLDER.get()
    if holder is None:
        # No request scope (SQLite, in-memory, scripts): nothing to bind. With
        # RLS enforced an unbound PostgreSQL checkout still fails closed.
        return
    if holder.access is not None and holder.access != access:
        # One request acts for one principal; re-binding to another is a bug.
        raise TenantAccessError("request access is already bound to another principal")
    holder.access = access


def bind_tenant(tenant_id: str) -> None:
    _bind(DatabaseAccess(tenant_id=tenant_id))


def bind_system(purpose: str) -> None:
    _bind(DatabaseAccess(purpose=purpose))


@contextmanager
def tenant_access(tenant_id: str) -> Iterator[None]:
    token = _OVERRIDE.set(DatabaseAccess(tenant_id=tenant_id))
    try:
        yield
    finally:
        _OVERRIDE.reset(token)


@contextmanager
def system_access(purpose: str) -> Iterator[None]:
    token = _OVERRIDE.set(DatabaseAccess(purpose=purpose))
    try:
        yield
    finally:
        _OVERRIDE.reset(token)


def bind_principal(*, tenant_id: str, platform_admin: bool) -> None:
    """Bind an authenticated human: platform administrators act cross-tenant."""
    if platform_admin:
        bind_system("platform_admin")
    else:
        bind_tenant(tenant_id)
