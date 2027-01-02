BEGIN;

-- 0028_tax_entity_integrity_and_rule_versions.sql
-- Enforce division + legal-entity consistency throughout tax records and add
-- source-backed, effective-dated rule version storage. No legal rate, threshold,
-- formula or tax identity is seeded by this migration.

ALTER TABLE tax.tax_profiles
  ADD CONSTRAINT uq_tax_profiles_division_entity_id
  UNIQUE (division_id, legal_entity_id, id),
  ADD CONSTRAINT fk_tax_profiles_division_entity
  FOREIGN KEY (division_id, legal_entity_id)
  REFERENCES core.legal_entities (division_id, id) ON DELETE RESTRICT;

ALTER TABLE tax.tax_categories
  ADD CONSTRAINT uq_tax_categories_division_entity_id
  UNIQUE (division_id, legal_entity_id, id),
  ADD CONSTRAINT fk_tax_categories_division_entity
  FOREIGN KEY (division_id, legal_entity_id)
  REFERENCES core.legal_entities (division_id, id) ON DELETE RESTRICT;

ALTER TABLE tax.tax_periods
  ADD CONSTRAINT uq_tax_periods_division_entity_id
  UNIQUE (division_id, legal_entity_id, id),
  ADD CONSTRAINT fk_tax_periods_division_entity
  FOREIGN KEY (division_id, legal_entity_id)
  REFERENCES core.legal_entities (division_id, id) ON DELETE RESTRICT;

ALTER TABLE tax.tax_transactions
  ADD CONSTRAINT uq_tax_transactions_division_entity_id
  UNIQUE (division_id, legal_entity_id, id),
  ADD CONSTRAINT fk_tax_transactions_division_entity
  FOREIGN KEY (division_id, legal_entity_id)
  REFERENCES core.legal_entities (division_id, id) ON DELETE RESTRICT;

ALTER TABLE tax.tax_transactions
  DROP CONSTRAINT IF EXISTS tax_transactions_tax_category_id_fkey,
  DROP CONSTRAINT IF EXISTS tax_transactions_tax_period_id_fkey,
  ADD CONSTRAINT fk_tax_transactions_category_entity
    FOREIGN KEY (division_id, legal_entity_id, tax_category_id)
    REFERENCES tax.tax_categories (division_id, legal_entity_id, id) ON DELETE RESTRICT,
  ADD CONSTRAINT fk_tax_transactions_period_entity
    FOREIGN KEY (division_id, legal_entity_id, tax_period_id)
    REFERENCES tax.tax_periods (division_id, legal_entity_id, id) ON DELETE RESTRICT;

ALTER TABLE tax.tax_export_records
  ADD CONSTRAINT uq_tax_exports_division_entity_id
  UNIQUE (division_id, legal_entity_id, id),
  ADD CONSTRAINT fk_tax_exports_division_entity
    FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities (division_id, id) ON DELETE RESTRICT;

ALTER TABLE tax.tax_export_records
  DROP CONSTRAINT IF EXISTS tax_export_records_tax_period_id_fkey,
  ADD CONSTRAINT fk_tax_exports_period_entity
    FOREIGN KEY (division_id, legal_entity_id, tax_period_id)
    REFERENCES tax.tax_periods (division_id, legal_entity_id, id) ON DELETE RESTRICT;

-- A rule is always tied to one entity, one category and one immutable source
-- document version. Approval metadata is mandatory before a rule is usable.
ALTER TABLE knowledge.documents
  ADD CONSTRAINT uq_knowledge_documents_division_entity_id
  UNIQUE (division_id, legal_entity_id, id);

ALTER TABLE knowledge.document_versions
  ADD CONSTRAINT uq_knowledge_versions_division_document_version
  UNIQUE (division_id, document_id, version_no);

