"""Explicit internal Olist composition; no routes, scheduler or live activation.

The caller supplies a controlled HTTPS connection and one shared read budget.
The existing authority and OAuth receipt are rechecked for every wire operation,
including enrichment. ERP-06 is still the sole consumed-page checkpoint.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from functools import partial
from http.client import HTTPSConnection

from kordena_fiscal.connectors.olist_v3_api import (
    OlistSandboxAccountReadBudget,
    OlistV3ReadClient,
    decode_olist_object,
    positive_id,
)
from kordena_fiscal.domain import FiscalEnvironment
from kordena_fiscal.integrations.erp_ingress import MAX_PAGE_RECORDS, ErpDurableIngress
from kordena_fiscal.integrations.erp_registry import (
    ErpConnectorRuntime,
    ErpInstallationSelection,
    ResolvedErpConnector,
)
from kordena_fiscal.integrations.olist_oauth_lifecycle import OlistSandboxOAuthLifecycle
from kordena_fiscal.integrations.olist_v3 import (
    OLIST_KEY,
    OLIST_SANDBOX_SHA256,
    OlistReviewRequired,
)
from kordena_fiscal.integrations.olist_v3_pull import (
    OlistCollectedDetail,
    OlistCollectedPage,
    OlistSandboxPull,
)
from kordena_fiscal.persistence.ports import FiscalUnitOfWorkFactory
from kordena_fiscal.security.s2s import WebhookSecurity

_OPERATIONS = {
    "product": ("read-product", "product"),
    "partner": ("read-partner", "contact"),
    "sale": ("read-sale", "order"),
}


class OlistAuthenticatedSnapshotSource:
    """Compose existing credential, wire and page ports, internal-only."""

    def __init__(
        self, runtime: ErpConnectorRuntime, oauth: OlistSandboxOAuthLifecycle,
        budget: OlistSandboxAccountReadBudget, clock: Callable[[], datetime], *,
        connection_factory: Callable[..., HTTPSConnection],
        runtime_environment: str, enabled: bool = False,
        customer_proof: Callable[[ErpInstallationSelection, bytes], bool] | None = None,
    ) -> None:
        self._runtime = runtime
        self._oauth = oauth
        self._budget = budget
        self._clock = clock
        self._connection_factory = connection_factory
        self._environment = runtime_environment
        self._enabled = enabled is True
        self._customer_proof = customer_proof

    def _now(self) -> datetime:
        now = self._clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise OlistReviewRequired("Olist collection clock invalid")
        return now

    def _check(self, resolved: ResolvedErpConnector, operation: str) -> None:
        selection = resolved.selection
        binding = selection.binding
        if (
            not self._enabled or self._environment not in {"test", "development"}
            or binding.scope.environment is not FiscalEnvironment.HOMOLOGATION
            or resolved.descriptor.key != OLIST_KEY
            or resolved.descriptor.manifest_sha256 != OLIST_SANDBOX_SHA256
            or resolved.operation.delivery_mode != "api"
        ):
            raise OlistReviewRequired("Olist authenticated source disabled")
        self._now()
        current = self._runtime.resolve_facts(
            binding.scope, binding.installation_id, operation,
        )
        if (
            current.selection != selection or current.descriptor != resolved.descriptor
            or current.operation.operation_id != operation
        ):
            raise OlistReviewRequired("Olist source authorization changed")

    def _client(
        self, resolved: ResolvedErpConnector, operation: str,
    ) -> tuple[OlistV3ReadClient, str]:
        self._check(resolved, operation)
        binding = resolved.selection.binding
        token = self._oauth.access_token(
            binding.scope, binding.installation_id, expected_selection=resolved.selection,
        )
        self._check(resolved, operation)
        client = OlistV3ReadClient(
            connection_factory=self._connection_factory, budget=self._budget,
            account_id=binding.external_account_id,
            before_send=partial(self._check, resolved, operation),
        )
        return client, token

    def _detail(
        self, resolved: ResolvedErpConnector, operation: str, kind: str, identifier: int,
    ) -> bytes:
        client, token = self._client(resolved, operation)
        raw = client.detail(kind, identifier, token)
        self._check(resolved, operation)
        return raw

    def company(self, resolved: ResolvedErpConnector) -> bytes:
        if resolved.operation.operation_id != "read-company":
            raise OlistReviewRequired("Olist company operation differs")
        client, token = self._client(resolved, "read-company")
        raw = client.company(token, expected_cnpj=resolved.selection.binding.external_company_id)
        self._check(resolved, "read-company")
        return raw

    def _collect_detail(
        self, resolved: ResolvedErpConnector, kind: str, operation: str,
        resource: str, identifier: int,
    ) -> OlistCollectedDetail:
        raw = self._detail(resolved, operation, resource, identifier)
        captured = self._now()
        competence = captured.strftime("%Y-%m")
        products: dict[int, bytes] | None = None
        customer = False
        if kind == "sale":
            value = decode_olist_object(raw)
            items = value.get("itens")
            order_date = value.get("data")
            if not isinstance(items, list) or not 1 <= len(items) <= 500:
                raise OlistReviewRequired("Olist sale items invalid")
            if not isinstance(order_date, str):
                raise OlistReviewRequired("Olist order date invalid")
            try:
                competence = date.fromisoformat(order_date).isoformat()[:7]
            except ValueError:
                raise OlistReviewRequired("Olist order date invalid") from None
            products = {}
            for item in items:
                product = item.get("produto") if isinstance(item, dict) else None
                product_id = positive_id(product.get("id") if isinstance(product, dict) else None)
                if product_id not in products:
                    products[product_id] = self._detail(
                        resolved, "read-product", "product", product_id,
                    )
        elif kind == "partner":
            if (
                self._customer_proof is None
                or self._customer_proof(resolved.selection, raw) is not True
            ):
                raise OlistReviewRequired("Olist customer relationship not verified")
            customer = True
        self._check(resolved, operation)
        observed = self._now()
        if observed < captured:
            raise OlistReviewRequired("Olist collection clock regressed")
        return OlistCollectedDetail(raw, captured, observed, competence, products, customer)

    def collect(
        self, resolved: ResolvedErpConnector, kind: str, *, limit: int, offset: int,
    ) -> OlistCollectedPage:
        declared = _OPERATIONS.get(kind)
        if declared is None or declared[0] != resolved.operation.operation_id:
            raise OlistReviewRequired("Olist source operation differs")
        if (
            type(limit) is not int or not 1 <= limit <= MAX_PAGE_RECORDS
            or type(offset) is not int or not 0 <= offset <= 2_147_483_647
        ):
            raise OlistReviewRequired("Olist collection bounds invalid")
        operation, resource = declared
        self._check(resolved, operation)
        if kind == "sale":
            self._check(resolved, "read-product")
        if kind == "partner" and self._customer_proof is None:
            raise OlistReviewRequired("Olist customer proof is unavailable")
        client, token = self._client(resolved, operation)
        page = client.page(resource, token, limit=limit, offset=offset)
        self._check(resolved, operation)
        details = tuple(
            self._collect_detail(resolved, kind, operation, resource, identifier)
            for identifier in page.ids
        )
        self._check(resolved, operation)
        return OlistCollectedPage(page.raw, details)

    def pull(
        self, ingress: ErpDurableIngress, security: WebhookSecurity,
        factory: FiscalUnitOfWorkFactory, *, limit: int = 20,
    ) -> OlistSandboxPull:
        """Authenticated composition always uses existing durable capture."""
        if not self._enabled or self._environment not in {"test", "development"}:
            raise OlistReviewRequired("Olist authenticated pull disabled")
        self._now()
        return OlistSandboxPull(
            self._runtime, ingress, self, security, self._clock,
            limit=limit, capture_factory=factory,
        )
