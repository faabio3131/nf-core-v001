"""Portal contract parity through the extracted shared planning authority."""

from dataclasses import replace

import pytest

from kordena_fiscal.application.service import FiscalApplicationService
from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, TaxRegimeCode
from kordena_fiscal.gateway.nfse_nacional_homologation import NACIONAL_HOMOLOGATION_PROVIDER_ID
from kordena_fiscal.runtime.native_nfse_policy import POLICY_ENV
from kordena_fiscal.runtime.nfse_preparation_core import plan_nfse_preparation
from kordena_fiscal.web import native_nfse_preparation

from .test_native_nfse_preparation_http import (
    _TAKER_ADDRESS,
    TENANT,
    UNIT,
    _client,
    _database,
    _payload,
    _post,
)


@pytest.mark.parametrize(("provider", "city", "series"), [
    (NACIONAL_HOMOLOGATION_PROVIDER_ID, "3509205", None),
    ("osasco-rtc-homologation", "3534401", "R1"),
])
def test_portal_uses_shared_plan_and_preserves_durable_numbering(tmp_path, monkeypatch,
                                                              provider, city, series):
    monkeypatch.delenv(POLICY_ENV, raising=False)
    db = _database(
        tmp_path / "shared-portal.sqlite", issuer_ibge=city, provider_id=provider,
        tax_regime=TaxRegimeCode.SIMPLES_NACIONAL if series is None else TaxRegimeCode.NORMAL,
    )
    observed = []

    def observe(*args, **kwargs):
        plan = plan_nfse_preparation(*args, **kwargs)
        observed.append(plan)
        return plan

    monkeypatch.setattr(native_nfse_preparation, "plan_nfse_preparation", observe)
    payload = _payload() | _TAKER_ADDRESS | {
        "service_municipality_ibge": city,
        "source_id": "shared-core-portal",
        "competence_date": "2026-11-15",
    }
    with _client(db) as web:
        response = _post(web, payload)
        assert response.status_code == 200, response.text
        assert response.json()["transmitted"] is False
        assert len(observed) == 1
        plan = observed[0]
        assert plan.provider_id == provider
        assert plan.municipal_rps_series == series
        assert plan.document.dps_number is None
        scope = ExecutionScope(TENANT, UNIT, FiscalEnvironment.HOMOLOGATION, "read", "fm-nfcore")
        app = FiscalApplicationService(db)
        identifier = response.json()["document_id"]
        saved = app.load_prepared_nfse_authorization(scope, identifier)
        # Archive reads rebind the correlation of the document and issuer to
        # the authenticated read scope, not the original request correlation.
        assert (
            saved.document.scope.identity_partition_key
            == plan.document.scope.identity_partition_key
        )
        assert (
            saved.document.issuer.scope.identity_partition_key
            == plan.document.issuer.scope.identity_partition_key
        )
        expected = replace(
            plan.document, scope=scope, issuer=replace(plan.document.issuer, scope=scope),
        )
        if series is None:
            assert saved.document.dps_number == 1
            assert saved.document == replace(expected, dps_number=1)
            assert response.json()["numbering_authority"] == "national_dps_durable"
        else:
            assert saved.document == expected
            assert response.json()["numbering_authority"] == "municipal_rps_durable"
            original = app.load_sp4_original_rps(scope, identifier)
            assert original.rps_number == "1" and original.rps_series == series
        replay = _post(web, payload)
        assert replay.status_code == 200, replay.text
        assert replay.json()["replay"] is True
        assert replay.json()["document_id"] == identifier
        assert app.load_prepared_nfse_authorization(scope, identifier) == saved
