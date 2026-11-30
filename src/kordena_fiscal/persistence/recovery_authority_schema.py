"""Additive v26: tenant-scoped recovery identity barrier.

Canonical writers take an exclusive transaction lock through database triggers,
including direct SQL, new rows and tenant moves. Recovery readers take the
matching shared transaction lock until their economy transaction commits.
"""
from __future__ import annotations

RECOVERY_AUTHORITY_VERSION = 26
RECOVERY_AUTHORITY_NAME = "recovery_t19_tenant_authority_barrier"
RECOVERY_AUTHORITY_TABLES = (
    "fm_control_plane_units",
    "fm_control_plane_fiscal_profiles",
    "fm_configuration_commands",
)
RECOVERY_AUTHORITY_CONFLICT = "canonical credit authority is changing"
RECOVERY_AUTHORITY_BODY = """BEGIN
    IF TG_OP <> 'INSERT' THEN
        IF NOT pg_catalog.pg_try_advisory_xact_lock(
            pg_catalog.hashtextextended(
                'nfcore:recovery-authority:' || TG_TABLE_SCHEMA || ':' ||
                OLD.tenant_id, 0
            )
        ) THEN
            RAISE EXCEPTION USING ERRCODE = '55P03',
                MESSAGE = 'canonical credit authority is changing';
        END IF;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        IF NOT pg_catalog.pg_try_advisory_xact_lock(
            pg_catalog.hashtextextended(
                'nfcore:recovery-authority:' || TG_TABLE_SCHEMA || ':' ||
                NEW.tenant_id, 0
            )
        ) THEN
            RAISE EXCEPTION USING ERRCODE = '55P03',
                MESSAGE = 'canonical credit authority is changing';
        END IF;
        RETURN NEW;
    END IF;
    RETURN OLD;
END;
"""
RECOVERY_AUTHORITY_SCHEMA = (
    "CREATE FUNCTION nfcore_recovery_authority_write_guard() RETURNS trigger "
    "LANGUAGE plpgsql SET search_path = pg_catalog AS $$"
    + RECOVERY_AUTHORITY_BODY + "$$",
    *(
        statement
        for table in RECOVERY_AUTHORITY_TABLES
        for statement in (
            "CREATE TRIGGER nfcore_recovery_authority_guard "
            f"BEFORE INSERT OR UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION nfcore_recovery_authority_write_guard()",
            f"ALTER TABLE {table} ENABLE ALWAYS TRIGGER nfcore_recovery_authority_guard",
        )
    ),
)

# Exact function/trigger identity, including ALWAYS, all three write operations,
# no condition or arguments, and the pinned function body. Fail closed on drift.
RECOVERY_AUTHORITY_CHECK_SQL = """
    SELECT count(*), count(DISTINCT c.relnamespace) FROM pg_catalog.pg_trigger AS t
    JOIN pg_catalog.pg_class AS c ON c.oid = t.tgrelid
    JOIN pg_catalog.pg_proc AS p ON p.oid = t.tgfoid
    WHERE c.oid IN (
        SELECT pg_catalog.to_regclass(name)
        FROM unnest(?::text[]) AS name
    ) AND t.tgname = 'nfcore_recovery_authority_guard'
      AND t.tgenabled = 'A' AND t.tgtype = 31
      AND NOT t.tgisinternal AND t.tgqual IS NULL AND t.tgnargs = 0
      AND p.pronamespace = c.relnamespace
      AND p.proname = 'nfcore_recovery_authority_write_guard'
      AND p.pronargs = 0 AND NOT p.prosecdef
      AND p.prorettype = 'pg_catalog.trigger'::regtype
      AND p.proconfig = ARRAY['search_path=pg_catalog']
      AND p.prosrc = ?
"""
RECOVERY_AUTHORITY_READ_SQL = """
    SELECT pg_catalog.pg_try_advisory_xact_lock_shared(
        pg_catalog.hashtextextended(
            'nfcore:recovery-authority:' || n.nspname || ':' || ?, 0
        )
    ) FROM pg_catalog.pg_class AS c
    JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
    WHERE c.oid = pg_catalog.to_regclass('fm_control_plane_units')
"""
