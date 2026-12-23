-- Wave 2 Marathon 8 acceptance; run after 016 under wave2_app_test.
SET search_path = wave2_option_a, public;
DO $w28$
DECLARE
  alkes uuid := '21000000-0000-0000-0000-000000000001';
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  actor_a uuid := '41000000-0000-0000-0000-000000000001';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  product_a uuid := '61000000-0000-0000-0000-000000000001';
  warehouse_a uuid := '71000000-0000-0000-0000-000000000001';
  lot_a uuid := '81000000-0000-0000-0000-000000000001';
  customer_a uuid := '53000000-0000-0000-0000-000000000008';
  reservation_id uuid;
  v_delivery_id uuid := '54000000-0000-0000-0000-000000000008';
  run_id uuid := 'e3000000-0000-0000-0000-000000000008';
  invoice_id uuid;
  invoice_again uuid;
  v_qty numeric(18,4);
  v_reserved numeric(18,4);
  v_before_qty numeric(18,4);
  v_before_reserved numeric(18,4);
  v_status text;
  v_count integer;
BEGIN
  PERFORM set_config('app.actor_id',actor_a::text,true);
  SELECT on_hand_qty,reserved_qty INTO v_before_qty,v_before_reserved FROM warehouse_balance
   WHERE division_id=alkes AND warehouse_id=warehouse_a AND product_id=product_a AND lot_id=lot_a;
  reservation_id:=create_stock_reservation(alkes,'RSV-W28','TEST-ORDER-W28',warehouse_a,product_a,lot_a,3,'reservation-w28-0001',now()+interval '1 day');
  IF create_stock_reservation(alkes,'RSV-W28','TEST-ORDER-W28',warehouse_a,product_a,lot_a,3,'reservation-w28-0001',now()+interval '1 day')<>reservation_id THEN
    RAISE EXCEPTION 'reservation idempotency did not return existing reservation';
  END IF;
  INSERT INTO customer(id,division_id,customer_code,legal_name) VALUES(customer_a,alkes,'CUS-W28','Customer Test');
  INSERT INTO delivery(id,division_id,customer_id,reservation_id,delivery_no,status,idempotency_key)
    VALUES(v_delivery_id,alkes,customer_a,reservation_id,'DLV-W28','DRAFT','delivery-w28-0001');
  INSERT INTO delivery_line(division_id,delivery_id,product_id,lot_id,quantity)
    VALUES(alkes,v_delivery_id,product_a,lot_a,3);
  PERFORM pick_delivery(v_delivery_id,alkes);
  PERFORM dispatch_delivery(v_delivery_id,alkes);
  SELECT on_hand_qty,reserved_qty INTO v_qty,v_reserved FROM warehouse_balance
   WHERE division_id=alkes AND warehouse_id=warehouse_a AND product_id=product_a AND lot_id=lot_a;
  IF v_qty<>v_before_qty-3 OR v_reserved<>v_before_reserved THEN RAISE EXCEPTION 'dispatch did not decrement on-hand and release its reservation correctly'; END IF;
  SELECT status INTO v_status FROM delivery WHERE id=v_delivery_id;
  IF v_status<>'DISPATCHED' THEN RAISE EXCEPTION 'delivery did not reach DISPATCHED'; END IF;
  IF NOT EXISTS(SELECT 1 FROM stock_ledger WHERE source_id=(SELECT id FROM delivery_line dl WHERE dl.delivery_id=v_delivery_id) AND event_type='DELIVERY' AND quantity_delta=-3) THEN
    RAISE EXCEPTION 'delivery stock ledger event missing';
  END IF;

  PERFORM set_config('app.actor_id',actor_c::text,true);
  INSERT INTO billing_run(id,division_id,billing_period,run_key,status)
    VALUES(run_id,cadas,CURRENT_DATE,'WAVE2-M8-'||CURRENT_DATE::text,'STARTED');
  invoice_id:=generate_recurring_invoice(run_id,cadas,'b1000000-0000-0000-0000-000000000001','e2000000-0000-0000-0000-000000000001',CURRENT_DATE);
  invoice_again:=generate_recurring_invoice(run_id,cadas,'b1000000-0000-0000-0000-000000000001','e2000000-0000-0000-0000-000000000001',CURRENT_DATE);
  IF invoice_id IS NULL OR invoice_again<>invoice_id THEN RAISE EXCEPTION 'recurring billing is not idempotent'; END IF;
  SELECT status INTO v_status FROM finance_invoice WHERE id=invoice_id;
  IF v_status<>'ISSUED' THEN RAISE EXCEPTION 'recurring invoice was not issued'; END IF;
  SELECT count(*) INTO v_count FROM accounting_outbox WHERE source_id=invoice_id AND event_type='INVOICE_ISSUED';
  IF v_count<>1 THEN RAISE EXCEPTION 'recurring invoice emitted duplicate or missing outbox event'; END IF;
END;
$w28$;
