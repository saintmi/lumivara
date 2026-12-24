BEGIN;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS alkes;
CREATE SCHEMA IF NOT EXISTS cadas;
CREATE SCHEMA IF NOT EXISTS integration;

CREATE TABLE core.schema_migrations (
 version text PRIMARY KEY,
 checksum_sha256 text NOT NULL,
 applied_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE core.divisions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 code text NOT NULL UNIQUE CHECK (code IN ('supplier_alkes','cadas')),
 name text NOT NULL,
 is_active boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO core.divisions(code,name) VALUES
 ('supplier_alkes','Supplier Alkes'),('cadas','CADAS')
ON CONFLICT(code) DO NOTHING;

CREATE TABLE core.app_users (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 auth_subject text NOT NULL UNIQUE,
 email text NOT NULL,
 display_name text NOT NULL,
 is_active boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE core.division_memberships (
 user_id uuid NOT NULL REFERENCES core.app_users(id) ON DELETE RESTRICT,
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 role_code text NOT NULL CHECK(role_code IN ('owner','division_admin','operator','finance_viewer','auditor')),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(user_id,division_id)
);
CREATE TABLE core.audit_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid REFERENCES core.divisions(id) ON DELETE RESTRICT,
 actor_user_id uuid REFERENCES core.app_users(id) ON DELETE RESTRICT,
 event_type text NOT NULL,
 entity_schema text NOT NULL,
 entity_table text NOT NULL,
 entity_id text NOT NULL,
 correlation_id text,
 payload jsonb NOT NULL DEFAULT '{}'::jsonb,
 occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE alkes.units_of_measure (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 code text NOT NULL, name text NOT NULL,
 precision smallint NOT NULL DEFAULT 0 CHECK(precision BETWEEN 0 AND 6),
 is_active boolean NOT NULL DEFAULT true,
 UNIQUE(division_id,code), UNIQUE(division_id,id)
);
CREATE TABLE alkes.suppliers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 supplier_code text NOT NULL, legal_name text NOT NULL,
 tax_identifier text, contact_name text, email text, phone text,
 address jsonb NOT NULL DEFAULT '{}'::jsonb,
 external_reference text, is_active boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,supplier_code), UNIQUE(division_id,id)
);
CREATE TABLE alkes.product_categories (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 code text NOT NULL, name text NOT NULL, parent_id uuid,
 is_active boolean NOT NULL DEFAULT true,
 UNIQUE(division_id,code), UNIQUE(division_id,id),
 FOREIGN KEY(division_id,parent_id) REFERENCES alkes.product_categories(division_id,id) ON DELETE RESTRICT
);
CREATE TABLE alkes.products (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 sku text NOT NULL, name text NOT NULL, description text,
 category_id uuid, base_uom_id uuid NOT NULL,
 manufacturer text, brand text, barcode text,
 requires_batch boolean NOT NULL DEFAULT false,
 requires_serial boolean NOT NULL DEFAULT false,
 is_active boolean NOT NULL DEFAULT true, external_reference text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,sku), UNIQUE(division_id,id),
 FOREIGN KEY(division_id,category_id) REFERENCES alkes.product_categories(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,base_uom_id) REFERENCES alkes.units_of_measure(division_id,id) ON DELETE RESTRICT,
 CHECK(NOT(requires_batch AND requires_serial))
);
CREATE TABLE alkes.warehouses (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 code text NOT NULL, name text NOT NULL, location_text text,
 is_quarantine boolean NOT NULL DEFAULT false, is_active boolean NOT NULL DEFAULT true,
 UNIQUE(division_id,code), UNIQUE(division_id,id)
);

