"""P0 additive tenant Row Level Security for the canonical PostgreSQL schema.

Registered as additive v27 after the recovery authority v26. It is opt-in, like
the economy v25 module: it is applied only by the governed migration path with
``enable_tenant_rls=True`` and becomes part of the certified schema boundary only
when ``NFCORE_TENANT_RLS_ENABLED=true``. No DDL runs on service startup.

Every covered table gets ``ENABLE`` + ``FORCE ROW LEVEL SECURITY`` and a single
``tenant_isolation`` policy for all commands. The tenant comes exclusively from
the transaction-local setting ``app.tenant_id`` (``SET LOCAL`` /
``set_config(..., true)``). When it is not set, or was reset to an empty string
on a pooled connection, the predicate is NULL and every row is denied for read
and write. Child tables without their own tenant column are bound through their
parent row, which carries the tenant explicitly in the same predicate.

``FORCE`` also subjects the table owner to these policies. Only PostgreSQL roles
with SUPERUSER or BYPASSRLS skip them, so runtime access must use a restricted,
non-owner role (see ``PostgresFiscalDatabase.tenant_scope``).
"""

from __future__ import annotations

TENANT_RLS_VERSION = 27
TENANT_RLS_NAME = "p0_tenant_rls_force"
TENANT_SETTING = "app.tenant_id"
TENANT_POLICY = "tenant_isolation"
# NULLIF: a GUC set locally once in a pooled session reads back as '' later.
CURRENT_TENANT = f"NULLIF(current_setting('{TENANT_SETTING}', true), '')"

# Tables that carry the internal (fiscal) tenant identifier directly.
DIRECT_TENANT_TABLES: tuple[tuple[str, str], ...] = (
    ("fm_cognitive_token_counters", "tenant_id"),
    ("fm_cognitive_token_reservations", "tenant_id"),
    ("fm_commercial_homologation_evidence", "tenant_id"),
    ("fm_commercial_numbering_configurations", "tenant_id"),
    ("fm_commercial_product_profiles", "tenant_id"),
    ("fm_commercial_provider_bindings", "tenant_id"),
    ("fm_commercial_provider_runtime_policies", "tenant_id"),
    ("fm_commercial_purchases", "tenant_id"),
    ("fm_commercial_subscriptions", "tenant_id"),
    ("fm_commercial_unit_modules", "tenant_id"),
    ("fm_commercial_webhook_destinations", "tenant_id"),
    ("fm_configuration_commands", "tenant_id"),
    ("fm_configuration_revisions", "tenant_id"),
    ("fm_control_plane_audit", "tenant_id"),
    ("fm_control_plane_fiscal_profiles", "tenant_id"),
    ("fm_control_plane_organizations", "tenant_id"),
    ("fm_control_plane_secret_references", "tenant_id"),
    ("fm_control_plane_units", "tenant_id"),
    ("fm_fiscal_archive", "tenant_id"),
    ("fm_fiscal_bindings", "fiscal_account_id"),
    ("fm_fiscal_delivery_attempts", "tenant_id"),
    ("fm_fiscal_inbox", "tenant_id"),
    ("fm_fiscal_lifecycle", "tenant_id"),
    ("fm_fiscal_outbox", "tenant_id"),
    ("fm_fiscal_reconciliation", "tenant_id"),
    ("fm_fiscal_sequences", "tenant_id"),
    ("fm_human_accounts", "tenant_id"),
    ("fm_nfse_dps_counters", "owner_tenant_id"),
    ("fm_nfse_dps_reservations", "tenant_id"),
)

# (table, key column, parent table, parent key column, parent tenant column)
CHILD_TENANT_TABLES: tuple[tuple[str, str, str, str, str], ...] = (
    ("fm_commercial_claims", "purchase_id", "fm_commercial_purchases", "purchase_id", "tenant_id"),
    ("fm_commercial_contracts", "purchase_id", "fm_commercial_purchases", "purchase_id",
     "tenant_id"),
    ("fm_fiscal_outbox_ordering", "entry_id", "fm_fiscal_outbox", "entry_id", "tenant_id"),
    ("fm_password_resets", "account_id", "fm_human_accounts", "account_id", "tenant_id"),
    ("fm_web_sessions", "account_id", "fm_human_accounts", "account_id", "tenant_id"),
)

# Metadata-only secret binding registry keeps the tenant inside its JSON document.
EXPRESSION_TENANT_TABLES: tuple[tuple[str, str], ...] = (
    ("fm_secret_bindings", "(metadata_json::jsonb ->> 'tenant_id')"),
)

# Optional modules: covered when installed, before or after v27.
BLING_DIRECT_TABLES: tuple[tuple[str, str], ...] = (("fm_bling_installations", "tenant_id"),)
BLING_CHILD_TABLES: tuple[tuple[str, str, str, str, str], ...] = (
    ("fm_bling_credentials", "installation_id", "fm_bling_installations", "installation_id",
     "tenant_id"),
    ("fm_bling_oauth_flows", "installation_id", "fm_bling_installations", "installation_id",
     "tenant_id"),
)
MFA_DIRECT_TABLES: tuple[tuple[str, str], ...] = (("fm_human_mfa_tenant_policy", "tenant_id"),)
MFA_CHILD_TABLES: tuple[tuple[str, str, str, str, str], ...] = tuple(
    (table, "account_id", "fm_human_accounts", "account_id", "tenant_id")
    for table in (
        "fm_human_mfa_challenges",
        "fm_human_mfa_factors",
        "fm_human_mfa_recovery_codes",
        "fm_human_mfa_step_ups",
        "fm_human_mfa_trusted_devices",
    )
)

