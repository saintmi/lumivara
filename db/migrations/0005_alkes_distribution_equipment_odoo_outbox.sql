BEGIN;
CREATE TABLE alkes.sales_orders (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL,
 order_number text NOT NULL, customer_name text NOT NULL, customer_reference text,
 order_date date NOT NULL DEFAULT CURRENT_DATE, required_date date,
 status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','confirmed','allocated','dispatched','delivered','cancelled')),
 currency_code char(3) NOT NULL DEFAULT 'IDR', notes text,
 created_by_subject text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id), UNIQUE(division_id,order_number),
 FOREIGN KEY(division_id) REFERENCES core.divisions(id) ON DELETE RESTRICT,
 CHECK(required_date IS NULL OR required_date>=order_date)
);
CREATE TABLE alkes.sales_order_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, sales_order_id uuid NOT NULL,
 line_no integer NOT NULL CHECK(line_no>0), product_id uuid NOT NULL, ordered_qty numeric(18,4) NOT NULL CHECK(ordered_qty>0),
 unit_price numeric(18,2) NOT NULL DEFAULT 0 CHECK(unit_price>=0), notes text,
 UNIQUE(division_id,id), UNIQUE(division_id,sales_order_id,line_no),
 FOREIGN KEY(division_id,sales_order_id) REFERENCES alkes.sales_orders(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,product_id) REFERENCES alkes.products(division_id,id) ON DELETE RESTRICT
);
CREATE TABLE alkes.distribution_picklists (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL,
 picklist_number text NOT NULL, sales_order_id uuid NOT NULL,
 status text NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','reserved','picked','cancelled')),
 created_by_subject text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), picked_at timestamptz,
 UNIQUE(division_id,id), UNIQUE(division_id,picklist_number),
 FOREIGN KEY(division_id,sales_order_id) REFERENCES alkes.sales_orders(division_id,id) ON DELETE RESTRICT
);
CREATE TABLE alkes.distribution_picklist_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, picklist_id uuid NOT NULL,
 sales_order_line_id uuid NOT NULL, warehouse_id uuid NOT NULL, batch_id uuid, serial_unit_id uuid,
 allocated_qty numeric(18,4) NOT NULL CHECK(allocated_qty>0),
 picked_qty numeric(18,4) NOT NULL DEFAULT 0 CHECK(picked_qty>=0 AND picked_qty<=allocated_qty),
 CHECK(serial_unit_id IS NULL OR picked_qty IN (0,1)),
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id),
 FOREIGN KEY(division_id,picklist_id) REFERENCES alkes.distribution_picklists(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,sales_order_line_id) REFERENCES alkes.sales_order_lines(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,warehouse_id) REFERENCES alkes.warehouses(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,batch_id) REFERENCES alkes.inventory_batches(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,serial_unit_id) REFERENCES alkes.serial_units(division_id,id) ON DELETE RESTRICT,
 CHECK(batch_id IS NULL OR serial_unit_id IS NULL)
);
CREATE OR REPLACE FUNCTION alkes.validate_picklist_allocation()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE prod uuid; needs_batch boolean; needs_serial boolean; available numeric; header_order uuid; header_status text;
BEGIN
 SELECT sol.product_id,p.requires_batch,p.requires_serial,ph.sales_order_id,ph.status
 INTO prod,needs_batch,needs_serial,header_order,header_status
 FROM alkes.sales_order_lines sol
 JOIN alkes.products p ON p.division_id=sol.division_id AND p.id=sol.product_id
 JOIN alkes.distribution_picklists ph ON ph.division_id=sol.division_id
  AND ph.id=NEW.picklist_id AND ph.sales_order_id=sol.sales_order_id
 WHERE sol.division_id=NEW.division_id AND sol.id=NEW.sales_order_line_id;
 IF prod IS NULL OR header_order IS NULL THEN
  RAISE EXCEPTION 'Picklist line and sales order line must belong to the same order';
 END IF;
 IF header_status<>'draft' THEN RAISE EXCEPTION 'Picklist allocations are immutable after reservation'; END IF;
 IF NOT EXISTS(SELECT 1 FROM alkes.warehouses w WHERE w.division_id=NEW.division_id
  AND w.id=NEW.warehouse_id AND NOT w.is_quarantine) THEN
  RAISE EXCEPTION 'Distribution cannot allocate from a quarantine warehouse';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(NEW.division_id::text||':'||prod::text||':'||
  NEW.warehouse_id::text||':'||COALESCE(NEW.batch_id::text,NEW.serial_unit_id::text,'untracked'),0));
 IF needs_batch THEN
  PERFORM pg_advisory_xact_lock(hashtextextended(
   NEW.division_id::text||':'||prod::text||':'||NEW.warehouse_id::text||':fefo',0));
 END IF;
 IF needs_batch AND NEW.batch_id IS NULL THEN
  RAISE EXCEPTION 'Batch-managed products require FEFO batch allocation';
 END IF;
 IF NOT needs_batch AND NEW.batch_id IS NOT NULL THEN
  RAISE EXCEPTION 'Batch supplied for non-batch-managed product';
 END IF;
 IF needs_serial AND (NEW.serial_unit_id IS NULL OR NEW.allocated_qty<>1) THEN
  RAISE EXCEPTION 'Serial-tracked equipment must be allocated one serial per picklist line';
 END IF;
 IF NOT needs_serial AND NEW.serial_unit_id IS NOT NULL THEN
  RAISE EXCEPTION 'Serial supplied for non-serial-tracked product';
 END IF;
 IF NEW.serial_unit_id IS NOT NULL AND NOT EXISTS(
  SELECT 1 FROM alkes.serial_units su
  WHERE su.division_id=NEW.division_id AND su.id=NEW.serial_unit_id AND su.product_id=prod
   AND su.lifecycle_state='available'
   AND NOT EXISTS(SELECT 1 FROM alkes.distribution_picklist_lines pl
    JOIN alkes.distribution_picklists ph ON ph.division_id=pl.division_id AND ph.id=pl.picklist_id
    WHERE pl.division_id=NEW.division_id AND pl.serial_unit_id=NEW.serial_unit_id
     AND ph.status IN ('reserved','picked') AND pl.id<>NEW.id)
   AND (SELECT COALESCE(sum(il.quantity_delta),0) FROM alkes.inventory_ledger il
    WHERE il.division_id=su.division_id AND il.serial_unit_id=su.id AND il.warehouse_id=NEW.warehouse_id)=1
 ) THEN
  RAISE EXCEPTION 'Serial unit is not available at the selected warehouse';
 END IF;
 IF NEW.batch_id IS NOT NULL THEN
  SELECT COALESCE(sum(quantity_delta),0) INTO available
  FROM alkes.inventory_ledger WHERE division_id=NEW.division_id AND product_id=prod
   AND warehouse_id=NEW.warehouse_id AND batch_id=NEW.batch_id;
  available := available - COALESCE((SELECT sum(pl.allocated_qty-pl.picked_qty)
    FROM alkes.distribution_picklist_lines pl
    JOIN alkes.distribution_picklists ph ON ph.division_id=pl.division_id AND ph.id=pl.picklist_id
    WHERE pl.division_id=NEW.division_id AND pl.batch_id=NEW.batch_id
     AND pl.warehouse_id=NEW.warehouse_id AND ph.status IN ('reserved','picked') AND pl.id<>NEW.id),0);
  IF NOT EXISTS(SELECT 1 FROM alkes.fefo_available_stock f
    WHERE f.division_id=NEW.division_id AND f.product_id=prod AND f.warehouse_id=NEW.warehouse_id
     AND f.batch_id=NEW.batch_id AND f.expiry_date>CURRENT_DATE)
    OR available<NEW.allocated_qty THEN
   RAISE EXCEPTION 'Allocation exceeds released, unexpired and unreserved batch stock';
  END IF;
  IF EXISTS(
   SELECT 1 FROM alkes.fefo_available_stock earlier
   WHERE earlier.division_id=NEW.division_id AND earlier.product_id=prod
    AND earlier.warehouse_id=NEW.warehouse_id
    AND earlier.fefo_rank < (SELECT chosen.fefo_rank FROM alkes.fefo_available_stock chosen
      WHERE chosen.division_id=NEW.division_id AND chosen.product_id=prod
       AND chosen.warehouse_id=NEW.warehouse_id AND chosen.batch_id=NEW.batch_id)
    AND earlier.on_hand_quantity-COALESCE((SELECT sum(pl.allocated_qty-pl.picked_qty)
      FROM alkes.distribution_picklist_lines pl
      JOIN alkes.distribution_picklists ph ON ph.division_id=pl.division_id AND ph.id=pl.picklist_id
      WHERE pl.division_id=NEW.division_id AND pl.batch_id=earlier.batch_id
       AND pl.warehouse_id=NEW.warehouse_id AND ph.status IN ('reserved','picked')
       AND pl.id<>NEW.id),0)>0
  ) THEN RAISE EXCEPTION 'FEFO requires allocating earlier-expiring available batches first'; END IF;
 ELSIF NEW.serial_unit_id IS NULL THEN
  SELECT COALESCE(sum(quantity_delta),0) INTO available
  FROM alkes.inventory_ledger WHERE division_id=NEW.division_id AND product_id=prod
   AND warehouse_id=NEW.warehouse_id AND batch_id IS NULL AND serial_unit_id IS NULL;
  available := available - COALESCE((SELECT sum(pl.allocated_qty-pl.picked_qty)
    FROM alkes.distribution_picklist_lines pl
    JOIN alkes.distribution_picklists ph ON ph.division_id=pl.division_id AND ph.id=pl.picklist_id
    WHERE pl.division_id=NEW.division_id AND pl.warehouse_id=NEW.warehouse_id
     AND pl.batch_id IS NULL AND pl.serial_unit_id IS NULL AND ph.status IN ('reserved','picked')
     AND pl.sales_order_line_id IN (SELECT id FROM alkes.sales_order_lines WHERE product_id=prod)
     AND pl.id<>NEW.id),0);
  IF available<NEW.allocated_qty THEN RAISE EXCEPTION 'Allocation exceeds unreserved on-hand stock'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_validate_picklist_allocation BEFORE INSERT OR UPDATE OF sales_order_line_id,warehouse_id,batch_id,serial_unit_id,allocated_qty ON alkes.distribution_picklist_lines
