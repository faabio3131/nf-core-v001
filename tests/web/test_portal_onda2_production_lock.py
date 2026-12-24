"""Onda 2: the portal bootstrap reflects the server's real production lock.

The lock comes only from injected human production grants (exact cells with an
active AUTHORIZE). The projection is informational; it never releases anything.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient

from kordena_fiscal.domain import BrazilianJurisdiction, FiscalDocumentKind
from kordena_fiscal.gateway.production_activation import (
    ProductionActivationKey,
    ProductionActivationRecord,
    ProductionActivationState,
    ProductionExecutionAuthority,
)
from kordena_fiscal.gateway.provider import ProviderOperation
from kordena_fiscal.security.human_identity import AuthenticatedHuman, PortalRole
from kordena_fiscal.web import create_app

from .test_portal_api import PASSWORD, RecordingPortalExecutor, identity


class UnitsExecutor(RecordingPortalExecutor):
    def __init__(self, declared: str | None = None) -> None:
        super().__init__()
        self.declared = declared

    def snapshot(self, *, authority: AuthenticatedHuman) -> Mapping[str, Any]:
        projection: dict[str, Any] = {
            "authorized_units": [
                {"unit_id": "unit-a", "display_name": "A", "environments": ["homologation"]},
                {"unit_id": "unit-b", "display_name": "B", "environments": ["homologation"]},
            ],
        }
        if self.declared is not None:
            projection["production_state"] = self.declared
        return projection


def grant(
    *, tenant: str = "tenant-authoritative", unit: str = "unit-a",
    operation: ProviderOperation = ProviderOperation.AUTHORIZE,
    state: ProductionActivationState = ProductionActivationState.ACTIVE,
) -> ProductionActivationRecord:
    return ProductionActivationRecord(
        key=ProductionActivationKey(
            tenant_id=tenant, unit_id=unit,
            provider_id="nfse-nacional-producao-restrita",
            document_kind=FiscalDocumentKind.NFSE,
            jurisdiction=BrazilianJurisdiction("SP", "3509205"),
            operation=operation,
        ),
        state=state,
        approval_reference="APROVACAO-TESTE-1",
        external_evidence_id="EVIDENCIA-TESTE-1",
        changed_by="owner-test",
        changed_at=datetime(2026, 12, 24, 12, 0, tzinfo=UTC),
        correlation_id="test-grant",
    )


def bootstrap(
    *records: ProductionActivationRecord,
    declared: str | None = None,
    readable: bool = True,
    restricted: bool = True,
) -> dict[str, Any]:
    authorities = (ProductionExecutionAuthority(tuple(records)),) if records else ()
    web = TestClient(
        create_app(
            human_identity=identity(PortalRole.OWNER),
            portal_executor=UnitsExecutor(declared),
            production_authorities=authorities,
            production_grants_readable=readable,
        ),
        base_url="https://nfcore.test",
    )
    assert web.post(
        "/v1/auth/login", json={"email": "owner@example.com", "password": PASSWORD},
    ).status_code == 200
    response = web.get("/v1/portal/bootstrap")
    assert response.status_code == 200
    projection = response.json()["projection"]
    assert isinstance(projection, dict)
    return projection


def test_without_grants_production_stays_locked_and_awaits_human_approval() -> None:
    projection = bootstrap()
    assert projection["production_state"] == "HUMAN_APPROVAL_REQUIRED"
    assert projection["production_lock"] == {
        "locked": True, "released_units": [], "source": "server_production_grants",
    }


def test_active_authorize_grant_releases_only_its_unit() -> None:
    projection = bootstrap(grant())
    assert projection["production_state"] == "APPROVED"
    assert projection["production_lock"]["locked"] is False
    assert projection["production_lock"]["released_units"] == ["unit-a"]


def test_grants_of_other_tenant_or_unit_outside_session_scope_do_not_release() -> None:
    # The session account only sees unit-a; a grant for unit-b is not shown.
    projection = bootstrap(grant(tenant="tenant-other"), grant(unit="unit-b"))
    assert projection["production_lock"]["locked"] is True
    assert projection["production_lock"]["released_units"] == []
    assert projection["production_state"] == "HUMAN_APPROVAL_REQUIRED"


def test_query_only_or_revoked_grants_keep_issuance_locked() -> None:
    projection = bootstrap(
        grant(operation=ProviderOperation.QUERY),
        grant(state=ProductionActivationState.REVOKED),
    )
    assert projection["production_lock"]["locked"] is True


def test_executor_cannot_claim_release_without_a_grant() -> None:
    assert bootstrap(declared="APPROVED")["production_state"] == "HUMAN_APPROVAL_REQUIRED"
    assert bootstrap(declared="READY")["production_state"] == "HUMAN_APPROVAL_REQUIRED"
    # A more specific locked reason from the executor is preserved.
    assert bootstrap(declared="BLOCKED_EXTERNAL")["production_state"] == "BLOCKED_EXTERNAL"


def test_unreadable_grants_file_reports_lock_fail_closed() -> None:
    projection = bootstrap(grant(), readable=False)
    assert projection["production_lock"] == {
        "locked": True, "released_units": [], "source": "production_grants_unreadable",
    }
    assert projection["production_state"] == "HUMAN_APPROVAL_REQUIRED"


def test_released_units_reader_is_scoped_to_authorize() -> None:
    authority = ProductionExecutionAuthority((
        grant(), grant(unit="unit-q", operation=ProviderOperation.QUERY),
    ))
    assert authority.released_units("tenant-authoritative") == frozenset({"unit-a"})
    assert authority.released_units("TENANT-AUTHORITATIVE") == frozenset({"unit-a"})
    assert authority.released_units("tenant-other") == frozenset()
    assert authority.released_units("   ") == frozenset()
