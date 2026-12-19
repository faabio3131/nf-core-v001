from dataclasses import replace
from datetime import date, datetime

import pytest

from kordena_fiscal.domain.errors import FiscalValidationError
from kordena_fiscal.domain.payroll import Engagement, EngagementKind, PayBasis, WorkerLinks
from kordena_fiscal.domain.primitives import ExecutionScope, FiscalEnvironment

SCOPE = ExecutionScope("t", "u", FiscalEnvironment.HOMOLOGATION, "request", "host")
DAY = date(2026, 12, 15)
BASE = Engagement(
    SCOPE, "worker", "contract", EngagementKind.CLT, frozenset({PayBasis.HOURLY}), DAY
)


@pytest.mark.parametrize("kind", list(EngagementKind))
def test_parallel_links_and_independent_pay_components(kind):
    other = replace(
        BASE,
        scope=replace(SCOPE, correlation_id="retry"),
        contract_id="second",
        kind=kind,
        bases=frozenset({PayBasis.HOURLY, PayBasis.COMMISSION}),
        end=DAY,
    )
    links = WorkerLinks(SCOPE, "worker", (BASE, other))
    assert links.active_on(DAY) == (BASE, other)
    assert links.active_on(date(2026, 12, 16)) == (BASE,)
    assert links.active_on(date(2026, 12, 14)) == ()


@pytest.mark.parametrize(
    "change",
    [
        {"tenant_id": "other"},
        {"unit_id": "other"},
        {"host_namespace": "other"},
        {"host_namespace": None},
        {"environment": FiscalEnvironment.PRODUCTION},
    ],
)
def test_reject_cross_partition(change):
    with pytest.raises(FiscalValidationError):
        WorkerLinks(SCOPE, "worker", (replace(BASE, scope=replace(SCOPE, **change)),))


@pytest.mark.parametrize(
    "change",
    [
        {"worker_id": "other"},
        {"contract_id": " contract "},
        {"kind": "clt"},
        {"bases": frozenset()},
        {"bases": {"hourly"}},
        {"bases": frozenset({"hourly"})},
        {"start": datetime(2026, 12, 15)},
        {"end": date(2026, 12, 14)},
        {"contract_id": " "},
    ],
)
def test_reject_wrong_worker_duplicate_or_invalid_link(change):
    with pytest.raises(FiscalValidationError):
        WorkerLinks(SCOPE, "worker", (BASE, replace(BASE, **({"contract_id": "new"} | change))))
