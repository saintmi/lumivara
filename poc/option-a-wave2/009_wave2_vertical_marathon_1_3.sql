-- Wave 2 Marathons 1-3: vertical aggregates, transactional guards and shared RLS.
-- Disposable Option A POC only. Never apply to production without a separate migration review.
SET search_path = wave2_option_a, public;

-- ---------------------------------------------------------------------------
-- A. Supplier Alkes: purchasing, receiving, warehouse ledger and fulfilment.
-- ---------------------------------------------------------------------------
CREATE TABLE purchase_order (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES division(id),
  supplier_id uuid NOT NULL,
  po_number text NOT NULL,
  ordered_on date NOT NULL,
  expected_on date,
  status text NOT NULL CHECK (status IN ('DRAFT','APPROVED','PART_RECEIVED','RECEIVED','CANCELLED')),
  currency char(3) NOT NULL DEFAULT 'IDR',
  idempotency_key text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, po_number),
  UNIQUE (id, division_id),
  FOREIGN KEY (supplier_id, division_id) REFERENCES supplier(id, division_id),
  CHECK (expected_on IS NULL OR expected_on >= ordered_on)
);
CREATE TABLE purchase_order_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  purchase_order_id uuid NOT NULL,
  product_id uuid NOT NULL,
  line_no integer NOT NULL CHECK (line_no > 0),
  ordered_qty numeric(18,4) NOT NULL CHECK (ordered_qty > 0),
  unit_price numeric(18,2) NOT NULL CHECK (unit_price >= 0),
  received_qty numeric(18,4) NOT NULL DEFAULT 0 CHECK (received_qty >= 0 AND received_qty <= ordered_qty),
  UNIQUE (purchase_order_id, line_no),
  UNIQUE (id, division_id),
  FOREIGN KEY (purchase_order_id, division_id) REFERENCES purchase_order(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id)
);
CREATE TABLE goods_receipt (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  purchase_order_id uuid NOT NULL,
  grn_number text NOT NULL,
  received_at timestamptz NOT NULL,
  status text NOT NULL CHECK (status IN ('DRAFT','STAGED','QC_PENDING','ACCEPTED','REJECTED','CANCELLED')),
  idempotency_key text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, grn_number),
  UNIQUE (id, division_id),
  FOREIGN KEY (purchase_order_id, division_id) REFERENCES purchase_order(id, division_id)
);
CREATE TABLE goods_receipt_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  goods_receipt_id uuid NOT NULL,
  purchase_order_line_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  received_qty numeric(18,4) NOT NULL CHECK (received_qty > 0),
  accepted_qty numeric(18,4) NOT NULL DEFAULT 0 CHECK (accepted_qty >= 0 AND accepted_qty <= received_qty),
  unit_cost numeric(18,2) NOT NULL CHECK (unit_cost >= 0),
  UNIQUE (id, division_id),
  FOREIGN KEY (goods_receipt_id, division_id) REFERENCES goods_receipt(id, division_id),
  FOREIGN KEY (purchase_order_line_id, division_id) REFERENCES purchase_order_line(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id),
  FOREIGN KEY (lot_id, division_id) REFERENCES inventory_lot(id, division_id)
);
CREATE TABLE warehouse_balance (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  warehouse_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  on_hand_qty numeric(18,4) NOT NULL DEFAULT 0 CHECK (on_hand_qty >= 0),
  reserved_qty numeric(18,4) NOT NULL DEFAULT 0 CHECK (reserved_qty >= 0 AND reserved_qty <= on_hand_qty),
  updated_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (warehouse_id, division_id) REFERENCES warehouse(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id),
  FOREIGN KEY (lot_id, division_id) REFERENCES inventory_lot(id, division_id)
);
CREATE UNIQUE INDEX ux_warehouse_balance_key
  ON warehouse_balance(division_id, warehouse_id, product_id, lot_id) NULLS NOT DISTINCT;
