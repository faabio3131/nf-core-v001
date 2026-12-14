"""Isolated PostgreSQL only. Run with PYTHONPATH=src python tests/contracts/erp14_load.py."""

import copy
import hashlib
import json
import math
import os
import resource
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Lock
from uuid import uuid4

import psycopg
from test_erp_ingress import (
    NOW,
    FiscalOutboxStatus,
    FixedWindowRateLimiter,
    PostgresFiscalDatabase,
    _receive,
    _setup,
    _wire,
    build_erp_review_worker,
)


def percentiles(values):
    ordered = sorted(values)
    return {
        str(n): round(ordered[math.ceil(len(values) * n / 100) - 1] * 1000, 3) for n in (50, 95, 99)
    }


def run():
    if not __debug__ or os.environ.get("ERP14_ISOLATED") != "yes":
        raise RuntimeError("Requires isolated test database and assertions")
    dsn = os.environ["NFCORE_TEST_POSTGRES_DSN"]
    full = "--full" in sys.argv
    seconds, burst = (1800, 60) if full else (4, 2)
    db = PostgresFiscalDatabase(dsn, max_pool_size=16)
    db.initialize()
    run_id = uuid4().hex
    limiter = FixedWindowRateLimiter(max_requests=300, window_seconds=60)
    partitions = []
    for i in range(20):
        tenant = f"load-{run_id}-{i // 2}"
        part = (tenant, f"unit-{i % 2}", f"synthetic-{i % 2}")
        s, _, a, _, k, _, b, w = _setup(None, database=db, partition=part, initialize=False)
        s._limiter = limiter
        partitions.append((Lock(), s, a, k, b, w))
    accepted = []
    finished = []
    seen = set()
    replayed = 0
    mutex = Lock()
    maximum = 0
    waits = 0

    def event(i, planned):
        nonlocal replayed
        lock, s, a, k, b, template = partitions[i % 20]
        with lock:
            w = copy.deepcopy(template)
            # Reverse adjacent source versions per partition.
            seq = (i // 20) ^ 1
            w["source"]["source_version"] = str(seq + 1)
            packet = _wire(w, "event", f"event-{i}")
            now = NOW + timedelta(seconds=planned - t0)
            result = _receive(s, k, b, "event", packet, now=now)
            ack = time.monotonic()
            assert not result.semantic_replay and not result.delivery_replay
            replay = (i % 20 + i // 20) % 10 == 0
            if replay:
                other = _receive(s, k, b, "event", packet, now=now)
                assert other.delivery_replay and other.outbox_entry_id == result.outbox_entry_id
            worker = build_erp_review_worker(db, a, b.scope, lambda: now)
            rows = worker.run_once(now=now)
            assert len(rows) == 1 and rows[0].entry_id == result.outbox_entry_id
            assert rows[0].status is FiscalOutboxStatus.SUCCEEDED
            assert rows[0].completion_reference == "erp-review-required:" + result.semantic_entry_id
            with db() as uow:
                stored = uow.inbox.get(result.semantic_entry_id)
                assert stored.version == 2
                assert stored.scope.identity_material == b.scope.identity_material
            with mutex:
                assert result.outbox_entry_id not in seen
                seen.add(result.outbox_entry_id)
                replayed += int(replay)
                accepted.append(ack - planned)
                finished.append(time.monotonic() - planned)

    with psycopg.connect(dsn, autocommit=True) as monitor, ThreadPoolExecutor(12) as pool:
        t0 = time.monotonic()
        cpu = time.process_time()
        for duration, rate in [(seconds, 10), (burst, 50)]:
            start = time.monotonic()
            offset = len(seen)
            pending = set()
            accepted.clear()
            finished.clear()
            for j in range(duration * rate):
                target = start + j / rate
                time.sleep(max(0, target - time.monotonic()))
                pending.add(pool.submit(event, offset + j, target))
                done = {f for f in pending if f.done()}
                for f in done:
                    f.result()
                pending -= done
                maximum = max(maximum, len(pending))
                assert maximum <= 500
                if j % (rate * 30) == 0:
                    waits = max(
                        waits,
                        monitor.execute(
                            "SELECT count(*) FROM pg_locks WHERE NOT granted"
                        ).fetchone()[0],
                    )
                    print("progress", offset + j, maximum, flush=True)
            for f in pending:
                f.result()
            drain = max(0, time.monotonic() - start - duration)
            latency = percentiles(accepted)
            completed = percentiles(finished)
            print(
                json.dumps(
                    dict(
                        seconds=duration,
                        rate=rate,
                        ack_ms=latency,
                        review_ms=completed,
                        drain_s=drain,
                        max_inflight=maximum,
                        waiting_locks_sample_max=waits,
                        wall_s=time.monotonic() - t0,
                        cpu_s=time.process_time() - cpu,
                        rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    )
                ),
                flush=True,
            )
            assert latency["95"] <= 500 and latency["99"] <= 2000 and completed["95"] <= 60000
            assert drain <= 300 and len(finished) == duration * rate
        assert len(seen) == seconds * 10 + burst * 50 and replayed == len(seen) // 10
        stats = monitor.execute(
            "SELECT xact_commit,deadlocks,pg_database_size(current_database()) "
            "FROM pg_stat_database WHERE datname=current_database()"
        ).fetchone()
        print(
            json.dumps(
                dict(
                    processed=len(seen),
                    replays=replayed,
                    quota=limiter.counters(),
                    commits_deadlocks_bytes=stats,
                    receipt_digest=hashlib.sha256("".join(sorted(seen)).encode()).hexdigest(),
                )
            )
        )
    db.close()


if __name__ == "__main__":
    run()
