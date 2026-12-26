"""Single authority mapping a fiscal environment to NFS-e Nacional parameters.

Homologation (produção restrita) keeps its fixed, pinned endpoint. Production
is deliberately *configuration-gated*: it needs an explicit kill switch, an
exact official host, and (enforced by the transport) an injected human
production grant. Nothing here performs I/O or reads secrets.

Each profile is also bound to exactly one DPS schema version (contract), so a
1.01 endpoint configuration can never carry a 1.02 DPS or the reverse. 1.02 is
accepted only for produção restrita; production stays on 1.01 (and behind its
own review gate) until the 1.02 external homologation is proven.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

from kordena_fiscal.domain import FiscalEnvironment, FiscalValidationError

SEFIN_HOMOLOGATION_NFSE_URL = (
    "https://sefin.producaorestrita.nfse.gov.br/API/SefinNacional/nfse"
)
# Official production host published by the national portal (SEFIN Nacional).
SEFIN_PRODUCTION_HOST = "sefin.nfse.gov.br"
ENV_PRODUCTION_ENABLED = "NFCORE_NFSE_PRODUCTION_ENABLED"
ENV_PRODUCTION_URL = "NFCORE_NFSE_SEFIN_PRODUCTION_URL"
DEFAULT_NATIONAL_SCHEMA_VERSION = "1.01"
_ENVIRONMENT_SCHEMA_VERSIONS: dict[FiscalEnvironment, frozenset[str]] = {
    FiscalEnvironment.HOMOLOGATION: frozenset({"1.01", "1.02"}),
    # Fail closed: no 1.02 production contract before external homologation.
    FiscalEnvironment.PRODUCTION: frozenset({"1.01"}),
}
# The single DPS layout each environment actually TRANSMITS. Produção restrita
# carries NT 009 (DPS 1.02, XSD 2026-12-08) on the same pinned endpoint, so
# homologation sends 1.02 by default. An operator may pin 1.01 on the host
# (rollback for already prepared legacy documents). Production stays on 1.01,
# behind its own review gate, until 1.02 is proven; no setting changes that.
ENV_HOMOLOGATION_DPS_VERSION = "NFCORE_NFSE_HOMOLOGATION_DPS_VERSION"
HOMOLOGATION_DISPATCH_SCHEMA_VERSION = "1.02"
PRODUCTION_DISPATCH_SCHEMA_VERSION = "1.01"


def national_dispatch_schema_version(
    environment: FiscalEnvironment, *, env: Mapping[str, str] | None = None,
) -> str:
    """Return the DPS ``versao`` sent to SEFIN for this fiscal environment."""
    if environment is FiscalEnvironment.PRODUCTION:
        return PRODUCTION_DISPATCH_SCHEMA_VERSION
    if environment is not FiscalEnvironment.HOMOLOGATION:
        raise FiscalValidationError("Unsupported national fiscal environment")
    source = os.environ if env is None else env
    configured = source.get(ENV_HOMOLOGATION_DPS_VERSION)
    if configured is None or configured == "":
        return HOMOLOGATION_DISPATCH_SCHEMA_VERSION
    if configured not in _ENVIRONMENT_SCHEMA_VERSIONS[FiscalEnvironment.HOMOLOGATION]:
        raise FiscalValidationError("Invalid homologation NFS-e DPS version setting")
    return configured


@dataclass(frozen=True, slots=True)
class NationalEnvironmentProfile:
    environment: FiscalEnvironment
    tp_amb: int
    nfse_url: str
    provider_label: str
    schema_version: str = DEFAULT_NATIONAL_SCHEMA_VERSION

    def __post_init__(self) -> None:
        allowed = _ENVIRONMENT_SCHEMA_VERSIONS.get(self.environment)
        if allowed is None:
            raise FiscalValidationError("Unsupported national fiscal environment")
        if not isinstance(self.schema_version, str) or self.schema_version not in allowed:
            raise FiscalValidationError(
                "NFS-e schema version is not bound to this national environment"
            )

    def require_dps_version(self, signed_dps: bytes) -> None:
        """Refuse a DPS whose root ``versao`` differs from this profile's contract."""
        from lxml import etree

        try:
            parser = etree.XMLParser(
                resolve_entities=False, no_network=True, load_dtd=False,
            )
            root = etree.fromstring(signed_dps, parser)
        except (etree.XMLSyntaxError, TypeError, ValueError):
            raise FiscalValidationError("Outgoing DPS is not well-formed XML") from None
        if root.get("versao") != self.schema_version:
            raise FiscalValidationError(
                "Outgoing DPS schema version does not match the national environment"
            )

    @property
    def tp_amb_text(self) -> str:
        return str(self.tp_amb)

    @property
    def base_url(self) -> str:
        return self.nfse_url.rsplit("/nfse", 1)[0]


