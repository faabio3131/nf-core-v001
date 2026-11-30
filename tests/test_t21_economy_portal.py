"""T21 HTTP integration on the certified T15–T20 PostgreSQL services."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_bling_canonical import mapping as _mapping
from test_t14_authorized_issuance import economy_database as _economy_database
from test_t15_historical_audit import MONTH
from test_t19_recovery_lifecycle import NOW, _fixture, _run, _session
from test_t20_accounting_dossier import _dossier, _inspect

from kordena_fiscal.archive.accounting_dossier import digest
from kordena_fiscal.cognitive import api as cognitive_api
from kordena_fiscal.cognitive.api import create_cognitive_router
from kordena_fiscal.web.human_auth import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE


# Register the original decorated fixtures for pytest discovery without shadowing imports.
mapping = _mapping
economy_database = _economy_database


def test_postgres_t21_recovery_and_dossier_library(economy_database, mapping, monkeypatch):
    db = economy_database
    scope, command, terms = _fixture(db, mapping, kind="restitution")
    recovery, token, csrf = _session(db, scope)
    for version, action in enumerate(("request", "transmit", "approve", "pay")):
        _run(recovery, token, csrf, scope, command, terms, version, action)
    dossier = _dossier(db, recovery)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW.astimezone(tz) if tz is not None else NOW.replace(tzinfo=None)

    monkeypatch.setattr(cognitive_api, "datetime", FrozenDateTime)
    app = FastAPI()
    app.include_router(create_cognitive_router(
        recovery.identity, None, None, dossier_service=dossier, recovery_service=recovery,
    ))
    prefix = "/v1/portal/cognitive/economy"
    body = {"unit_id": scope.unit_id, "environment": "homologation",
            "competence": MONTH.isoformat()}
    headers = {CSRF_HEADER: csrf}
    library = prefix + "/accounting-dossier/library"
    with TestClient(app) as client:
        assert client.post(prefix + "/recovery", json=body).status_code == 401
        client.cookies.set(SESSION_COOKIE, token)
        client.cookies.set(CSRF_COOKIE, csrf)
        response = client.post(prefix + "/recovery", json=body, headers=headers)
        assert response.status_code == 200, response.text
        report = response.json()
        assert report["credit_recognized"] is False
        assert report["findings_status"] == "reviewed"
        assert any(row["finding_id"] == command.finding_id for row in report["findings"])
        assert report["cases"][0]["status"] == "paid"
        assert report["lots"][0]["events"][-1]["movement"] == "restituted"
        assert report["by_tax"]["pis"]["restituted"] == {
            name: str(value) for name, value in command.amount.model_dump().items()
        }
        assert client.post(
            prefix + "/recovery", json=body | {"environment": "production"}, headers=headers,
        ).status_code == 403
        assert client.post(
            prefix + "/recovery", json=body | {"unit_id": "other-unit"}, headers=headers,
        ).status_code == 403
        candidates = client.post(prefix + "/accounting-dossier/candidates",
                                 json=body, headers=headers).json()
        source = candidates["source"]
        exported = client.post(prefix + "/accounting-dossier/export", json=body | {
            "finding_id": command.finding_id, "source_version": source["version"],
            "source_digest": source["digest"],
        }, headers=headers)
        assert exported.status_code == 200, exported.text
        memory, _ = _inspect(exported.content)
        raw = exported.content
        listing = client.post(library, json=body | {"offset": 0}, headers=headers)
        assert listing.status_code == 200, listing.text
        row, = listing.json()["items"]
        assert row["digest"] == digest(raw) and row["excluded"] is False
        assert row["dossier_id"] == memory["identification"]["dossier_id"]
        selection = body | {key: row[key] for key in ("dossier_id", "version", "digest")}
        preview = client.post(library + "/preview", json=selection, headers=headers)
        assert preview.status_code == 200, preview.text
        assert preview.json()["estimated_cents"] == str(memory["t17"]["estimated_cents"])
        assert any(file["path"] == "dossie.pdf" for file in preview.json()["files"])
        download = client.post(library + "/download", json=selection, headers=headers)
        assert download.status_code == 200 and download.content == raw
        assert download.headers["cache-control"] == "no-store"
        assert client.post(
            library + "/download", json=selection | {"digest": "a" * 64}, headers=headers,
        ).status_code == 409
        exclusion = selection | {"reason": "Documento substituído na revisão interna"}
        removed = client.post(library + "/exclude", json=exclusion, headers=headers)
        assert removed.status_code == 200, removed.text
        assert removed.json() == {"excluded": True, "archive_preserved": True, "replay": False}
        assert client.post(
            library + "/exclude", json=exclusion, headers=headers,
        ).json()["replay"] is True
        assert (
            client.post(library + "/download", json=selection, headers=headers).status_code == 409
        )
        assert client.post(
            library, json=body | {"offset": 0}, headers=headers,
        ).json()["items"][0]["excluded"] is True
        after = client.post(prefix + "/recovery", json=body, headers=headers)
        assert after.status_code == 200 and after.json() == report
        with db.economy(scope) as store:
            assert store.record("fm_economy_dossiers", row["dossier_id"], row["version"])[
                "digest"
            ] == digest(raw)
        # A different designated accountant must not discover or select this archive.
        original = recovery.identity.authenticate_session(session_token=token, now=NOW).account
        other = replace(original, account_id="t21-other-accountant", email="other@example.test")
        recovery.identity._accounts.save(other)
        issued = recovery.identity.issue_session(other, now=NOW)
        client.cookies.set(SESSION_COOKIE, issued.session_token)
        client.cookies.set(CSRF_COOKIE, issued.csrf_token)
        other_headers = {CSRF_HEADER: issued.csrf_token}
        assert client.post(
            library, json=body | {"offset": 0}, headers=other_headers,
        ).json()["items"] == []
        assert client.post(
            library + "/preview", json=selection, headers=other_headers,
        ).status_code == 409