CREATE VIEW eligible_fefo_lots WITH (security_invoker = true) AS
SELECT b.division_id, b.warehouse_id, b.product_id, b.lot_id,
       l.lot_code, l.expires_on,
       b.on_hand_qty - b.reserved_qty AS available_qty
  FROM warehouse_balance b
  JOIN warehouse w ON w.id=b.warehouse_id AND w.division_id=b.division_id
  JOIN product p ON p.id=b.product_id AND p.division_id=b.division_id
  JOIN inventory_lot l ON l.id=b.lot_id AND l.division_id=b.division_id
 WHERE w.role='RELEASED'
   AND l.status='RELEASED'
   AND b.on_hand_qty > b.reserved_qty
   AND (l.expires_on IS NULL OR l.expires_on >= CURRENT_DATE + p.min_remaining_shelf_days);

CREATE TABLE stock_ledger (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  warehouse_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  serial_id uuid,
  source_type text NOT NULL,
  source_id uuid NOT NULL,
  event_type text NOT NULL CHECK (event_type IN ('RECEIPT','QC_RELEASE','TRANSFER_IN','TRANSFER_OUT','RESERVE','RELEASE_RESERVATION','PICK','DELIVERY','CUSTOMER_RETURN','SUPPLIER_RETURN','RECALL_BLOCK','ADJUSTMENT')),
  quantity_delta numeric(18,4) NOT NULL CHECK (quantity_delta <> 0),
  idempotency_key text NOT NULL UNIQUE,
  payload_version integer NOT NULL DEFAULT 1 CHECK (payload_version > 0),
  payload_hash text NOT NULL,
  actor_id uuid,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  FOREIGN KEY (warehouse_id, division_id) REFERENCES warehouse(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id),
  FOREIGN KEY (lot_id, division_id) REFERENCES inventory_lot(id, division_id),
  FOREIGN KEY (serial_id, division_id) REFERENCES serial_asset(id, division_id)
);
CREATE TABLE stock_reservation (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES division(id),
  reservation_no text NOT NULL,
  source_ref text NOT NULL,
  status text NOT NULL CHECK (status IN ('ACTIVE','PART_PICKED','FULFILLED','EXPIRED','RELEASED')),
  expires_at timestamptz,
  idempotency_key text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, reservation_no),
  UNIQUE (id, division_id)
);
CREATE TABLE stock_reservation_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  reservation_id uuid NOT NULL,
  warehouse_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  quantity numeric(18,4) NOT NULL CHECK (quantity > 0),
  picked_qty numeric(18,4) NOT NULL DEFAULT 0 CHECK (picked_qty >= 0 AND picked_qty <= quantity),
  FOREIGN KEY (reservation_id, division_id) REFERENCES stock_reservation(id, division_id),
  FOREIGN KEY (warehouse_id, division_id) REFERENCES warehouse(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id),
  FOREIGN KEY (lot_id, division_id) REFERENCES inventory_lot(id, division_id)
);
CREATE TABLE warehouse_transfer (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES division(id),
  transfer_no text NOT NULL,
  from_warehouse_id uuid NOT NULL,
  to_warehouse_id uuid NOT NULL,
  status text NOT NULL CHECK (status IN ('DRAFT','POSTED','CANCELLED')),
  idempotency_key text NOT NULL UNIQUE,
  posted_at timestamptz,
  UNIQUE (division_id, transfer_no),
  UNIQUE (id, division_id),
  FOREIGN KEY (from_warehouse_id, division_id) REFERENCES warehouse(id, division_id),
  FOREIGN KEY (to_warehouse_id, division_id) REFERENCES warehouse(id, division_id),
  CHECK (from_warehouse_id <> to_warehouse_id)
);
CREATE TABLE warehouse_transfer_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  transfer_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  serial_id uuid,
  quantity numeric(18,4) NOT NULL CHECK (quantity > 0),
  FOREIGN KEY (transfer_id, division_id) REFERENCES warehouse_transfer(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id),
  FOREIGN KEY (lot_id, division_id) REFERENCES inventory_lot(id, division_id),
  FOREIGN KEY (serial_id, division_id) REFERENCES serial_asset(id, division_id)
);
CREATE TABLE customer (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES division(id),
  customer_code text NOT NULL,
  legal_name text NOT NULL,
  UNIQUE (division_id, customer_code),
  UNIQUE (id, division_id)
);
CREATE TABLE delivery (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  customer_id uuid NOT NULL,
  reservation_id uuid,
  delivery_no text NOT NULL,
  delivered_at timestamptz,
  status text NOT NULL CHECK (status IN ('DRAFT','PICKED','DISPATCHED','DELIVERED','CANCELLED')),
  idempotency_key text NOT NULL UNIQUE,
  UNIQUE (division_id, delivery_no),
  UNIQUE (id, division_id),
  FOREIGN KEY (customer_id, division_id) REFERENCES customer(id, division_id),
  FOREIGN KEY (reservation_id, division_id) REFERENCES stock_reservation(id, division_id)
);
CREATE TABLE delivery_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  delivery_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  serial_id uuid,
  quantity numeric(18,4) NOT NULL CHECK (quantity > 0),
  customer_site text,
  FOREIGN KEY (delivery_id, division_id) REFERENCES delivery(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id),
  FOREIGN KEY (lot_id, division_id) REFERENCES inventory_lot(id, division_id),
  FOREIGN KEY (serial_id, division_id) REFERENCES serial_asset(id, division_id)
);
CREATE TABLE return_case (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  delivery_id uuid,
  goods_receipt_id uuid,
  return_no text NOT NULL,
  return_type text NOT NULL CHECK (return_type IN ('CUSTOMER','SUPPLIER')),
  status text NOT NULL CHECK (status IN ('OPEN','RECEIVED_QUARANTINE','QC_PENDING','ACCEPTED','REJECTED','CLOSED')),
  reason text NOT NULL,
  idempotency_key text NOT NULL UNIQUE,
  UNIQUE (division_id, return_no),
  UNIQUE (id, division_id),
  FOREIGN KEY (delivery_id, division_id) REFERENCES delivery(id, division_id),
  FOREIGN KEY (goods_receipt_id, division_id) REFERENCES goods_receipt(id, division_id),
  CHECK ((return_type='CUSTOMER' AND delivery_id IS NOT NULL) OR (return_type='SUPPLIER' AND goods_receipt_id IS NOT NULL))
);
CREATE TABLE return_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  return_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  serial_id uuid,
  quantity numeric(18,4) NOT NULL CHECK (quantity > 0),
  disposition text CHECK (disposition IN ('QUARANTINE','REWORK','RESTOCK','SUPPLIER_RETURN','SCRAP')),
  FOREIGN KEY (return_id, division_id) REFERENCES return_case(id, division_id),
  FOREIGN KEY (product_id, division_id) REFERENCES product(id, division_id),
  FOREIGN KEY (lot_id, division_id) REFERENCES inventory_lot(id, division_id),
  FOREIGN KEY (serial_id, division_id) REFERENCES serial_asset(id, division_id)
);