def validate_production_nfse_url(url: object) -> str:
    """Accept only the exact official HTTPS production host and a /nfse path."""
    if not isinstance(url, str) or not url or url != url.strip() or len(url) > 256:
        raise FiscalValidationError("NFS-e production URL is not configured")
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname != SEFIN_PRODUCTION_HOST
        or parts.port not in (None, 443)
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or not parts.path.endswith("/nfse")
        or ".." in parts.path
        or "//" in parts.path
    ):
        raise FiscalValidationError("NFS-e production URL must be the official SEFIN host")
    return url


def resolve_national_environment(
    environment: FiscalEnvironment, *, env: Mapping[str, str] | None = None,
    schema_version: str = DEFAULT_NATIONAL_SCHEMA_VERSION,
) -> NationalEnvironmentProfile:
    source = os.environ if env is None else env
    if environment is FiscalEnvironment.HOMOLOGATION:
        return NationalEnvironmentProfile(
            environment, 2, SEFIN_HOMOLOGATION_NFSE_URL, "nfse-nacional-producao-restrita",
            schema_version,
        )
    if environment is FiscalEnvironment.PRODUCTION:
        # Check the contract before any host configuration is read.
        if schema_version not in _ENVIRONMENT_SCHEMA_VERSIONS[environment]:
            raise FiscalValidationError(
                "NFS-e schema version is not bound to this national environment"
            )
        if source.get(ENV_PRODUCTION_ENABLED, "").strip().lower() != "true":
            raise FiscalValidationError("NFS-e production emission is not enabled on this host")
        url = validate_production_nfse_url(source.get(ENV_PRODUCTION_URL))
        return NationalEnvironmentProfile(
            environment, 1, url, "nfse-nacional-producao", schema_version,
        )
    raise FiscalValidationError("Unsupported national fiscal environment")


ENV_PRODUCTION_GRANTS_FILE = "NFCORE_NFSE_PRODUCTION_GRANTS_FILE"
# "authorize" also grants read-only "query"; "cancel" must be explicit.
_GRANTABLE_OPERATIONS = frozenset({"authorize", "cancel"})
_MAX_GRANTS_BYTES = 64 * 1024