FOR EACH ROW EXECUTE FUNCTION alkes.validate_picklist_allocation();

CREATE OR REPLACE FUNCTION alkes.post_picked_quantity()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE picked_delta numeric(18,4);
DECLARE product uuid;
DECLARE parent_status text;
BEGIN
 SELECT status INTO parent_status FROM alkes.distribution_picklists
  WHERE division_id=NEW.division_id AND id=NEW.picklist_id;
 IF parent_status IS DISTINCT FROM 'reserved' THEN
  RAISE EXCEPTION 'Picklist must be reserved before confirming picked quantities';
 END IF;
 picked_delta := NEW.picked_qty-OLD.picked_qty;
 IF picked_delta<0 THEN RAISE EXCEPTION 'Picked quantity cannot be reduced; use a controlled return workflow'; END IF;
 IF picked_delta>0 THEN
  SELECT product_id INTO product FROM alkes.sales_order_lines
   WHERE division_id=NEW.division_id AND id=NEW.sales_order_line_id;
  INSERT INTO alkes.inventory_ledger(division_id,movement_number,product_id,warehouse_id,batch_id,
   serial_unit_id,movement_type,quantity_delta,source_type,source_id,recorded_by_subject)
  VALUES(NEW.division_id,'PICK-'||replace(gen_random_uuid()::text,'-',''),product,NEW.warehouse_id,
   NEW.batch_id,NEW.serial_unit_id,'issue',-picked_delta,'distribution_picklist',NEW.id::text,'distribution-service');
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_post_picked_quantity AFTER UPDATE OF picked_qty ON alkes.distribution_picklist_lines
FOR EACH ROW EXECUTE FUNCTION alkes.post_picked_quantity();

