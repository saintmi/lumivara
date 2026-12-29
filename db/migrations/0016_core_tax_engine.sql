BEGIN;
CREATE SCHEMA IF NOT EXISTS tax;

-- Tax profile per legal entity. Identity fields (NPWP/NITKU) and rates are
-- left NULL: the owner must supply verified values from official sources.
-- No tax identifier or tariff is invented here.
CREATE TABLE tax.tax_profiles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    tax_id text,            -- NPWP / NITKU, owner-provided only
    tax_name text,          -- registered tax name, owner-provided only
    effective_from date NOT NULL DEFAULT CURRENT_DATE,
    effective_thru date,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id),
    UNIQUE(division_id, id)
);

CREATE TABLE tax.tax_categories (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    code text NOT NULL,      -- e.g. PPN, PPh21, PPh23
    name text NOT NULL,
    rate numeric(7,4),       -- NULL until verified against official source
    type text NOT NULL CHECK(type IN ('input','output','withholding')),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id, code),
    UNIQUE(division_id, id)
);

CREATE TABLE tax.tax_periods (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    period_code text NOT NULL, -- e.g. '202612'
    start_date date NOT NULL,
    end_date date NOT NULL,
    is_closed boolean NOT NULL DEFAULT false,
    closed_at timestamptz,
    closed_by_subject text,
    UNIQUE(division_id, period_code),
    CHECK(end_date >= start_date),
    UNIQUE(division_id, id)
);

-- Tax transaction classification linked to a source document; no automatic DJP submission.
CREATE TABLE tax.tax_transactions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    tax_category_id uuid NOT NULL REFERENCES tax.tax_categories(id) ON DELETE RESTRICT,
    tax_period_id uuid REFERENCES tax.tax_periods(id) ON DELETE RESTRICT,
    source_schema text NOT NULL,
    source_table text NOT NULL,
    source_id text NOT NULL,
    classification text NOT NULL CHECK(classification IN ('taxable','non_taxable','exempt','outside_scope')),
    dpp numeric(18,4) NOT NULL DEFAULT 0 CHECK(dpp >= 0),
    tax_amount numeric(18,4) NOT NULL DEFAULT 0 CHECK(tax_amount >= 0),
    idempotency_key text NOT NULL,
    created_by_subject text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id, idempotency_key),
    UNIQUE(division_id, source_schema, source_table, source_id, tax_category_id),
    UNIQUE(division_id, id)
);

-- Coretax/DJP export records: file-based manual handoff only. Generated file is
-- not evidence of submission or acceptance until the owner records official status.
CREATE TABLE tax.tax_export_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    tax_period_id uuid NOT NULL REFERENCES tax.tax_periods(id) ON DELETE RESTRICT,
    format text NOT NULL,        -- prescribed official format per workflow (XML/Excel/converter)
    format_version text NOT NULL,
    object_key text,             -- reference to stored export file (if any)
    object_sha256 char(64),
    status text NOT NULL DEFAULT 'prepared'
       CHECK(status IN ('prepared','validated','handed_off','imported','rejected')),
    djp_reference text,          -- recorded only from actual official evidence
    submitted_at timestamptz,
    submitted_by_subject text,
    validation_report jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by_subject text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id, tax_period_id, format),
    UNIQUE(division_id, id),
    CHECK(object_sha256 IS NULL OR object_sha256 ~ '^[0-9a-f]{64}$')
);

ALTER TABLE tax.tax_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_profiles FORCE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_categories FORCE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_periods ENABLE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_periods FORCE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_transactions FORCE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_export_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_export_records FORCE ROW LEVEL SECURITY;

DO $$
DECLARE t text; p text;
BEGIN
    FOREACH t IN ARRAY ARRAY['tax.tax_profiles','tax.tax_categories','tax.tax_periods',
        'tax.tax_transactions','tax.tax_export_records'] LOOP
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

GRANT USAGE ON SCHEMA tax TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;
GRANT SELECT,INSERT,UPDATE ON tax.tax_profiles, tax.tax_categories, tax.tax_periods
    TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT SELECT,INSERT ON tax.tax_transactions, tax.tax_export_records
    TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA tax TO lumivara_owner_readonly;

-- Coretax/DJP submission remains manual; no API or automatic filing is assumed.
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0016_core_tax_engine','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