def load_nfse_production_authority(env: Mapping[str, str] | None = None):  # type: ignore[no-untyped-def]
    """Load the host-owned human production grants; absent file means no grant.

    The file is operator-managed on the server (outside the repository and the
    container image). Each entry is one exact human-approved production cell:
    tenant_id, unit_id, uf, municipality_ibge_code, approved_by,
    approval_reference, external_evidence_id, approved_at (ISO-8601 with TZ),
    and optional operations (["authorize"] by default; "cancel" must be listed
    explicitly; "authorize" also allows the read-only recovery query).
    A configured-but-malformed file fails closed (raises) instead of silently
    granting or silently ignoring entries.
    """
    import json
    from datetime import datetime
    from pathlib import Path

    from kordena_fiscal.domain import BrazilianJurisdiction, FiscalDocumentKind
    from kordena_fiscal.gateway.production_activation import (
        ProductionActivationKey,
        ProductionActivationRecord,
        ProductionActivationState,
        ProductionExecutionAuthority,
    )
    from kordena_fiscal.gateway.provider import ProviderOperation

    source = os.environ if env is None else env
    raw_path = source.get(ENV_PRODUCTION_GRANTS_FILE, "").strip()
    if source.get("NFCORE_FISCAL_PRODUCTION_GRANTS_DB", "").strip().casefold() == "enabled":
        # Bloco Comercial 1: governed grants in the database replace this file.
        # Both at once would be two production authorities; refuse loudly.
        if raw_path:
            raise FiscalValidationError(
                "NFS-e production grants file is replaced by governed database grants"
            )
        from kordena_fiscal.persistence.fiscal_production_grants import (
            GOVERNED_GRANT_STORES,
            GovernedProductionAuthority,
        )

        return GovernedProductionAuthority(GOVERNED_GRANT_STORES)
    if not raw_path:
        return None
    path = Path(raw_path)
    try:
        if not path.is_file() or path.stat().st_size > _MAX_GRANTS_BYTES:
            raise ValueError
        payload = json.loads(path.read_text(encoding="utf-8"))
        entries = payload["grants"]
        if not isinstance(entries, list):
            raise ValueError
        records = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError
            operations = entry.get("operations", ["authorize"])
            if (
                not isinstance(operations, list) or not operations
                or len(set(operations)) != len(operations)
                or any(op not in _GRANTABLE_OPERATIONS for op in operations)
            ):
                raise ValueError
            granted = {ProviderOperation(op) for op in operations}
            if ProviderOperation.AUTHORIZE in granted:
                # Whoever may emit in this exact cell must be able to recover
                # what was emitted (read-only GET); never implies cancellation.
                granted.add(ProviderOperation.QUERY)
            for operation in sorted(granted, key=lambda item: item.value):
                key = ProductionActivationKey(
                    tenant_id=entry["tenant_id"], unit_id=entry["unit_id"],
                    provider_id="nfse-nacional-producao-restrita",
                    document_kind=FiscalDocumentKind.NFSE,
                    jurisdiction=BrazilianJurisdiction(
                        entry["uf"], entry["municipality_ibge_code"],
                    ),
                    operation=operation,
                )
                records.append(ProductionActivationRecord(
                    key=key, state=ProductionActivationState.ACTIVE,
                    approval_reference=entry["approval_reference"],
                    external_evidence_id=entry["external_evidence_id"],
                    changed_by=entry["approved_by"],
                    changed_at=datetime.fromisoformat(entry["approved_at"]),
                    correlation_id="host-grant-file",
                ))
    except (OSError, ValueError, KeyError, TypeError, FiscalValidationError):
        raise FiscalValidationError("NFS-e production grants file is invalid") from None
    return ProductionExecutionAuthority(tuple(records))


def require_national_production_grant(
    authority: object, *, tenant_id: str, unit_id: str,
    jurisdiction: object, operation: object,
) -> None:
    """Fail closed unless an exact human production grant exists for the cell."""
    from kordena_fiscal.domain import FiscalDocumentKind
    from kordena_fiscal.gateway.production_activation import (
        FiscalProductionActivationError,
        ProductionActivationKey,
        ProductionExecutionAuthority,
    )

    if not isinstance(authority, ProductionExecutionAuthority):
        raise FiscalValidationError(
            "NFS-e production requires an injected human production grant"
        )
    try:
        authority.require_key(ProductionActivationKey(
            tenant_id=tenant_id, unit_id=unit_id,
            provider_id="nfse-nacional-producao-restrita",
            document_kind=FiscalDocumentKind.NFSE,
            jurisdiction=jurisdiction,  # type: ignore[arg-type]
            operation=operation,  # type: ignore[arg-type]
        ))
    except FiscalProductionActivationError:
        raise FiscalValidationError(
            "NFS-e production grant is not active for this exact cell and operation"
        ) from None
