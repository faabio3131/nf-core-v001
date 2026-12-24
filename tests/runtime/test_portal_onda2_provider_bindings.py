"""Onda 2: provider bindings are updated in place with their version (CAS).

The portal reads each binding with its version and updates the same binding id
with that version. A second binding for an already bound cell, or a stale
version, is refused with a specific code the portal can explain.
"""
from __future__ import annotations

from test_p02_t03_configuration_surfaces import client, database, mutate

__all__ = ["database"]

CELL = {
    "document_kind": "nfe",
    "state_code": "SP",
    "operation": "authorize",
    "enabled": True,
}


def _providers(http):
    rows = http.get("/v1/portal/surfaces/providers?unit_id=unit-a").json()["rows"]
    return {row["binding_id"]: row for row in rows if row.get("record_type") == "providers"}


def test_existing_binding_is_read_with_version_and_updated_in_place(database) -> None:
    http = client(database)
    before = _providers(http)
    assert before["binding-a"]["version"] == 0
    assert before["binding-a"]["provider_id"] == "synthetic"

    second = mutate(http, "configureProviders",
                    {**CELL, "binding_id": "binding-duplicate", "provider_id": "synthetic"},
                    key="onda2-duplicate")
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "PROVIDER_BINDING_IDENTITY_CONFLICT"

    switched = mutate(http, "configureProviders",
                      {**CELL, "binding_id": "binding-a", "provider_id": "synthetic-switch"},
                      version=0, key="onda2-switch")
    assert switched.status_code == 200, switched.text
    assert switched.json()["version"] == 1
    after = _providers(client(database))
    assert after["binding-a"]["provider_id"] == "synthetic-switch"
    assert after["binding-a"]["version"] == 1
    assert "binding-duplicate" not in after

    stale = mutate(http, "configureProviders",
                   {**CELL, "binding_id": "binding-a", "provider_id": "synthetic"},
                   version=0, key="onda2-stale")
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "PROVIDER_BINDING_VERSION_CONFLICT"
    assert _providers(http)["binding-a"]["provider_id"] == "synthetic-switch"


def test_binding_id_owned_elsewhere_is_an_identity_conflict(database) -> None:
    http = client(database)
    # binding-b already exists for unit-b; it cannot be reused for a unit-a cell.
    taken = mutate(http, "configureProviders",
                   {**CELL, "document_kind": "nfce", "binding_id": "binding-b",
                    "provider_id": "synthetic"},
                   key="onda2-taken")
    assert taken.status_code == 409
    assert taken.json()["detail"]["code"] == "PROVIDER_BINDING_IDENTITY_CONFLICT"
    assert "binding-b" not in _providers(http)
