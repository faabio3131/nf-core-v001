"""Opt-in regression pass of the PostgreSQL suites with tenant RLS v27 enforced.

With ``NFCORE_TEST_TENANT_RLS=true`` (and the CI-provisioned restricted roles in
``NFCORE_TENANT_RLS_RUNTIME_ROLE`` / ``NFCORE_TENANT_RLS_SYSTEM_ROLE``) every
``PostgresFiscalDatabase`` enforces tenant RLS. Test *fixtures* seed data as the
named ``bootstrap`` system purpose, exactly like process start-up; HTTP requests
served by the app open their own request scope and must bind a tenant or a named
system purpose themselves, so any unbound runtime path fails the pass.
"""

from __future__ import annotations

import contextvars
import os
import threading
from collections.abc import Iterator

import pytest

_TENANT_RLS_PASS = os.environ.get("NFCORE_TEST_TENANT_RLS") == "true"

if _TENANT_RLS_PASS:
    os.environ["NFCORE_TENANT_RLS_ENABLED"] = "true"

    # Tests start raw threads to race workers and requests. In production those
    # paths run inside a request (Starlette copies the context into its threadpool)
    # or inside the worker's ``system_access("worker")``; plain threads would drop
    # the context instead. Threads started by a test therefore inherit the access
    # of the code that started them, exactly like ``run_in_threadpool``.
    _original_start = threading.Thread.start

    def _start_with_context(self: threading.Thread) -> None:
        context = contextvars.copy_context()
        run = self.run
        self.run = lambda: context.run(run)  # type: ignore[method-assign]
        _original_start(self)

    threading.Thread.start = _start_with_context  # type: ignore[method-assign]


@pytest.fixture(autouse=True)
def _tenant_rls_test_seeding() -> Iterator[None]:
    if not _TENANT_RLS_PASS:
        yield
        return
    from kordena_fiscal.tenant_access import system_access

    with system_access("bootstrap"):
        yield
