BEGIN;
CREATE TABLE alkes.inventory_batches (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 product_id uuid NOT NULL,
 warehouse_id uuid NOT NULL,
 batch_number text NOT NULL,
 manufacture_date date,
 expiry_date date NOT NULL,
 quality_state text NOT NULL DEFAULT 'quarantine'
  CHECK(quality_state IN ('quarantine','released','rejected','recalled')),
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id),
 UNIQUE(division_id,product_id,batch_number),
 FOREIGN KEY(division_id,product_id) REFERENCES alkes.products(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,warehouse_id) REFERENCES alkes.warehouses(division_id,id) ON DELETE RESTRICT,
 CHECK(manufacture_date IS NULL OR manufacture_date<=expiry_date)
);
CREATE OR REPLACE FUNCTION alkes.guard_batch_quality_state()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='INSERT' AND NEW.quality_state<>'quarantine' THEN
  RAISE EXCEPTION 'New batches must enter quarantine pending QC';
 END IF;
 IF TG_OP='UPDATE' AND NEW.quality_state IS DISTINCT FROM OLD.quality_state AND pg_trigger_depth()<=1 THEN
  RAISE EXCEPTION 'Batch quality state can only change through QC, quarantine or recall workflows';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_batch_quality_state BEFORE INSERT OR UPDATE ON alkes.inventory_batches
FOR EACH ROW EXECUTE FUNCTION alkes.guard_batch_quality_state();

CREATE TABLE alkes.serial_units (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 product_id uuid NOT NULL,
 batch_id uuid,
 serial_number text NOT NULL,
 lifecycle_state text NOT NULL DEFAULT 'quarantine'
  CHECK(lifecycle_state IN ('quarantine','available','allocated','sold','returned','recalled','scrapped','rejected')),
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id),
 UNIQUE(division_id,product_id,serial_number),
 FOREIGN KEY(division_id,product_id) REFERENCES alkes.products(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,batch_id) REFERENCES alkes.inventory_batches(division_id,id) ON DELETE RESTRICT
);
CREATE OR REPLACE FUNCTION alkes.guard_serial_state()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='INSERT' AND NEW.lifecycle_state<>'quarantine' THEN
  RAISE EXCEPTION 'New serial units must enter quarantine pending QC';
 END IF;
 IF TG_OP='UPDATE' AND NEW.lifecycle_state IS DISTINCT FROM OLD.lifecycle_state AND pg_trigger_depth()<=1 THEN
  RAISE EXCEPTION 'Serial state can only change through QC, quarantine or recall workflows';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_serial_state BEFORE INSERT OR UPDATE ON alkes.serial_units
FOR EACH ROW EXECUTE FUNCTION alkes.guard_serial_state();

ALTER TABLE alkes.grn_staging_lines
 ADD CONSTRAINT uq_grn_staging_lines_division_id UNIQUE(division_id,id);

CREATE TABLE alkes.qc_inspections (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 grn_line_id uuid NOT NULL,
 batch_id uuid,
 serial_unit_id uuid,
 inspection_number text NOT NULL,
 result text NOT NULL CHECK(result IN ('accepted','quarantined','rejected')),
 inspected_by_subject text NOT NULL,
 inspected_at timestamptz NOT NULL DEFAULT now(),
 evidence_object_key text,
 evidence_sha256 char(64),
 notes text,
 UNIQUE(division_id,id),
 UNIQUE(division_id,inspection_number),
 FOREIGN KEY(division_id,grn_line_id) REFERENCES alkes.grn_staging_lines(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,batch_id) REFERENCES alkes.inventory_batches(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,serial_unit_id) REFERENCES alkes.serial_units(division_id,id) ON DELETE RESTRICT,
 CHECK((batch_id IS NOT NULL)::int + (serial_unit_id IS NOT NULL)::int <= 1),
 CHECK(evidence_sha256 IS NULL OR evidence_sha256 ~ '^[0-9a-f]{64}$'),
 CHECK(result<>'rejected' OR NULLIF(btrim(notes),'') IS NOT NULL)
);
CREATE OR REPLACE FUNCTION alkes.validate_qc_target()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE expected_product uuid;
DECLARE requires_batch boolean;
DECLARE requires_serial boolean;
BEGIN
 SELECT pol.product_id,p.requires_batch,p.requires_serial INTO expected_product,requires_batch,requires_serial
 FROM alkes.grn_staging_lines gl
 JOIN alkes.purchase_order_lines pol
  ON pol.division_id=gl.division_id AND pol.purchase_order_id=gl.purchase_order_id
  AND pol.id=gl.purchase_order_line_id
 JOIN alkes.products p ON p.division_id=pol.division_id AND p.id=pol.product_id
 WHERE gl.division_id=NEW.division_id AND gl.id=NEW.grn_line_id;
 IF expected_product IS NULL THEN RAISE EXCEPTION 'QC inspection must reference a valid GRN line'; END IF;
 IF requires_batch AND NEW.batch_id IS NULL THEN RAISE EXCEPTION 'Batch-tracked product QC requires a batch'; END IF;
 IF requires_serial AND NEW.serial_unit_id IS NULL THEN RAISE EXCEPTION 'Serial-tracked product QC requires a serial'; END IF;
 IF NOT requires_batch AND NEW.batch_id IS NOT NULL THEN RAISE EXCEPTION 'QC batch supplied for untracked product'; END IF;
 IF NOT requires_serial AND NEW.serial_unit_id IS NOT NULL THEN RAISE EXCEPTION 'QC serial supplied for untracked product'; END IF;
 IF NEW.batch_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM alkes.inventory_batches
  WHERE division_id=NEW.division_id AND id=NEW.batch_id AND product_id=expected_product) THEN
  RAISE EXCEPTION 'QC batch must match the GRN product';
 END IF;
 IF NEW.serial_unit_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM alkes.serial_units
  WHERE division_id=NEW.division_id AND id=NEW.serial_unit_id AND product_id=expected_product) THEN
  RAISE EXCEPTION 'QC serial must match the GRN product';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_validate_qc_target BEFORE INSERT ON alkes.qc_inspections
