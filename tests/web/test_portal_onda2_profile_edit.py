"""Onda 2: full issuer registration edit through the portal, with history.

The edit is a new profile version (compare-and-set on the version the browser
saw); the previous version is closed at the same instant and audited. The CNPJ
is the issuer identity and stays immutable here.
"""
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from kordena_fiscal.domain import FiscalEnvironment
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER

from .test_cl06_customer_journey import TENANT_ID, _onboarding_client

PROFILE = {
    "unit_id": "matriz", "environment": "homologation", "cnpj": "11222333000181",
    "legal_name": "Synthetic Edit Ltda", "crt": 1, "primary_cnae": "6202300",
    "state_registration": "", "state_registration_exempt": True,
    "street": "Rua Teste", "number": "100", "district": "Centro",
    "municipality_name": "Cajamar", "state_code": "SP",
    "municipality_ibge_code": "3509205", "postal_code": "07750000",
}
ENDPOINT = "/v1/portal/operations/updateFiscalProfile"


def _registered(tmp_path: Path) -> tuple[TestClient, Any, str]:
    web, database = _onboarding_client(tmp_path)
    csrf = web.cookies.get(CSRF_COOKIE)
    assert csrf
    assert web.post(
        "/v1/portal/operations/onboardUnit",
        headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-unit"},
        json={"unit_id": "matriz", "display_name": "Matriz"},
    ).status_code == 200
    assert web.post(
        "/v1/portal/operations/registerFiscalProfile", json=PROFILE,
        headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-profile"},
    ).status_code == 200
    return web, database, csrf


def _edit(**changes: Any) -> dict[str, Any]:
    body = {key: value for key, value in PROFILE.items() if key != "cnpj"}
    body.update({"expected_version": 1, "municipal_registration": ""})
    body.update(changes)
    return body


def test_issuer_row_returns_cnpj_and_every_editable_field(tmp_path: Path) -> None:
    web, _database, _csrf = _registered(tmp_path)
    row = web.get(
        "/v1/portal/surfaces/tax-reform?unit_id=matriz&environment=homologation"
    ).json()["rows"][0]
    assert row["cnpj"] == "11222333000181"
    assert row["state_registration"] == "" and row["state_registration_exempt"] is True
    assert row["municipal_registration"] == ""
    assert (row["street"], row["number"], row["district"]) == ("Rua Teste", "100", "Centro")
    assert (row["municipality_name"], row["postal_code"]) == ("Cajamar", "07750000")
    assert "tenant_id" not in row


def test_owner_edits_registration_as_new_version_and_keeps_history(tmp_path: Path) -> None:
    web, database, csrf = _registered(tmp_path)
    change = _edit(
        legal_name="Synthetic Edit Servicos Ltda", crt=3,
        state_registration="110042490114", state_registration_exempt=False,
        municipal_registration="998877", street="Avenida Nova", number="2000",
        district="Polvilho", postal_code="07790-000", cnpj="11.222.333/0001-81",
    )
    assert web.post(ENDPOINT, json=change,
                    headers={"Idempotency-Key": "edit-no-csrf"}).status_code == 403
    assert web.post(ENDPOINT, json={**change, "tenant_id": "attacker"},
                    headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-spoof"}
                    ).status_code == 400
    stale = web.post(ENDPOINT, json={**change, "expected_version": 9},
                     headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-stale"})
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "FISCAL_PROFILE_CONFLICT"

    first = web.post(ENDPOINT, json=change,
                     headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-1"})
    assert first.status_code == 200, first.text
    assert first.json() == {"status": "profile_superseded", "version": 2, "replay": False}
    retry = web.post(ENDPOINT, json=change,
                     headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-1-retry"})
    assert retry.status_code == 200
    assert retry.json()["replay"] is True

    with database.unit_of_work() as uow:
        current = uow.control_plane.resolve_profile(
            host_namespace="fm-nfcore", tenant_id=TENANT_ID, unit_id="matriz",
            environment=FiscalEnvironment.HOMOLOGATION, instant=datetime.now(UTC),
        )
        assert current is not None
        old = uow.control_plane.get_profile(current.profile_id, 1)
        audit = uow.control_plane.list_audit(TENANT_ID)
    assert old is not None
    assert current.version == 2 and old.effective_to == current.effective_from
    assert current.cnpj == old.cnpj
    assert current.legal_name == "Synthetic Edit Servicos Ltda"
    assert int(current.tax_regime) == 3 and int(old.tax_regime) == 1
    assert current.state_registration.number == "110042490114"
    assert current.municipal_registration is not None
    assert current.municipal_registration.number == "998877"
    assert current.address.street == "Avenida Nova" and current.address.postal_code == "07790000"
    assert old.address.street == "Rua Teste"
    assert sum(e.action.value == "fiscal_profile.superseded" for e in audit) == 1

    row = web.get(
        "/v1/portal/surfaces/tax-reform?unit_id=matriz&environment=homologation"
    ).json()["rows"][0]
    assert row["profile_version"] == 2 and row["street"] == "Avenida Nova"


def test_cnpj_is_immutable_and_unchanged_edit_is_rejected(tmp_path: Path) -> None:
    web, _database, csrf = _registered(tmp_path)
    other = web.post(ENDPOINT, json=_edit(legal_name="X Ltda", cnpj="12345678000195"),
                     headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-cnpj"})
    assert other.status_code == 409
    assert other.json()["detail"]["code"] == "FISCAL_PROFILE_CNPJ_IMMUTABLE"
    unchanged = web.post(ENDPOINT, json=_edit(),
                         headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-same"})
    assert unchanged.status_code == 400
    assert unchanged.json()["detail"]["code"] == "FISCAL_PROFILE_UNCHANGED"
    invalid = web.post(ENDPOINT, json=_edit(postal_code="123"),
                       headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-invalid"})
    # An invalid address never becomes a profile version.
    assert invalid.status_code == 400
    assert invalid.json()["detail"]["code"] == "INVALID_FISCAL_PROFILE"


def test_profile_edit_requires_an_existing_profile(tmp_path: Path) -> None:
    web, _database = _onboarding_client(tmp_path)
    csrf = web.cookies.get(CSRF_COOKIE)
    assert csrf
    assert web.post(
        "/v1/portal/operations/onboardUnit",
        headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-unit-only"},
        json={"unit_id": "matriz", "display_name": "Matriz"},
    ).status_code == 200
    missing = web.post(ENDPOINT, json=_edit(legal_name="Sem Perfil Ltda"),
                       headers={CSRF_HEADER: csrf, "Idempotency-Key": "edit-missing"})
    assert missing.status_code == 409
    assert missing.json()["detail"]["code"] == "FISCAL_PROFILE_REQUIRED"