-- ---------------------------------------------------------------------------
-- B. CADAS Finance: effective fees, recurring billing, scholarships, cash events.
-- ---------------------------------------------------------------------------
ALTER TABLE enrollment ADD CONSTRAINT uq_enrollment_id_division UNIQUE (id, division_id);

CREATE TABLE fee_schedule (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  package_id uuid NOT NULL,
  version_no integer NOT NULL CHECK (version_no > 0),
  effective_from date NOT NULL,
  effective_to date,
  amount numeric(18,2) NOT NULL CHECK (amount >= 0),
  currency char(3) NOT NULL DEFAULT 'IDR',
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, package_id, version_no),
  UNIQUE (id, division_id),
  FOREIGN KEY (package_id, division_id) REFERENCES service_package(id, division_id),
  CHECK (effective_to IS NULL OR effective_to >= effective_from)
);
CREATE INDEX ix_fee_schedule_effective ON fee_schedule(division_id, package_id, effective_from, effective_to);
CREATE TABLE billing_run (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES division(id),
  billing_period date NOT NULL,
  run_key text NOT NULL,
  status text NOT NULL CHECK (status IN ('STARTED','COMPLETED','FAILED')),
  started_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  UNIQUE (division_id, run_key),
  UNIQUE (id, division_id)
);
CREATE TABLE billing_run_item (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  billing_run_id uuid NOT NULL,
  enrollment_id uuid NOT NULL,
  invoice_id uuid,
  fee_schedule_id uuid NOT NULL,
  billing_period date NOT NULL,
  deterministic_key text NOT NULL,
  status text NOT NULL CHECK (status IN ('PENDING','INVOICED','SKIPPED','FAILED')),
  UNIQUE (division_id, deterministic_key),
  FOREIGN KEY (billing_run_id, division_id) REFERENCES billing_run(id, division_id),
  FOREIGN KEY (enrollment_id, division_id) REFERENCES enrollment(id, division_id),
  FOREIGN KEY (invoice_id, division_id) REFERENCES finance_invoice(id, division_id),
  FOREIGN KEY (fee_schedule_id, division_id) REFERENCES fee_schedule(id, division_id)
);
CREATE TABLE invoice_adjustment (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  invoice_id uuid NOT NULL,
  adjustment_no text NOT NULL,
  adjustment_type text NOT NULL CHECK (adjustment_type IN ('CREDIT','DEBIT','VOID_REVERSAL')),
  amount numeric(18,2) NOT NULL CHECK (amount > 0),
  reason text NOT NULL,
  idempotency_key text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, adjustment_no),
  FOREIGN KEY (invoice_id, division_id) REFERENCES finance_invoice(id, division_id)
);
CREATE TABLE unapplied_cash_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  receipt_id uuid NOT NULL,
  event_type text NOT NULL CHECK (event_type IN ('RECEIVED_UNAPPLIED','ALLOCATED','REFUNDED','REVERSED')),
  amount numeric(18,2) NOT NULL CHECK (amount > 0),
  source_ref text NOT NULL,
  idempotency_key text NOT NULL UNIQUE,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (receipt_id, division_id) REFERENCES payment_receipt(id, division_id)
);
CREATE TABLE scholarship_program (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES division(id),
  program_code text NOT NULL,
  name text NOT NULL,
  starts_on date NOT NULL,
  ends_on date,
  quota_amount numeric(18,2) NOT NULL CHECK (quota_amount >= 0),
  consumed_amount numeric(18,2) NOT NULL DEFAULT 0 CHECK (consumed_amount >= 0 AND consumed_amount <= quota_amount),
  max_award_percent numeric(5,2) NOT NULL DEFAULT 100 CHECK (max_award_percent > 0 AND max_award_percent <= 100),
  status text NOT NULL CHECK (status IN ('DRAFT','ACTIVE','EXHAUSTED','CLOSED')),
  UNIQUE (division_id, program_code),
  UNIQUE (id, division_id),
  CHECK (ends_on IS NULL OR ends_on >= starts_on)
);
ALTER TABLE scholarship_award ADD COLUMN program_id uuid;
ALTER TABLE scholarship_award ADD COLUMN approved_at timestamptz;
ALTER TABLE scholarship_award ADD COLUMN evidence_ref text;
ALTER TABLE scholarship_award ADD CONSTRAINT fk_scholarship_program_division
  FOREIGN KEY (program_id, division_id) REFERENCES scholarship_program(id, division_id);

