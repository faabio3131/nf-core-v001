"""ERP-14. Internal load, isolated partitions and deterministic fault recovery."""

import copy
import hashlib
import json
import os
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta

import pytest
from test_erp_ingress import (
    NOW,
    PROCESS_OPERATION,
    DurableFiscalOutboxWorker,
    ErpDurableIngress,
    ErpIngressError,
    ErpReviewHandler,
    FiscalOutboxStatus,
    FixedWindowRateLimiter,
    OutboxClaimSelection,
    PostgresFiscalDatabase,
    _page,
    _receive,
    _setup,
    _wire,
    build_erp_review_worker,
)

from kordena_fiscal.contingency.outbox import FiscalRetryPolicy
from kordena_fiscal.integrations.erp_pull import ErpPullCoordinator, ProviderBusy


def test_atomic_quota():
    limiter = FixedWindowRateLimiter(max_requests=10, window_seconds=60)
    with ThreadPoolExecutor(16) as pool:
        accepted = list(pool.map(lambda i: limiter.allow_all((str(i), "shared"), NOW), range(100)))
    assert sum(accepted) == 10
    assert limiter.counters() == dict(accepted=10, denied=90, active_buckets=11)
    assert limiter.allow_all(("fresh", "another"), NOW)
    assert limiter.allow_all(("fresh", "shared"), NOW + timedelta(minutes=2))
    assert not limiter.allow("old", NOW)
    assert limiter.counters()["active_buckets"] == 2


def test_account_across_installations(tmp_path):
    limiter = FixedWindowRateLimiter(max_requests=1, window_seconds=60)
    for tenant, unit, allowed in [("a", "1", True), ("a", "2", False), ("b", "2", True)]:
        path = tmp_path / (tenant + unit)
        path.mkdir()
        svc, _, _, _, security, _, binding, wire = _setup(
            path, partition=(tenant, unit, "synthetic-erp")
        )
        svc._limiter = limiter
        raw = _wire(wire, "event")
        if allowed:
            assert not _receive(svc, security, binding, "event", raw).semantic_replay
        else:
            with pytest.raises(ErpIngressError, match="rate exceeded"):
                _receive(svc, security, binding, "event", raw)


@pytest.mark.parametrize("fault", ["ok", "exhausted", "changed", "delay"])
def test_retry(tmp_path, fault):
    svc, runtime, authority, _, key, _, binding, wire = _setup(tmp_path)
    clock = [NOW]
    delays = []

    class Transport:
        calls = 0

        def transport(self, resolved):
            return self

        def fetch(self, request):
            self.calls += 1
            assert request.cursor is None
            if self.calls == 1:
                raise ProviderBusy(429, 7)
            if self.calls == 2:
                raise TimeoutError
            if self.calls == 3:
                raise ProviderBusy(503)
            raw = _page(binding, wire)
            return raw, key.sign(raw, now=clock[0])

    def wait(seconds):
        delays.append(seconds)
        if fault != "delay":
            clock[0] += timedelta(seconds=seconds)
        if fault == "changed":
            authority.selection = replace(authority.selection, configuration_revision=2)

    t = Transport()
    c = ErpPullCoordinator(runtime, svc, t, receipt_clock=lambda: clock[0])
    args = binding.scope, binding.installation_id, "api", "history", 0

    def pull():
        return c.pull_resilient(
            *args,
            policy=FiscalRetryPolicy(max_attempts=3 if fault == "exhausted" else 4),
            wait=wait,
        )

    if fault == "ok":
        assert len(pull().records) == 1 and delays == [7, 10, 20]
    else:
        with pytest.raises(ProviderBusy if fault == "exhausted" else ErpIngressError):
            pull()
        assert t.calls == (3 if fault == "exhausted" else 1)


@pytest.fixture(params=["sqlite", "postgres"])
def world(tmp_path, request):
    db = None
    if request.param == "postgres":
        if not (dsn := os.getenv("NFCORE_TEST_POSTGRES_DSN")):
            pytest.skip("requires PostgreSQL")
        db = PostgresFiscalDatabase(dsn)
    try:
        yield _setup(tmp_path, quota=500, database=db, unique_tenant=True)
    finally:
        if db is not None:
            db.close()


