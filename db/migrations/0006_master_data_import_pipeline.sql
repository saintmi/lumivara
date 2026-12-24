BEGIN;
CREATE TABLE integration.master_import_batches (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 target_entity text NOT NULL CHECK(target_entity IN
  ('supplier','customer','unit_of_measure','product_category','product','warehouse','student','tutor','service','class_group')),
 source_filename text NOT NULL,
 source_sha256 char(64) NOT NULL CHECK(source_sha256 ~ '^[0-9a-f]{64}$'),
 source_size_bytes bigint NOT NULL CHECK(source_size_bytes>0),
 row_count integer NOT NULL CHECK(row_count>=0),
 status text NOT NULL DEFAULT 'uploaded' CHECK(status IN ('uploaded','validating','validated','applying','completed','completed_with_rejections','failed')),
 created_by_subject text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 validated_at timestamptz,
 completed_at timestamptz,
 UNIQUE(division_id,id),
 UNIQUE(division_id,target_entity,source_sha256),
 FOREIGN KEY(division_id) REFERENCES core.divisions(id) ON DELETE RESTRICT,
 CHECK((status IN ('completed','completed_with_rejections','failed') AND completed_at IS NOT NULL) OR status NOT IN ('completed','completed_with_rejections','failed'))
);
CREATE TABLE integration.master_import_rows (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 batch_id uuid NOT NULL,
 row_number integer NOT NULL CHECK(row_number>0),
 natural_key text NOT NULL,
 payload jsonb NOT NULL,
 row_sha256 char(64) NOT NULL CHECK(row_sha256 ~ '^[0-9a-f]{64}$'),
 status text NOT NULL DEFAULT 'staged' CHECK(status IN ('staged','validated','rejected','duplicate','applied')),
 duplicate_of uuid,
 target_record_id uuid,
 created_at timestamptz NOT NULL DEFAULT now(),
 applied_at timestamptz,
 UNIQUE(division_id,id),
 UNIQUE(division_id,batch_id,row_number),
 UNIQUE(division_id,batch_id,natural_key),
 FOREIGN KEY(division_id,batch_id) REFERENCES integration.master_import_batches(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,duplicate_of) REFERENCES integration.master_import_rows(division_id,id) ON DELETE RESTRICT,
 CHECK(duplicate_of IS NULL OR status='duplicate'),
 CHECK(status<>'applied' OR (target_record_id IS NOT NULL AND applied_at IS NOT NULL))
);
CREATE TABLE integration.master_import_rejections (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 import_row_id uuid NOT NULL,
 rejection_code text NOT NULL,
 field_name text,
 message text NOT NULL,
 severity text NOT NULL DEFAULT 'error' CHECK(severity IN ('warning','error')),
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id),
 FOREIGN KEY(division_id,import_row_id) REFERENCES integration.master_import_rows(division_id,id) ON DELETE RESTRICT
);
CREATE TABLE integration.master_import_reports (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 batch_id uuid NOT NULL,
 report_type text NOT NULL CHECK(report_type IN ('validation','application')),
 total_rows integer NOT NULL CHECK(total_rows>=0),
 accepted_rows integer NOT NULL CHECK(accepted_rows>=0),
 rejected_rows integer NOT NULL CHECK(rejected_rows>=0),
 duplicate_rows integer NOT NULL CHECK(duplicate_rows>=0),
 applied_rows integer NOT NULL CHECK(applied_rows>=0),
 report_payload jsonb NOT NULL,
 report_sha256 char(64) NOT NULL CHECK(report_sha256 ~ '^[0-9a-f]{64}$'),
 generated_by_subject text NOT NULL,
 generated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id),
 FOREIGN KEY(division_id,batch_id) REFERENCES integration.master_import_batches(division_id,id) ON DELETE RESTRICT,
 CHECK(accepted_rows+rejected_rows+duplicate_rows<=total_rows),
 CHECK(applied_rows<=accepted_rows)
);
CREATE OR REPLACE FUNCTION integration.guard_master_import_batch()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' AND (NEW.division_id,NEW.target_entity,NEW.source_filename,NEW.source_sha256,
  NEW.source_size_bytes,NEW.row_count,NEW.created_by_subject)
 IS DISTINCT FROM (OLD.division_id,OLD.target_entity,OLD.source_filename,OLD.source_sha256,
  OLD.source_size_bytes,OLD.row_count,OLD.created_by_subject) THEN
  RAISE EXCEPTION 'Master import source identity is immutable';
 END IF;
 IF TG_OP='UPDATE' AND OLD.status IN ('completed','completed_with_rejections','failed')
  AND NEW.status IS DISTINCT FROM OLD.status THEN
  RAISE EXCEPTION 'Terminal import batch status is immutable';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_master_import_batch BEFORE UPDATE ON integration.master_import_batches
FOR EACH ROW EXECUTE FUNCTION integration.guard_master_import_batch();

CREATE INDEX idx_master_import_batch_status ON integration.master_import_batches(division_id,status,created_at);
CREATE INDEX idx_master_import_rows_status ON integration.master_import_rows(division_id,batch_id,status);
CREATE INDEX idx_master_import_rejections_row ON integration.master_import_rejections(division_id,import_row_id);
CREATE INDEX idx_master_import_reports_batch ON integration.master_import_reports(division_id,batch_id,generated_at);

DO $$
DECLARE t text; p text;
BEGIN
 FOREACH t IN ARRAY ARRAY['integration.master_import_batches','integration.master_import_rows',
 'integration.master_import_rejections','integration.master_import_reports'] LOOP
  EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY',t);
  p := $policy$
   ((current_user='lumivara_supplier_alkes_runtime' AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes'))
    OR (current_user='lumivara_cadas_runtime' AND division_id=(SELECT id FROM core.divisions WHERE code='cadas')))
  $policy$;
  EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING (%s) WITH CHECK (%s)',t,p,p);
  EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user=%L)',t,'lumivara_owner_readonly');
 END LOOP;
END $$;
GRANT SELECT,INSERT,UPDATE ON integration.master_import_batches,integration.master_import_rows,
 integration.master_import_rejections,integration.master_import_reports
 TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
GRANT SELECT ON integration.master_import_batches,integration.master_import_rows,
 integration.master_import_rejections,integration.master_import_reports TO lumivara_owner_readonly;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0006_master_data_import_pipeline','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
