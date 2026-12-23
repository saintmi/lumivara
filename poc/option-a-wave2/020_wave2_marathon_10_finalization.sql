-- Wave 2 Marathon 10: final financial handoff and idempotent reversal hardening.
-- Disposable POC only. Apply after 017; do not apply to production without review.

CREATE OR REPLACE FUNCTION wave2_option_a.reverse_payment_allocation(
  p_allocation uuid,p_division uuid,p_amount numeric,p_reason text,p_idempotency_key text
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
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
  v_existing payment_allocation_reversal%ROWTYPE;
  v_actor uuid;
  v_company uuid;
  v_new_status text;
  v_payload jsonb;
BEGIN
  v_actor := NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF p_idempotency_key IS NULL OR length(btrim(p_idempotency_key)) < 8
     OR p_reason IS NULL OR length(btrim(p_reason)) = 0
     OR p_amount IS NULL OR p_amount <= 0 THEN
    RAISE EXCEPTION 'reversal amount, reason and idempotency key are required' USING ERRCODE='22023';
  END IF;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN
    RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501';
  END IF;
  -- Serialize duplicate keys even if callers race on different allocation rows.
  PERFORM pg_advisory_xact_lock(hashtextextended(p_idempotency_key,0));

  SELECT * INTO v_existing FROM payment_allocation_reversal
   WHERE idempotency_key=p_idempotency_key;
  IF FOUND THEN
    IF v_existing.division_id<>p_division OR v_existing.allocation_id<>p_allocation
       OR v_existing.amount<>p_amount OR v_existing.reason<>p_reason THEN
      RAISE EXCEPTION 'reversal idempotency key reused with different payload' USING ERRCODE='23505';
    END IF;
    RETURN v_existing.id;
  END IF;

  SELECT * INTO v_alloc FROM payment_allocation
   WHERE id=p_allocation AND division_id=p_division;
  IF NOT FOUND THEN RAISE EXCEPTION 'allocation not found' USING ERRCODE='23503'; END IF;

  -- Lock shared receipt and invoice rows so independent reversal sessions serialize.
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
  IF v_reversed+p_amount>v_alloc.amount THEN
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
  v_new_status := CASE
    WHEN v_remaining=0 THEN 'PAID'
    WHEN v_net_allocated=0 THEN 'ISSUED'
    ELSE 'PART_PAID' END;
  UPDATE finance_invoice SET status=v_new_status
   WHERE id=v_alloc.invoice_id AND division_id=p_division;

  INSERT INTO workflow_transition_event(
    division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload
  ) VALUES(p_division,'PAYMENT_ALLOCATION',p_allocation,v_invoice_status,
    v_new_status,v_actor,'payment-allocation-reversed:'||p_idempotency_key,
    jsonb_build_object('reversal_id',v_id,'amount',p_amount,'reason',p_reason));

  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  v_payload := jsonb_build_object(
    'reversal_id',v_id,'allocation_id',p_allocation,'invoice_id',v_alloc.invoice_id,
    'receipt_id',v_alloc.receipt_id,'division_id',p_division,'amount',p_amount,
    'currency','IDR','reason',p_reason,'invoice_status',v_new_status
  );
  INSERT INTO accounting_outbox(
    company_id,division_id,source_type,source_id,event_type,idempotency_key,
    payload,payload_hash,status
  ) VALUES(
    v_company,p_division,'PAYMENT_ALLOCATION_REVERSAL',v_id,'PAYMENT_ALLOCATION_REVERSED',
    'payment-reversal:'||p_idempotency_key,v_payload,md5(v_payload::text),'PENDING'
  );
  RETURN v_id;
END;
$fn$;

-- This migration deliberately does not mutate any production rows or apply to
-- the Neon default branch. It only replaces the POC function definition.
