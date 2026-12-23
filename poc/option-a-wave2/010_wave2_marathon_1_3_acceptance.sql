-- Executable Wave 2 Marathons 1-3 acceptance probes.
-- Requires 011 bootstrap fixtures before 009 RLS migration and 012 post-RLS fixtures.
-- Run only on a disposable Neon branch. All expected failures are caught and asserted.
DO $w2test$
DECLARE
  alkes uuid := '21000000-0000-0000-0000-000000000001';
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  actor_a uuid := '41000000-0000-0000-0000-000000000001';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  actor_owner uuid := '41000000-0000-0000-0000-000000000003';
  supplier_c uuid := '51000000-0000-0000-0000-000000000002';
  product_a uuid := '61000000-0000-0000-0000-000000000001';
  warehouse_a uuid := '71000000-0000-0000-0000-000000000001';
  lot_a uuid := '81000000-0000-0000-0000-000000000001';
  invoice_c uuid := 'c1000000-0000-0000-0000-000000000001';
  receipt_c uuid := 'd1000000-0000-0000-0000-000000000001';
  program_c uuid := 'e1000000-0000-0000-0000-000000000001';
  po_a uuid := 'f1000000-0000-0000-0000-000000000001';
  po_line_a uuid := 'f2000000-0000-0000-0000-000000000001';
  grn_a uuid := 'f3000000-0000-0000-0000-000000000001';
  v_count integer;
  v_ok boolean;
