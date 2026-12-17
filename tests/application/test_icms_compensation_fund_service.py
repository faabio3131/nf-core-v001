"""R1-RTC bloco B: a triagem do Fundo fica registrada na Central de Economia."""
from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest

from kordena_fiscal.application.icms_compensation_fund_service import (
    RECORD_PREFIX,
    record_fund_milestone,
    record_fund_triage,
)
from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.persistence.economy_store import _digest

ISSUER = Cnpj("12345678000195")


def facts(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "tax": "ICMS", "uf": "SP", "benefit_reference": "Decreto sintético 1/2020",
        "granted_on": "2020-03-01", "fixed_term": True, "conditioned": True,
        "lc160_registration_deposit": True, "lc160_art3_s2a": False,
        "conditions_met_timely": True, "zfm_alc": False,
        "regularity": {"rfb": True, "cadin": True, "fgts": True},
        "economic_repercussion_evidence": True, "review_reference": "synthetic-fund-review",
    }
    base.update(overrides)
    return base


class MemoryStore:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, int], dict[str, Any]] = {}

    def append_snapshot(
        self, *, record_id: str, version: int, competence: date,
        issuer: Cnpj, content: dict[str, Any],
    ) -> str:
        assert (record_id, version) not in self.rows
        payload, digest = _digest(content)
        self.rows[(record_id, version)] = {
            "record_id": record_id, "version": version, "digest": digest,
            "issuer_cnpj": issuer.value, "content": json.loads(payload),
        }
        return digest

    def record(
        self, table: str, record_id: str, version: int | None = None,
    ) -> dict[str, Any] | None:
        assert table == "fm_economy_snapshots"
        found = [row for (rid, _), row in self.rows.items() if rid == record_id]
        return max(found, key=lambda row: row["version"]) if found else None


def test_triage_is_recorded_once_and_versioned_on_change() -> None:
    store = MemoryStore()
    first = record_fund_triage(store, ISSUER, date(2026, 12, 1), facts(), date(2026, 12, 17))
    assert first["created"] is True and first["version"] == 1
    assert first["record_id"].startswith(RECORD_PREFIX)
    stored = store.rows[(first["record_id"], 1)]["content"]
    assert stored["result"]["transmission_authorized"] is False
    assert stored["result"]["estimated_cents"] is None
    again = record_fund_triage(store, ISSUER, date(2026, 12, 1), facts(), date(2026, 12, 17))
    assert again["created"] is False and again["digest"] == first["digest"]
    changed = record_fund_triage(
        store, ISSUER, date(2026, 12, 1), facts(lc160_registration_deposit=None),
        date(2026, 12, 17),
    )
    assert changed["version"] == 2
    assert changed["result"]["status"] == "insufficient_basis"


def test_bad_competence_and_bad_facts_are_refused_before_writing() -> None:
    store = MemoryStore()
    with pytest.raises(FiscalValidationError):
        record_fund_triage(store, ISSUER, date(2026, 12, 2), facts(), date(2026, 12, 17))
    with pytest.raises(FiscalValidationError):
        record_fund_triage(store, ISSUER, date(2026, 12, 1), facts(extra=1), date(2026, 12, 17))
    assert store.rows == {}


def test_milestones_keep_estimate_request_decision_receipt_and_reconciliation_apart() -> None:
    store = MemoryStore()
    triage = record_fund_triage(store, ISSUER, date(2026, 12, 1), facts(), date(2026, 12, 17))
    rid = triage["record_id"]
    requested = record_fund_milestone(
        store, ISSUER, rid, stage="habilitation_requested", on=date(2027, 2, 1),
        evidence_reference="protocolo-sintetico-1",
    )
    assert requested["stage"] == "habilitation_requested"
    with pytest.raises(FiscalValidationError, match="ordem"):
        record_fund_milestone(
            store, ISSUER, rid, stage="amount_received", on=date(2029, 3, 1),
            evidence_reference="extrato-sintetico", amount_cents=100,
        )
    record_fund_milestone(
        store, ISSUER, rid, stage="habilitation_decided", on=date(2027, 6, 1),
        evidence_reference="despacho-sintetico", decision="granted",
    )
    record_fund_milestone(
        store, ISSUER, rid, stage="right_recognized", on=date(2029, 2, 1),
        evidence_reference="reconhecimento-sintetico",
    )
    received = record_fund_milestone(
        store, ISSUER, rid, stage="amount_received", on=date(2029, 3, 1),
        evidence_reference="extrato-sintetico", amount_cents=12345,
    )
    assert received["amount_cents"] == 12345
    reconciled = record_fund_milestone(
        store, ISSUER, rid, stage="reconciled", on=date(2029, 4, 1),
        evidence_reference="conciliacao-sintetica",
    )
    assert reconciled["stages"] == [
        "triage", "habilitation_requested", "habilitation_decided",
        "right_recognized", "amount_received", "reconciled",
    ]


def test_denied_habilitation_stops_the_flow_and_amounts_need_receipt_stage() -> None:
    store = MemoryStore()
    rid = record_fund_triage(
        store, ISSUER, date(2026, 12, 1), facts(), date(2026, 12, 17))["record_id"]
    with pytest.raises(FiscalValidationError):
        record_fund_milestone(
            store, ISSUER, rid, stage="habilitation_requested", on=date(2027, 2, 1),
            evidence_reference="p", amount_cents=10,
        )
    record_fund_milestone(store, ISSUER, rid, stage="habilitation_requested",
                          on=date(2027, 2, 1), evidence_reference="p")
    record_fund_milestone(store, ISSUER, rid, stage="habilitation_decided",
                          on=date(2027, 3, 1), evidence_reference="d", decision="denied")
    with pytest.raises(FiscalValidationError):
        record_fund_milestone(store, ISSUER, rid, stage="right_recognized",
                              on=date(2029, 2, 1), evidence_reference="r")


def test_triage_cannot_be_redone_after_a_request_is_registered() -> None:
    store = MemoryStore()
    rid = record_fund_triage(
        store, ISSUER, date(2026, 12, 1), facts(), date(2026, 12, 17))["record_id"]
    record_fund_milestone(store, ISSUER, rid, stage="habilitation_requested",
                          on=date(2027, 2, 1), evidence_reference="p")
    with pytest.raises(FiscalValidationError):
        record_fund_triage(store, ISSUER, date(2026, 12, 1),
                           facts(lc160_registration_deposit=None), date(2027, 3, 1))