FOR EACH ROW EXECUTE FUNCTION alkes.validate_qc_target();

CREATE OR REPLACE FUNCTION alkes.apply_qc_disposition()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.batch_id IS NOT NULL THEN
  UPDATE alkes.inventory_batches SET quality_state =
   CASE NEW.result WHEN 'accepted' THEN 'released' WHEN 'quarantined' THEN 'quarantine' ELSE 'rejected' END
  WHERE division_id=NEW.division_id AND id=NEW.batch_id;
 ELSIF NEW.serial_unit_id IS NOT NULL THEN
  UPDATE alkes.serial_units SET lifecycle_state =
   CASE NEW.result WHEN 'accepted' THEN 'available' WHEN 'quarantined' THEN 'quarantine' ELSE 'rejected' END
  WHERE division_id=NEW.division_id AND id=NEW.serial_unit_id;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_apply_qc_disposition AFTER INSERT ON alkes.qc_inspections
FOR EACH ROW EXECUTE FUNCTION alkes.apply_qc_disposition();

CREATE TABLE alkes.quarantine_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 batch_id uuid,
 serial_unit_id uuid,
 reason_code text NOT NULL,
 reason_detail text NOT NULL,
 opened_by_subject text NOT NULL,
 opened_at timestamptz NOT NULL DEFAULT now(),
 released_by_subject text,
 released_at timestamptz,
 release_notes text,
 UNIQUE(division_id,id),
 FOREIGN KEY(division_id,batch_id) REFERENCES alkes.inventory_batches(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,serial_unit_id) REFERENCES alkes.serial_units(division_id,id) ON DELETE RESTRICT,
 CHECK((batch_id IS NOT NULL)::int + (serial_unit_id IS NOT NULL)::int = 1),
 CHECK((released_at IS NULL AND released_by_subject IS NULL) OR
       (released_at IS NOT NULL AND released_by_subject IS NOT NULL AND NULLIF(btrim(release_notes),'') IS NOT NULL))
);
CREATE OR REPLACE FUNCTION alkes.apply_quarantine_event()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.batch_id IS NOT NULL THEN
  UPDATE alkes.inventory_batches SET quality_state='quarantine'
   WHERE division_id=NEW.division_id AND id=NEW.batch_id;
 ELSE
  UPDATE alkes.serial_units SET lifecycle_state='quarantine'
   WHERE division_id=NEW.division_id AND id=NEW.serial_unit_id;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_apply_quarantine_event AFTER INSERT ON alkes.quarantine_events
FOR EACH ROW EXECUTE FUNCTION alkes.apply_quarantine_event();

