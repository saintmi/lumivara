BEGIN;
CREATE SCHEMA IF NOT EXISTS finance;

-- Chart of Accounts per legal entity. Official account codes/names are
-- configured by the owner; no statutory COA is invented here.
CREATE TABLE finance.accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    code text NOT NULL,
    name text NOT NULL,
    type text NOT NULL CHECK(type IN ('asset','liability','equity','revenue','expense')),
    normal_side text NOT NULL CHECK(normal_side IN ('debit','credit')),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id, code),
    UNIQUE(division_id, id)
);

CREATE TABLE finance.fiscal_periods (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    period_code text NOT NULL,
    start_date date NOT NULL,
    end_date date NOT NULL,
    is_closed boolean NOT NULL DEFAULT false,
    closed_at timestamptz,
    closed_by_subject text,
    UNIQUE(division_id, period_code),
    CHECK(end_date >= start_date),
    UNIQUE(division_id, id)
);

CREATE TABLE finance.journal_entries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    journal_number text NOT NULL,
    entry_date date NOT NULL,
    period_id uuid REFERENCES finance.fiscal_periods(id) ON DELETE RESTRICT,
    description text,
    status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','posted','reversed')),
    reversal_of uuid REFERENCES finance.journal_entries(id) ON DELETE RESTRICT,
    idempotency_key text NOT NULL,
    created_by_subject text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id, idempotency_key),
    UNIQUE(division_id, journal_number),
    UNIQUE(division_id, id),
    CHECK(reversal_of IS NULL OR reversal_of <> id)
);

-- Double-entry: every line posts exactly one side (debit XOR credit, both > 0).
CREATE TABLE finance.journal_lines (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    journal_entry_id uuid NOT NULL REFERENCES finance.journal_entries(id) ON DELETE CASCADE,
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    account_id uuid NOT NULL REFERENCES finance.accounts(id) ON DELETE RESTRICT,
    debit numeric(18,4) NOT NULL DEFAULT 0 CHECK(debit >= 0),
    credit numeric(18,4) NOT NULL DEFAULT 0 CHECK(credit >= 0),
    CHECK((debit > 0) <> (credit > 0)),
    description text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id, journal_entry_id, account_id)
);

-- Posted journal is immutable: corrections use linked reversals.
CREATE OR REPLACE FUNCTION finance.prevent_posted_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'posted' THEN
        RAISE EXCEPTION 'Posted journal entry % is immutable; use a reversal', OLD.id;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_journal_entries_immutable
BEFORE UPDATE ON finance.journal_entries
FOR EACH ROW EXECUTE FUNCTION finance.prevent_posted_mutation();

CREATE OR REPLACE FUNCTION finance.prevent_posted_line_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE j_status text; target_id uuid;
BEGIN
    target_id := CASE WHEN TG_OP = 'DELETE' THEN OLD.journal_entry_id ELSE NEW.journal_entry_id END;
    SELECT status INTO j_status FROM finance.journal_entries WHERE id = target_id;
    IF j_status = 'posted' THEN
        RAISE EXCEPTION 'Lines of posted journal entry % are immutable', target_id;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_journal_lines_immutable
BEFORE INSERT OR UPDATE OR DELETE ON finance.journal_lines
FOR EACH ROW EXECUTE FUNCTION finance.prevent_posted_line_mutation();

-- A posted journal entry must be balanced: total debit = total credit.
CREATE OR REPLACE FUNCTION finance.validate_posted_balance()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d numeric; c numeric; line_count integer;
BEGIN
    IF NEW.status = 'posted' AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM 'posted') THEN
        SELECT COALESCE(sum(debit), 0), COALESCE(sum(credit), 0)
        INTO d, c
        FROM finance.journal_lines
        WHERE journal_entry_id = NEW.id;
        SELECT count(*) INTO line_count FROM finance.journal_lines WHERE journal_entry_id = NEW.id;
        IF line_count < 2 OR d <> c THEN
            RAISE EXCEPTION
                'Journal entry % is not balanced: total debit % != total credit %',
                NEW.id, d, c;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_journal_entries_balance
BEFORE INSERT OR UPDATE OF status ON finance.journal_entries
FOR EACH ROW EXECUTE FUNCTION finance.validate_posted_balance();

-- Reversal: a reversed entry links to its source and may not reverse itself.
CREATE OR REPLACE FUNCTION finance.validate_reversal()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE src_status text;
BEGIN
    IF NEW.reversal_of IS NOT NULL THEN
        SELECT status INTO src_status FROM finance.journal_entries WHERE id = NEW.reversal_of;
        IF src_status IS NULL THEN
            RAISE EXCEPTION 'Reversal target journal entry % does not exist', NEW.reversal_of;
        END IF;
        IF src_status <> 'posted' THEN
            RAISE EXCEPTION 'Only posted journal entries can be reversed';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_journal_entries_reversal
BEFORE INSERT OR UPDATE OF reversal_of ON finance.journal_entries
FOR EACH ROW EXECUTE FUNCTION finance.validate_reversal();

ALTER TABLE finance.accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE finance.accounts FORCE ROW LEVEL SECURITY;
ALTER TABLE finance.fiscal_periods ENABLE ROW LEVEL SECURITY;
ALTER TABLE finance.fiscal_periods FORCE ROW LEVEL SECURITY;
ALTER TABLE finance.journal_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE finance.journal_entries FORCE ROW LEVEL SECURITY;
ALTER TABLE finance.journal_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE finance.journal_lines FORCE ROW LEVEL SECURITY;

DO $$
DECLARE t text; p text;
BEGIN
    FOREACH t IN ARRAY ARRAY['finance.accounts','finance.fiscal_periods','finance.journal_entries','finance.journal_lines'] LOOP
        p := $policy$
        (
            (current_user = 'lumivara_supplier_alkes_runtime'
             AND division_id = (SELECT id FROM core.divisions WHERE code='supplier_alkes'))
            OR
            (current_user = 'lumivara_cadas_runtime'
             AND division_id = (SELECT id FROM core.divisions WHERE code='cadas'))
        )
        $policy$;
        EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING %s WITH CHECK %s',
            t, p, p);
        EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user = %L)',
            t, 'lumivara_owner_readonly');
    END LOOP;
END $$;

GRANT USAGE ON SCHEMA finance TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;
GRANT SELECT,INSERT,UPDATE ON finance.accounts, finance.fiscal_periods
    TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT SELECT,INSERT ON finance.journal_entries, finance.journal_lines
    TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA finance TO lumivara_owner_readonly;

-- Finance is native to Lumivara. No live posting is activated until F7 acceptance
-- and the owner supplies verified legal-entity identity and chart of accounts.
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0015_core_native_accounting','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