CREATE TABLE tax.tax_rule_versions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  legal_entity_id uuid NOT NULL,
  tax_category_id uuid NOT NULL,
  rule_code text NOT NULL CHECK (length(trim(rule_code)) > 0),
  version_no integer NOT NULL CHECK (version_no > 0),
  effective_from date NOT NULL,
  effective_thru date,
  rate numeric(18,8) CHECK (rate IS NULL OR rate >= 0),
  formula jsonb NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(formula) = 'object'),
  source_document_id uuid NOT NULL,
  source_version_no integer NOT NULL CHECK (source_version_no > 0),
  source_locator text NOT NULL CHECK (length(trim(source_locator)) > 0),
  status text NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft','source_verified','practitioner_reviewed','approved','rejected')),
  source_verified_at timestamptz,
  source_verified_by text,
  practitioner_reviewed_at timestamptz,
  practitioner_reviewed_by text,
  approved_at timestamptz,
  approved_by text,
  created_by_subject text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (effective_thru IS NULL OR effective_thru >= effective_from),
  CHECK (status NOT IN ('source_verified','practitioner_reviewed','approved')
         OR (source_verified_at IS NOT NULL AND source_verified_by IS NOT NULL)),
  CHECK (status NOT IN ('practitioner_reviewed','approved')
         OR (practitioner_reviewed_at IS NOT NULL AND practitioner_reviewed_by IS NOT NULL)),
  CHECK (status <> 'approved' OR (approved_at IS NOT NULL AND approved_by IS NOT NULL)),
  UNIQUE (division_id, legal_entity_id, rule_code, version_no),
  UNIQUE (division_id, legal_entity_id, tax_category_id, id),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities (division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, tax_category_id)
    REFERENCES tax.tax_categories (division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, source_document_id)
    REFERENCES knowledge.documents (division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, source_document_id, source_version_no)
    REFERENCES knowledge.document_versions (division_id, document_id, version_no) ON DELETE RESTRICT
);

ALTER TABLE tax.tax_transactions
  ADD COLUMN rule_version_id uuid,
  ADD COLUMN calculation_trace jsonb NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(calculation_trace) = 'object'),
  ADD COLUMN rounding_mode text,
  ADD CONSTRAINT fk_tax_transactions_rule_version
    FOREIGN KEY (division_id, legal_entity_id, tax_category_id, rule_version_id)
    REFERENCES tax.tax_rule_versions (division_id, legal_entity_id, tax_category_id, id)
    ON DELETE RESTRICT;

CREATE OR REPLACE FUNCTION tax.prevent_approved_rule_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF OLD.status = 'approved' THEN
    RAISE EXCEPTION 'Approved tax rule versions are immutable; create a new version';
  END IF;
  IF TG_OP = 'DELETE' THEN
    RETURN OLD;
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_tax_rule_versions_immutable
BEFORE UPDATE OR DELETE ON tax.tax_rule_versions
FOR EACH ROW EXECUTE FUNCTION tax.prevent_approved_rule_mutation();

CREATE OR REPLACE FUNCTION tax.prevent_approved_rule_overlap()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF NEW.status = 'approved' THEN
    PERFORM pg_advisory_xact_lock(
      hashtextextended(
        NEW.division_id::text || ':' || NEW.legal_entity_id::text || ':' || NEW.rule_code,
        0
      )
    );
    IF EXISTS (
      SELECT 1
      FROM tax.tax_rule_versions existing
      WHERE existing.division_id = NEW.division_id
        AND existing.legal_entity_id = NEW.legal_entity_id
        AND existing.rule_code = NEW.rule_code
        AND existing.status = 'approved'
        AND existing.id IS DISTINCT FROM NEW.id
        AND daterange(existing.effective_from, existing.effective_thru, '[]')
            && daterange(NEW.effective_from, NEW.effective_thru, '[]')
    ) THEN
      RAISE EXCEPTION USING
        ERRCODE = '23P01',
        MESSAGE = 'Approved tax rule effective periods may not overlap';
    END IF;
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_tax_rule_versions_no_overlap
BEFORE INSERT OR UPDATE OF status, effective_from, effective_thru, rule_code,
  division_id, legal_entity_id ON tax.tax_rule_versions
FOR EACH ROW EXECUTE FUNCTION tax.prevent_approved_rule_overlap();

ALTER TABLE tax.tax_rule_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE tax.tax_rule_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY division_runtime_scope ON tax.tax_rule_versions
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

CREATE POLICY owner_read_scope ON tax.tax_rule_versions
FOR SELECT USING (current_user = 'lumivara_owner_readonly');

GRANT SELECT, INSERT, UPDATE ON tax.tax_rule_versions
  TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT SELECT ON tax.tax_rule_versions TO lumivara_owner_readonly;

INSERT INTO core.schema_migrations(version, checksum_sha256)
VALUES ('0028_tax_entity_integrity_and_rule_versions', 'recorded-by-ci')
ON CONFLICT (version) DO NOTHING;

COMMIT;