CREATE TABLE alkes.recall_cases (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 recall_number text NOT NULL,
 source_type text NOT NULL CHECK(source_type IN ('manufacturer','regulator','internal','customer')),
 source_reference text,
 reason text NOT NULL,
 status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','investigating','contained','closed')),
 opened_by_subject text NOT NULL,
 opened_at timestamptz NOT NULL DEFAULT now(),
 closed_by_subject text,
 closed_at timestamptz,
 closure_notes text,
 UNIQUE(division_id,id),
 UNIQUE(division_id,recall_number),
 FOREIGN KEY(division_id) REFERENCES core.divisions(id) ON DELETE RESTRICT,
 CHECK((status='closed' AND closed_at IS NOT NULL AND closed_by_subject IS NOT NULL AND closure_notes IS NOT NULL) OR status<>'closed')
);
CREATE OR REPLACE FUNCTION alkes.apply_recall_target()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.batch_id IS NOT NULL THEN
  UPDATE alkes.inventory_batches SET quality_state='recalled'
   WHERE division_id=NEW.division_id AND id=NEW.batch_id;
 ELSE
  UPDATE alkes.serial_units SET lifecycle_state='recalled'
   WHERE division_id=NEW.division_id AND id=NEW.serial_unit_id;
 END IF;
 RETURN NEW;
END $$;

CREATE TABLE alkes.recall_targets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 recall_case_id uuid NOT NULL,
 batch_id uuid,
 serial_unit_id uuid,
 customer_name text,
 customer_reference text,
 affected_quantity numeric(18,4),
 containment_state text NOT NULL DEFAULT 'pending' CHECK(containment_state IN ('pending','located','blocked','customer_notified','returned','resolved')),
 notes text,
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id),
 FOREIGN KEY(division_id,recall_case_id) REFERENCES alkes.recall_cases(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,batch_id) REFERENCES alkes.inventory_batches(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,serial_unit_id) REFERENCES alkes.serial_units(division_id,id) ON DELETE RESTRICT,
 CHECK((batch_id IS NOT NULL)::int + (serial_unit_id IS NOT NULL)::int = 1),
 CHECK(affected_quantity IS NULL OR affected_quantity>0)
);
CREATE TRIGGER trg_apply_recall_target AFTER INSERT ON alkes.recall_targets
FOR EACH ROW EXECUTE FUNCTION alkes.apply_recall_target();