CREATE OR REPLACE FUNCTION alkes.mark_serial_issued()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.serial_unit_id IS NOT NULL AND NEW.movement_type='issue' THEN
  UPDATE alkes.serial_units SET lifecycle_state='sold'
   WHERE division_id=NEW.division_id AND id=NEW.serial_unit_id;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_mark_serial_issued AFTER INSERT ON alkes.inventory_ledger
FOR EACH ROW EXECUTE FUNCTION alkes.mark_serial_issued();

CREATE TABLE alkes.delivery_runs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL,
 run_number text NOT NULL, status text NOT NULL DEFAULT 'planned'
  CHECK(status IN ('planned','in_transit','completed','failed','cancelled')),
 carrier_name text, driver_name text, vehicle_reference text,
 departed_at timestamptz, completed_at timestamptz, proof_object_key text, proof_sha256 char(64),
 created_by_subject text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id), UNIQUE(division_id,run_number),
 FOREIGN KEY(division_id) REFERENCES core.divisions(id) ON DELETE RESTRICT,
 CHECK(proof_sha256 IS NULL OR proof_sha256 ~ '^[0-9a-f]{64}$')
);
CREATE TABLE alkes.delivery_run_orders (
 division_id uuid NOT NULL, delivery_run_id uuid NOT NULL, sales_order_id uuid NOT NULL,
 delivery_status text NOT NULL DEFAULT 'pending' CHECK(delivery_status IN ('pending','delivered','partial','failed','returned')),
 delivered_at timestamptz, recipient_name text, proof_object_key text, proof_sha256 char(64), notes text,
 PRIMARY KEY(division_id,delivery_run_id,sales_order_id),
 FOREIGN KEY(division_id,delivery_run_id) REFERENCES alkes.delivery_runs(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,sales_order_id) REFERENCES alkes.sales_orders(division_id,id) ON DELETE RESTRICT,
 CHECK(proof_sha256 IS NULL OR proof_sha256 ~ '^[0-9a-f]{64}$'),
 CHECK(delivery_status NOT IN ('delivered','partial') OR (delivered_at IS NOT NULL AND recipient_name IS NOT NULL))
);
CREATE TABLE alkes.equipment_assets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL,
 product_id uuid NOT NULL, serial_unit_id uuid NOT NULL, customer_name text,
 customer_site text, asset_tag text NOT NULL, installation_date date,
 commissioning_date date, warranty_start date, warranty_end date,
 lifecycle_state text NOT NULL DEFAULT 'received'
  CHECK(lifecycle_state IN ('received','allocated','sold','installed','commissioned','in_service','under_maintenance','decommissioned','returned')),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id), UNIQUE(division_id,asset_tag), UNIQUE(division_id,serial_unit_id),
 FOREIGN KEY(division_id,product_id) REFERENCES alkes.products(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,serial_unit_id) REFERENCES alkes.serial_units(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id) REFERENCES core.divisions(id) ON DELETE RESTRICT,
 CHECK(warranty_end IS NULL OR warranty_start IS NULL OR warranty_end>=warranty_start)
);
CREATE OR REPLACE FUNCTION alkes.guard_equipment_asset_state()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE serial_state text;
DECLARE serial_product uuid;
DECLARE serial_tracking boolean;
BEGIN
 SELECT su.lifecycle_state,su.product_id,p.requires_serial
 INTO serial_state,serial_product,serial_tracking
 FROM alkes.serial_units su JOIN alkes.products p
  ON p.division_id=su.division_id AND p.id=su.product_id
 WHERE su.division_id=NEW.division_id AND su.id=NEW.serial_unit_id;
 IF serial_product IS NULL OR serial_product<>NEW.product_id OR NOT serial_tracking THEN
  RAISE EXCEPTION 'Equipment asset must reference a serial-tracked product serial';
 END IF;
 IF serial_state NOT IN ('available','sold','returned') THEN
  RAISE EXCEPTION 'Serial unit is not eligible for equipment asset registration';
 END IF;
 IF TG_OP='UPDATE' AND NEW.lifecycle_state IS DISTINCT FROM OLD.lifecycle_state AND pg_trigger_depth()<=1 THEN
  RAISE EXCEPTION 'Equipment lifecycle state must change through lifecycle events';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_equipment_asset_state BEFORE INSERT OR UPDATE ON alkes.equipment_assets
