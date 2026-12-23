-- Wave 2 Marathon 11 acceptance; run after 022 under wave2_app_test.
SET search_path = wave2_option_a, public;
DO $w211$
DECLARE
  alkes uuid := '21000000-0000-0000-0000-000000000001';
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  actor_a uuid := '41000000-0000-0000-0000-000000000001';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  product_a uuid := '61000000-0000-0000-0000-000000000001';
  warehouse_a uuid := '71000000-0000-0000-0000-000000000001';
  original_lot uuid := '81000000-0000-0000-0000-000000000001';
  supplier_lot uuid := '82000000-0000-0000-0000-000000000007';
  source_grn uuid := 'f3000000-0000-0000-0000-000000000001';
  customer_a uuid := '53000000-0000-0000-0000-000000000008';
  source_delivery uuid := '54000000-0000-0000-0000-000000000008';
  return_id uuid;
  return_line_id uuid;
  supplier_return_id uuid;
  supplier_return_line_id uuid;
  quarantine_lot uuid;
  recall_id uuid;
  reservation_id uuid;
  tutor_contract_id uuid := 'b9000000-0000-0000-0000-000000000014';
  worklog_id uuid := 'b9000000-0000-0000-0000-000000000015';
  payable_id uuid;
  expense_id uuid := 'b9000000-0000-0000-0000-000000000016';
  v_award_id uuid := 'b9000000-0000-0000-0000-000000000017';
  invoice_id uuid := 'c9000000-0000-0000-0000-000000000014';
  scholarship_app_id uuid;
  v_status text;
  v_amount numeric(18,2);
  v_discount numeric(18,2);
  v_total numeric(18,2);
  v_count integer;
  v_balance_after numeric(18,4);
