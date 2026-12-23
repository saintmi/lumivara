-- Wave 2 Marathon 8: stock reservation/pick/dispatch and recurring billing.
-- Disposable POC only. Apply after 015.
SET search_path = wave2_option_a, public;

CREATE OR REPLACE FUNCTION create_stock_reservation(
  p_division uuid,p_reservation_no text,p_source_ref text,
  p_warehouse uuid,p_product uuid,p_lot uuid,p_qty numeric,
  p_idempotency_key text,p_expires_at timestamptz DEFAULT NULL
) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_reservation uuid;
  v_balance warehouse_balance%ROWTYPE;
  v_actor uuid;
  v_company uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  IF p_qty IS NULL OR p_qty<=0 OR p_idempotency_key IS NULL OR length(p_idempotency_key)<8 THEN
    RAISE EXCEPTION 'reservation quantity and idempotency key are required' USING ERRCODE='22023';
  END IF;
  SELECT id INTO v_reservation FROM stock_reservation WHERE idempotency_key=p_idempotency_key;
  IF FOUND THEN
    IF NOT EXISTS(
      SELECT 1 FROM stock_reservation_line
       WHERE reservation_id=v_reservation AND division_id=p_division
         AND warehouse_id=p_warehouse AND product_id=p_product AND lot_id=p_lot AND quantity=p_qty
    ) THEN
      RAISE EXCEPTION 'reservation idempotency key reused with different payload' USING ERRCODE='23505';
    END IF;
    RETURN v_reservation;
  END IF;
  IF NOT EXISTS(
    SELECT 1 FROM warehouse w JOIN inventory_lot l ON l.division_id=w.division_id
     JOIN product p ON p.id=l.product_id AND p.division_id=l.division_id
     WHERE w.id=p_warehouse AND w.division_id=p_division AND w.role='RELEASED'
       AND l.id=p_lot AND l.division_id=p_division AND l.product_id=p_product AND l.status='RELEASED'
       AND (l.expires_on IS NULL OR l.expires_on>=CURRENT_DATE+p.min_remaining_shelf_days)
  ) THEN
    RAISE EXCEPTION 'reservation requires released warehouse and eligible QC-released lot' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_balance FROM warehouse_balance
   WHERE division_id=p_division AND warehouse_id=p_warehouse AND product_id=p_product AND lot_id=p_lot
   FOR UPDATE;
  IF NOT FOUND OR v_balance.on_hand_qty-v_balance.reserved_qty<p_qty THEN
    RAISE EXCEPTION 'insufficient available stock for reservation' USING ERRCODE='23514';
  END IF;
  INSERT INTO stock_reservation(division_id,reservation_no,source_ref,status,expires_at,idempotency_key)
    VALUES(p_division,p_reservation_no,p_source_ref,'ACTIVE',p_expires_at,p_idempotency_key)
    ON CONFLICT(idempotency_key) DO NOTHING RETURNING id INTO v_reservation;
  IF v_reservation IS NULL THEN
    SELECT id INTO v_reservation FROM stock_reservation WHERE idempotency_key=p_idempotency_key;
    IF NOT EXISTS(SELECT 1 FROM stock_reservation_line WHERE reservation_id=v_reservation AND division_id=p_division
      AND warehouse_id=p_warehouse AND product_id=p_product AND lot_id=p_lot AND quantity=p_qty) THEN
      RAISE EXCEPTION 'reservation idempotency key reused with different payload' USING ERRCODE='23505';
    END IF;
    RETURN v_reservation;
  END IF;
  INSERT INTO stock_reservation_line(division_id,reservation_id,warehouse_id,product_id,lot_id,quantity)
    VALUES(p_division,v_reservation,p_warehouse,p_product,p_lot,p_qty);
  UPDATE warehouse_balance SET reserved_qty=reserved_qty+p_qty,updated_at=now()
   WHERE id=v_balance.id;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'STOCK_RESERVATION',v_reservation,NULL,'ACTIVE',v_actor,
      'stock-reserved:'||p_idempotency_key,jsonb_build_object('product_id',p_product,'lot_id',p_lot,'quantity',p_qty));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
    VALUES(v_company,p_division,'STOCK_RESERVATION',v_reservation,'STOCK_RESERVED',
      'stock-reserved:'||p_idempotency_key,
      jsonb_build_object('reservation_id',v_reservation,'product_id',p_product,'lot_id',p_lot,'quantity',p_qty),
      md5(jsonb_build_object('reservation_id',v_reservation,'product_id',p_product,'lot_id',p_lot,'quantity',p_qty)::text),'PENDING');
  RETURN v_reservation;
END;
$fn$;