def test_60_months(world):
    svc, runtime, authority, auth, key, db, b, wire = world
    start = time.monotonic()
    expected = hashlib.sha256()
    actual = hashlib.sha256()

    class Transport:
        def transport(self, resolved):
            return self

        def fetch(self, r):
            n = r.sequence
            assert r.cursor == (f"p{n}" if n else None)
            data = copy.deepcopy(wire)
            data["competence"] = f"{2022 + n // 12}-{n % 12 + 1:02}"
            data["source"]["source_version"] = str(n + 1)
            row = json.loads(_wire(data, "api", f"month-{n}"))
            raw = _page(
                b,
                wire,
                sequence=n,
                cursor=r.cursor,
                next_cursor=f"p{n + 1}" if n < 59 else None,
                records=[row],
            )
            return raw, key.sign(raw, now=NOW)

    args = b.scope, b.installation_id, "api", "history"
    tracemalloc.start()
    try:
        for n in range(60):
            if n in (0, 30):
                svc = ErpDurableIngress(
                    runtime,
                    db,
                    auth,
                    limiter=FixedWindowRateLimiter(max_requests=100, window_seconds=60),
                )
                pull = ErpPullCoordinator(runtime, svc, Transport())
            page = pull.pull_next(*args, n, now=NOW)
            assert not page.replay and len(page.records) == 1
            expected.update(page.records[0].outbox_entry_id.encode())
            results = build_erp_review_worker(db, authority, b.scope, lambda: NOW).run_once(now=NOW)
            assert len(results) == 1 and results[0].status is FiscalOutboxStatus.SUCCEEDED
            actual.update(results[0].entry_id.encode())
        assert pull.pull_next(*args, 60, now=NOW) is None
        assert actual.digest() == expected.digest()
        print(
            "backfill60",
            type(db).__name__,
            round(time.monotonic() - start, 3),
            tracemalloc.get_traced_memory()[1],
        )
    finally:
        tracemalloc.stop()


def test_restart_after_commit(world):
    svc, _, authority, _, key, db, b, wire = world
    receipt = _receive(svc, key, b, "api", _wire(wire, "api"))
    handler = ErpReviewHandler(db, authority, b.scope, lambda: NOW)

    class Crash(BaseException):
        pass

    class Interrupted:
        def dispatch(self, entry):
            handler.dispatch(entry)
            raise Crash

    worker = DurableFiscalOutboxWorker(
        uow_factory=db,
        handler=Interrupted(),
        claim_selection=OutboxClaimSelection(b.scope, frozenset({PROCESS_OPERATION})),
    )
    with pytest.raises(Crash):
        worker.run_once(now=NOW, lease_duration=timedelta(seconds=5))
    later = NOW + timedelta(seconds=6)

    def restart(_):
        return build_erp_review_worker(db, authority, b.scope, lambda: later).run_once(now=later)

    with ThreadPoolExecutor(2) as pool:
        results = [row for batch in pool.map(restart, range(2)) for row in batch]
    assert len(results) == 1 and results[0].status is FiscalOutboxStatus.SUCCEEDED
    with db() as uow:
        assert uow.inbox.get(receipt.semantic_entry_id).version == 2


def test_aggregate_only_metrics():
    from kordena_fiscal.runtime.erp_metrics import register_erp_admission
    from kordena_fiscal.runtime.observability import MetricsRegistry

    registry = MetricsRegistry()
    limiter = FixedWindowRateLimiter(max_requests=1,window_seconds=60)
    register_erp_admission(registry,limiter)
    for _ in range(2):
        limiter.allow_all(("synthetic-account","synthetic-tenant"),NOW)
    first = registry.as_dicts()
    assert len(first)==3 and registry.as_dicts()==first
    assert "synthetic" not in json.dumps(first)
    assert sorted(row["value"] for row in first)==[1,1,2]
