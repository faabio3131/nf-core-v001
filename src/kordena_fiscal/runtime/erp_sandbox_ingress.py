"""Opt-in ERP-06 internal sandbox HTTP composition. No default mount."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from kordena_fiscal.domain import ExecutionScope, FiscalEnvironment, FiscalValidationError
from kordena_fiscal.events.inbox import InboxConflictError
from kordena_fiscal.integrations.erp_contract import MAX_ENVELOPE_BYTES, ErpContractError
from kordena_fiscal.integrations.erp_ingress import (
    ErpDurableIngress,
    ErpIngressError,
    ErpMappingAuthority,
)
from kordena_fiscal.integrations.erp_mapping import MappingReview
from kordena_fiscal.security.s2s import WebhookSignature, WebhookSignatureError


class ErpIngressScopeAuthority(Protocol):
    """Resolve the canonical scope from trusted installation configuration.

    Route identifiers locate an installation. Neither the body nor an HTTP
    scope header can create or extend fiscal authority.
    """

    def resolve_scope(
        self, installation_id: str, operation_id: str,
    ) -> ExecutionScope | None: ...


def build_erp_sandbox_ingress(
    ingress: ErpDurableIngress,
    scopes: ErpIngressScopeAuthority,
    clock: Callable[[], datetime],
    *,
    enabled: bool = False,
    mappings: ErpMappingAuthority | None = None,
) -> APIRouter:
    router = APIRouter()
    if enabled is not True:
        return router

    @router.post(
        "/internal/erp-sync/v1/installations/{installation_id}/operations/{operation_id}/{channel}",
        status_code=202, include_in_schema=False,
    )
    async def receive(
        installation_id: str, operation_id: str, channel: str, request: Request,
    ) -> dict[str, object]:
        modes = {"api": "api", "events": "event", "batch": "batch"}
        if channel not in {*modes, "mapped-api", "mapped-events", "mapped-batch", "pages"}:
            raise HTTPException(404, "ERP ingress route unavailable")
        if len(installation_id) > 128 or len(operation_id) > 128:
            raise HTTPException(404, "ERP ingress unavailable")
        scope = await run_in_threadpool(scopes.resolve_scope, installation_id, operation_id)
        if scope is None or scope.environment is not FiscalEnvironment.HOMOLOGATION:
            raise HTTPException(404, "ERP ingress unavailable")
        signatures = request.headers.getlist("X-NFCore-ERP-Signature")
        if len(signatures) != 1:
            raise HTTPException(401, "ERP signature required")
        try:
            signature = WebhookSignature.parse(signatures[0])
        except (WebhookSignatureError, FiscalValidationError, ValueError):
            raise HTTPException(401, "ERP signature invalid") from None
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_ENVELOPE_BYTES:
                raise HTTPException(413, "ERP ingress exceeds size limit")
            body.extend(chunk)
        raw = bytes(body)
        now = clock()
        try:
            if channel == "pages":
                page = await run_in_threadpool(
                    ingress.receive_page, scope, installation_id, operation_id,
                    raw, signature, now=now,
                )
                return {
                    "status": "persisted", "checkpoint_id": page.checkpoint_id,
                    "sequence": page.sequence, "next_cursor": page.next_cursor,
                    "replay": page.replay,
                    "records": [asdict(receipt) for receipt in page.records],
                }
            if channel.startswith("mapped-"):
                if mappings is None:
                    raise HTTPException(404, "ERP mapping unavailable")
                mapped = await run_in_threadpool(
                    ingress.receive_mapped, scope, installation_id, operation_id,
                    raw, signature, now=now, mappings=mappings,
                    expected_delivery_mode=modes[channel.removeprefix("mapped-")],
                )
                if isinstance(mapped, MappingReview):
                    raise HTTPException(422, "ERP mapping requires review")
                receipt = mapped
            else:
                receipt = await run_in_threadpool(
                    ingress.receive, scope, installation_id, operation_id,
                    raw, signature, now=now, expected_delivery_mode=modes[channel],
                )
        except WebhookSignatureError:
            raise HTTPException(401, "ERP signature invalid") from None
        except InboxConflictError:
            raise HTTPException(409, "ERP delivery or semantic conflict") from None
        except ErpIngressError as exc:
            if str(exc) == "ERP installation ingress rate exceeded":
                raise HTTPException(429, "ERP ingress quota exceeded") from None
            raise HTTPException(422, "ERP ingress rejected") from None
        except (ErpContractError, FiscalValidationError):
            raise HTTPException(422, "ERP contract or binding rejected") from None
        return {"status": "persisted_review_required", **asdict(receipt)}

    return router