BEGIN
  -- Customer returns enter a distinct quarantine lot, require QC release, then restock.
  PERFORM set_config('app.actor_id',actor_a::text,true);
  return_id:=open_return_case(alkes,'RET-W211-CUST','CUSTOMER',source_delivery,
    'customer return test','return-w211-customer-0001');
  IF open_return_case(alkes,'RET-W211-CUST','CUSTOMER',source_delivery,
    'customer return test','return-w211-customer-0001')<>return_id THEN
    RAISE EXCEPTION 'return case idempotency failed';
  END IF;
  return_line_id:=receive_customer_return_line(return_id,alkes,product_a,original_lot,1,warehouse_a,'return-line-w211-customer-0001');
  IF receive_customer_return_line(return_id,alkes,product_a,original_lot,1,warehouse_a,'return-line-w211-customer-0001')<>return_line_id THEN
    RAISE EXCEPTION 'customer return line idempotency failed';
  END IF;
  SELECT quarantine_lot_id INTO quarantine_lot FROM return_line WHERE id=return_line_id AND division_id=alkes;
  IF NOT EXISTS(SELECT 1 FROM inventory_lot WHERE id=quarantine_lot AND status='QUARANTINE' AND available_qty=0) THEN
    RAISE EXCEPTION 'customer return was not isolated in quarantine';
  END IF;
  SELECT on_hand_qty INTO v_balance_after FROM warehouse_balance
   WHERE division_id=alkes AND warehouse_id=warehouse_a AND product_id=product_a AND lot_id=quarantine_lot;
  IF v_balance_after<>1 THEN RAISE EXCEPTION 'physical customer return was not booked into quarantined on-hand stock'; END IF;
  PERFORM record_qc_disposition(quarantine_lot,alkes,'FAIL','REWORK','{"return_inspection":"rework-required"}'::jsonb);
  IF NOT EXISTS(SELECT 1 FROM inventory_lot WHERE id=quarantine_lot AND status='QUARANTINE') THEN
    RAISE EXCEPTION 'QC rework did not keep returned lot quarantined';
  END IF;
  PERFORM record_qc_disposition(quarantine_lot,alkes,'PASS','RELEASE','{"return_inspection":"retest-pass"}'::jsonb);
  PERFORM post_customer_return_restock(return_line_id,alkes);
  PERFORM post_customer_return_restock(return_line_id,alkes);
  IF NOT EXISTS(SELECT 1 FROM return_line WHERE id=return_line_id AND disposition='RESTOCK') THEN
    RAISE EXCEPTION 'QC-released customer return did not restock';
  END IF;
  SELECT on_hand_qty INTO v_balance_after FROM warehouse_balance
   WHERE division_id=alkes AND warehouse_id=warehouse_a AND product_id=product_a AND lot_id=quarantine_lot;
  IF v_balance_after<>1 OR NOT EXISTS(SELECT 1 FROM inventory_lot WHERE id=quarantine_lot AND available_qty=1) THEN
    RAISE EXCEPTION 'QC release changed physical quantity or failed to make returned stock available';
  END IF;
  SELECT count(*) INTO v_count FROM stock_ledger
   WHERE source_id=return_line_id AND event_type='CUSTOMER_RETURN';
  IF v_count<>1 THEN RAISE EXCEPTION 'customer return restock ledger event is not idempotent'; END IF;

  -- Recall blocks a released lot and delivery picking is denied even if it was reserved earlier.
  recall_id:=open_recall_case(alkes,'RECALL-W211-001','supplier safety notice',ARRAY[quarantine_lot]);
  IF open_recall_case(alkes,'RECALL-W211-001','supplier safety notice',ARRAY[quarantine_lot])<>recall_id THEN
    RAISE EXCEPTION 'recall idempotency failed';
  END IF;
  SELECT id INTO reservation_id FROM stock_reservation WHERE idempotency_key='reservation-w28-0001';
  INSERT INTO delivery(id,division_id,customer_id,reservation_id,delivery_no,status,idempotency_key)
  VALUES('54000000-0000-0000-0000-000000000014',alkes,customer_a,reservation_id,'DLV-W211-RECALLED','DRAFT','delivery-w211-recalled-0001');
  INSERT INTO delivery_line(division_id,delivery_id,product_id,lot_id,quantity)
  VALUES(alkes,'54000000-0000-0000-0000-000000000014',product_a,quarantine_lot,1);
  BEGIN
    UPDATE delivery SET status='PICKED'
     WHERE id='54000000-0000-0000-0000-000000000014' AND division_id=alkes;
    RAISE EXCEPTION 'delivery unexpectedly picked recalled lot';
  EXCEPTION WHEN check_violation THEN
    NULL;
  END;
  IF NOT EXISTS(SELECT 1 FROM inventory_lot WHERE id=quarantine_lot AND status='RECALLED') THEN
    RAISE EXCEPTION 'recall did not block the lot';
  END IF;


  -- Supplier returns decrement only unreserved stock and append a negative stock ledger event.
  supplier_return_id:=open_return_case(alkes,'RET-W211-SUP','SUPPLIER',source_grn,
    'supplier return test','return-w211-supplier-0001');
  supplier_return_line_id:=post_supplier_return_line(
    supplier_return_id,alkes,product_a,supplier_lot,1,warehouse_a,'return-line-w211-supplier-0001'
  );
  IF post_supplier_return_line(
    supplier_return_id,alkes,product_a,supplier_lot,1,warehouse_a,'return-line-w211-supplier-0001'
  )<>supplier_return_line_id THEN RAISE EXCEPTION 'supplier return posting is not idempotent'; END IF;
  IF NOT EXISTS(SELECT 1 FROM return_line WHERE id=supplier_return_line_id AND disposition='SUPPLIER_RETURN') THEN
    RAISE EXCEPTION 'supplier return line was not posted';
  END IF;
  IF NOT EXISTS(SELECT 1 FROM stock_ledger WHERE source_id=supplier_return_line_id AND event_type='SUPPLIER_RETURN' AND quantity_delta=-1) THEN
    RAISE EXCEPTION 'supplier return stock ledger event missing';
  END IF;

  -- CADAS tutor payable: verified worklog -> draft payable -> approved -> paid.
  PERFORM set_config('app.actor_id',actor_c::text,true);
  INSERT INTO tutor_contract(id,division_id,tutor_ref,compensation_basis,rate,starts_on)
  VALUES(tutor_contract_id,cadas,'TUTOR-W211','PER_SESSION',150,CURRENT_DATE-5);
  INSERT INTO tutor_worklog(id,division_id,contract_id,work_ref,work_date,quantity,status)
  VALUES(worklog_id,cadas,tutor_contract_id,'WORK-W211',CURRENT_DATE,2,'VERIFIED');
  payable_id:=generate_tutor_payable(worklog_id,cadas,30);
  IF generate_tutor_payable(worklog_id,cadas,30)<>payable_id THEN RAISE EXCEPTION 'tutor payable generation is not idempotent'; END IF;
  IF NOT EXISTS(SELECT 1 FROM tutor_payable WHERE id=payable_id AND gross_amount=300 AND withholding_amount=30 AND net_amount=270) THEN
    RAISE EXCEPTION 'tutor payable calculation is incorrect';
  END IF;
  PERFORM approve_tutor_payable(payable_id,cadas);
  PERFORM mark_tutor_payable_paid(payable_id,cadas,'BANK-TRANSFER-W211');
  IF NOT EXISTS(SELECT 1 FROM tutor_worklog WHERE id=worklog_id AND status='PAID') THEN
    RAISE EXCEPTION 'paid tutor payable did not close worklog';
  END IF;

  -- Expense requires evidence and follows DRAFT -> SUBMITTED -> RECORDED with one handoff.
  INSERT INTO operating_expense(id,division_id,expense_ref,expense_date,category,amount,evidence_ref,status)
  VALUES(expense_id,cadas,'EXP-W211',CURRENT_DATE,'INTERNET',250000,'receipt://w211','DRAFT');
  PERFORM submit_operating_expense(expense_id,cadas);
  PERFORM record_operating_expense(expense_id,cadas);
  PERFORM record_operating_expense(expense_id,cadas);
  IF NOT EXISTS(SELECT 1 FROM operating_expense WHERE id=expense_id AND status='RECORDED') THEN
    RAISE EXCEPTION 'expense did not reach RECORDED';
  END IF;
  SELECT count(*) INTO v_count FROM accounting_outbox
   WHERE source_id=expense_id AND event_type='OPERATING_EXPENSE_RECORDED';
  IF v_count<>1 THEN RAISE EXCEPTION 'expense generated duplicate/missing outbox event'; END IF;

  -- Approved scholarship award applies once to a draft invoice and is reconcilable.
  INSERT INTO scholarship_award(id,division_id,student_id,award_type,award_value,starts_on,approved_at,evidence_ref)
  VALUES(v_award_id,cadas,'91000000-0000-0000-0000-000000000001','FIXED',200,CURRENT_DATE-1,now(),'award-proof://w211');
  INSERT INTO finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,
    subtotal,discount_total,tax_total,total)
  VALUES(invoice_id,cadas,'INV-W211-SCHOLARSHIP','91000000-0000-0000-0000-000000000001',
    CURRENT_DATE,CURRENT_DATE+7,'DRAFT',1000,0,0,1000);
  scholarship_app_id:=apply_scholarship_award(v_award_id,invoice_id,cadas,'scholarship-w211-apply-0001');
  IF apply_scholarship_award(v_award_id,invoice_id,cadas,'scholarship-w211-apply-0001')<>scholarship_app_id THEN
    RAISE EXCEPTION 'scholarship application idempotency failed';
  END IF;
  SELECT discount_total,total INTO v_discount,v_total FROM finance_invoice WHERE id=invoice_id;
  IF v_discount<>200 OR v_total<>800 THEN RAISE EXCEPTION 'scholarship discount did not recalculate invoice totals'; END IF;
  SELECT applied_amount INTO v_amount FROM scholarship_award_reconciliation
   WHERE scholarship_award_reconciliation.award_id=v_award_id;
  IF v_amount<>200 THEN RAISE EXCEPTION 'scholarship reconciliation view mismatch'; END IF;
END;
$w211$;