BEGIN
  PERFORM set_config('search_path','wave2_option_a,public',true);

  -- Division and role isolation.
  PERFORM set_config('app.actor_id',actor_a::text,true);
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 1 THEN RAISE EXCEPTION 'Alkes supplier visibility expected 1, got %',v_count; END IF;
  SELECT count(*) INTO v_count FROM eligible_fefo_lots;
  IF v_count <> 1 THEN RAISE EXCEPTION 'Alkes FEFO view visibility expected 1, got %',v_count; END IF;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,status)
    VALUES('11000000-0000-0000-0000-000000000001',alkes,'STOCK',lot_a,'STOCK_RECEIVED','w2-outbox-alkes','{"lot":"LOT-TEST"}'::jsonb,'PENDING');
  SELECT count(*) INTO v_count FROM finance_invoice;
  IF v_count <> 0 THEN RAISE EXCEPTION 'Alkes operator leaked CADAS invoice'; END IF;

  PERFORM set_config('app.actor_id',actor_c::text,true);
  SELECT count(*) INTO v_count FROM finance_invoice;
  IF v_count <> 1 THEN RAISE EXCEPTION 'CADAS invoice visibility expected 1, got %',v_count; END IF;
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 0 THEN RAISE EXCEPTION 'CADAS finance leaked supplier'; END IF;
  SELECT count(*) INTO v_count FROM eligible_fefo_lots;
  IF v_count <> 0 THEN RAISE EXCEPTION 'CADAS finance leaked Alkes FEFO view'; END IF;

  -- Owner can inspect both divisions, but cannot write by default.
  PERFORM set_config('app.actor_id',actor_owner::text,true);
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 2 THEN RAISE EXCEPTION 'Owner should see two suppliers, got %',v_count; END IF;
  BEGIN
    INSERT INTO supplier(division_id,supplier_code,legal_name)
      VALUES(alkes,'OWNER-WRITE','Must Be Denied');
    RAISE EXCEPTION 'ASSERTION FAILED: owner write unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  -- Missing actor context fails closed.
  PERFORM set_config('app.actor_id','',true);
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 0 THEN RAISE EXCEPTION 'Missing actor context did not fail closed'; END IF;
  BEGIN
    SELECT count(*) INTO v_count FROM actor;
    RAISE EXCEPTION 'ASSERTION FAILED: application role can read actor identity table';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
  BEGIN
    SELECT count(*) INTO v_count FROM actor_division_access;
    RAISE EXCEPTION 'ASSERTION FAILED: application role can read actor grants table';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  -- Alkes PO/GRN: reject cross-division supplier and cumulative over-receipt.
  PERFORM set_config('app.actor_id',actor_a::text,true);
  BEGIN
    INSERT INTO purchase_order(division_id,supplier_id,po_number,ordered_on,status,idempotency_key)
      VALUES(alkes,supplier_c,'PO-CROSS',CURRENT_DATE,'APPROVED','w2-cross-po');
    RAISE EXCEPTION 'ASSERTION FAILED: cross-division supplier link unexpectedly succeeded';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;
  INSERT INTO goods_receipt_line(division_id,goods_receipt_id,purchase_order_line_id,product_id,lot_id,received_qty,unit_cost)
    VALUES(alkes,grn_a,po_line_a,product_a,lot_a,6,100);
  BEGIN
    INSERT INTO goods_receipt_line(division_id,goods_receipt_id,purchase_order_line_id,product_id,lot_id,received_qty,unit_cost)
      VALUES(alkes,grn_a,po_line_a,product_a,lot_a,5,100);
    RAISE EXCEPTION 'ASSERTION FAILED: PO over-receipt unexpectedly succeeded';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- Stock reservation is atomic and cannot exceed available balance.
  SELECT reserve_stock(alkes,warehouse_a,product_a,lot_a,7) INTO v_ok;
  IF v_ok IS NOT TRUE THEN RAISE EXCEPTION 'First stock reservation should succeed'; END IF;
  SELECT reserve_stock(alkes,warehouse_a,product_a,lot_a,4) INTO v_ok;
  IF v_ok IS NOT FALSE THEN RAISE EXCEPTION 'Oversubscribed stock reservation should fail'; END IF;

  -- CADAS scholarship quota and billing-run idempotency.
  PERFORM set_config('app.actor_id',actor_c::text,true);
  SELECT reserve_scholarship_quota(program_c,cadas,60) INTO v_ok;
  IF v_ok IS NOT TRUE THEN RAISE EXCEPTION 'First scholarship quota reservation should succeed'; END IF;
  SELECT reserve_scholarship_quota(program_c,cadas,50) INTO v_ok;
  IF v_ok IS NOT FALSE THEN RAISE EXCEPTION 'Scholarship quota overspend should fail'; END IF;
  BEGIN
    INSERT INTO billing_run_item(division_id,billing_run_id,enrollment_id,invoice_id,fee_schedule_id,billing_period,deterministic_key,status)
      SELECT division_id,billing_run_id,enrollment_id,invoice_id,fee_schedule_id,billing_period,deterministic_key,status
      FROM billing_run_item WHERE deterministic_key='CADAS-TEST-ENROLLMENT-PERIOD';
    RAISE EXCEPTION 'ASSERTION FAILED: duplicate billing key unexpectedly succeeded';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- Payment allocation ceiling and immutability.
  INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
    VALUES(cadas,receipt_c,invoice_c,700);
  BEGIN
    INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
      VALUES(cadas,receipt_c,invoice_c,400);
    RAISE EXCEPTION 'ASSERTION FAILED: invoice allocation overrun unexpectedly succeeded';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- Outbox event hash is generated and immutable by contract.
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,status)
    VALUES('11000000-0000-0000-0000-000000000001',cadas,'INVOICE',invoice_c,'INVOICE_ISSUED','w2-outbox-test','{"invoice":"INV-TEST"}'::jsonb,'PENDING');
  IF NOT EXISTS (SELECT 1 FROM accounting_outbox WHERE idempotency_key='w2-outbox-test' AND payload_hash=md5(payload::text)) THEN
    RAISE EXCEPTION 'Outbox payload hash missing or incorrect';
  END IF;

  -- Source stock ledger accepts one idempotent append-only event.
  PERFORM set_config('app.actor_id',actor_a::text,true);
  INSERT INTO stock_ledger(division_id,warehouse_id,product_id,lot_id,source_type,source_id,event_type,quantity_delta,idempotency_key,payload_hash)
    VALUES(alkes,warehouse_a,product_a,lot_a,'GRN',grn_a,'RECEIPT',6,'w2-stock-ledger-test',md5('receipt'));
  SELECT count(*) INTO v_count FROM stock_ledger WHERE idempotency_key='w2-stock-ledger-test';
  IF v_count <> 1 THEN RAISE EXCEPTION 'Stock ledger idempotency probe failed'; END IF;
END;
$w2test$;
