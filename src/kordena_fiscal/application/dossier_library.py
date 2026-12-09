"""T21 archive projection and logical exclusion over the immutable T20 store."""

from __future__ import annotations

import io
import json
import re
from datetime import date
from typing import Any
from zipfile import ZipFile

from kordena_fiscal.application.accounting_dossier import (
    ARCHIVE_SCHEMA,
    HASH,
    AccountingDossierService,
    DossierSelectionError,
    _load_archive,
)
from kordena_fiscal.application.historical_audit import TABLE
from kordena_fiscal.archive.accounting_dossier import SCHEMA, digest, json_bytes
from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.persistence.economy_store import EconomyStore

DOSSIER_KEY = re.compile(r"^t20-dossier-[0-9a-f]{64}$")
EXCLUDED = "nfcore.accounting-dossier-exclusion/v1"


def _selection(key: Any, version: Any, fingerprint: Any) -> None:
    if (
        not isinstance(key, str) or not DOSSIER_KEY.fullmatch(key)
        or type(version) is not int or not 1 <= version <= 2147483647
        or not isinstance(fingerprint, str) or not HASH.fullmatch(fingerprint)
    ):
        raise DossierSelectionError("invalid archived dossier selection")


def _binding(
    store: EconomyStore, issuer: Cnpj, period: date, actor: str, dossier: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    key, version = dossier["record_id"], dossier["version"]
    _selection(key, version, dossier["digest"])
    opportunity = store.record("fm_economy_opportunities", f"{key}-opportunity", version)
    if (
        opportunity is None or dossier["opportunity_id"] != f"{key}-opportunity"
        or dossier["opportunity_version"] != version
        or dossier["archive_reference"] != f"snapshot:{key}-archive:{version}"
        or opportunity["benefit_id"] is not None
    ):
        raise FiscalValidationError("dossier archive binding mismatch")
    content = opportunity["content"]
    basis = content["basis"]
    if (
        content["schema_version"] != SCHEMA or content["basis_digest"] != digest(json_bytes(basis))
        or content["advisory_only"] is not True or content["credit_recognized"] is not False
        or content["realized_cents"] is not None or content["issuance_authorized"] is not False
        or basis["scope"] != list(store.scope_identity) or basis["issuer"] != issuer.value
        or basis["competence"] != period.isoformat() or basis["actor_id"] != actor
        or opportunity["snapshot_id"] != basis["t17"]["record_id"]
        or opportunity["snapshot_version"] != basis["t17"]["version"]
    ):
        raise FiscalValidationError("dossier archive binding mismatch")
    expected_key = "t20-dossier-" + digest(json_bytes({
        "scope": basis["scope"], "issuer": issuer.value, "period": period.isoformat(),
        "finding_id": basis["finding_id"], "actor": actor,
    }))
    if key != expected_key:
        raise FiscalValidationError("dossier identity mismatch")
    index = store.record(TABLE, f"{key}-archive", version)
    if (
        index is None or index["issuer_cnpj"] != issuer.value
        or index["competence"] != period.isoformat()
        or index["content"]["schema_version"] != ARCHIVE_SCHEMA
        or index["content"]["basis_digest"] != content["basis_digest"]
        or index["content"]["sha256"] != dossier["digest"]
    ):
        raise FiscalValidationError("dossier archive index mismatch")
    return opportunity, index


def _marker_key(dossier: dict[str, Any]) -> str:
    return "t21-dossier-excluded-" + digest(json_bytes({
        "id": dossier["record_id"], "version": dossier["version"],
    }))


def _marker(
    store: EconomyStore, issuer: Cnpj, period: date, actor: str, dossier: dict[str, Any],
) -> dict[str, Any] | None:
    row = store.record(TABLE, _marker_key(dossier))
    if row is not None:
        item = row["content"]
        if (
            row["version"] != 1 or row["issuer_cnpj"] != issuer.value
            or row["competence"] != period.isoformat()
            or item["schema_version"] != EXCLUDED or item["dossier_id"] != dossier["record_id"]
            or item["dossier_version"] != dossier["version"]
            or item["dossier_digest"] != dossier["digest"] or item["actor_id"] != actor
            or not isinstance(item["reason"], str) or not 5 <= len(item["reason"]) <= 240
        ):
            raise FiscalValidationError("dossier exclusion evidence mismatch")
    return row


class DossierLibrary:
    def __init__(self, service: AccountingDossierService) -> None:
        self.service = service

    def page(
        self, token: str, csrf: str, unit: str, period: date, offset: int,
    ) -> dict[str, Any]:
        with self.service._scoped(token, csrf, unit, period) as (store, issuer, _, human, _now):
            actor = human.account.account_id
            rows = store.dossier_page(competence=period, issuer=issuer, actor=actor, offset=offset)
            items = []
            for row in rows[:50]:
                opportunity, index = _binding(store, issuer, period, actor, row)
                marker = _marker(store, issuer, period, actor, row)
                items.append({
                    "dossier_id": row["record_id"], "version": row["version"],
                    "digest": row["digest"], "created_at": row["created_at"],
                    "finding_id": opportunity["content"]["basis"]["finding_id"],
                    "bytes": index["content"]["bytes"],
                    "excluded": marker is not None,
                    "exclusion_reason": marker["content"]["reason"] if marker else None,
                })
            return {
                "items": items, "next_offset": offset + 50 if len(rows) > 50 and offset < 10000
                else None, "simulation_only": True, "credit_recognized": False,
            }

    def select(
        self, token: str, csrf: str, unit: str, period: date, key: str, version: int,
        fingerprint: str, *, action: str, reason: str | None = None,
    ) -> dict[str, Any] | bytes:
        _selection(key, version, fingerprint)
        if action not in {"preview", "download", "exclude"}:
            raise DossierSelectionError("invalid dossier action")
        if action == "exclude" and (
            not isinstance(reason, str) or not 5 <= len(reason.strip()) <= 240
        ):
            raise DossierSelectionError("invalid dossier exclusion reason")
        with self.service._scoped(token, csrf, unit, period) as (store, issuer, _, human, _now):
            actor = human.account.account_id
            row = store.record("fm_economy_dossiers", key, version)
            if row is None or row["digest"] != fingerprint:
                raise FiscalValidationError("dossier selection changed")
            opportunity, _ = _binding(store, issuer, period, actor, row)
            marker = _marker(store, issuer, period, actor, row)
            if marker is not None:
                if action == "exclude" and reason is not None:
                    if marker["content"]["reason"] != reason.strip():
                        raise FiscalValidationError("dossier exclusion already recorded")
                    return {"excluded": True, "archive_preserved": True, "replay": True}
                raise FiscalValidationError("dossier excluded from operational library")
            raw = _load_archive(
                store, issuer, period, row, key, opportunity["content"]["basis_digest"],
            )
            if action == "download":
                return raw
            if action == "exclude":
                assert reason is not None
                store.append_snapshot(
                    record_id=_marker_key(row), version=1, competence=period, issuer=issuer,
                    content={
                        "schema_version": EXCLUDED, "dossier_id": key, "dossier_version": version,
                        "dossier_digest": fingerprint, "actor_id": actor, "reason": reason.strip(),
                    },
                )
                return {"excluded": True, "archive_preserved": True, "replay": False}
            with ZipFile(io.BytesIO(raw)) as archive:
                memory = json.loads(archive.read("memoria.json"))
                manifest = json.loads(archive.read("manifesto.json"))
            finding = memory["t17"]
            return {
                "dossier_id": key, "version": version, "digest": fingerprint,
                "competence": period.isoformat(), "finding_id": finding["finding_id"],
                "tax": finding["tax"], "estimated_cents": str(finding["estimated_cents"]),
                "opinion": memory["opinion"], "files": manifest["files"],
                "simulation_only": True, "credit_recognized": False,
            }
