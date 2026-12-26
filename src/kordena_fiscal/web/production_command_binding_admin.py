"""Platform-admin-only production binding of the Command events signing secret.

The NFCore receiver of `/v1/commercial/command/events` verifies the Command
signature with a secret that lives in Google Secret Manager (GSM). Production
needs two durable records that point at it, and this route is the governed way
to write them: the pinned GSM secret binding and the `fm_command_bindings`
row that names the key id.

No secret value passes through here: the owner adds the GSM secret version
outside the application, and this route records references only. It is off by
default (NFCORE_PRODUCTION_COMMAND_BINDING_ADMIN=platform-admin-v1), production
only, and requires a signed-in platform administrator with a valid CSRF token.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request

from kordena_fiscal.control_plane.models import AdminPrincipal, ControlPlanePermission
from kordena_fiscal.persistence.command_commercial import CommandCommercialStore
from kordena_fiscal.persistence.ports import FiscalPersistenceError
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.product.command_commercial import CommandBinding
from kordena_fiscal.product.commercial_fulfillment import CommercialFulfillmentError
from kordena_fiscal.runtime.production_gsm import production_config
from kordena_fiscal.runtime.secret_manager import SecretBindingAdministration
from kordena_fiscal.security.human_identity import HumanIdentityService
from kordena_fiscal.security.secret_binding import SecretBinding
from kordena_fiscal.security.secrets import SecretResolutionError
from kordena_fiscal.web.portal_api import _csrf
from kordena_fiscal.web.pricing_admin import _platform_actor

ADMIN_FLAG = "NFCORE_PRODUCTION_COMMAND_BINDING_ADMIN"
ADMIN_MODE = "platform-admin-v1"
PROVIDER_ID = "google-secret-manager"
WORKLOAD_ID = "nfcore-api"
PRODUCT_ID = "nfcore"
ENVIRONMENT = "production"
COMMAND_MODE = "scoped-production-command-gsm-v1"
# A binding is a rotation unit, not a permanent credential.
MAX_LIFETIME = timedelta(days=400)
_FIELDS = frozenset({
    "key_id", "binding_id", "reference_id", "resource", "cloud_version",
    "secret_version", "not_after", "enabled",
    "secret_expected_revision", "command_expected_revision",
})
_SECRET_ID = re.compile(r"[A-Za-z0-9_-]{1,255}")


def _int(value: object, *, minimum: int) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError
    return value


def create_production_command_binding_router(
    identity: HumanIdentityService,
    administration: SecretBindingAdministration,
    database: PostgresFiscalDatabase,
    *,
    store: CommandCommercialStore | None = None,
    verifier: Callable[[PostgresFiscalDatabase, Mapping[str, str]], object] | None = None,
    environ: Mapping[str, str] | None = None,
    clock: Callable[[], datetime] | None = None,
) -> APIRouter:
    """Only a signed-in platform_admin binds the production Command events key."""
    source = os.environ if environ is None else environ
    now_of = clock or (lambda: datetime.now(UTC))
    router = APIRouter(tags=["production-command-binding"])

    @router.post("/internal/production/command-events-binding", include_in_schema=False)
    async def write_binding(request: Request) -> dict[str, object]:
        actor, _principal = _platform_actor(request, identity)
        _csrf(request, identity, actor)
        if (
            source.get("NFCORE_ENVIRONMENT") != ENVIRONMENT
            or source.get(ADMIN_FLAG) != ADMIN_MODE
        ):
            raise HTTPException(status_code=403, detail="COMMAND_BINDING_ADMIN_DISABLED")
        now = now_of()
        try:
            project = production_config(source, "API").project
            data = await request.json()
            if not isinstance(data, dict) or set(data) != _FIELDS:
                raise ValueError
            resource = data["resource"]
            prefix = f"projects/{project}/secrets/"
            if (
                not isinstance(resource, str)
                or not resource.startswith(prefix)
                or not _SECRET_ID.fullmatch(resource.removeprefix(prefix))
            ):
                raise ValueError
            cloud_version = data["cloud_version"]
            if not isinstance(cloud_version, str):
                raise ValueError
            secret_version = _int(data["secret_version"], minimum=1)
            secret_expected = _int(data["secret_expected_revision"], minimum=0)
            raw_expected = data["command_expected_revision"]
            command_expected: int | None = (
                None if raw_expected is None else _int(raw_expected, minimum=1)
            )
            enabled = data["enabled"]
            if type(enabled) is not bool:
                raise ValueError
            not_after = datetime.fromisoformat(str(data["not_after"]))
            if (
                not_after.tzinfo is None
                or not_after <= now
                or not_after - now > MAX_LIFETIME
            ):
                raise ValueError
            command = CommandBinding(
                key_id=str(data["key_id"]),
                binding_id=str(data["binding_id"]),
                product_id=PRODUCT_ID,
                environment=ENVIRONMENT,
                secret_reference=str(data["reference_id"]),
                secret_version=secret_version,
                not_after=not_after,
                enabled=enabled,
            )
            scope = command.scope
            secret = SecretBinding(
                reference_id=command.secret_reference,
                tenant_id=scope.tenant_id,
                unit_id=scope.unit_id,
                purpose=scope.purpose,
                runtime_environment=ENVIRONMENT,
                fiscal_environment=None,
                provider_id=PROVIDER_ID,
                workload_id=WORKLOAD_ID,
                kind="signature",
                canonical_version=secret_version,
                resource=resource,
                cloud_version=cloud_version,
                revision=secret_expected + 1,
                not_after=not_after,
            )
            principal = AdminPrincipal(
                actor_id=actor.account.account_id,
                permissions=frozenset({
                    ControlPlanePermission.COMMERCIAL_CONFIG_WRITE,
                    ControlPlanePermission.SECRET_REFERENCE_WRITE,
                }),
                global_scope=True,
            )
            if store is None:
                # Commit both durable bindings atomically in one PostgreSQL transaction:
                # a revision conflict or write error on either table rolls back both so
                # DurableGsmReader never sees a version skew between secret and Command.
                command_store = CommandCommercialStore(database.connection)
                with database.connection() as connection:
                    try:
                        revision = command_store.configure_in_connection(
                            connection,
                            actor=principal,
                            binding=command,
                            expected_revision=command_expected,
                            now=now,
                        )
                        administration.put_in_connection(
                            connection,
                            actor=actor,
                            binding=secret,
                            expected_revision=secret_expected,
                            correlation_id=uuid4().hex,
                            now=now,
                        )
                        connection.commit()
                    except Exception:
                        connection.rollback()
                        raise
            else:
                administration.put(
                    actor=actor,
                    binding=secret,
                    expected_revision=secret_expected,
                    correlation_id=uuid4().hex,
                )
                revision = store.configure(
                    actor=principal,
                    binding=command,
                    expected_revision=command_expected,
                    now=now,
                )
        except (
            ValueError, TypeError, KeyError, AttributeError, SecretResolutionError,
            CommercialFulfillmentError, FiscalPersistenceError, RuntimeError,
        ):
            raise HTTPException(status_code=409, detail="COMMAND_BINDING_DENIED") from None
        verified: bool | None = None
        if enabled:
            # Read the GSM version once through the same production resolver the
            # API uses at start-up, as if this key were configured, so a wrong
            # binding is found here and never as an API that refuses to start.
            # The answer says only whether it worked, never what it read.
            check = verifier
            if check is None:
                from kordena_fiscal.runtime.production_command_ingress import (
                    production_command_resolver,
                )

                check = production_command_resolver
            try:
                probe = {
                    **source,
                    "NFCORE_PRODUCTION_COMMAND_MODE": COMMAND_MODE,
                    "NFCORE_PRODUCTION_COMMAND_KEY_ID": command.key_id,
                }
                verified = check(database, probe) is not None
            except Exception:
                verified = False
        return {
            "status": "bound" if enabled else "disabled",
            "key_id": command.key_id,
            "reference_id": secret.reference_id,
            "secret_revision": secret.revision,
            "command_revision": revision,
            "verified": verified,
        }

    return router