CREATE OR REPLACE FUNCTION pick_delivery(p_delivery uuid,p_division uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_delivery delivery%ROWTYPE;
  v_reservation stock_reservation%ROWTYPE;
  v_line delivery_line%ROWTYPE;
  v_res_line stock_reservation_line%ROWTYPE;
  v_actor uuid;
  v_available numeric(18,4);
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_delivery FROM delivery WHERE id=p_delivery AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_delivery.status<>'DRAFT' OR v_delivery.reservation_id IS NULL THEN
    RAISE EXCEPTION 'delivery missing, not DRAFT, or has no reservation' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_reservation FROM stock_reservation
   WHERE id=v_delivery.reservation_id AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_reservation.status NOT IN ('ACTIVE','PART_PICKED') THEN
    RAISE EXCEPTION 'reservation is not pickable' USING ERRCODE='23514';
  END IF;
  FOR v_line IN SELECT * FROM delivery_line WHERE delivery_id=p_delivery AND division_id=p_division ORDER BY id
  LOOP
    SELECT * INTO v_res_line FROM stock_reservation_line
     WHERE reservation_id=v_delivery.reservation_id AND division_id=p_division
       AND product_id=v_line.product_id AND lot_id IS NOT DISTINCT FROM v_line.lot_id
       AND quantity-picked_qty>=v_line.quantity
     ORDER BY id LIMIT 1 FOR UPDATE;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'delivery line exceeds unpicked reservation quantity' USING ERRCODE='23514';
    END IF;
    UPDATE stock_reservation_line SET picked_qty=picked_qty+v_line.quantity
     WHERE id=v_res_line.id;
  END LOOP;
  IF NOT EXISTS(SELECT 1 FROM delivery_line WHERE delivery_id=p_delivery AND division_id=p_division) THEN
    RAISE EXCEPTION 'delivery requires at least one line' USING ERRCODE='23514';
  END IF;
  UPDATE delivery SET status='PICKED' WHERE id=p_delivery AND division_id=p_division;
  UPDATE stock_reservation SET status=CASE
    WHEN NOT EXISTS(SELECT 1 FROM stock_reservation_line WHERE reservation_id=v_delivery.reservation_id AND picked_qty<quantity)
    THEN 'FULFILLED' ELSE 'PART_PICKED' END
   WHERE id=v_delivery.reservation_id AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'DELIVERY',p_delivery,'DRAFT','PICKED',v_actor,
      'delivery-picked:'||p_delivery::text,jsonb_build_object('reservation_id',v_delivery.reservation_id));
  RETURN p_delivery;
END;
$fn$;

CREATE OR REPLACE FUNCTION dispatch_delivery(p_delivery uuid,p_division uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_delivery delivery%ROWTYPE;
  v_line delivery_line%ROWTYPE;
  v_res_line stock_reservation_line%ROWTYPE;
  v_actor uuid;
  v_company uuid;
  v_rows integer;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_delivery FROM delivery WHERE id=p_delivery AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_delivery.status<>'PICKED' OR v_delivery.reservation_id IS NULL THEN
    RAISE EXCEPTION 'delivery must be PICKED before dispatch' USING ERRCODE='23514';
  END IF;
  IF EXISTS(SELECT 1 FROM stock_reservation_line WHERE reservation_id=v_delivery.reservation_id AND picked_qty<quantity) THEN
    RAISE EXCEPTION 'all reserved quantities must be picked before dispatch' USING ERRCODE='23514';
  END IF;
  FOR v_line IN SELECT * FROM delivery_line WHERE delivery_id=p_delivery AND division_id=p_division ORDER BY id
  LOOP
    SELECT * INTO v_res_line FROM stock_reservation_line
     WHERE reservation_id=v_delivery.reservation_id AND division_id=p_division
       AND product_id=v_line.product_id AND lot_id IS NOT DISTINCT FROM v_line.lot_id
       AND picked_qty>=v_line.quantity
     ORDER BY id LIMIT 1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'picked reservation line missing at dispatch' USING ERRCODE='23514'; END IF;
    UPDATE warehouse_balance
       SET on_hand_qty=on_hand_qty-v_line.quantity,
           reserved_qty=reserved_qty-v_line.quantity,updated_at=now()
     WHERE division_id=p_division AND warehouse_id=v_res_line.warehouse_id
       AND product_id=v_line.product_id AND lot_id IS NOT DISTINCT FROM v_line.lot_id
       AND on_hand_qty>=v_line.quantity AND reserved_qty>=v_line.quantity;
    GET DIAGNOSTICS v_rows=ROW_COUNT;
    IF v_rows<>1 THEN RAISE EXCEPTION 'stock balance changed before dispatch' USING ERRCODE='23514'; END IF;
    UPDATE inventory_lot SET available_qty=available_qty-v_line.quantity
     WHERE id=v_line.lot_id AND division_id=p_division AND available_qty>=v_line.quantity;
    GET DIAGNOSTICS v_rows=ROW_COUNT;
    IF v_rows<>1 THEN RAISE EXCEPTION 'lot available quantity changed before dispatch' USING ERRCODE='23514'; END IF;
    INSERT INTO stock_ledger(division_id,warehouse_id,product_id,lot_id,source_type,source_id,event_type,
      quantity_delta,idempotency_key,payload_hash,actor_id,metadata)
    VALUES(p_division,v_res_line.warehouse_id,v_line.product_id,v_line.lot_id,'DELIVERY_LINE',v_line.id,'DELIVERY',
      -v_line.quantity,'delivery-dispatched:'||v_line.id::text,
      md5(jsonb_build_object('delivery_line_id',v_line.id,'qty',v_line.quantity)::text),v_actor,
      jsonb_build_object('delivery_id',p_delivery));
  END LOOP;
  UPDATE delivery SET status='DISPATCHED' WHERE id=p_delivery AND division_id=p_division;
  UPDATE stock_reservation SET status='FULFILLED'
   WHERE id=v_delivery.reservation_id AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'DELIVERY',p_delivery,'PICKED','DISPATCHED',v_actor,
      'delivery-dispatched:'||p_delivery::text,jsonb_build_object('reservation_id',v_delivery.reservation_id));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
    VALUES(v_company,p_division,'DELIVERY',p_delivery,'DELIVERY_DISPATCHED',
      'delivery-dispatched:'||p_delivery::text,jsonb_build_object('delivery_id',p_delivery),
      md5(jsonb_build_object('delivery_id',p_delivery)::text),'PENDING');
  RETURN p_delivery;
