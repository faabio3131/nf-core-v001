"""Container entrypoint for the FM NFCORE worker process.

The worker validates durable production dependencies before doing work. Continuous
execution requires an explicit handler registry; an empty/unconfigured registry fails
closed instead of idling forever or consuming unknown jobs. The CI ``ONESHOT`` probe
continues to validate database/migration readiness without dispatching any operation.
"""

from __future__ import annotations

import os
import signal
from collections.abc import Callable, Mapping
from pathlib import Path
from threading import Event

from kordena_fiscal.contingency import FiscalOutboxHandler
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.tenant_access import system_access

from .bling_multi_worker import BlingMultiTenantWorkerComposition
from .config import RuntimeConfigurationError, RuntimeSettings
from .production_multi_gsm import MultiTenantGsmWorkerComposition
from .worker_composition import (
    ScopedWorkerHandlerComposition,
    WorkerWebhookDependencies,
    build_canonical_worker_handlers,
    build_production_worker_runtime,
)
from .worker_health import HEALTH_PATH, WorkerHealthPublisher

WorkerHandlers = (
    Mapping[str, FiscalOutboxHandler]
    | ScopedWorkerHandlerComposition
    | MultiTenantGsmWorkerComposition
    | BlingMultiTenantWorkerComposition
)
WorkerHandlerFactory = Callable[[PostgresFiscalDatabase, RuntimeSettings], WorkerHandlers]


def _oneshot_requested() -> bool:
    return os.environ.get("NFCORE_WORKER_ONESHOT", "").strip().lower() == "true"


def run(
    *,
    handler_factory: WorkerHandlerFactory | None = None,
    webhook: WorkerWebhookDependencies | None = None,
    health_path: Path = HEALTH_PATH,
) -> int:
    # The worker drains every tenant's outbox: it is the named cross-tenant
    # "worker" path under tenant RLS, never the table owner.
    with system_access("worker"):
        return _run(handler_factory=handler_factory, webhook=webhook, health_path=health_path)


def _run(
    *,
    handler_factory: WorkerHandlerFactory | None,
    webhook: WorkerWebhookDependencies | None,
    health_path: Path,
) -> int:
    stop = Event()
    publisher = WorkerHealthPublisher(stop, path=health_path)
    previous = {}

    def request_stop(_signum: int, _frame: object) -> None:
        stop.set()

    try:
        # Install before bootstrap and never clear an already received signal.
        for signum in (signal.SIGTERM, signal.SIGINT):
            previous[signum] = signal.signal(signum, request_stop)
        publisher.start()
        settings = RuntimeSettings.from_environ()
        if settings.persistence_backend != "postgres":
            raise RuntimeConfigurationError(
                "durable worker runtime requires PostgreSQL persistence"
            )
        assert settings.database_url is not None

        # Gate the continuous process before even opening the database. A Railway
        # deployment that lacks the approved signing/handler composition must not
        # masquerade as a healthy worker or attempt any startup database work.
        # ONESHOT remains a dedicated read-only dependency probe in staging CI.
        oneshot = _oneshot_requested()
        if not oneshot and not stop.is_set():
            if handler_factory is not None and webhook is not None:
                raise RuntimeConfigurationError("worker must use one handler composition source")
            if handler_factory is None and webhook is None:
                raise RuntimeConfigurationError(
                    "continuous worker requires an explicitly configured handler factory "
                    "or canonical webhook signing dependencies"
                )
            if handler_factory is not None and not callable(handler_factory):
                raise RuntimeConfigurationError("worker handler factory is invalid")
            if webhook is not None and not isinstance(webhook, WorkerWebhookDependencies):
                raise RuntimeConfigurationError("worker webhook signing dependencies are invalid")

        database = PostgresFiscalDatabase(settings.database_url)
        try:
            if settings.is_production_like:
                if os.environ.get("NFCORE_BLING_INSTALLATIONS_ENABLED") == "true":
                    database.require_current_schema(require_bling=True)
                else:
                    database.require_current_schema()
            else:
                database.initialize()
            with database.connection() as connection:
                connection.execute("SELECT 1").fetchone()

            # ONESHOT probes dependencies only and never publishes continuous readiness.
            # A signal received during bootstrap must not be lost or followed by a claim.
            if oneshot or stop.is_set():
                return 0

            handler_composition = (
                handler_factory(database, settings)
                if handler_factory is not None
                else build_canonical_worker_handlers(uow_factory=database, webhook=webhook)
            )
            # Opt-in multi-tenant mode owns one process and cycles over dynamic,
            # individually authorized exact partitions using the existing Worker.
            if isinstance(
                handler_composition,
                (MultiTenantGsmWorkerComposition, BlingMultiTenantWorkerComposition),
            ):
                publisher.attach(handler_composition.health)
                handler_composition.run_forever(stop)
                return 0

            claim_selection = None
            if isinstance(handler_composition, ScopedWorkerHandlerComposition):
                handlers = handler_composition.handlers
                claim_selection = handler_composition.claim_selection
            else:
                handlers = handler_composition
            composition = build_production_worker_runtime(
                uow_factory=database,
                handlers=handlers,
                environment=settings.environment.value,
                claim_selection=claim_selection,
            )
            publisher.attach(composition.health)
            composition.runtime.run_forever(stop)
            return 0
        finally:
            database.close()
    finally:
        # Restore caller signal dispositions even after configuration/DB failure.
        try:
            publisher.close()
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)


def main() -> int:
    # The existing container CMD uses this entrypoint. ONESHOT is exclusively a
    # dependency probe; no signing handler can be silently replaced by a stub.
    if _oneshot_requested():
        return run()
    connector = os.environ.get("NFCORE_WORKER_CONNECTOR", "").strip()
    if connector:
        if os.environ.get("NFCORE_WORKER_GSM_MODE"):
            raise RuntimeConfigurationError("ambiguous worker connector")
        if connector == "bling-multi":
            from .bling_multi_worker import build_bling_multi_worker

            return run(handler_factory=lambda database, settings: build_bling_multi_worker(
                database, settings, os.environ,
            ))
        if connector != "bling" or os.environ.get("NFCORE_BLING_INSTALLATIONS_ENABLED") == "true":
            raise RuntimeConfigurationError("ambiguous or unsupported worker connector")
        from .bling_worker import build_bling_worker

        return run(handler_factory=lambda database, settings: build_bling_worker(
            database, os.environ,
        ))
    if os.environ.get("NFCORE_ENVIRONMENT") == "production" and os.environ.get(
        "NFCORE_WORKER_LOCAL_VAULT_MODE"
    ):
        if os.environ.get("NFCORE_WORKER_GSM_MODE"):
            raise RuntimeConfigurationError("ambiguous worker secret backend")
        from .production_local_vault import production_local_vault_worker_handler_factory

        return run(handler_factory=production_local_vault_worker_handler_factory(os.environ))
    if os.environ.get("NFCORE_ENVIRONMENT") == "production":
        from .production_gsm import production_worker_handler_factory
        from .production_multi_gsm import MULTI_MODE, production_multi_worker_handler_factory

        if os.environ.get("NFCORE_WORKER_GSM_MODE") == MULTI_MODE:
            return run(handler_factory=production_multi_worker_handler_factory())
        return run(handler_factory=production_worker_handler_factory())
    from .worker_staging_gsm_bootstrap import staging_gsm_handler_factory

    return run(handler_factory=staging_gsm_handler_factory())


if __name__ == "__main__":
    raise SystemExit(main())
