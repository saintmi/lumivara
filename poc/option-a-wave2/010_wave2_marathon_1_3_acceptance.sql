-- Executable Wave 2 Marathons 1-3 acceptance probes.
-- Run only after 001_shared_domains.sql, 005_payment_allocation_guard.sql and 009_wave2_vertical_marathon_1_3.sql.
-- Fixtures are created on a disposable branch. No production data or ledger is touched.
DO $w2test$
DECLARE
  co uuid := '11000000-0000-0000-0000-000000000001';
  alkes uuid := '21000000-0000-0000-0000-000000000001';
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  cc_a uuid := '31000000-0000-0000-0000-000000000001';
  cc_c uuid := '31000000-0000-0000-0000-000000000002';
  actor_a uuid := '41000000-0000-0000-0000-000000000001';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  actor_owner uuid := '41000000-0000-0000-0000-000000000003';
  supplier_a uuid := '51000000-0000-0000-0000-000000000001';
  supplier_c uuid := '51000000-0000-0000-0000-000000000002';
  product_a uuid := '61000000-0000-0000-0000-000000000001';
  warehouse_a uuid := '71000000-0000-0000-0000-000000000001';
  lot_a uuid := '81000000-0000-0000-0000-000000000001';
  student_c uuid := '91000000-0000-0000-0000-000000000001';
  package_c uuid := 'a1000000-0000-0000-0000-000000000001';
  enrollment_c uuid := 'b1000000-0000-0000-0000-000000000001';
  invoice_c uuid := 'c1000000-0000-0000-0000-000000000001';
  receipt_c uuid := 'd1000000-0000-0000-0000-000000000001';
  program_c uuid := 'e1000000-0000-0000-0000-000000000001';
  po_a uuid := 'f1000000-0000-0000-0000-000000000001';
  po_line_a uuid := 'f2000000-0000-0000-0000-000000000001';
  grn_a uuid := 'f3000000-0000-0000-0000-000000000001';
  grn_line_a uuid := 'f4000000-0000-0000-0000-000000000001';
  v_count integer;
  v_ok boolean;
  r record;