FOR EACH ROW EXECUTE FUNCTION alkes.guard_equipment_asset_state();

CREATE TABLE alkes.equipment_lifecycle_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, asset_id uuid NOT NULL,
 event_type text NOT NULL CHECK(event_type IN ('received','allocated','sold','delivered','installed','commissioned','warranty_started','maintenance','calibration','repair','decommissioned','returned')),
 event_at timestamptz NOT NULL DEFAULT now(), location_text text, performed_by text NOT NULL,
 reference_number text, evidence_object_key text, evidence_sha256 char(64), notes text,
 UNIQUE(division_id,id),
 FOREIGN KEY(division_id,asset_id) REFERENCES alkes.equipment_assets(division_id,id) ON DELETE RESTRICT,
 CHECK(evidence_sha256 IS NULL OR evidence_sha256 ~ '^[0-9a-f]{64}$')
);
CREATE OR REPLACE FUNCTION alkes.prevent_equipment_event_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Equipment lifecycle history is append-only'; END $$;
CREATE TRIGGER trg_equipment_event_immutable BEFORE UPDATE OR DELETE ON alkes.equipment_lifecycle_events
FOR EACH ROW EXECUTE FUNCTION alkes.prevent_equipment_event_mutation();

CREATE OR REPLACE FUNCTION alkes.apply_equipment_lifecycle_event()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE next_state text;
BEGIN
 next_state := CASE NEW.event_type
  WHEN 'received' THEN 'received'
  WHEN 'allocated' THEN 'allocated'
  WHEN 'sold' THEN 'sold'
  WHEN 'delivered' THEN 'sold'
  WHEN 'installed' THEN 'installed'
  WHEN 'commissioned' THEN 'commissioned'
  WHEN 'warranty_started' THEN 'in_service'
  WHEN 'maintenance' THEN 'under_maintenance'
  WHEN 'calibration' THEN 'in_service'
  WHEN 'repair' THEN 'in_service'
  WHEN 'decommissioned' THEN 'decommissioned'
  WHEN 'returned' THEN 'returned'
 END;
 UPDATE alkes.equipment_assets SET lifecycle_state=next_state,updated_at=now()
 WHERE division_id=NEW.division_id AND id=NEW.asset_id;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_apply_equipment_lifecycle_event AFTER INSERT ON alkes.equipment_lifecycle_events
