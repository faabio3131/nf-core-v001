"""Expectations shared by the normal pass and the opt-in tenant-RLS pass.

When ``NFCORE_TENANT_RLS_ENABLED=true`` the database enforces tenant RLS and
``initialize()`` installs migration 27 as part of the same additive run. Tests
that assert the exact migration tuple of a *real* schema use these helpers so
both passes check the same plan without loosening either.
"""

from __future__ import annotations

import pytest

from kordena_fiscal.persistence.postgres import tenant_rls_enforced
from kordena_fiscal.persistence.tenant_rls_schema import TENANT_RLS_VERSION


def with_tenant_rls(versions: tuple[int, ...]) -> tuple[int, ...]:
    """Expected tuple for a run that installs v27 when RLS is enforced."""
    return tuple(sorted((*versions, TENANT_RLS_VERSION))) if tenant_rls_enforced() else versions


def _rebuilds_pre_rls_schema_reason() -> str:
    return (
        "rebuilds a pre-v27 schema by dropping tables by hand; that migration path is "
        "covered by the normal pass and by tests/persistence/test_p0_tenant_rls_postgres.py"
    )


# Only for tests that hand-edit DDL/history to fake a schema older than v27. They
# still run in the normal pass; the RLS pass cannot fake "v27 never installed"
# after FORCE RLS policies exist on the other tables.
skip_when_rebuilding_pre_rls_schema = pytest.mark.skipif(
    tenant_rls_enforced(), reason=_rebuilds_pre_rls_schema_reason(),
)