CREATE TABLE cadas.students (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 student_code text NOT NULL, full_name text NOT NULL,
 guardian_name text, guardian_phone text, email text,
 school_name text, grade_level text, notes text,
 is_active boolean NOT NULL DEFAULT true, external_reference text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,student_code), UNIQUE(division_id,id)
);
CREATE TABLE cadas.tutors (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 tutor_code text NOT NULL, full_name text NOT NULL, email text, phone text,
 expertise text[] NOT NULL DEFAULT ARRAY[]::text[],
 compensation_basis text NOT NULL DEFAULT 'per_session'
 CHECK(compensation_basis IN ('per_session','monthly','per_hour')),
 is_active boolean NOT NULL DEFAULT true, external_reference text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,tutor_code), UNIQUE(division_id,id)
);
CREATE TABLE cadas.services (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 service_code text NOT NULL, name text NOT NULL, description text,
 subject_name text, grade_level text,
 default_price numeric(14,2) NOT NULL DEFAULT 0 CHECK(default_price >= 0),
 billing_unit text NOT NULL DEFAULT 'month' CHECK(billing_unit IN ('month','session','package')),
 is_active boolean NOT NULL DEFAULT true, external_reference text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,service_code), UNIQUE(division_id,id)
);
CREATE TABLE integration.odoo_references (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 entity_schema text NOT NULL, entity_table text NOT NULL, entity_id uuid NOT NULL,
 odoo_model text NOT NULL, odoo_record_id text NOT NULL, external_key text,
 sync_state text NOT NULL DEFAULT 'not_linked'
 CHECK(sync_state IN ('not_linked','pending','linked','reconciliation_required','error')),
 last_synced_at timestamptz, payload_sha256 text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,odoo_model,odoo_record_id),
 UNIQUE(division_id,entity_schema,entity_table,entity_id)
);

DO $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='lumivara_supplier_alkes_runtime') THEN
  EXECUTE 'CREATE ROLE lumivara_supplier_alkes_runtime NOLOGIN';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='lumivara_cadas_runtime') THEN
  EXECUTE 'CREATE ROLE lumivara_cadas_runtime NOLOGIN';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname='lumivara_owner_readonly') THEN
  EXECUTE 'CREATE ROLE lumivara_owner_readonly NOLOGIN';
 END IF;
END $$;

GRANT USAGE ON SCHEMA core,alkes,cadas,integration
 TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime,lumivara_owner_readonly;
GRANT SELECT ON core.divisions TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime,lumivara_owner_readonly;
GRANT SELECT,INSERT,UPDATE ON core.division_memberships,core.audit_events
 TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
GRANT SELECT ON core.division_memberships,core.audit_events TO lumivara_owner_readonly;

GRANT USAGE ON SCHEMA alkes TO lumivara_supplier_alkes_runtime;
GRANT SELECT,INSERT,UPDATE ON alkes.units_of_measure,alkes.suppliers,alkes.product_categories,
 alkes.products,alkes.warehouses TO lumivara_supplier_alkes_runtime;
GRANT USAGE ON SCHEMA cadas TO lumivara_cadas_runtime;
GRANT SELECT,INSERT,UPDATE ON cadas.students,cadas.tutors,cadas.services TO lumivara_cadas_runtime;
GRANT SELECT,INSERT,UPDATE ON integration.odoo_references
 TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA core,alkes,cadas,integration TO lumivara_owner_readonly;

DO $$
DECLARE t text;
DECLARE policy_expr text;
BEGIN
 FOREACH t IN ARRAY ARRAY[
  'core.division_memberships','core.audit_events',
  'alkes.units_of_measure','alkes.suppliers','alkes.product_categories',
  'alkes.products','alkes.warehouses',
  'cadas.students','cadas.tutors','cadas.services',
  'integration.odoo_references'
 ] LOOP
  EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY',t);
  policy_expr := $policy$
   (
    (current_user = 'lumivara_supplier_alkes_runtime'
     AND division_id = (SELECT id FROM core.divisions WHERE code='supplier_alkes'))
    OR
    (current_user = 'lumivara_cadas_runtime'
     AND division_id = (SELECT id FROM core.divisions WHERE code='cadas'))
   )
  $policy$;
  EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING %s WITH CHECK %s',
    t,policy_expr,policy_expr);
  EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user = %L)',
    t,'lumivara_owner_readonly');
 END LOOP;
END $$;

-- Provision separate secret-bearing Neon login roles. Each ordinary login
-- must inherit exactly one division role; never grant both division roles.
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0001_core_foundation','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
