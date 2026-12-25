"""Additive v29: governed fiscal production grants (Bloco Comercial 1).

Replaces the host-owned NFS-e grants file with an append-only, audited record
per exact production cell (tenant, unit, provider, document kind, UF,
municipality, operation). It never creates a grant by itself: every ACTIVE row
comes from FiscalProductionActivationService (explicit human PRODUCTION_APPROVED
decision + official homologation evidence), so the "Aguardando aprovação
humana" lock stays in force until a human approves each cell.

Opt-in like economy/MFA: installed only by the governed migration path with
``enable_fiscal_production_grants=True`` and part of the certified schema only
when ``NFCORE_FISCAL_PRODUCTION_GRANTS_DB=enabled``. Platform-owned table (the
authority is FM's), read through the named system path.
"""

FISCAL_PRODUCTION_GRANTS_VERSION = 29
FISCAL_PRODUCTION_GRANTS_NAME = "fiscal_production_grants"
FISCAL_PRODUCTION_GRANTS_FLAG = "NFCORE_FISCAL_PRODUCTION_GRANTS_DB"
# Platform-owned tables that only the dedicated system role may touch. The
# tenant runtime role never gets (and loses) every privilege on them, so a
# tenant-scoped connection cannot insert an ACTIVE grant or erase a revocation.
SYSTEM_ONLY_TABLES = ("fm_fiscal_production_grants",)
FISCAL_PRODUCTION_GRANTS_SCHEMA = (
    """CREATE TABLE fm_fiscal_production_grants (
        tenant_id TEXT NOT NULL,
        unit_id TEXT NOT NULL,
        provider_id TEXT NOT NULL,
        document_kind TEXT NOT NULL,
        state_code TEXT NOT NULL,
        municipality_ibge_code TEXT NOT NULL DEFAULT '',
        operation TEXT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('active', 'revoked')),
        approval_reference TEXT NOT NULL,
        external_evidence_id TEXT NOT NULL,
        changed_by TEXT NOT NULL,
        changed_at TEXT NOT NULL,
        correlation_id TEXT NOT NULL,
        PRIMARY KEY (
            tenant_id, unit_id, provider_id, document_kind, state_code,
            municipality_ibge_code, operation, changed_at
        )
    )""",
    """CREATE INDEX fm_fiscal_production_grants_tenant_idx
        ON fm_fiscal_production_grants (tenant_id, unit_id)""",
)