CREATE OR REPLACE FUNCTION enforce_po_receipt_ceiling()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_ordered numeric(18,4);
  v_received numeric(18,4);
BEGIN
  SELECT ordered_qty, received_qty INTO v_ordered, v_received
    FROM wave2_option_a.purchase_order_line
   WHERE id = NEW.purchase_order_line_id AND division_id = NEW.division_id
   FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'purchase order line not found' USING ERRCODE='23503';
  END IF;
  IF v_received + NEW.received_qty > v_ordered THEN
    RAISE EXCEPTION 'cumulative goods receipt exceeds ordered quantity' USING ERRCODE='23514';
  END IF;
  UPDATE wave2_option_a.purchase_order_line
     SET received_qty = received_qty + NEW.received_qty
   WHERE id = NEW.purchase_order_line_id AND division_id = NEW.division_id;
  RETURN NEW;
END;
$fn$;
CREATE TRIGGER trg_po_receipt_ceiling
  BEFORE INSERT ON goods_receipt_line
  FOR EACH ROW EXECUTE FUNCTION enforce_po_receipt_ceiling();

CREATE OR REPLACE FUNCTION reserve_scholarship_quota(
  p_program uuid, p_division uuid, p_amount numeric
) RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_rows integer;
BEGIN
  IF p_amount IS NULL OR p_amount <= 0 THEN
    RAISE EXCEPTION 'scholarship amount must be positive' USING ERRCODE='22023';
  END IF;
  IF NOT wave2_option_a.can_access_division(p_division, ARRAY['FINANCE']::text[], true) THEN
    RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501';
  END IF;
  UPDATE wave2_option_a.scholarship_program
     SET consumed_amount = consumed_amount + p_amount,
         status = CASE WHEN consumed_amount + p_amount = quota_amount THEN 'EXHAUSTED' ELSE status END
   WHERE id = p_program
     AND division_id = p_division
     AND status = 'ACTIVE'
     AND consumed_amount + p_amount <= quota_amount;
  GET DIAGNOSTICS v_rows = ROW_COUNT;
  RETURN v_rows = 1;
