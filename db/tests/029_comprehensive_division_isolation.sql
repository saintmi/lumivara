\set ON_ERROR_STOP on
BEGIN;

-- Wave 3: comprehensive database isolation acceptance.
-- Every application table in a division-scoped schema must have RLS + FORCE RLS.
-- Every table carrying division_id must have an RLS policy and must hide rows
-- belonging to the other division from each division runtime role.

DO $$
DECLARE
    item record;
    expected_division uuid;
    visible_other_rows bigint;
    role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY[
        'lumivara_supplier_alkes_runtime',
        'lumivara_cadas_runtime',
        'lumivara_owner_readonly'
    ] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
            RAISE EXCEPTION 'Required runtime role is missing: %', role_name;
        END IF;
        IF EXISTS (
            SELECT 1 FROM pg_roles
            WHERE rolname = role_name AND (rolsuper OR rolbypassrls)
        ) THEN
            RAISE EXCEPTION 'Runtime role must not bypass RLS or be superuser: %', role_name;
        END IF;
    END LOOP;

    FOR item IN
        SELECT n.nspname, c.relname, c.relrowsecurity, c.relforcerowsecurity
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('alkes','cadas','integration','finance','tax','knowledge')
          AND c.relkind IN ('r','p')
    LOOP
        IF NOT item.relrowsecurity OR NOT item.relforcerowsecurity THEN
            RAISE EXCEPTION 'RLS and FORCE RLS are required on %.%',
                item.nspname, item.relname;
        END IF;
    END LOOP;

    FOR item IN
        SELECT n.nspname, c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_attribute a ON a.attrelid = c.oid
        WHERE n.nspname IN ('alkes','cadas','integration','finance','tax','knowledge')
          AND c.relkind IN ('r','p')
          AND a.attname = 'division_id'
          AND a.attnum > 0
          AND NOT a.attisdropped
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_policy p WHERE p.polrelid = format('%I.%I',item.nspname,item.relname)::regclass
        ) THEN
            RAISE EXCEPTION 'Division-scoped table has no RLS policy: %.%',
                item.nspname, item.relname;
        END IF;
    END LOOP;
END $$;

-- Supplier Alkes runtime must not observe any CADAS rows in any table it can read.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE
    item record;
    other_division uuid;
    visible_other_rows bigint;
BEGIN
    SELECT id INTO other_division FROM core.divisions WHERE code='cadas';
    IF other_division IS NULL THEN RAISE EXCEPTION 'CADAS division seed missing'; END IF;
    FOR item IN
        SELECT n.nspname, c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_attribute a ON a.attrelid = c.oid
        WHERE n.nspname IN ('alkes','cadas','integration','finance','tax','knowledge')
          AND c.relkind IN ('r','p')
          AND a.attname = 'division_id' AND a.attnum > 0 AND NOT a.attisdropped
          AND has_table_privilege(current_user, format('%I.%I',n.nspname,c.relname), 'SELECT')
    LOOP
        EXECUTE format(
            'SELECT count(*) FROM %I.%I WHERE division_id = $1',
            item.nspname, item.relname
        ) INTO visible_other_rows USING other_division;
        IF visible_other_rows <> 0 THEN
            RAISE EXCEPTION 'Supplier Alkes runtime can see % CADAS rows in %.%',
                visible_other_rows, item.nspname, item.relname;
        END IF;
    END LOOP;
END $$;
RESET ROLE;

-- CADAS runtime must not observe any Supplier Alkes rows in any table it can read.
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE
    item record;
    other_division uuid;
    visible_other_rows bigint;
BEGIN
    SELECT id INTO other_division FROM core.divisions WHERE code='supplier_alkes';
    IF other_division IS NULL THEN RAISE EXCEPTION 'Supplier Alkes division seed missing'; END IF;
    FOR item IN
        SELECT n.nspname, c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_attribute a ON a.attrelid = c.oid
        WHERE n.nspname IN ('alkes','cadas','integration','finance','tax','knowledge')
          AND c.relkind IN ('r','p')
          AND a.attname = 'division_id' AND a.attnum > 0 AND NOT a.attisdropped
          AND has_table_privilege(current_user, format('%I.%I',n.nspname,c.relname), 'SELECT')
    LOOP
        EXECUTE format(
            'SELECT count(*) FROM %I.%I WHERE division_id = $1',
            item.nspname, item.relname
        ) INTO visible_other_rows USING other_division;
        IF visible_other_rows <> 0 THEN
            RAISE EXCEPTION 'CADAS runtime can see % Supplier Alkes rows in %.%',
                visible_other_rows, item.nspname, item.relname;
        END IF;
    END LOOP;
END $$;
RESET ROLE;

-- Owner is intentionally cross-division read-only, never a write-capable bypass role.
DO $$
DECLARE
    item record;
BEGIN
    FOR item IN
        SELECT n.nspname, c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('alkes','cadas','integration','finance','tax','knowledge')
          AND c.relkind IN ('r','p')
    LOOP
        IF has_table_privilege('lumivara_owner_readonly',format('%I.%I',item.nspname,item.relname),'INSERT')
           OR has_table_privilege('lumivara_owner_readonly',format('%I.%I',item.nspname,item.relname),'UPDATE')
           OR has_table_privilege('lumivara_owner_readonly',format('%I.%I',item.nspname,item.relname),'DELETE')
           OR has_table_privilege('lumivara_owner_readonly',format('%I.%I',item.nspname,item.relname),'TRUNCATE') THEN
            RAISE EXCEPTION 'Owner read-only role has write privilege on %.%',
                item.nspname,item.relname;
        END IF;
    END LOOP;
END $$;

ROLLBACK;
