"""Loopback-only #654 scenario proof: real Portal, FastAPI backend and PostgreSQL.

Isolated, disposable schema with synthetic data only. Nothing here is a
production fixture, homologation evidence or a fiscal transmission. The single
external boundary (Bling HTTP/OAuth) is never called: the listed browser flows
only read and write the NFCore Bling installation records in PostgreSQL.
Secrets are generated per process in a private temporary directory.
"""
from __future__ import annotations

import base64
import importlib.util
import os
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from uuid import uuid4

import psycopg
from fastapi import FastAPI
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from kordena_fiscal.application.bling_operations import BlingOperationsService
from kordena_fiscal.application.federal_regime_store import declare_federal_regime
from kordena_fiscal.compliance import (
    CapabilityReadinessService,
    FiscalActionCapability,
    FiscalCapabilityLevel,
    JurisdictionCapabilityMatrix,
    JurisdictionCapabilityRule,
    TechnicalValidationMode,
)
from kordena_fiscal.control_plane import (
    AdminPrincipal,
    ControlPlanePermission,
    DurableControlPlaneService,
)
from kordena_fiscal.control_plane.models import FiscalUnitRegistration
from kordena_fiscal.domain import (
    BrazilianJurisdiction,
    CnaeCode,
    Cnpj,
    ExecutionScope,
    FiscalAddress,
    FiscalDocumentKind,
    FiscalEnvironment,
    FiscalProfile,
    StateRegistration,
    TaxRegimeCode,
)
from kordena_fiscal.persistence.postgres import PostgresFiscalDatabase
from kordena_fiscal.runtime.bling_oauth_factory import build_bling_oauth_service
from kordena_fiscal.runtime.bling_oauth_routes import build_bling_oauth_router
from kordena_fiscal.runtime.bling_operations import build_bling_operations_router
from kordena_fiscal.runtime.composition import build_postgres_runtime_composition
from kordena_fiscal.tax.regimes import FederalIncomeTaxRegime
from kordena_fiscal.web import create_app

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "p02_fixture_scenarios", ROOT / "tests/support/p02_fiscal_fixture.py"
)
assert _spec and _spec.loader
fixture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fixture)

EXTREMA = ("MG", "3125101", "Extrema")
SAO_PAULO = ("SP", "3550308", "Sao Paulo")
# Synthetic valid check digits; not real companies.
CNPJS = {"unit-a": "11222333000181", "unit-b": "11444777000161"}


def _profile(unit: str, place: tuple[str, str, str], now: datetime) -> FiscalProfile:
    state, ibge, city = place
    return FiscalProfile(
        profile_id="synthetic-scenario-" + unit,
        scope=fixture.scope(unit=unit),
        cnpj=Cnpj(CNPJS[unit]),
        legal_name="Synthetic scenario issuer " + unit,
        tax_regime=TaxRegimeCode.SIMPLES_NACIONAL,
        state_registration=StateRegistration(state_code=state, exempt=True),
        primary_cnae=CnaeCode("6202300"),
        address=FiscalAddress(
            street="Synthetic street", number="100", district="Synthetic district",
            municipality_name=city,
            jurisdiction=BrazilianJurisdiction(state_code=state, municipality_ibge_code=ibge),
            postal_code="37640000" if state == "MG" else "01001000",
        ),
        effective_from=now - timedelta(days=30),
    )


def _readiness(now: datetime) -> CapabilityReadinessService:
    """Synthetic declarations: CONTRACT_ONLY, never homologation or production."""
    rules = tuple(
        JurisdictionCapabilityRule(
            rule_id="synthetic-scenario-" + state.lower() + "-" + kind.value,
            version=1, state_code=state, municipality_ibge_code=ibge, document_kind=kind,
            environment=FiscalEnvironment.HOMOLOGATION,
            capability_level=FiscalCapabilityLevel.CONTRACT_ONLY,
            validation_mode=TechnicalValidationMode.STRICT_REJECTION,
            effective_from=now - timedelta(days=30),
            source_normative="synthetic #654 browser scenario; not official evidence",
            capabilities=frozenset({FiscalActionCapability.QUERY}),
        )
        for state, ibge, kind in (
            (EXTREMA[0], EXTREMA[1], FiscalDocumentKind.NFSE),
            (SAO_PAULO[0], SAO_PAULO[1], FiscalDocumentKind.NFE),
        )
    )
    return CapabilityReadinessService(JurisdictionCapabilityMatrix(rules))