FOR EACH ROW EXECUTE FUNCTION alkes.apply_equipment_lifecycle_event();

CREATE TABLE alkes.equipment_service_orders (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, asset_id uuid NOT NULL,
 service_number text NOT NULL, service_type text NOT NULL CHECK(service_type IN ('preventive','corrective','calibration','installation')),
 status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','scheduled','in_progress','completed','cancelled')),
 scheduled_at timestamptz, completed_at timestamptz, assigned_to text, findings text, actions_taken text,
 evidence_object_key text, evidence_sha256 char(64), created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id), UNIQUE(division_id,service_number),
 FOREIGN KEY(division_id,asset_id) REFERENCES alkes.equipment_assets(division_id,id) ON DELETE RESTRICT,
 CHECK(evidence_sha256 IS NULL OR evidence_sha256 ~ '^[0-9a-f]{64}$'),
 CHECK(status<>'completed' OR completed_at IS NOT NULL)
);
CREATE TABLE integration.odoo_outbox (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL,
 idempotency_key text NOT NULL, event_type text NOT NULL,
 source_schema text NOT NULL, source_table text NOT NULL, source_id text NOT NULL,
 payload jsonb NOT NULL, payload_sha256 char(64) NOT NULL,
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','processing','sent','retry','dead_letter')),
 attempt_count integer NOT NULL DEFAULT 0 CHECK(attempt_count>=0),
 next_attempt_at timestamptz NOT NULL DEFAULT now(), last_error text,
 odoo_model text, odoo_record_id text, created_at timestamptz NOT NULL DEFAULT now(), sent_at timestamptz,
 UNIQUE(division_id,id), UNIQUE(division_id,idempotency_key),
 FOREIGN KEY(division_id) REFERENCES core.divisions(id) ON DELETE RESTRICT,
 CHECK(payload_sha256 ~ '^[0-9a-f]{64}$')
);
CREATE TABLE integration.odoo_sync_attempts (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), division_id uuid NOT NULL, outbox_id uuid NOT NULL,
 attempt_number integer NOT NULL CHECK(attempt_number>0), outcome text NOT NULL CHECK(outcome IN ('success','retry','failure')),
 request_sha256 char(64), response_sha256 char(64), http_status integer, error_code text, attempted_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,id), UNIQUE(division_id,outbox_id,attempt_number),
 FOREIGN KEY(division_id,outbox_id) REFERENCES integration.odoo_outbox(division_id,id) ON DELETE RESTRICT
);
CREATE OR REPLACE FUNCTION integration.prevent_outbox_payload_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (NEW.division_id,NEW.idempotency_key,NEW.event_type,NEW.source_schema,NEW.source_table,NEW.source_id,NEW.payload,NEW.payload_sha256)
 IS DISTINCT FROM
 (OLD.division_id,OLD.idempotency_key,OLD.event_type,OLD.source_schema,OLD.source_table,OLD.source_id,OLD.payload,OLD.payload_sha256)
 THEN RAISE EXCEPTION 'Odoo outbox event identity and payload are immutable'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_outbox_payload_immutable BEFORE UPDATE ON integration.odoo_outbox
