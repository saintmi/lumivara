BEGIN;
CREATE TABLE alkes.customers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 customer_code text NOT NULL,
 legal_name text NOT NULL,
 customer_type text NOT NULL DEFAULT 'institution'
  CHECK(customer_type IN ('hospital','clinic','laboratory','pharmacy','distributor','government','institution','other')),
 tax_identifier text,
 email text,
 phone text,
 contact_name text,
 billing_address jsonb NOT NULL DEFAULT '{}'::jsonb,
 shipping_address jsonb NOT NULL DEFAULT '{}'::jsonb,
 external_reference text,
 is_active boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,customer_code), UNIQUE(division_id,id)
);
ALTER TABLE alkes.sales_orders ADD COLUMN customer_id uuid;
ALTER TABLE alkes.sales_orders ADD CONSTRAINT fk_sales_order_customer
 FOREIGN KEY(division_id,customer_id) REFERENCES alkes.customers(division_id,id) ON DELETE RESTRICT;
ALTER TABLE alkes.customer_qualification_evidence ADD COLUMN customer_id uuid;
ALTER TABLE alkes.customer_qualification_evidence ADD CONSTRAINT fk_customer_qualification_customer
 FOREIGN KEY(division_id,customer_id) REFERENCES alkes.customers(division_id,id) ON DELETE RESTRICT;
CREATE INDEX idx_alkes_customers_name ON alkes.customers(division_id,legal_name);
ALTER TABLE alkes.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE alkes.customers FORCE ROW LEVEL SECURITY;
CREATE POLICY division_runtime_scope ON alkes.customers FOR ALL
 USING(current_user='lumivara_supplier_alkes_runtime'
  AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes'))
 WITH CHECK(current_user='lumivara_supplier_alkes_runtime'
  AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes'));
CREATE POLICY owner_read_scope ON alkes.customers FOR SELECT
 USING(current_user='lumivara_owner_readonly');
GRANT SELECT,INSERT,UPDATE ON alkes.customers TO lumivara_supplier_alkes_runtime;
GRANT SELECT ON alkes.customers TO lumivara_owner_readonly;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0008_alkes_customer_master','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