def _bling_environment(folder: Path) -> dict[str, str]:
    """Process-local synthetic OAuth material, mode 0600, never persisted."""
    def secret_file(name: str, value: str) -> str:
        path = folder / name
        path.write_text(value, encoding="ascii")
        path.chmod(0o600)
        return str(path)

    return {
        "NFCORE_BLING_INSTALLATIONS_ENABLED": "true",
        "NFCORE_SECRET_BACKEND": "external",
        "NFCORE_BLING_CLIENT_ID": "synthetic-scenario-client",
        "NFCORE_BLING_APPROVED_SCOPES": "synthetic.orders",
        "NFCORE_BLING_TOKEN_MASTER_KEY_FILE": secret_file(
            "token.key", base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        ),
        "NFCORE_BLING_CLIENT_SECRET_FILE": secret_file(
            "client.secret", secrets.token_urlsafe(32),
        ),
    }


def build_scenarios_app() -> FastAPI:
    dsn = os.environ.get("NFCORE_TEST_POSTGRES_DSN", "").strip()
    if not dsn:
        app = FastAPI()

        @app.get("/__test/health")
        def unavailable():
            return {"postgres_configured": False}

        return app
    if conninfo_to_dict(dsn).get("host") not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("scenario browser fixture requires disposable loopback PostgreSQL")
    schema = "web654_browser_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    uri = urlsplit(dsn)
    query = dict(parse_qsl(uri.query, keep_blank_values=True))
    query["options"] = f"-c search_path={schema}"
    database = PostgresFiscalDatabase(
        urlunsplit(uri._replace(query=urlencode(query, quote_via=quote)))
    )
    # Same opt-in migration flag as the production Bling multi-installation mode.
    database.initialize(enable_bling=os.environ.get("NFCORE_E2E_SCENARIOS_BLING") == "1")
    now = datetime.now(UTC)
    fixture.seed(database)
    control = DurableControlPlaneService(database)
    control.onboard_unit(
        actor=AdminPrincipal(
            actor_id="synthetic-tenant", tenant_ids=frozenset({"tenant-a"}),
            permissions=frozenset({ControlPlanePermission.UNIT_WRITE}),
        ),
        registration=FiscalUnitRegistration(
            tenant_id="tenant-a", unit_id="unit-c", display_name="Synthetic unit-c",
            enabled_environments=frozenset({FiscalEnvironment.HOMOLOGATION}),
        ),
        correlation_id="scenario-unit-c",
    )
    profile_actor = AdminPrincipal(
        actor_id="synthetic-profile-admin", tenant_ids=frozenset({"tenant-a"}),
        permissions=frozenset({ControlPlanePermission.PROFILE_WRITE}),
    )
    profiles = {"unit-a": _profile("unit-a", EXTREMA, now),
                "unit-b": _profile("unit-b", SAO_PAULO, now)}
    for profile in profiles.values():
        control.add_fiscal_profile(actor=profile_actor, profile=profile)
    # Same server rule as declareFederalRegime: civil date at America/Sao_Paulo midnight.
    from zoneinfo import ZoneInfo
    declare_federal_regime(
        database,
        scope=ExecutionScope(
            host_namespace="fm-nfcore", tenant_id="tenant-a", unit_id="unit-a",
            environment=FiscalEnvironment.HOMOLOGATION, correlation_id="scenario-regime",
        ),
        crt=profiles["unit-a"].tax_regime, issuer_cnpj=profiles["unit-a"].cnpj,
        federal_income_tax_regime=FederalIncomeTaxRegime.SIMPLES_NACIONAL,
        effective_from=datetime(2026, 1, 1, tzinfo=ZoneInfo("America/Sao_Paulo")),
        source_reference="synthetic-scenario-evidence",
        actor="synthetic-owner", idempotency_key="scenario-regime-1", occurred_at=now,
    )
    fixture.identity(database.human_accounts())
    composition = build_postgres_runtime_composition(
        database, capability_readiness=_readiness(now),
    )
    app = create_app(
        human_identity=composition.human_identity, portal_executor=composition.portal_executor,
    )
    secret_folder = TemporaryDirectory(prefix="nfcore-web654-")
    if os.environ.get("NFCORE_E2E_SCENARIOS_BLING") == "1":
        installations, oauth = build_bling_oauth_service(
            database, _bling_environment(Path(secret_folder.name)),
        )
        app.include_router(build_bling_oauth_router(
            composition.human_identity, installations, oauth,
        ))
        app.include_router(build_bling_operations_router(
            composition.human_identity, installations,
            BlingOperationsService(database, installations, oauth),
        ))

    @app.get("/__test/health")
    def health():
        return {"postgres_configured": True, "schema_isolated": True}

    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            database.close()
            secret_folder.cleanup()
            with psycopg.connect(dsn, autocommit=True) as connection:
                connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

    app.router.lifespan_context = lifespan
    return app