# The v23 delegated-upload table is not in v27: additive v28 gives it the
# host-neutral name fm_a1_delegations (ADR-UIR-001, no baseline exception) and
# A1_DELEGATION_DIRECT_TABLES below puts it under FORCE RLS.
#
# Deliberately NOT tenant-scoped (no tenant key; documented in the P0 checkpoint):
# fm_schema_migrations, fm_commercial_pricing_catalog_versions,
# fm_commercial_release_versions, fm_commercial_event_receipts,
# fm_commercial_acquisitions (pre-tenant buyer funnel), fm_command_* (FM Command
# platform), fm_commercial_workload_credentials (host-level), fm_public_trial_rate_windows,
# fm_idempotency_attempts (evaluated: every key is a SHA-256 over tenant, unit,
# environment and host -- lifecycle.idempotency.build_issuance_key and
# issuance.nfe_nfse.build_nfse_issuance_key -- and each reservation is checked
# against the tenant-scoped fm_fiscal_lifecycle; the attempt is inserted before
# its lifecycle row, so a child policy cannot apply, and a tenant column needs
# its own backfill migration). Economy v25 and the
# payroll module already enforce their own FORCE RLS and are untouched.
NON_TENANT_TABLES: tuple[str, ...] = (
    "fm_schema_migrations",
    "fm_commercial_pricing_catalog_versions",
    "fm_commercial_release_versions",
    "fm_commercial_event_receipts",
    "fm_commercial_acquisitions",
    "fm_command_binding_audit",
    "fm_command_bindings",
    "fm_command_commercial_correlations",
    "fm_command_commercial_inbox",
    "fm_commercial_workload_credentials",
    "fm_public_trial_rate_windows",
    "fm_idempotency_attempts",
)


def _policy(table: str, predicate: str) -> tuple[str, ...]:
    return (
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        (
            f"CREATE POLICY {TENANT_POLICY} ON {table} FOR ALL "
            f"USING ({predicate}) WITH CHECK ({predicate})"
        ),
    )


def tenant_rls_statements(
    direct: tuple[tuple[str, str], ...] = (),
    child: tuple[tuple[str, str, str, str, str], ...] = (),
    expression: tuple[tuple[str, str], ...] = (),
) -> tuple[str, ...]:
    statements: list[str] = []
    for table, column in (*direct, *expression):
        statements.extend(_policy(table, f"{column} = {CURRENT_TENANT}"))
    for table, key, parent, parent_key, parent_tenant in child:
        predicate = (
            f"EXISTS (SELECT 1 FROM {parent} p WHERE p.{parent_key} = {table}.{key} "
            f"AND p.{parent_tenant} = {CURRENT_TENANT})"
        )
        statements.extend(_policy(table, predicate))
    return tuple(statements)


TENANT_RLS_SCHEMA = tenant_rls_statements(
    DIRECT_TENANT_TABLES, CHILD_TENANT_TABLES, EXPRESSION_TENANT_TABLES,
)
# Delegated A1 upload grants, under the host-neutral name given by additive v28
# (ADR-UIR-001). v28 applies this policy when v27 is installed; v27 applies it when
# v28 is already installed. There is no baseline exception for the old name.
A1_DELEGATION_DIRECT_TABLES: tuple[tuple[str, str], ...] = (
    ("fm_a1_delegations", "fiscal_tenant_id"),
)
TENANT_RLS_A1_DELEGATION_SCHEMA = tenant_rls_statements(A1_DELEGATION_DIRECT_TABLES)
TENANT_RLS_BLING_SCHEMA = tenant_rls_statements(BLING_DIRECT_TABLES, BLING_CHILD_TABLES)
TENANT_RLS_MFA_SCHEMA = tenant_rls_statements(MFA_DIRECT_TABLES, MFA_CHILD_TABLES)

CORE_TABLES: tuple[str, ...] = tuple(
    item[0] for item in (*DIRECT_TENANT_TABLES, *CHILD_TENANT_TABLES, *EXPRESSION_TENANT_TABLES)
)
BLING_TABLES: tuple[str, ...] = tuple(item[0] for item in (*BLING_DIRECT_TABLES,
                                                           *BLING_CHILD_TABLES))
MFA_TABLES: tuple[str, ...] = tuple(item[0] for item in (*MFA_DIRECT_TABLES, *MFA_CHILD_TABLES))
A1_DELEGATION_TABLES: tuple[str, ...] = tuple(item[0] for item in A1_DELEGATION_DIRECT_TABLES)
ALL_TENANT_TABLES: tuple[str, ...] = (
    *CORE_TABLES, *A1_DELEGATION_TABLES, *BLING_TABLES, *MFA_TABLES,
)