CREATE TABLE alkes.inventory_ledger (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 movement_number text NOT NULL,
 product_id uuid NOT NULL,
 warehouse_id uuid NOT NULL,
 batch_id uuid,
 serial_unit_id uuid,
 movement_type text NOT NULL CHECK(movement_type IN ('receipt','issue','transfer_in','transfer_out','adjustment_in','adjustment_out','customer_return','supplier_return')),
 quantity_delta numeric(18,4) NOT NULL CHECK(quantity_delta<>0),
 source_type text NOT NULL,
 source_id text NOT NULL,
 qc_inspection_id uuid,
 occurred_at timestamptz NOT NULL DEFAULT now(),
 recorded_by_subject text NOT NULL,
 correlation_id text,
 UNIQUE(division_id,id),
 UNIQUE(division_id,movement_number),
 UNIQUE(division_id,source_type,source_id,movement_type,serial_unit_id),
 FOREIGN KEY(division_id,product_id) REFERENCES alkes.products(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,warehouse_id) REFERENCES alkes.warehouses(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,batch_id) REFERENCES alkes.inventory_batches(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,serial_unit_id) REFERENCES alkes.serial_units(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,qc_inspection_id) REFERENCES alkes.qc_inspections(division_id,id) ON DELETE RESTRICT,
 CHECK((movement_type IN ('receipt','transfer_in','adjustment_in','customer_return') AND quantity_delta>0)
    OR (movement_type IN ('issue','transfer_out','adjustment_out','supplier_return') AND quantity_delta<0)),
 CHECK(serial_unit_id IS NULL OR abs(quantity_delta)=1)
);
CREATE OR REPLACE FUNCTION alkes.validate_inventory_movement()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE needs_batch boolean;
DECLARE needs_serial boolean;
DECLARE batch_state text;
DECLARE batch_expiry date;
DECLARE serial_state text;
DECLARE warehouse_quarantine boolean;
DECLARE on_hand numeric;
DECLARE reserved_qty numeric;
DECLARE outbound boolean;
DECLARE lock_key bigint;
BEGIN
 SELECT requires_batch,requires_serial INTO needs_batch,needs_serial
 FROM alkes.products WHERE division_id=NEW.division_id AND id=NEW.product_id;
 IF needs_batch IS NULL THEN RAISE EXCEPTION 'Unknown product for inventory movement'; END IF;
 IF needs_batch AND NEW.batch_id IS NULL THEN RAISE EXCEPTION 'Batch-tracked product requires a batch'; END IF;
 IF needs_serial AND NEW.serial_unit_id IS NULL THEN RAISE EXCEPTION 'Serial-tracked product requires a serial'; END IF;
 IF NOT needs_batch AND NEW.batch_id IS NOT NULL THEN RAISE EXCEPTION 'Batch supplied for untracked product'; END IF;
 IF NOT needs_serial AND NEW.serial_unit_id IS NOT NULL THEN RAISE EXCEPTION 'Serial supplied for untracked product'; END IF;
 outbound := NEW.movement_type IN ('issue','transfer_out','supplier_return');
 SELECT is_quarantine INTO warehouse_quarantine FROM alkes.warehouses
 WHERE division_id=NEW.division_id AND id=NEW.warehouse_id;
 IF warehouse_quarantine IS NULL THEN RAISE EXCEPTION 'Unknown warehouse'; END IF;
 IF outbound AND warehouse_quarantine THEN RAISE EXCEPTION 'Quarantine warehouse stock cannot be dispatched'; END IF;
 IF NEW.batch_id IS NOT NULL THEN
  SELECT quality_state,expiry_date INTO batch_state,batch_expiry FROM alkes.inventory_batches
  WHERE division_id=NEW.division_id AND id=NEW.batch_id AND product_id=NEW.product_id;
  IF batch_state IS NULL THEN RAISE EXCEPTION 'Batch does not belong to product'; END IF;
  IF outbound AND (batch_state<>'released' OR batch_expiry<=CURRENT_DATE) THEN
   RAISE EXCEPTION 'Blocked or expired batch cannot leave stock';
  END IF;
 END IF;
 IF NEW.serial_unit_id IS NOT NULL THEN
  SELECT lifecycle_state INTO serial_state FROM alkes.serial_units
  WHERE division_id=NEW.division_id AND id=NEW.serial_unit_id AND product_id=NEW.product_id;
  IF serial_state IS NULL THEN RAISE EXCEPTION 'Serial does not belong to product'; END IF;
  IF outbound AND serial_state<>'available' THEN
   RAISE EXCEPTION 'Serial is not available for outbound movement';
  END IF;
 END IF;
 IF NEW.movement_type IN ('receipt','customer_return','adjustment_in') AND NOT warehouse_quarantine
    AND NEW.qc_inspection_id IS NULL THEN
  RAISE EXCEPTION 'Stock entering a normal warehouse requires QC evidence';
 END IF;
 IF NEW.qc_inspection_id IS NOT NULL AND NOT EXISTS (
  SELECT 1 FROM alkes.qc_inspections q WHERE q.division_id=NEW.division_id
   AND q.id=NEW.qc_inspection_id AND q.result='accepted'
   AND ((NEW.batch_id IS NOT NULL AND q.batch_id=NEW.batch_id)
     OR (NEW.serial_unit_id IS NOT NULL AND q.serial_unit_id=NEW.serial_unit_id)
     OR (NEW.batch_id IS NULL AND NEW.serial_unit_id IS NULL AND q.batch_id IS NULL AND q.serial_unit_id IS NULL))
 ) THEN RAISE EXCEPTION 'Accepted QC evidence must match the received product, batch or serial'; END IF;
 IF outbound THEN
  lock_key := hashtextextended(NEW.division_id::text||':'||NEW.product_id::text||':'||
    NEW.warehouse_id::text||':'||COALESCE(NEW.batch_id::text,NEW.serial_unit_id::text,'untracked'),0);
  PERFORM pg_advisory_xact_lock(lock_key);
  SELECT COALESCE(sum(quantity_delta),0) INTO on_hand
  FROM alkes.inventory_ledger
  WHERE division_id=NEW.division_id AND product_id=NEW.product_id AND warehouse_id=NEW.warehouse_id
   AND batch_id IS NOT DISTINCT FROM NEW.batch_id
   AND serial_unit_id IS NOT DISTINCT FROM NEW.serial_unit_id;
  SELECT COALESCE(sum(pl.allocated_qty-pl.picked_qty),0) INTO reserved_qty
  FROM alkes.distribution_picklist_lines pl
  JOIN alkes.distribution_picklists ph ON ph.division_id=pl.division_id AND ph.id=pl.picklist_id
  JOIN alkes.sales_order_lines sol ON sol.division_id=pl.division_id AND sol.id=pl.sales_order_line_id
  WHERE pl.division_id=NEW.division_id AND sol.product_id=NEW.product_id
   AND pl.warehouse_id=NEW.warehouse_id
   AND pl.batch_id IS NOT DISTINCT FROM NEW.batch_id
   AND pl.serial_unit_id IS NOT DISTINCT FROM NEW.serial_unit_id
   AND ph.status IN ('reserved','picked')
   AND (NEW.source_type<>'distribution_picklist' OR pl.id::text<>NEW.source_id);
  IF on_hand-reserved_qty<abs(NEW.quantity_delta) THEN
   RAISE EXCEPTION 'Insufficient unreserved on-hand stock';
  END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_validate_inventory_movement BEFORE INSERT ON alkes.inventory_ledger
