-- Wave 2 Marathon 7 acceptance; run after 014 under wave2_app_test.
SET search_path = wave2_option_a, public;
DO $w27$
DECLARE
  alkes uuid := '21000000-0000-0000-0000-000000000001';
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  actor_a uuid := '41000000-0000-0000-0000-000000000001';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  product_a uuid := '61000000-0000-0000-0000-000000000001';
  warehouse_a uuid := '71000000-0000-0000-0000-000000000001';
  supplier_a uuid := '51000000-0000-0000-0000-000000000001';
  grn_a uuid := 'f3000000-0000-0000-0000-000000000001';
  lot_new uuid := '82000000-0000-0000-0000-000000000007';
  line_new uuid := 'f4000000-0000-0000-0000-000000000007';
  receipt_new uuid := 'd1000000-0000-0000-0000-000000000007';
  allocation_new uuid;
  reversal_new uuid;
  outbox_new uuid;
  company_a uuid;
  invoice_c uuid := 'c1000000-0000-0000-0000-000000000001';
  invoice_c2 uuid := 'c3000000-0000-0000-0000-000000000007';
  allocation_2 uuid;
  v_qty numeric(18,4);
  v_status text;
  v_next timestamptz;
BEGIN
  PERFORM set_config('app.actor_id',actor_a::text,true);
  INSERT INTO inventory_lot(id,division_id,product_id,supplier_id,lot_code,expires_on,status,received_qty,available_qty)
    VALUES(lot_new,alkes,product_a,supplier_a,'LOT-W27',CURRENT_DATE+300,'RELEASED',2,0);
  INSERT INTO goods_receipt_line(id,division_id,goods_receipt_id,purchase_order_line_id,product_id,lot_id,
    received_qty,accepted_qty,unit_cost,warehouse_id)
    VALUES(line_new,alkes,grn_a,'f2000000-0000-0000-0000-000000000001',product_a,lot_new,2,2,100,warehouse_a);
  PERFORM post_goods_receipt(grn_a,alkes);
  SELECT on_hand_qty INTO v_qty FROM warehouse_balance
   WHERE division_id=alkes AND warehouse_id=warehouse_a AND product_id=product_a AND lot_id=lot_new;
  IF v_qty<>2 THEN RAISE EXCEPTION 'posted GRN did not update warehouse balance'; END IF;
  IF NOT EXISTS(SELECT 1 FROM stock_ledger WHERE source_id=line_new AND event_type='RECEIPT' AND quantity_delta=2) THEN
    RAISE EXCEPTION 'stock ledger receipt event missing';
  END IF;
  BEGIN
    UPDATE stock_ledger SET quantity_delta=99 WHERE source_id=line_new;
    RAISE EXCEPTION 'stock ledger mutation was accepted';
  EXCEPTION WHEN SQLSTATE '55000' THEN NULL;
  END;
  SELECT id INTO outbox_new FROM claim_accounting_outbox(alkes,20)
   WHERE source_id=grn_a AND event_type='STOCK_RECEIPT_POSTED' LIMIT 1;
  IF outbox_new IS NULL THEN RAISE EXCEPTION 'stock receipt outbox event was not claimable'; END IF;
  v_next:=fail_accounting_outbox(outbox_new,alkes,'simulated Odoo sandbox timeout');
  IF v_next<=now() OR NOT EXISTS(
    SELECT 1 FROM accounting_outbox WHERE id=outbox_new AND status='FAILED' AND next_attempt_at>now()
  ) THEN RAISE EXCEPTION 'outbox retry backoff was not scheduled'; END IF;

  PERFORM set_config('app.actor_id',actor_c::text,true);
  INSERT INTO payment_receipt(id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key)
    VALUES(receipt_new,cadas,'RCPT-W27','TEST-PAYER',400,now(),'CONFIRMED','receipt-w27-001');
  INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
    VALUES(cadas,receipt_new,invoice_c,300) RETURNING id INTO allocation_new;
  reversal_new:=reverse_payment_allocation(allocation_new,cadas,100,'Test partial reversal','reverse-w27-001');
  IF NOT EXISTS(SELECT 1 FROM payment_allocation_reversal WHERE id=reversal_new AND amount=100) THEN
    RAISE EXCEPTION 'payment reversal event missing';
  END IF;
  SELECT status INTO v_status FROM finance_invoice WHERE id=invoice_c AND division_id=cadas;
  IF v_status<>'PART_PAID' THEN RAISE EXCEPTION 'invoice status not recalculated after partial reversal'; END IF;
  INSERT INTO finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total)
    VALUES(invoice_c2,cadas,'INV-W27-SECOND','91000000-0000-0000-0000-000000000001',CURRENT_DATE,CURRENT_DATE+7,'ISSUED',500,0,0,500);
  INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
    VALUES(cadas,receipt_new,invoice_c2,150) RETURNING id INTO allocation_2;
  IF allocation_2 IS NULL THEN RAISE EXCEPTION 'reversed receipt capacity could not be reallocated'; END IF;
  BEGIN
    PERFORM reverse_payment_allocation(allocation_new,cadas,250,'Over reversal','reverse-w27-over');
    RAISE EXCEPTION 'over-reversal was accepted';
  EXCEPTION WHEN SQLSTATE '23514' THEN NULL;
  END;
END;
$w27$;