FOR EACH ROW EXECUTE FUNCTION integration.prevent_outbox_payload_mutation();

CREATE INDEX idx_sales_orders_status ON alkes.sales_orders(division_id,status,order_date);
CREATE INDEX idx_picklists_order_status ON alkes.distribution_picklists(division_id,sales_order_id,status);
CREATE INDEX idx_delivery_runs_status ON alkes.delivery_runs(division_id,status);
CREATE INDEX idx_equipment_customer_state ON alkes.equipment_assets(division_id,customer_name,lifecycle_state);
CREATE INDEX idx_equipment_service_due ON alkes.equipment_service_orders(division_id,status,scheduled_at);
CREATE INDEX idx_odoo_outbox_pending ON integration.odoo_outbox(state,next_attempt_at) WHERE state IN ('pending','retry');

DO $$
DECLARE t text; p text;
BEGIN
 FOREACH t IN ARRAY ARRAY['alkes.sales_orders','alkes.sales_order_lines','alkes.distribution_picklists',
 'alkes.distribution_picklist_lines','alkes.delivery_runs','alkes.delivery_run_orders','alkes.equipment_assets',
 'alkes.equipment_lifecycle_events','alkes.equipment_service_orders','integration.odoo_outbox','integration.odoo_sync_attempts'] LOOP
  EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY',t);
  p := $policy$ current_user='lumivara_supplier_alkes_runtime'
   AND division_id=(SELECT id FROM core.divisions WHERE code='supplier_alkes') $policy$;
  EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING (%s) WITH CHECK (%s)',t,p,p);
  EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user=%L)',t,'lumivara_owner_readonly');
 END LOOP;
END $$;
CREATE POLICY division_runtime_scope_cadas ON integration.odoo_outbox FOR ALL
 USING (current_user='lumivara_cadas_runtime'
  AND division_id=(SELECT id FROM core.divisions WHERE code='cadas'))
 WITH CHECK (current_user='lumivara_cadas_runtime'
  AND division_id=(SELECT id FROM core.divisions WHERE code='cadas'));
CREATE POLICY division_runtime_scope_cadas ON integration.odoo_sync_attempts FOR ALL
 USING (current_user='lumivara_cadas_runtime'
  AND division_id=(SELECT id FROM core.divisions WHERE code='cadas'))
 WITH CHECK (current_user='lumivara_cadas_runtime'
  AND division_id=(SELECT id FROM core.divisions WHERE code='cadas'));
GRANT SELECT,INSERT,UPDATE ON alkes.sales_orders,alkes.sales_order_lines,alkes.distribution_picklists,
 alkes.distribution_picklist_lines,alkes.delivery_runs,alkes.delivery_run_orders,alkes.equipment_assets,
 alkes.equipment_lifecycle_events,alkes.equipment_service_orders TO lumivara_supplier_alkes_runtime;
GRANT SELECT,INSERT,UPDATE ON integration.odoo_outbox TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
GRANT SELECT,INSERT ON integration.odoo_sync_attempts TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
GRANT SELECT ON alkes.sales_orders,alkes.sales_order_lines,alkes.distribution_picklists,
 alkes.distribution_picklist_lines,alkes.delivery_runs,alkes.delivery_run_orders,alkes.equipment_assets,
 alkes.equipment_lifecycle_events,alkes.equipment_service_orders,integration.odoo_outbox,integration.odoo_sync_attempts
 TO lumivara_owner_readonly;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0005_alkes_distribution_equipment_odoo_outbox','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
