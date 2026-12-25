"""Bloco Comercial 1: a revoked plan refuses new portal work with 402."""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from kordena_fiscal.control_plane.durable import DurableControlPlaneService
from kordena_fiscal.control_plane.models import AdminPrincipal, ControlPlanePermission
from kordena_fiscal.persistence import SqliteFiscalDatabase
from kordena_fiscal.persistence.commercial_access import CommercialAccessDenied
from kordena_fiscal.web import create_app
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER
from kordena_fiscal.web.portal_runtime import DurableHumanPortalExecutor

from .test_cl06_customer_journey import EMAIL, PASSWORD, TENANT_ID, _identity_stack


class _PlanExecutor(DurableHumanPortalExecutor):
    standing: Mapping[str, Any] | None = None
    deny_with: str | None = None

    def commercial_standing(self, *, authority: Any) -> Mapping[str, Any] | None:
        return self.standing

    def execute(self, **kwargs: Any) -> Mapping[str, Any]:
        if kwargs.get("operation_id") in {"queryArchiveReference", "queryFiscalDocument"}:
            return {"status": "read", "operation_id": kwargs["operation_id"]}
        if self.deny_with is not None:
            raise CommercialAccessDenied(self.deny_with, "plan limit")
        return super().execute(**kwargs)


def _client(tmp_path: Path) -> tuple[TestClient, _PlanExecutor, str]:
    database = SqliteFiscalDatabase(tmp_path / "bc1-portal.sqlite3")
    database.initialize()
    DurableControlPlaneService(database).onboard_organization(
        actor=AdminPrincipal(actor_id="commercial-provisioner",
                             permissions=frozenset({ControlPlanePermission.ORGANIZATION_WRITE}),
                             global_scope=True),
        tenant_id=TENANT_ID, legal_name="Commercial Tenant Ltda",
        correlation_id="bc1-portal-provisioning",
    )
    identity, _recovery, _accounts, _sessions = _identity_stack()
    executor = _PlanExecutor(database)
    web = TestClient(create_app(human_identity=identity, portal_executor=executor),
                     base_url="https://nfcore.test")
    assert web.post("/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}
                    ).status_code == 200
    csrf = web.cookies.get(CSRF_COOKIE)
    assert csrf
    return web, executor, csrf


def _onboard(web: TestClient, csrf: str, key: str):  # type: ignore[no-untyped-def]
    return web.post("/v1/portal/operations/onboardUnit",
                    headers={CSRF_HEADER: csrf, "Idempotency-Key": key},
                    json={"unit_id": "matriz-" + key, "display_name": "Matriz"})


def test_revoked_plan_blocks_portal_operations_and_shows_in_bootstrap(tmp_path: Path) -> None:
    web, executor, csrf = _client(tmp_path)
    assert _onboard(web, csrf, "a").status_code == 200  # tenant not governed: works

    executor.standing = {"managed": True, "allowed": False,
                         "code": "COMMERCIAL_ACCESS_REVOKED", "status": "canceled"}
    blocked = _onboard(web, csrf, "b")
    assert blocked.status_code == 402
    assert blocked.json()["detail"]["code"] == "COMMERCIAL_ACCESS_REVOKED"
    bootstrap = web.get("/v1/portal/bootstrap").json()
    assert bootstrap["projection"]["commercial_access"]["status"] == "canceled"

    # An expired period is not a portal-wide block; the fiscal guard refuses
    # the document itself.
    executor.standing = {"managed": True, "allowed": False,
                         "code": "COMMERCIAL_PERIOD_EXPIRED", "status": "active"}
    assert _onboard(web, csrf, "c").status_code == 200


def test_plan_limit_raised_by_the_fiscal_guard_maps_to_402(tmp_path: Path) -> None:
    web, executor, csrf = _client(tmp_path)
    executor.deny_with = "COMMERCIAL_CNPJ_LIMIT_REACHED"
    response = _onboard(web, csrf, "d")
    assert response.status_code == 402
    assert response.json()["detail"]["code"] == "COMMERCIAL_CNPJ_LIMIT_REACHED"
    assert "upgrade" in response.json()["detail"]["message"]


def test_revoked_plan_still_reads_existing_documents(tmp_path: Path) -> None:
    """Codex P2 on #759: archive and document queries are not new work."""
    web, executor, csrf = _client(tmp_path)
    executor.standing = {"managed": True, "allowed": False,
                         "code": "COMMERCIAL_ACCESS_REVOKED", "status": "canceled"}
    for operation in ("queryArchiveReference", "queryFiscalDocument"):
        response = web.post(f"/v1/portal/operations/{operation}",
                            headers={CSRF_HEADER: csrf, "Idempotency-Key": "q-" + operation},
                            json={"document_id": "doc-1"})
        assert response.status_code == 200, response.text
        assert response.json() == {"status": "read", "operation_id": operation}
    # New work stays blocked.
    assert _onboard(web, csrf, "after").status_code == 402