END;
$fn$;
ALTER TABLE operating_expense ADD CONSTRAINT uq_operating_expense_id_division UNIQUE (id, division_id);
CREATE TABLE expense_evidence (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  expense_id uuid NOT NULL,
  evidence_ref text NOT NULL,
  content_hash text NOT NULL,
  uploaded_at timestamptz NOT NULL DEFAULT now(),
  uploaded_by uuid,
  FOREIGN KEY (expense_id, division_id) REFERENCES operating_expense(id, division_id),
  UNIQUE (division_id, content_hash)
);

-- ---------------------------------------------------------------------------
-- C. Shared accounting outbox, immutable audit and transaction-local RLS.
-- ---------------------------------------------------------------------------
ALTER TABLE accounting_outbox ADD COLUMN payload_version integer NOT NULL DEFAULT 1 CHECK (payload_version > 0);
ALTER TABLE accounting_outbox ADD COLUMN payload_hash text;
ALTER TABLE accounting_outbox ADD COLUMN attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0);
ALTER TABLE accounting_outbox ADD COLUMN next_attempt_at timestamptz;
ALTER TABLE accounting_outbox ADD COLUMN last_error text;
ALTER TABLE accounting_outbox ADD COLUMN receiver_ref text;
ALTER TABLE accounting_outbox ADD COLUMN sent_at timestamptz;
ALTER TABLE accounting_outbox ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now();
CREATE UNIQUE INDEX ux_outbox_source_event ON accounting_outbox(division_id, source_type, source_id, event_type);
CREATE INDEX ix_outbox_retry ON accounting_outbox(status, next_attempt_at) WHERE status IN ('PENDING','FAILED','REPLAY');

UPDATE accounting_outbox SET payload_hash = md5(payload::text) WHERE payload_hash IS NULL;
ALTER TABLE accounting_outbox ALTER COLUMN payload_hash SET NOT NULL;

CREATE OR REPLACE FUNCTION protect_outbox_payload()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
BEGIN
  IF TG_OP = 'UPDATE' AND (
    NEW.company_id IS DISTINCT FROM OLD.company_id OR
    NEW.division_id IS DISTINCT FROM OLD.division_id OR
    NEW.source_type IS DISTINCT FROM OLD.source_type OR
    NEW.source_id IS DISTINCT FROM OLD.source_id OR
    NEW.event_type IS DISTINCT FROM OLD.event_type OR
    NEW.idempotency_key IS DISTINCT FROM OLD.idempotency_key OR
    NEW.payload IS DISTINCT FROM OLD.payload OR
    NEW.payload_version IS DISTINCT FROM OLD.payload_version OR
    NEW.payload_hash IS DISTINCT FROM OLD.payload_hash
  ) THEN
    RAISE EXCEPTION 'outbox event payload is immutable' USING ERRCODE='55000';
  END IF;
  IF TG_OP = 'INSERT' THEN
    NEW.payload_hash := md5(NEW.payload::text);
  END IF;
  NEW.updated_at := now();
  RETURN NEW;