END;
$fn$;

CREATE OR REPLACE FUNCTION generate_recurring_invoice(
  p_run uuid,p_division uuid,p_enrollment uuid,p_fee_schedule uuid,p_period date
) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE
  v_enrollment enrollment%ROWTYPE;
  v_fee fee_schedule%ROWTYPE;
  v_run billing_run%ROWTYPE;
  v_item billing_run_item%ROWTYPE;
  v_key text;
  v_invoice uuid;
  v_invoice_no text;
  v_actor uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN
    RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_run FROM billing_run WHERE id=p_run AND division_id=p_division FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'billing run not found' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_enrollment FROM enrollment WHERE id=p_enrollment AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_enrollment.status<>'ACTIVE' OR p_period<v_enrollment.starts_on
     OR (v_enrollment.ends_on IS NOT NULL AND p_period>v_enrollment.ends_on) THEN
    RAISE EXCEPTION 'enrollment is not eligible for billing period' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_fee FROM fee_schedule WHERE id=p_fee_schedule AND division_id=p_division
    AND package_id=v_enrollment.package_id AND effective_from<=p_period
    AND (effective_to IS NULL OR effective_to>=p_period) FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'no effective fee schedule for enrollment period' USING ERRCODE='23514'; END IF;
  v_key:='recurring:'||p_enrollment::text||':'||p_period::text||':'||p_fee_schedule::text;
  SELECT * INTO v_item FROM billing_run_item
   WHERE division_id=p_division AND deterministic_key=v_key FOR UPDATE;
  IF FOUND AND v_item.invoice_id IS NOT NULL THEN RETURN v_item.invoice_id; END IF;
  IF v_run.status NOT IN ('STARTED','FAILED') THEN
    RAISE EXCEPTION 'billing run is not open' USING ERRCODE='23514';
  END IF;
  INSERT INTO billing_run_item(division_id,billing_run_id,enrollment_id,fee_schedule_id,billing_period,deterministic_key,status)
    VALUES(p_division,p_run,p_enrollment,p_fee_schedule,p_period,v_key,'PENDING')
    ON CONFLICT(division_id,deterministic_key) DO NOTHING;
  SELECT * INTO v_item FROM billing_run_item
   WHERE division_id=p_division AND deterministic_key=v_key FOR UPDATE;
  IF v_item.invoice_id IS NOT NULL THEN RETURN v_item.invoice_id; END IF;
  v_invoice:=gen_random_uuid();
  v_invoice_no:='RC-'||substr(md5(v_key),1,20);
  INSERT INTO finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total)
    VALUES(v_invoice,p_division,v_invoice_no,v_enrollment.student_id,p_period,p_period+7,'DRAFT',v_fee.amount,0,0,v_fee.amount);
  INSERT INTO finance_invoice_line(division_id,invoice_id,description,quantity,unit_price,line_total)
    VALUES(p_division,v_invoice,'Recurring service fee '||p_period::text,1,v_fee.amount,v_fee.amount);
  PERFORM issue_finance_invoice(v_invoice,p_division);
  UPDATE billing_run_item SET invoice_id=v_invoice,status='INVOICED'
   WHERE id=v_item.id AND division_id=p_division;
  UPDATE billing_run SET status='COMPLETED',completed_at=now()
   WHERE id=p_run AND division_id=p_division
     AND NOT EXISTS(SELECT 1 FROM billing_run_item WHERE billing_run_id=p_run AND status='PENDING');
  RETURN v_invoice;
END;
$fn$;
