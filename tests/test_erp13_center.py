"""Real portal session, registry and SQLite installation tests."""

import pytest
from test_bling_b03_http import login_client

from kordena_fiscal.web import erp_center

CATALOG = "/v1/portal/integrations/catalog?unit_id="
AVAILABLE = "/v1/portal/integrations/bling/installations/available?unit_id=unit"


def test_registry(tmp_path, monkeypatch):
    client, *_ = login_client(tmp_path)
    result = client.get(CATALOG + "unit")
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    rows = result.json()["rows"]
    assert len(rows) == 12 and sum(x["kind"] == "file" for x in rows) == 4
    assert all(
        set(x) == {"kind", "version", "name", "capabilities"} and x["capabilities"] for x in rows
    )
    assert client.get(CATALOG + "other").status_code == 403

    def broken():
        raise ValueError("sensitive internal detail")

    monkeypatch.setattr(erp_center, "contracts", broken)
    bad = client.get(CATALOG + "unit")
    assert bad.status_code == 503 and "sensitive" not in bad.text
    client.cookies.clear()
    assert client.get(CATALOG + "unit").status_code == 401


@pytest.mark.parametrize("role", ["billing", "auditor"])
def test_denied(tmp_path, role):
    client, *_ = login_client(tmp_path, role=role)
    assert client.get(CATALOG + "unit").status_code == 403


def test_mapping_projection(tmp_path):
    client, record, scope, service, *_ = login_client(tmp_path)
    row = client.get(AVAILABLE).json()["rows"][0]
    store = service.installations
    current = store.configure_status_mapping(
        scope,
        record.installation_id,
        authorized_status_id=35,
        rejected_status_id=47,
        expected_revision=row["revision"],
    )
    result = client.get(AVAILABLE)
    assert result.status_code == 200
    item = result.json()["rows"][0]
    assert item["mapping"] == {"authorized": 35, "rejected": 47}
    assert item["revision"] == current.revision
    assert not any(x in result.text for x in ("token", "payload", "secret"))
