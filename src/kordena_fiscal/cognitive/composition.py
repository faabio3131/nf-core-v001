"""Composition of the cognitive advisory route for the runtime. Disabled unless explicitly on.

With no central FM model configured the route serves only the deterministic baseline
(``aiEnabled: false``): useful, free of AI cost and requiring no credential. Connecting the
central model is a separate, owner-authorized configuration step (Vault Secret Reference).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from typing import Any

from fastapi import APIRouter

from kordena_fiscal.application.accounting_dossier import AccountingDossierService
from kordena_fiscal.application.recovery_lifecycle import RecoveryCaseService
from kordena_fiscal.security.human_identity import HumanIdentityService

from .accounting_review_api import AccountingReviewRunner
from .adapters.control_plane_audit import ControlPlaneAuditSink
from .adapters.logging_audit import LoggingAuditSink
from .adapters.openai_compatible import build_model_from_environ
from .api import create_cognitive_router
from .command_api import create_command_metrics_router
from .durable_usage import DurableTokenQuotaStore
from .economy_reader import EconomyReader
from .federal_benefits_api import FederalBenefitRunner, FederalBenefitSearchRunner
from .governance import DEFAULT_PILOT_DAILY_LIMIT, InMemoryUsageLedger, pilot_entitlement
from .historical_audit_api import HistoricalAuditRunner
from .icms_fund_api import IcmsFundRunner
from .knowledge.official import OfficialTablesError, cached_official_catalog
from .normative_radar_api import build_normative_reader
from .opportunity_radar_api import OpportunityRunner
from .portal_evidence import PortalSurfaceEvidenceProvider, SurfaceReader
from .ports import AuditSinkPort
from .quota_model import QuotaGovernedAdvisoryClient
from .registry import default_baselines
from .rtc_cbenef_api import CbenefReviewRunner
from .rtc_presumed_credit_api import PresumedCreditReviewRunner
from .rtc_timeline_api import RtcTimelineRunner
from .service import CognitiveAdviceService
from .simples_diagnostic_api import DiagnosticRunner
from .state_benefits_api import StateBenefitRunner, StateSearchRunner
from .usage_aggregates import CognitiveUsageAggregates

ENABLE_FLAG = "NFCORE_COGNITIVE_ENABLED"


def _daily_limit(environ: Mapping[str, str]) -> int:
    try:
        value = int(environ.get("NFCORE_COGNITIVE_AI_DAILY_LIMIT", ""))
    except ValueError:
        return DEFAULT_PILOT_DAILY_LIMIT
    return value if value >= 0 else DEFAULT_PILOT_DAILY_LIMIT


def build_cognitive_routers(
    identity: HumanIdentityService | None,
    portal_executor: SurfaceReader | None,
    environ: Mapping[str, str],
    *,
    audit_uow_factory: Callable[[], AbstractContextManager[Any]] | None = None,
    runtime_environment: str | None = None,
    quota_store: DurableTokenQuotaStore | None = None,
    model_key_readers: Mapping[str, Callable[[], str | None]] | None = None,
    economy_reader: EconomyReader | None = None,
    diagnostic_runner: DiagnosticRunner | None = None,
    segregation_runner: DiagnosticRunner | None = None,
    assessment_runner: DiagnosticRunner | None = None,
    federal_benefit_runner: FederalBenefitRunner | None = None,
    federal_benefit_search_runner: FederalBenefitSearchRunner | None = None,
    state_benefit_runner: StateBenefitRunner | None = None,
    state_search_runner: StateSearchRunner | None = None,
    opportunity_runner: OpportunityRunner | None = None,
    simulation_runner: OpportunityRunner | None = None,
    annual_comparison_runner: OpportunityRunner | None = None,
    accounting_review_runner: AccountingReviewRunner | None = None,
    historical_audit_runner: HistoricalAuditRunner | None = None,
    dossier_service: AccountingDossierService | None = None,
    recovery_service: RecoveryCaseService | None = None,
    icms_fund_runner: IcmsFundRunner | None = None,
    rtc_timeline_runner: RtcTimelineRunner | None = None,
    presumed_credit_review_runner: PresumedCreditReviewRunner | None = None,
    cbenef_review_runner: CbenefReviewRunner | None = None,
) -> list[APIRouter]:
    """Portal advisory route (opt-in) plus the Command read-only metrics route (always mounted).

    With a model configured, durable audit (control-plane ledger) is mandatory in the sense of
    the service rule "no audit, no model"; the log sink is only the non-durable dev fallback.

    The Command metrics route (``/v1/command/cognitive/metrics``) is intentionally mounted
    regardless of ``NFCORE_COGNITIVE_ENABLED``: it is a read-only, bearer-token-authenticated,
    rate-limited facts endpoint that must let the Command control plane observe whether the
    cognitive capability is operational and what ``aiEnabled`` currently is, even while the
    advisory/AI feature itself stays off. Conflating "AI advisory is on" with "the read-only
    status route exists" made the Command see a 404/connection failure instead of an honest
    ``aiEnabled: false`` snapshot. The route's own token check is unaffected by this change.
    """
    aggregates = CognitiveUsageAggregates()
    if environ.get(ENABLE_FLAG, "").strip().lower() != "true":
        return [create_command_metrics_router(aggregates, environ, ai_enabled=False)]
    if identity is None or portal_executor is None:
        return [create_command_metrics_router(aggregates, environ, ai_enabled=False)]
    try:
        catalog = cached_official_catalog()
    except OfficialTablesError:
        # Fail-open: without the official tables the advice says "não verificado".
        catalog = None
    # Production model use requires an independent opt-in, canonical subscription
    # quota storage and durable audit. A mere API key or ENABLE_FLAG is insufficient.
    allow_pilot_model = runtime_environment in {"development", "test"}
    allow_paid_model = (
        runtime_environment in {"staging", "production"}
        and environ.get("NFCORE_COGNITIVE_DURABLE_AI_ENABLED", "").lower() == "true"
        and quota_store is not None
        and audit_uow_factory is not None
    )
    model = (
        (
            build_model_from_environ(environ, key_readers=model_key_readers)
            if model_key_readers
            else build_model_from_environ(environ)
        )
        if (allow_pilot_model or allow_paid_model)
        else None
    )
    audit: AuditSinkPort | None = None
    entitlements = None
    ledger = None
    if model is not None:
        if allow_paid_model:
            assert quota_store is not None
            model = QuotaGovernedAdvisoryClient(model, quota_store)
            assert audit_uow_factory is not None
            audit = ControlPlaneAuditSink(audit_uow_factory)
        else:
            audit = (
                ControlPlaneAuditSink(audit_uow_factory)
                if audit_uow_factory is not None
                else LoggingAuditSink()
            )
            ledger = InMemoryUsageLedger()
            entitlements = pilot_entitlement(ledger, daily_limit=_daily_limit(environ))
    service = CognitiveAdviceService(
        baselines=default_baselines(classification_catalog=catalog),
        model=model,
        audit=audit,
        entitlements=entitlements,
        ledger=ledger,
        metrics=aggregates,
    )
    return [
        create_cognitive_router(
            identity,
            service,
            PortalSurfaceEvidenceProvider(portal_executor, economy_reader=economy_reader),
            ai_enabled=model is not None,
            normative_radar=build_normative_reader(portal_executor, environ),
            diagnostic_runner=diagnostic_runner,
            segregation_runner=segregation_runner,
            assessment_runner=assessment_runner,
            federal_benefit_runner=federal_benefit_runner,
            federal_benefit_search_runner=federal_benefit_search_runner,
            state_benefit_runner=state_benefit_runner,
            state_search_runner=state_search_runner,
            opportunity_runner=opportunity_runner,
            simulation_runner=simulation_runner,
            annual_comparison_runner=annual_comparison_runner,
            accounting_review_runner=accounting_review_runner,
            historical_audit_runner=historical_audit_runner,
            dossier_service=dossier_service,
            recovery_service=recovery_service,
            icms_fund_runner=icms_fund_runner,
            rtc_timeline_runner=rtc_timeline_runner,
            presumed_credit_review_runner=presumed_credit_review_runner,
            cbenef_review_runner=cbenef_review_runner,
        ),
        create_command_metrics_router(aggregates, environ, ai_enabled=model is not None),
    ]


def build_cognitive_router(
    identity: HumanIdentityService | None,
    portal_executor: SurfaceReader | None,
    environ: Mapping[str, str],
    *,
    audit_uow_factory: Callable[[], AbstractContextManager[Any]] | None = None,
    runtime_environment: str | None = None,
    quota_store: DurableTokenQuotaStore | None = None,
    model_key_readers: Mapping[str, Callable[[], str | None]] | None = None,
    economy_reader: EconomyReader | None = None,
    diagnostic_runner: DiagnosticRunner | None = None,
    segregation_runner: DiagnosticRunner | None = None,
    assessment_runner: DiagnosticRunner | None = None,
    federal_benefit_runner: FederalBenefitRunner | None = None,
    federal_benefit_search_runner: FederalBenefitSearchRunner | None = None,
    state_benefit_runner: StateBenefitRunner | None = None,
    state_search_runner: StateSearchRunner | None = None,
    opportunity_runner: OpportunityRunner | None = None,
    simulation_runner: OpportunityRunner | None = None,
    annual_comparison_runner: OpportunityRunner | None = None,
    accounting_review_runner: AccountingReviewRunner | None = None,
    historical_audit_runner: HistoricalAuditRunner | None = None,
    dossier_service: AccountingDossierService | None = None,
    recovery_service: RecoveryCaseService | None = None,
    icms_fund_runner: IcmsFundRunner | None = None,
    rtc_timeline_runner: RtcTimelineRunner | None = None,
    presumed_credit_review_runner: PresumedCreditReviewRunner | None = None,
    cbenef_review_runner: CbenefReviewRunner | None = None,
) -> APIRouter | None:
    """One router mounting the Portal advisory route and the Command metrics route."""
    routers = build_cognitive_routers(
        identity, portal_executor, environ,
        audit_uow_factory=audit_uow_factory,
        runtime_environment=runtime_environment,
        quota_store=quota_store,
        model_key_readers=model_key_readers,
        economy_reader=economy_reader,
        diagnostic_runner=diagnostic_runner,
        segregation_runner=segregation_runner,
        assessment_runner=assessment_runner,
        federal_benefit_runner=federal_benefit_runner,
        federal_benefit_search_runner=federal_benefit_search_runner,
        state_benefit_runner=state_benefit_runner,
        state_search_runner=state_search_runner,
        opportunity_runner=opportunity_runner,
        simulation_runner=simulation_runner,
        annual_comparison_runner=annual_comparison_runner,
        accounting_review_runner=accounting_review_runner,
        historical_audit_runner=historical_audit_runner,
        dossier_service=dossier_service,
        recovery_service=recovery_service,
        icms_fund_runner=icms_fund_runner,
        rtc_timeline_runner=rtc_timeline_runner,
        presumed_credit_review_runner=presumed_credit_review_runner,
        cbenef_review_runner=cbenef_review_runner,
    )
    if not routers:
        return None
    combined = APIRouter()
    for router in routers:
        combined.include_router(router)
    return combined
