BEGIN;
CREATE TABLE core.legal_entities (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_name text,
    tax_identifier text,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id)
);

-- Division-to-legal-entity mapping shell. Identity fields are intentionally
-- left NULL: the owner must supply verified legal names and tax identifiers
-- before any finance/tax flow is activated. No official identity is invented here.
INSERT INTO core.legal_entities(division_id, legal_name, tax_identifier, is_active)
SELECT d.id, NULL, NULL, true
FROM core.divisions d
WHERE d.code IN ('supplier_alkes','cadas')
ON CONFLICT(division_id) DO NOTHING;

ALTER TABLE core.legal_entities ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.legal_entities FORCE ROW LEVEL SECURITY;

CREATE POLICY division_runtime_scope ON core.legal_entities
FOR ALL
USING (
    (current_user = 'lumivara_supplier_alkes_runtime'
     AND division_id = (SELECT id FROM core.divisions WHERE code='supplier_alkes'))
    OR
    (current_user = 'lumivara_cadas_runtime'
     AND division_id = (SELECT id FROM core.divisions WHERE code='cadas'))
)
WITH CHECK (
    (current_user = 'lumivara_supplier_alkes_runtime'
     AND division_id = (SELECT id FROM core.divisions WHERE code='supplier_alkes'))
    OR
    (current_user = 'lumivara_cadas_runtime'
     AND division_id = (SELECT id FROM core.divisions WHERE code='cadas'))
);

CREATE POLICY owner_read_scope ON core.legal_entities
FOR SELECT
USING (current_user = 'lumivara_owner_readonly');

GRANT USAGE ON SCHEMA core TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;
GRANT SELECT ON core.legal_entities TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;

-- Server-side resolver: returns the legal entity row for a division code.
-- Resolved entirely in PostgreSQL as the invoking role, so RLS division
-- isolation applies; never trusts client-supplied entity identity.
CREATE OR REPLACE FUNCTION core.legal_entity_for_division(p_division text)
RETURNS TABLE (
    id uuid, division_id uuid, division_code text, legal_name text,
    tax_identifier text, is_active boolean
) LANGUAGE plpgsql SECURITY INVOKER AS $$
BEGIN
    RETURN QUERY
    SELECT le.id, le.division_id, d.code, le.legal_name, le.tax_identifier, le.is_active
    FROM core.legal_entities le
    JOIN core.divisions d ON d.id = le.division_id
    WHERE d.code = p_division AND le.is_active;
END;
$$;

REVOKE ALL ON FUNCTION core.legal_entity_for_division(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION core.legal_entity_for_division(text)
TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;

INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0014_core_legal_entity','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
