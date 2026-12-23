-- Wave 2 Marathon 7 / Wave 3 integration foundation.
-- Disposable POC only. Apply after 013; do not apply to production.
SET search_path = wave2_option_a, public;

-- Receipt lines must explicitly target a warehouse. A released lot is required
-- before accepted quantity can become available stock.
ALTER TABLE goods_receipt_line
  ADD COLUMN warehouse_id uuid;
ALTER TABLE goods_receipt_line
  ADD CONSTRAINT fk_grn_line_warehouse_division
  FOREIGN KEY (warehouse_id, division_id) REFERENCES warehouse(id, division_id);

CREATE OR REPLACE FUNCTION post_goods_receipt(p_grn uuid, p_division uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_grn goods_receipt%ROWTYPE;
  v_line goods_receipt_line%ROWTYPE;
  v_actor uuid;
  v_company uuid;
  v_count integer := 0;
BEGIN
  v_actor := NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division, ARRAY['OPERATIONS']::text[], true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_grn FROM goods_receipt
   WHERE id=p_grn AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_grn.status NOT IN ('STAGED','QC_PENDING') THEN
    RAISE EXCEPTION 'goods receipt missing or not postable' USING ERRCODE='23514';
  END IF;
  FOR v_line IN
    SELECT * FROM goods_receipt_line
     WHERE goods_receipt_id=p_grn AND division_id=p_division
     ORDER BY id FOR UPDATE
  LOOP
    IF v_line.accepted_qty <= 0 THEN
      CONTINUE;
    END IF;
    IF v_line.warehouse_id IS NULL OR v_line.lot_id IS NULL THEN
      RAISE EXCEPTION 'accepted receipt line requires warehouse and lot' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM warehouse w
       WHERE w.id=v_line.warehouse_id AND w.division_id=p_division AND w.role='RELEASED'
    ) THEN
      RAISE EXCEPTION 'receipt posting target warehouse must be RELEASED' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (
      SELECT 1 FROM inventory_lot l
       WHERE l.id=v_line.lot_id AND l.division_id=p_division
         AND l.product_id=v_line.product_id AND l.status='RELEASED'
    ) THEN
      RAISE EXCEPTION 'receipt posting requires a QC-released matching lot' USING ERRCODE='23514';
    END IF;
    INSERT INTO stock_ledger(
      division_id,warehouse_id,product_id,lot_id,source_type,source_id,event_type,
      quantity_delta,idempotency_key,payload_hash,actor_id,metadata
    ) VALUES (
      p_division,v_line.warehouse_id,v_line.product_id,v_line.lot_id,
      'GOODS_RECEIPT_LINE',v_line.id,'RECEIPT',v_line.accepted_qty,
      'grn-receipt:'||v_line.id::text,
      md5(jsonb_build_object('grn_line_id',v_line.id,'qty',v_line.accepted_qty)::text),
      v_actor,jsonb_build_object('grn_id',p_grn,'unit_cost',v_line.unit_cost)
    );
    INSERT INTO warehouse_balance(division_id,warehouse_id,product_id,lot_id,on_hand_qty,reserved_qty)
    VALUES(p_division,v_line.warehouse_id,v_line.product_id,v_line.lot_id,v_line.accepted_qty,0)
    ON CONFLICT (division_id,warehouse_id,product_id,lot_id)
    DO UPDATE SET on_hand_qty=warehouse_balance.on_hand_qty+EXCLUDED.on_hand_qty,
                  updated_at=now();
    UPDATE inventory_lot
       SET available_qty=LEAST(received_qty,available_qty+v_line.accepted_qty)
     WHERE id=v_line.lot_id AND division_id=p_division;
    v_count := v_count + 1;
  END LOOP;
  IF v_count=0 THEN
    RAISE EXCEPTION 'goods receipt has no accepted lines to post' USING ERRCODE='23514';
  END IF;
  UPDATE goods_receipt SET status='ACCEPTED' WHERE id=p_grn AND division_id=p_division;
  UPDATE purchase_order po
     SET status=CASE
       WHEN NOT EXISTS (
         SELECT 1 FROM purchase_order_line pol
          WHERE pol.purchase_order_id=po.id AND pol.received_qty<pol.ordered_qty
       ) THEN 'RECEIVED' ELSE 'PART_RECEIVED' END
   WHERE po.id=v_grn.purchase_order_id AND po.division_id=p_division;
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO workflow_transition_event(
    division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload
  ) VALUES(
    p_division,'GOODS_RECEIPT',p_grn,v_grn.status,'ACCEPTED',v_actor,
    'goods-receipt-posted:'||p_grn::text,jsonb_build_object('posted_lines',v_count)
  );
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,
    idempotency_key,payload,payload_hash,status)
  VALUES(v_company,p_division,'GOODS_RECEIPT',p_grn,'STOCK_RECEIPT_POSTED',
    'stock-receipt-posted:'||p_grn::text,
    jsonb_build_object('goods_receipt_id',p_grn,'posted_lines',v_count),
    md5(jsonb_build_object('goods_receipt_id',p_grn,'posted_lines',v_count)::text),'PENDING');
  RETURN p_grn;