END;
$fn$;
CREATE TRIGGER trg_outbox_payload_immutable
  BEFORE INSERT OR UPDATE ON accounting_outbox
  FOR EACH ROW EXECUTE FUNCTION protect_outbox_payload();
CREATE TABLE audit_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id uuid NOT NULL REFERENCES company(id),
  division_id uuid NOT NULL REFERENCES division(id),
  actor_id uuid,
  action text NOT NULL,
  resource_type text NOT NULL,
  resource_id uuid NOT NULL,
  before_data jsonb,
  after_data jsonb,
  correlation_id uuid,
  occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION can_access_division(
  p_division uuid,
  p_levels text[] DEFAULT ARRAY['OPERATIONS','FINANCE','READ_ONLY']::text[],
  p_write boolean DEFAULT false
) RETURNS boolean
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_actor uuid;
  v_active boolean;
  v_owner boolean;
  v_allowed boolean;
BEGIN
  BEGIN
    v_actor := nullif(current_setting('app.actor_id', true), '')::uuid;
  EXCEPTION WHEN invalid_text_representation THEN
    RETURN false;
  END;
  IF v_actor IS NULL THEN RETURN false; END IF;

  SELECT a.active, a.owner_scope INTO v_active, v_owner
  FROM wave2_option_a.actor a WHERE a.id = v_actor;

  IF coalesce(v_active, false) IS NOT TRUE THEN RETURN false; END IF;
  IF coalesce(v_owner, false) AND NOT p_write THEN RETURN true; END IF;

  SELECT EXISTS (
    SELECT 1 FROM wave2_option_a.actor_division_access ada
    WHERE ada.actor_id = v_actor
      AND ada.division_id = p_division
      AND ada.access_level = ANY(p_levels)
  ) INTO v_allowed;
  RETURN coalesce(v_allowed, false);
END;
$fn$;

CREATE OR REPLACE FUNCTION reserve_stock(
  p_division uuid, p_warehouse uuid, p_product uuid, p_lot uuid, p_quantity numeric
) RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_rows integer;
BEGIN
  IF p_quantity IS NULL OR p_quantity <= 0 THEN
    RAISE EXCEPTION 'quantity must be positive' USING ERRCODE='22023';
  END IF;
  IF NOT can_access_division(p_division, ARRAY['OPERATIONS']::text[], true) THEN
    RAISE EXCEPTION 'division operation not authorized' USING ERRCODE='42501';
  END IF;
  UPDATE wave2_option_a.warehouse_balance
     SET reserved_qty = reserved_qty + p_quantity, updated_at = now()
   WHERE division_id = p_division
     AND warehouse_id = p_warehouse
     AND product_id = p_product
     AND lot_id IS NOT DISTINCT FROM p_lot
     AND on_hand_qty - reserved_qty >= p_quantity
     AND EXISTS (
       SELECT 1 FROM wave2_option_a.warehouse w
        WHERE w.id=p_warehouse AND w.division_id=p_division AND w.role='RELEASED'
     )
     AND EXISTS (
       SELECT 1 FROM wave2_option_a.product p
        WHERE p.id=p_product AND p.division_id=p_division
          AND (
            (p_lot IS NULL AND p.tracking_mode='NONE') OR
            (p_lot IS NOT NULL AND EXISTS (
              SELECT 1 FROM wave2_option_a.inventory_lot l
               WHERE l.id=p_lot AND l.division_id=p_division
                 AND l.product_id=p_product AND l.status='RELEASED'
                 AND (l.expires_on IS NULL OR l.expires_on >= CURRENT_DATE + p.min_remaining_shelf_days)
            ))
          )
     );
  GET DIAGNOSTICS v_rows = ROW_COUNT;
  RETURN v_rows = 1;
END;
$fn$;

CREATE OR REPLACE FUNCTION reject_ledger_mutation()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
BEGIN
  RAISE EXCEPTION 'append-only ledger: use compensating event' USING ERRCODE='55000';
END;
$fn$;
CREATE TRIGGER trg_stock_ledger_immutable
  BEFORE UPDATE OR DELETE ON stock_ledger
  FOR EACH ROW EXECUTE FUNCTION reject_ledger_mutation();