FOR EACH ROW EXECUTE FUNCTION alkes.validate_inventory_movement();
CREATE OR REPLACE FUNCTION alkes.prevent_inventory_ledger_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Inventory ledger is append-only'; END $$;
CREATE TRIGGER trg_inventory_ledger_immutable BEFORE UPDATE OR DELETE ON alkes.inventory_ledger
FOR EACH ROW EXECUTE FUNCTION alkes.prevent_inventory_ledger_mutation();

CREATE VIEW alkes.inventory_balances WITH (security_invoker=true) AS
 SELECT l.division_id,l.product_id,l.warehouse_id,l.batch_id,l.serial_unit_id,
        sum(l.quantity_delta) AS on_hand_quantity
 FROM alkes.inventory_ledger l
 GROUP BY l.division_id,l.product_id,l.warehouse_id,l.batch_id,l.serial_unit_id;
CREATE VIEW alkes.fefo_available_stock WITH (security_invoker=true) AS
 SELECT b.division_id,b.product_id,b.warehouse_id,b.batch_id,b.on_hand_quantity,
        ib.batch_number,ib.expiry_date,
        row_number() OVER(PARTITION BY b.division_id,b.product_id,b.warehouse_id
          ORDER BY ib.expiry_date ASC,ib.batch_number ASC) AS fefo_rank
 FROM alkes.inventory_balances b
 JOIN alkes.inventory_batches ib ON ib.division_id=b.division_id AND ib.id=b.batch_id
 JOIN alkes.warehouses w ON w.division_id=b.division_id AND w.id=b.warehouse_id
 WHERE b.on_hand_quantity>0 AND ib.quality_state='released'
   AND ib.expiry_date>CURRENT_DATE AND NOT w.is_quarantine
   AND NOT EXISTS(SELECT 1 FROM alkes.recall_targets rt
     JOIN alkes.recall_cases rc ON rc.division_id=rt.division_id AND rc.id=rt.recall_case_id
     WHERE rt.division_id=b.division_id AND rt.batch_id=b.batch_id AND rc.status<>'closed');

CREATE INDEX idx_alkes_batches_fefo ON alkes.inventory_batches(division_id,product_id,expiry_date);
CREATE INDEX idx_alkes_ledger_stock ON alkes.inventory_ledger(division_id,product_id,warehouse_id,occurred_at);
CREATE INDEX idx_alkes_recall_target_batch ON alkes.recall_targets(division_id,batch_id);
CREATE INDEX idx_alkes_qc_grn_line ON alkes.qc_inspections(division_id,grn_line_id);

DO $$
DECLARE t text; p text;
BEGIN
 FOREACH t IN ARRAY ARRAY['alkes.inventory_batches','alkes.serial_units','alkes.qc_inspections',
 'alkes.quarantine_events','alkes.recall_cases','alkes.recall_targets','alkes.inventory_ledger'] LOOP
  EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY',t);
  p := $policy$ current_user='lumivara_supplier_alkes_runtime'
   AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes') $policy$;
  EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING (%s) WITH CHECK (%s)',t,p,p);
  EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user=%L)',t,'lumivara_owner_readonly');
 END LOOP;
END $$;
GRANT SELECT,INSERT,UPDATE ON alkes.inventory_batches,alkes.serial_units,alkes.qc_inspections,
 alkes.quarantine_events,alkes.recall_cases,alkes.recall_targets TO lumivara_supplier_alkes_runtime;
GRANT SELECT,INSERT ON alkes.inventory_ledger TO lumivara_supplier_alkes_runtime;
GRANT SELECT ON alkes.inventory_batches,alkes.serial_units,alkes.qc_inspections,
 alkes.quarantine_events,alkes.recall_cases,alkes.recall_targets,alkes.inventory_ledger,
 alkes.inventory_balances,alkes.fefo_available_stock TO lumivara_owner_readonly,lumivara_supplier_alkes_runtime;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0004_alkes_inventory_quality_traceability','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