END;
$fn$;

-- Payment allocation remains immutable. Corrections are represented by
-- append-only reversal rows, with both receipt and invoice balances rechecked.
CREATE TABLE payment_allocation_reversal (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  allocation_id uuid NOT NULL REFERENCES payment_allocation(id),
  amount numeric(18,2) NOT NULL CHECK(amount>0),
  reason text NOT NULL,
  idempotency_key text NOT NULL UNIQUE,
  actor_id uuid,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_payment_reversal_allocation
  ON payment_allocation_reversal(division_id,allocation_id);
ALTER TABLE payment_allocation_reversal ENABLE ROW LEVEL SECURITY;
ALTER TABLE payment_allocation_reversal FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_payment_allocation_reversal ON payment_allocation_reversal
  USING (can_access_division(division_id,ARRAY['FINANCE','READ_ONLY']::text[],false))
  WITH CHECK (can_access_division(division_id,ARRAY['FINANCE']::text[],true));

CREATE OR REPLACE FUNCTION reject_payment_reversal_mutation()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
BEGIN
  RAISE EXCEPTION 'payment reversal history is append-only' USING ERRCODE='55000';
END;
$fn$;
CREATE TRIGGER trg_payment_reversal_immutable
  BEFORE UPDATE OR DELETE ON payment_allocation_reversal
  FOR EACH ROW EXECUTE FUNCTION reject_payment_reversal_mutation();

CREATE OR REPLACE FUNCTION protect_issued_invoice()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
BEGIN
  IF OLD.status <> 'DRAFT' AND (
    NEW.division_id IS DISTINCT FROM OLD.division_id OR
    NEW.invoice_no IS DISTINCT FROM OLD.invoice_no OR
    NEW.student_id IS DISTINCT FROM OLD.student_id OR
    NEW.issued_on IS DISTINCT FROM OLD.issued_on OR
    NEW.due_on IS DISTINCT FROM OLD.due_on OR
    NEW.subtotal IS DISTINCT FROM OLD.subtotal OR
    NEW.discount_total IS DISTINCT FROM OLD.discount_total OR
    NEW.tax_total IS DISTINCT FROM OLD.tax_total OR
    NEW.total IS DISTINCT FROM OLD.total
  ) THEN
    RAISE EXCEPTION 'issued invoice commercial fields are immutable; use adjustment/reversal' USING ERRCODE='55000';
  END IF;
  IF NEW.status IS DISTINCT FROM OLD.status AND NOT (
    (OLD.status='DRAFT' AND NEW.status='ISSUED') OR
    (OLD.status='ISSUED' AND NEW.status IN ('PART_PAID','PAID','VOID')) OR
    (OLD.status='PART_PAID' AND NEW.status IN ('PAID','VOID','ISSUED')) OR
    (OLD.status='PAID' AND NEW.status IN ('PART_PAID','ISSUED'))
  ) THEN
    RAISE EXCEPTION 'invalid invoice status transition: % -> %',OLD.status,NEW.status USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$fn$;

CREATE OR REPLACE FUNCTION enforce_payment_allocation_limits()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_receipt_amount numeric(18,2);
  v_receipt_status text;
  v_invoice_total numeric(18,2);
  v_invoice_status text;
  v_receipt_net numeric(18,2);
  v_invoice_net numeric(18,2);
BEGIN
  IF TG_OP <> 'INSERT' THEN
    RAISE EXCEPTION 'payment allocations are immutable; use auditable reversal events' USING ERRCODE='23514';
  END IF;
  SELECT amount,status INTO v_receipt_amount,v_receipt_status
    FROM payment_receipt WHERE id=NEW.receipt_id AND division_id=NEW.division_id FOR UPDATE;
  IF NOT FOUND OR v_receipt_status<>'CONFIRMED' THEN
    RAISE EXCEPTION 'only confirmed receipts may be allocated' USING ERRCODE='23514';
  END IF;
  SELECT total,status INTO v_invoice_total,v_invoice_status
    FROM finance_invoice WHERE id=NEW.invoice_id AND division_id=NEW.division_id FOR UPDATE;
  IF NOT FOUND OR v_invoice_status IN ('DRAFT','VOID') THEN
    RAISE EXCEPTION 'draft or void invoices may not receive allocations' USING ERRCODE='23514';
  END IF;
  SELECT COALESCE(sum(pa.amount),0)-COALESCE((
    SELECT sum(pr.amount) FROM payment_allocation_reversal pr
    JOIN payment_allocation pa2 ON pa2.id=pr.allocation_id
    WHERE pa2.receipt_id=NEW.receipt_id
  ),0) INTO v_receipt_net
    FROM payment_allocation pa WHERE pa.receipt_id=NEW.receipt_id;
  SELECT COALESCE(sum(pa.amount),0)-COALESCE((
    SELECT sum(pr.amount) FROM payment_allocation_reversal pr
    JOIN payment_allocation pa2 ON pa2.id=pr.allocation_id
    WHERE pa2.invoice_id=NEW.invoice_id
  ),0) INTO v_invoice_net
    FROM payment_allocation pa WHERE pa.invoice_id=NEW.invoice_id;
  IF v_receipt_net+NEW.amount>v_receipt_amount THEN
    RAISE EXCEPTION 'allocation exceeds confirmed receipt net balance' USING ERRCODE='23514';
  END IF;
  IF v_invoice_net+NEW.amount>v_invoice_total THEN
    RAISE EXCEPTION 'allocation exceeds invoice outstanding net balance' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$fn$;

CREATE OR REPLACE FUNCTION reverse_payment_allocation(
  p_allocation uuid,p_division uuid,p_amount numeric,p_reason text,p_idempotency_key text
) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_alloc payment_allocation%ROWTYPE;
  v_receipt_amount numeric(18,2);
  v_receipt_status text;
  v_reversed numeric(18,2);
  v_remaining numeric(18,2);
  v_invoice_total numeric(18,2);
  v_invoice_status text;
  v_net_allocated numeric(18,2);
  v_id uuid := gen_random_uuid();
  v_actor uuid;
BEGIN
  v_actor := NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN
    RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_alloc FROM payment_allocation
   WHERE id=p_allocation AND division_id=p_division;
  IF NOT FOUND THEN RAISE EXCEPTION 'allocation not found' USING ERRCODE='23503'; END IF;
  PERFORM 1 FROM payment_receipt
   WHERE id=v_alloc.receipt_id AND division_id=p_division FOR UPDATE;
  SELECT amount,status INTO v_receipt_amount,v_receipt_status
   FROM payment_receipt WHERE id=v_alloc.receipt_id AND division_id=p_division;
  IF v_receipt_status IS DISTINCT FROM 'CONFIRMED' THEN
    RAISE EXCEPTION 'receipt must remain confirmed to reverse allocation' USING ERRCODE='23514';
  END IF;
  PERFORM 1 FROM finance_invoice
   WHERE id=v_alloc.invoice_id AND division_id=p_division FOR UPDATE;
  SELECT total,status INTO v_invoice_total,v_invoice_status
   FROM finance_invoice WHERE id=v_alloc.invoice_id AND division_id=p_division;
  IF v_invoice_status IN ('DRAFT','VOID') THEN
    RAISE EXCEPTION 'draft or void invoice cannot have allocation reversed' USING ERRCODE='23514';
  END IF;
  SELECT COALESCE(sum(amount),0) INTO v_reversed
    FROM payment_allocation_reversal WHERE allocation_id=p_allocation;
  IF p_amount IS NULL OR p_amount<=0 OR v_reversed+p_amount>v_alloc.amount THEN
    RAISE EXCEPTION 'reversal exceeds allocation balance' USING ERRCODE='23514';
  END IF;
  INSERT INTO payment_allocation_reversal(
    id,division_id,allocation_id,amount,reason,idempotency_key,actor_id
  ) VALUES(v_id,p_division,p_allocation,p_amount,p_reason,p_idempotency_key,v_actor);
  SELECT COALESCE(sum(pa.amount),0)-COALESCE((
    SELECT sum(pr.amount) FROM payment_allocation_reversal pr
    JOIN payment_allocation pa2 ON pa2.id=pr.allocation_id
    WHERE pa2.invoice_id=v_alloc.invoice_id AND pa2.division_id=p_division
  ),0) INTO v_net_allocated
    FROM payment_allocation pa
   WHERE pa.invoice_id=v_alloc.invoice_id AND pa.division_id=p_division;
  v_remaining := GREATEST(0,v_invoice_total-v_net_allocated);
  UPDATE finance_invoice SET status=CASE
    WHEN v_remaining=0 THEN 'PAID'
    WHEN v_net_allocated=0 THEN 'ISSUED'
    ELSE 'PART_PAID' END
   WHERE id=v_alloc.invoice_id AND division_id=p_division;
  INSERT INTO workflow_transition_event(
    division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload
  ) VALUES(p_division,'PAYMENT_ALLOCATION',p_allocation,v_invoice_status,
    CASE WHEN v_remaining=0 THEN 'PAID' WHEN v_net_allocated=0 THEN 'ISSUED' ELSE 'PART_PAID' END,
    v_actor,'payment-allocation-reversed:'||p_idempotency_key,
    jsonb_build_object('reversal_id',v_id,'amount',p_amount,'reason',p_reason));
  RETURN v_id;
END;
$fn$;

-- Failed outbox delivery is rescheduled with bounded exponential backoff.
CREATE OR REPLACE FUNCTION fail_accounting_outbox(
  p_event uuid,p_division uuid,p_error text
) RETURNS timestamptz LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE v_next timestamptz;
BEGIN
  IF NOT can_access_division(p_division,ARRAY['FINANCE','OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division accounting access not authorized' USING ERRCODE='42501';
  END IF;
  UPDATE accounting_outbox
     SET status='FAILED',
         last_error=left(COALESCE(p_error,'delivery failed'),1000),
         next_attempt_at=now()+make_interval(secs=>LEAST(3600,(30*power(2,GREATEST(attempt_count-1,0)))::integer)),
         updated_at=now()
   WHERE id=p_event AND division_id=p_division AND status='SENT'
  RETURNING next_attempt_at INTO v_next;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'only SENT outbox events may be failed' USING ERRCODE='23514';
  END IF;
  RETURN v_next;
END;
$fn$;