CREATE TRIGGER trg_unapplied_cash_immutable
  BEFORE UPDATE OR DELETE ON unapplied_cash_event
  FOR EACH ROW EXECUTE FUNCTION reject_ledger_mutation();
CREATE TRIGGER trg_audit_event_immutable
  BEFORE UPDATE OR DELETE ON audit_event
  FOR EACH ROW EXECUTE FUNCTION reject_ledger_mutation();

-- Generic division-scoped policies. Owner is read-only by default; write paths
-- require explicit division membership at the relevant functional access level.
DO $rls$
DECLARE
  t text;
  level_list text[];
  ops_tables text[] := ARRAY[
    'supplier','product','warehouse','inventory_lot','serial_asset','qc_case','stock_event','recall_case','recall_lot',
    'purchase_order','purchase_order_line','goods_receipt','goods_receipt_line','warehouse_balance','stock_ledger',
    'stock_reservation','stock_reservation_line','warehouse_transfer','warehouse_transfer_line','customer',
    'delivery','delivery_line','return_case','return_line'
  ];
  finance_tables text[] := ARRAY[
    'student','guardian','student_guardian','service_package','enrollment','finance_invoice','finance_invoice_line',
    'payment_receipt','payment_allocation','scholarship_award','tutor_contract','tutor_worklog','tutor_payable',
    'operating_expense','fee_schedule','billing_run','billing_run_item','invoice_adjustment','unapplied_cash_event',
    'scholarship_program','expense_evidence'
  ];
BEGIN
  FOREACH t IN ARRAY ops_tables LOOP
    EXECUTE format('ALTER TABLE wave2_option_a.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE wave2_option_a.%I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY %I ON wave2_option_a.%I USING (wave2_option_a.can_access_division(division_id, ARRAY[''OPERATIONS'',''READ_ONLY'']::text[], false)) WITH CHECK (wave2_option_a.can_access_division(division_id, ARRAY[''OPERATIONS'']::text[], true))', 'w2_rls_'||t, t);
  END LOOP;
  FOREACH t IN ARRAY finance_tables LOOP
    EXECUTE format('ALTER TABLE wave2_option_a.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE wave2_option_a.%I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY %I ON wave2_option_a.%I USING (wave2_option_a.can_access_division(division_id, ARRAY[''FINANCE'',''READ_ONLY'']::text[], false)) WITH CHECK (wave2_option_a.can_access_division(division_id, ARRAY[''FINANCE'']::text[], true))', 'w2_rls_'||t, t);
  END LOOP;
END;
$rls$;

ALTER TABLE accounting_outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounting_outbox FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_accounting_outbox ON accounting_outbox
  USING (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE','READ_ONLY']::text[], false))
  WITH CHECK (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE']::text[], true));

ALTER TABLE company ENABLE ROW LEVEL SECURITY;
ALTER TABLE company FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_company ON company
  USING (EXISTS (SELECT 1 FROM division d WHERE d.company_id=company.id AND can_access_division(d.id, ARRAY['OPERATIONS','FINANCE','READ_ONLY']::text[], false)))
  WITH CHECK (false);
ALTER TABLE division ENABLE ROW LEVEL SECURITY;
ALTER TABLE division FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_division ON division
  USING (can_access_division(id, ARRAY['OPERATIONS','FINANCE','READ_ONLY']::text[], false))
  WITH CHECK (can_access_division(id, ARRAY['OPERATIONS','FINANCE']::text[], true));
ALTER TABLE audit_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_event FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_audit_event ON audit_event
  USING (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE','READ_ONLY']::text[], false))
  WITH CHECK (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE']::text[], true));
ALTER TABLE cost_center ENABLE ROW LEVEL SECURITY;
ALTER TABLE cost_center FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_cost_center ON cost_center
  USING (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE','READ_ONLY']::text[], false))
  WITH CHECK (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE']::text[], true));

-- Keep security identity tables inaccessible through ordinary row-scoped reads.
-- They are intentionally not granted to application roles; trusted server code
-- resolves membership and sets app.actor_id inside each database transaction.
