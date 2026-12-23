-- Acceptance for Wave 2 Marathons 4-6 workflow service layer.
SET search_path = wave2_option_a, public;
DO $w246$
DECLARE
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  alkes uuid := '21000000-0000-0000-0000-000000000001';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  actor_a uuid := '41000000-0000-0000-0000-000000000001';
  invoice_id uuid := 'c2000000-0000-0000-0000-000000000001';
  qc_lot uuid := '82000000-0000-0000-0000-000000000001';
  qc_id uuid;
  outbox_id uuid;
  v_count integer;
  v_status text;
BEGIN
  PERFORM set_config('app.actor_id',actor_c::text,true);
  INSERT INTO finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total)
    VALUES(invoice_id,cadas,'INV-W246','91000000-0000-0000-0000-000000000001',CURRENT_DATE,CURRENT_DATE+7,'DRAFT',1000,0,0,1000);
  INSERT INTO finance_invoice_line(division_id,invoice_id,description,quantity,unit_price,line_total)
    VALUES(cadas,invoice_id,'Monthly tuition',1,1000,1000);
  PERFORM issue_finance_invoice(invoice_id,cadas);
  SELECT status INTO v_status FROM finance_invoice WHERE id=invoice_id;
  IF v_status <> 'ISSUED' THEN RAISE EXCEPTION 'invoice issue service did not issue invoice'; END IF;
  SELECT count(*) INTO v_count FROM accounting_outbox WHERE source_id=invoice_id AND event_type='INVOICE_ISSUED';
  IF v_count <> 1 THEN RAISE EXCEPTION 'invoice outbox event missing'; END IF;
  BEGIN
    UPDATE finance_invoice SET total=999 WHERE id=invoice_id;
    RAISE EXCEPTION 'issued invoice total mutation was accepted';
  EXCEPTION WHEN SQLSTATE '55000' THEN NULL;
  END;
  BEGIN
    INSERT INTO finance_invoice_line(division_id,invoice_id,description,quantity,unit_price,line_total)
      VALUES(cadas,invoice_id,'late line',1,1,1);
    RAISE EXCEPTION 'issued invoice line insertion was accepted';
  EXCEPTION WHEN SQLSTATE '55000' THEN NULL;
  END;
  SELECT id INTO outbox_id FROM claim_accounting_outbox(cadas,10) WHERE source_id=invoice_id LIMIT 1;
  IF outbox_id IS NULL THEN RAISE EXCEPTION 'outbox claim did not return invoice event'; END IF;
  IF NOT acknowledge_accounting_outbox(outbox_id,cadas,'ODOO-TEST-ACK-1') THEN
    RAISE EXCEPTION 'outbox acknowledgement failed';
  END IF;
  SELECT status INTO v_status FROM accounting_outbox WHERE id=outbox_id;
  IF v_status <> 'ACKNOWLEDGED' THEN RAISE EXCEPTION 'outbox ack status mismatch'; END IF;

  PERFORM set_config('app.actor_id',actor_a::text,true);
  INSERT INTO inventory_lot(id,division_id,product_id,supplier_id,lot_code,expires_on,status,received_qty,available_qty)
    VALUES(qc_lot,alkes,'61000000-0000-0000-0000-000000000001','51000000-0000-0000-0000-000000000001','LOT-QC-W246',CURRENT_DATE+200,'QUARANTINE',5,0);
  qc_id := record_qc_disposition(qc_lot,alkes,'PASS','RELEASE',jsonb_build_object('checklist','PASS'));
  SELECT status INTO v_status FROM inventory_lot WHERE id=qc_lot;
  IF v_status <> 'RELEASED' THEN RAISE EXCEPTION 'QC release did not release lot'; END IF;
  SELECT count(*) INTO v_count FROM qc_case WHERE id=qc_id AND result='PASS' AND disposition='RELEASE';
  IF v_count <> 1 THEN RAISE EXCEPTION 'QC case evidence missing'; END IF;
  SELECT count(*) INTO v_count FROM accounting_outbox WHERE source_id=qc_id AND source_type='QC_CASE' AND event_type='QC_DISPOSITION';
  IF v_count <> 1 THEN RAISE EXCEPTION 'QC outbox event missing'; END IF;
  BEGIN
    UPDATE workflow_transition_event SET to_state='TAMPERED' WHERE aggregate_id=qc_id AND aggregate_type='QC_CASE';
    RAISE EXCEPTION 'workflow event mutation was accepted';
  EXCEPTION WHEN SQLSTATE '55000' THEN NULL;
  END;
  BEGIN
    PERFORM record_qc_disposition(qc_lot,alkes,'FAIL','RELEASE','{}'::jsonb);
    RAISE EXCEPTION 'invalid QC disposition was accepted';
  EXCEPTION WHEN SQLSTATE '23514' THEN NULL;
  END;
END;
$w246$;
