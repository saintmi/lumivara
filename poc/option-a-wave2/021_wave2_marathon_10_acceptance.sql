-- Wave 2 Marathon 10 finalization acceptance; run as wave2_app_test after 020.
SET search_path = wave2_option_a, public;
DO $w210$
DECLARE
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  invoice_id uuid := 'c9000000-0000-0000-0000-000000000013';
  receipt_id uuid := 'd9000000-0000-0000-0000-000000000013';
  v_allocation_id uuid;
  reversal_a uuid;
  reversal_a_repeat uuid;
  reversal_b uuid;
  invoice_status text;
  event_id uuid;
  retry_at timestamptz;
  event_status text;
  attempts integer;
  event_count integer;
BEGIN
  PERFORM set_config('app.actor_id',actor_c::text,true);

  INSERT INTO finance_invoice(
    id,division_id,invoice_no,student_id,issued_on,due_on,status,
    subtotal,discount_total,tax_total,total
  ) VALUES(
    invoice_id,cadas,'INV-W210-REVERSAL-2-2', '91000000-0000-0000-0000-000000000001',
    CURRENT_DATE,CURRENT_DATE+7,'ISSUED',100,0,0,100
  );
  INSERT INTO payment_receipt(
    id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key
  ) VALUES(
    receipt_id,cadas,'RCPT-W210-REVERSAL-2-2','W210-PAYER',100,now(),'CONFIRMED','receipt-w210-reversal-0002'
  );
  INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
  VALUES(cadas,receipt_id,invoice_id,100)
  RETURNING id INTO v_allocation_id;
  UPDATE finance_invoice SET status='PAID' WHERE id=invoice_id AND division_id=cadas;

  reversal_a:=reverse_payment_allocation(v_allocation_id,cadas,40,'partial reversal test','reversal-w210-a-0002');
  reversal_a_repeat:=reverse_payment_allocation(v_allocation_id,cadas,40,'partial reversal test','reversal-w210-a-0002');
  IF reversal_a_repeat<>reversal_a THEN RAISE EXCEPTION 'same reversal idempotency key did not return same id'; END IF;
  SELECT status INTO invoice_status FROM finance_invoice WHERE id=invoice_id;
  IF invoice_status<>'PART_PAID' THEN RAISE EXCEPTION 'PAID invoice did not return to PART_PAID after partial reversal'; END IF;

  reversal_b:=reverse_payment_allocation(v_allocation_id,cadas,60,'final reversal test','reversal-w210-b-0002');
  SELECT status INTO invoice_status FROM finance_invoice WHERE id=invoice_id;
  IF invoice_status<>'ISSUED' THEN RAISE EXCEPTION 'fully reversed invoice did not return to ISSUED'; END IF;
  SELECT count(*) INTO event_count FROM payment_allocation_reversal WHERE payment_allocation_reversal.allocation_id=v_allocation_id;
  IF event_count<>2 THEN RAISE EXCEPTION 'expected exactly two reversal rows, got %',event_count; END IF;
  SELECT count(*) INTO event_count FROM accounting_outbox
   WHERE source_type='PAYMENT_ALLOCATION_REVERSAL' AND source_id IN (reversal_a,reversal_b)
     AND event_type='PAYMENT_ALLOCATION_REVERSED';
  IF event_count<>2 THEN RAISE EXCEPTION 'each reversal must emit one accounting outbox event'; END IF;

  -- Outbox failure must schedule a retry; a due retry is claimable and ackable.
  INSERT INTO accounting_outbox(
    company_id,division_id,source_type,source_id,event_type,idempotency_key,
    payload,payload_hash,status
  ) VALUES(
    '11000000-0000-0000-0000-000000000001',cadas,'MARATHON_10_RETRY',
    'a9000000-0000-0000-0000-000000000013','M10_RETRY_TEST','m10-outbox-retry-0002',
    '{"retry": true}'::jsonb,md5('{"retry": true}'::jsonb::text),'PENDING'
  ) RETURNING id INTO event_id;
  PERFORM id FROM claim_accounting_outbox(cadas,100) WHERE id=event_id;
  retry_at:=fail_accounting_outbox(event_id,cadas,'simulated receiver timeout');
  IF retry_at<=now() THEN RAISE EXCEPTION 'failed outbox event was not scheduled for future retry'; END IF;
  UPDATE accounting_outbox SET next_attempt_at=now()
   WHERE id=event_id AND division_id=cadas AND status='FAILED';
  PERFORM id FROM claim_accounting_outbox(cadas,100) WHERE id=event_id;
  SELECT status,attempt_count INTO event_status,attempts
   FROM accounting_outbox WHERE id=event_id AND division_id=cadas;
  IF event_status<>'SENT' OR attempts<>2 THEN RAISE EXCEPTION 'outbox retry did not increment attempts and return to SENT'; END IF;
  IF NOT acknowledge_accounting_outbox(event_id,cadas,'ODOO-POC-READBACK-REF') THEN
    RAISE EXCEPTION 'outbox acknowledgement failed after read-back reference';
  END IF;
  SELECT status INTO event_status FROM accounting_outbox WHERE id=event_id;
  IF event_status<>'ACKNOWLEDGED' THEN RAISE EXCEPTION 'outbox event not acknowledged'; END IF;
END;
$w210$;