BEGIN
  PERFORM set_config('search_path','wave2_option_a,public',true);
  -- Fixture bootstrap is deliberately performed before RLS is re-enabled.
  FOR r IN SELECT n.nspname, c.relname FROM pg_class c
           JOIN pg_namespace n ON n.oid=c.relnamespace
           WHERE n.nspname='wave2_option_a' AND c.relkind='r' AND c.relrowsecurity
  LOOP
    EXECUTE format('ALTER TABLE %I.%I DISABLE ROW LEVEL SECURITY', r.nspname, r.relname);
  END LOOP;

  INSERT INTO company(id,legal_name,tax_id) VALUES(co,'PT Lumivara Wave2 Acceptance','99.999.999.9-999.999');
  INSERT INTO division(id,company_id,code,name) VALUES
    (alkes,co,'ALKES','Supplier Alkes'),(cadas,co,'CADAS','CADAS');
  INSERT INTO cost_center(id,division_id,code,name) VALUES
    (cc_a,alkes,'WH','Warehouse'),(cc_c,cadas,'TUTOR','Tutor Operations');
  INSERT INTO actor(id,email,display_name,owner_scope) VALUES
    (actor_a,'alkes-ops@example.invalid','Alkes Operations',false),
    (actor_c,'cadas-finance@example.invalid','CADAS Finance',false),
    (actor_owner,'owner@example.invalid','Owner Read Only',true);
  INSERT INTO actor_division_access(actor_id,division_id,access_level) VALUES
    (actor_a,alkes,'OPERATIONS'),(actor_c,cadas,'FINANCE');
  INSERT INTO supplier(id,division_id,supplier_code,legal_name) VALUES
    (supplier_a,alkes,'SUP-A','Supplier Alkes'),
    (supplier_c,cadas,'SUP-C','Cross Division Fixture');
  INSERT INTO product(id,division_id,sku,name,tracking_mode,uom,min_remaining_shelf_days)
    VALUES(product_a,alkes,'ALK-TEST','Test Product','LOT','box',30);
  INSERT INTO warehouse(id,division_id,code,name,role) VALUES
    (warehouse_a,alkes,'REL','Released','RELEASED');
  INSERT INTO inventory_lot(id,division_id,product_id,supplier_id,lot_code,expires_on,status,received_qty,available_qty)
    VALUES(lot_a,alkes,product_a,supplier_a,'LOT-TEST',CURRENT_DATE+180,'RELEASED',20,20);
  INSERT INTO warehouse_balance(division_id,warehouse_id,product_id,lot_id,on_hand_qty,reserved_qty)
    VALUES(alkes,warehouse_a,product_a,lot_a,10,0);
  INSERT INTO student(id,division_id,student_code,display_name,status)
    VALUES(student_c,cadas,'STD-TEST','Student Test','ACTIVE');
  INSERT INTO service_package(id,division_id,code,name)
    VALUES(package_c,cadas,'PKG-TEST','Monthly Test Package');
  INSERT INTO enrollment(id,division_id,student_id,package_id,starts_on,status)
    VALUES(enrollment_c,cadas,student_c,package_c,CURRENT_DATE,'ACTIVE');
  INSERT INTO finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total)
    VALUES(invoice_c,cadas,'INV-TEST',student_c,CURRENT_DATE,CURRENT_DATE+7,'ISSUED',1000,0,0,1000);
  INSERT INTO payment_receipt(id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key)
    VALUES(receipt_c,cadas,'RCPT-TEST','TEST-PAYER',1000,now(),'CONFIRMED','w2-acceptance-receipt');
  INSERT INTO scholarship_program(id,division_id,program_code,name,starts_on,quota_amount,status)
    VALUES(program_c,cadas,'SCH-TEST','Test Scholarship',CURRENT_DATE,100,'ACTIVE');
  INSERT INTO purchase_order(id,division_id,supplier_id,po_number,ordered_on,status,idempotency_key)
    VALUES(po_a,alkes,supplier_a,'PO-TEST',CURRENT_DATE,'APPROVED','w2-acceptance-po');
  INSERT INTO purchase_order_line(id,division_id,purchase_order_id,product_id,line_no,ordered_qty,unit_price)
    VALUES(po_line_a,alkes,po_a,product_a,1,10,100);
  INSERT INTO goods_receipt(id,division_id,purchase_order_id,grn_number,received_at,status,idempotency_key)
    VALUES(grn_a,alkes,po_a,'GRN-TEST',now(),'STAGED','w2-acceptance-grn');

  FOR r IN SELECT n.nspname, c.relname FROM pg_class c
           JOIN pg_namespace n ON n.oid=c.relnamespace
           WHERE n.nspname='wave2_option_a' AND c.relkind='r'
             AND c.relrowsecurity=false
             AND c.relname IN (
               'supplier','product','warehouse','inventory_lot','warehouse_balance',
               'student','service_package','enrollment','finance_invoice','payment_receipt',
               'scholarship_program','purchase_order','purchase_order_line','goods_receipt',
               'goods_receipt_line','stock_ledger','accounting_outbox','audit_event',
               'company','division','cost_center','delivery','return_case','fee_schedule',
               'billing_run','billing_run_item','invoice_adjustment','unapplied_cash_event',
               'expense_evidence','scholarship_award','tutor_contract','tutor_worklog','tutor_payable',
               'payment_allocation','guardian','student_guardian','operating_expense','recall_case','recall_lot',
               'serial_asset','qc_case','stock_event','stock_reservation','stock_reservation_line',
               'warehouse_transfer','warehouse_transfer_line','customer','delivery_line','return_line'
             )
  LOOP
    EXECUTE format('ALTER TABLE %I.%I ENABLE ROW LEVEL SECURITY', r.nspname, r.relname);
    EXECUTE format('ALTER TABLE %I.%I FORCE ROW LEVEL SECURITY', r.nspname, r.relname);
  END LOOP;

  -- Alkes operator can see only Alkes operations; finance tables stay invisible.
  PERFORM set_config('app.actor_id',actor_a::text,true);
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 1 THEN RAISE EXCEPTION 'RLS Alkes supplier expected 1, got %',v_count; END IF;
  SELECT count(*) INTO v_count FROM finance_invoice;
  IF v_count <> 0 THEN RAISE EXCEPTION 'RLS Alkes operator leaked CADAS invoice'; END IF;

  -- CADAS finance can see CADAS finance but not Alkes supplier.
  PERFORM set_config('app.actor_id',actor_c::text,true);
  SELECT count(*) INTO v_count FROM finance_invoice;
  IF v_count <> 1 THEN RAISE EXCEPTION 'RLS CADAS invoice expected 1, got %',v_count; END IF;
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 0 THEN RAISE EXCEPTION 'RLS CADAS finance leaked supplier'; END IF;

  -- Owner is cross-division read-only by default.
  PERFORM set_config('app.actor_id',actor_owner::text,true);
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 2 THEN RAISE EXCEPTION 'Owner should see both division suppliers, got %',v_count; END IF;
  BEGIN
    INSERT INTO supplier(division_id,supplier_code,legal_name)
      VALUES(alkes,'OWNER-WRITE','Must Be Denied');
    RAISE EXCEPTION 'ASSERTION FAILED: owner write unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  -- Missing context fails closed.
  PERFORM set_config('app.actor_id','',true);
  SELECT count(*) INTO v_count FROM supplier;
  IF v_count <> 0 THEN RAISE EXCEPTION 'Missing actor context did not fail closed'; END IF;

  -- Alkes operations actor: cumulative GRN over-receipt is rejected atomically.
  PERFORM set_config('app.actor_id',actor_a::text,true);
  INSERT INTO goods_receipt_line(id,division_id,goods_receipt_id,purchase_order_line_id,product_id,lot_id,received_qty,unit_cost)
    VALUES(grn_line_a,alkes,grn_a,po_line_a,product_a,lot_a,6,100);
  BEGIN
    INSERT INTO goods_receipt_line(division_id,goods_receipt_id,purchase_order_line_id,product_id,lot_id,received_qty,unit_cost)
      VALUES(alkes,grn_a,po_line_a,product_a,lot_a,5,100);
    RAISE EXCEPTION 'ASSERTION FAILED: PO over-receipt unexpectedly succeeded';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- Atomic stock reservation: second request cannot oversubscribe the same balance.
  SELECT reserve_stock(alkes,warehouse_a,product_a,lot_a,7) INTO v_ok;
  IF v_ok IS NOT TRUE THEN RAISE EXCEPTION 'First stock reservation should succeed'; END IF;
  SELECT reserve_stock(alkes,warehouse_a,product_a,lot_a,4) INTO v_ok;
  IF v_ok IS NOT FALSE THEN RAISE EXCEPTION 'Oversubscribed stock reservation should fail'; END IF;

  -- CADAS finance actor: scholarship quota is serialized and capped.
  PERFORM set_config('app.actor_id',actor_c::text,true);
  SELECT reserve_scholarship_quota(program_c,cadas,60) INTO v_ok;
  IF v_ok IS NOT TRUE THEN RAISE EXCEPTION 'First scholarship quota reservation should succeed'; END IF;
  SELECT reserve_scholarship_quota(program_c,cadas,50) INTO v_ok;
  IF v_ok IS NOT FALSE THEN RAISE EXCEPTION 'Scholarship quota overspend should fail'; END IF;

  -- Payment allocation guard enforces both receipt and invoice ceilings.
  INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
    VALUES(cadas,receipt_c,invoice_c,700);
  BEGIN
    INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
      VALUES(cadas,receipt_c,invoice_c,400);
    RAISE EXCEPTION 'ASSERTION FAILED: invoice allocation overrun unexpectedly succeeded';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- Outbox hash is computed at insert and payload cannot be rewritten.
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,status)
    VALUES(co,cadas,'INVOICE',invoice_c,'INVOICE_ISSUED','w2-outbox-test','{"invoice":"INV-TEST"}'::jsonb,'PENDING');
  IF NOT EXISTS (SELECT 1 FROM accounting_outbox WHERE idempotency_key='w2-outbox-test' AND payload_hash=md5(payload::text)) THEN
    RAISE EXCEPTION 'Outbox payload hash missing or incorrect';
  END IF;
  BEGIN
    UPDATE accounting_outbox SET payload='{"invoice":"TAMPERED"}'::jsonb WHERE idempotency_key='w2-outbox-test';
    RAISE EXCEPTION 'ASSERTION FAILED: outbox payload mutation unexpectedly succeeded';
  EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL;
  END;

  -- Append-only stock ledger rejects destructive correction.
  INSERT INTO stock_ledger(division_id,warehouse_id,product_id,lot_id,source_type,source_id,event_type,quantity_delta,idempotency_key,payload_hash)
    VALUES(alkes,warehouse_a,product_a,lot_a,'GRN',grn_a,'RECEIPT',6,'w2-stock-ledger-test',md5('receipt'));
  BEGIN
    DELETE FROM stock_ledger WHERE idempotency_key='w2-stock-ledger-test';
    RAISE EXCEPTION 'ASSERTION FAILED: stock ledger delete unexpectedly succeeded';
  EXCEPTION WHEN object_not_in_prerequisite_state THEN NULL;
  END;
END;
$w2test$;
