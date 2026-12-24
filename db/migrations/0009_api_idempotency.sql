BEGIN;
CREATE TABLE core.api_idempotency (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
 idempotency_key text NOT NULL,
 operation text NOT NULL,
 request_sha256 char(64) NOT NULL CHECK(request_sha256 ~ '^[0-9a-f]{64}$'),
 response_json jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,idempotency_key,operation)
);
ALTER TABLE core.api_idempotency ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.api_idempotency FORCE ROW LEVEL SECURITY;
CREATE POLICY division_runtime_scope ON core.api_idempotency FOR ALL
 USING (
  (current_user='lumivara_supplier_alkes_runtime' AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes'))
  OR
  (current_user='lumivara_cadas_runtime' AND division_id=(SELECT id FROM core.divisions WHERE code='cadas'))
 )
 WITH CHECK (
  (current_user='lumivara_supplier_alkes_runtime' AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes'))
  OR
  (current_user='lumivara_cadas_runtime' AND division_id=(SELECT id FROM core.divisions WHERE code='cadas'))
 );
CREATE POLICY owner_read_scope ON core.api_idempotency FOR SELECT
 USING(current_user='lumivara_owner_readonly');
GRANT SELECT,INSERT ON core.api_idempotency TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
GRANT SELECT ON core.api_idempotency TO lumivara_owner_readonly;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0009_api_idempotency','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
