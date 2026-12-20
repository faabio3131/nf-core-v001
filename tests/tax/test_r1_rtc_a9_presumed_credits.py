"""Testes V3 para A9 — Créditos Presumidos IBS/CBS sobre EconomyStore canônico."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from kordena_fiscal.application.rtc_presumed_credit_service import (
    get_presumed_credit_balance,
    record_presumed_credit_appropriation,
    record_presumed_credit_reversal,
)
from kordena_fiscal.domain import Cnpj, FiscalValidationError
from kordena_fiscal.tax.rtc_presumed_credits import (
    PresumedCreditAppropriationInput,
    PresumedCreditReversalInput,
)

ISSUER = Cnpj("12345678000195")
ACCESS_KEY = "35261212345678000195550010000001231000000123"


class _ScopedEconomyStoreDouble:
    """Test double fiel ao contrato RLS/imutável do EconomyStore (sem SQLite paralelo)."""

    def __init__(
        self,
        scope: tuple[str, ...],
        shared: dict[tuple[tuple[str, ...], str, int], dict[str, Any]],
    ) -> None:
        self._scope = scope
        self._shared = shared

    @property
    def scope_identity(self) -> tuple[str, ...]:
        return self._scope

    def lock_presumed_credit_record(self, record_id: str) -> None:
        assert record_id.startswith("rtc-presumed-credit-")

    def append_snapshot(
        self,
        *,
        record_id: str,
        version: int,
        competence: date,
        issuer: Cnpj,
        content: dict[str, Any],
    ) -> str:
        key = (self._scope, record_id, version)
        if key in self._shared:
            raise FiscalValidationError("violacao de chave primaria imutavel")
        raw = json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        self._shared[key] = {
            "record_id": record_id,
            "version": version,
            "competence": competence.isoformat(),
            "issuer_cnpj": issuer.value,
            "content": dict(content),
            "digest": digest,
        }
        return digest

    def record(
        self,
        table: str,
        record_id: str,
        version: int | None = None,
    ) -> dict[str, Any] | None:
        assert table == "fm_economy_snapshots"
        if version is not None:
            return self._shared.get((self._scope, record_id, version))
        matches = [
            v
            for (sc, rid, _ver), v in self._shared.items()
            if sc == self._scope and rid == record_id
        ]
        if not matches:
            return None
        return max(matches, key=lambda item: int(item["version"]))


def _entry() -> PresumedCreditAppropriationInput:
    return PresumedCreditAppropriationInput(
        document_access_key=ACCESS_KEY,
        item_number=1,
        tax_code="IBS",
        c_cred_pres="01",
        table_version="1.70",
        normative_reference="LC 214/2025 art. 168",
        base_amount=Decimal("1000.00"),
        credit_rate_pct=Decimal("2.5000"),
        reviewed_by="contador@fmtec",
        approval_reference="APR-A9-001",
        appropriation_channel="evento",
    )


def test_a9_appropriation_reversal_balance_and_tenant_isolation() -> None:
    backing: dict[tuple[tuple[str, ...], str, int], dict[str, Any]] = {}
    scope_a = ("fm-nfcore", "tenant-a", "unit-1", "homologation")
    store_a = _ScopedEconomyStoreDouble(scope_a, backing)
    scope_b = ("fm-nfcore", "tenant-b", "unit-1", "homologation")
    store_b = _ScopedEconomyStoreDouble(scope_b, backing)

    created = record_presumed_credit_appropriation(store_a, ISSUER, date(2027, 1, 1), _entry())
    assert created["version"] == 1
    assert created["appropriated_cents"] == 2500
    assert created["balance_cents"] == 2500
    assert created["status"] == "appropriated"

    # Unicidade: nao permite apropriar duas vezes a mesma chave/item/tributo/cCredPres
    with pytest.raises(FiscalValidationError, match="ja apropriado"):
        record_presumed_credit_appropriation(store_a, ISSUER, date(2027, 1, 1), _entry())

    # Isolamento de tenant (RLS): tenant-b nao enxerga registro de tenant-a
    with pytest.raises(FiscalValidationError, match="nao encontrado"):
        get_presumed_credit_balance(store_b, ISSUER, created["record_id"])

    # Estorno parcial 1
    rev1 = record_presumed_credit_reversal(
        store_a,
        ISSUER,
        date(2027, 1, 1),
        created["record_id"],
        PresumedCreditReversalInput(
            reversal_reference="EST-001",
            amount_cents=1000,
            reason="devolucao parcial",
            reviewed_by="contador@fmtec",
        ),
    )
    assert rev1["version"] == 2
    assert rev1["balance_cents"] == 1500
    assert rev1["status"] == "partially_reversed"

    # Estorno duplicado rejeitado
    with pytest.raises(FiscalValidationError, match="estorno duplicado"):
        record_presumed_credit_reversal(
            store_a,
            ISSUER,
            date(2027, 1, 1),
            created["record_id"],
            PresumedCreditReversalInput(
                reversal_reference="EST-001",
                amount_cents=500,
                reason="duplicado",
                reviewed_by="contador@fmtec",
            ),
        )

    # Estorno cumulativo acima do saldo rejeitado (1000 + 1600 > 2500)
    with pytest.raises(FiscalValidationError, match="excede o saldo"):
        record_presumed_credit_reversal(
            store_a,
            ISSUER,
            date(2027, 1, 1),
            created["record_id"],
            PresumedCreditReversalInput(
                reversal_reference="EST-002",
                amount_cents=1600,
                reason="estorno excessivo",
                reviewed_by="contador@fmtec",
            ),
        )

    # Estorno final exato zera saldo
    rev2 = record_presumed_credit_reversal(
        store_a,
        ISSUER,
        date(2027, 1, 1),
        created["record_id"],
        PresumedCreditReversalInput(
            reversal_reference="EST-003",
            amount_cents=1500,
            reason="devolucao complementar",
            reviewed_by="contador@fmtec",
        ),
    )
    assert rev2["version"] == 3
    assert rev2["balance_cents"] == 0
    assert rev2["status"] == "fully_reversed"

    bal = get_presumed_credit_balance(store_a, ISSUER, created["record_id"])
    assert bal["balance_cents"] == 0
    assert bal["reversals_count"] == 2


@pytest.mark.parametrize(
    ("change", "competence", "message"),
    [
        # Antes desta correcao, cada um destes lancamentos era gravado no registro.
        ({}, date(2026, 12, 1), "vigência"),
        ({"table_version": "RFB-2026.1"}, date(2027, 1, 1), "versão oficial"),
        ({"c_cred_pres": "02"}, date(2027, 1, 1), "documento"),
        ({"c_cred_pres": "99"}, date(2027, 1, 1), "inexistente"),
        ({"c_cred_pres": "07", "tax_code": "CBS"}, date(2027, 1, 1), "tributo"),
        ({"appropriation_channel": "documento"}, date(2027, 1, 1), "modalidade"),
    ],
)
def test_a9_ledger_refuses_what_the_official_ccredpres_table_does_not_allow(
    change: dict[str, Any], competence: date, message: str,
) -> None:
    from dataclasses import replace

    backing: dict[tuple[tuple[str, ...], str, int], dict[str, Any]] = {}
    store = _ScopedEconomyStoreDouble(("fm-nfcore", "tenant-a", "unit-1", "homologation"), backing)
    with pytest.raises(FiscalValidationError, match=message):
        record_presumed_credit_appropriation(store, ISSUER, competence, replace(_entry(), **change))
    assert backing == {}


def test_a9_ledger_records_the_official_table_it_checked() -> None:
    backing: dict[tuple[tuple[str, ...], str, int], dict[str, Any]] = {}
    store = _ScopedEconomyStoreDouble(("fm-nfcore", "tenant-a", "unit-1", "homologation"), backing)
    created = record_presumed_credit_appropriation(store, ISSUER, date(2027, 1, 1), _entry())
    content = store.record("fm_economy_snapshots", created["record_id"])["content"]
    assert content["official_table"] == {
        "artifact_id": "tabela_ccredpres_nfe",
        "version": "1.70",
        "sha256": "5afee01483e532b342700f8c2786f95ba6cf91a4e23ceccfbeb34bf1afef9ee1",
    }
    assert content["appropriation_channel"] == "evento"
    assert content["payment_declaration_required"] is True
    assert content["transmission_authorized"] is False
