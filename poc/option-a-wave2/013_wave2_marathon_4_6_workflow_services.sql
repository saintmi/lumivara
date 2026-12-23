-- Wave 2 Marathons 4-6: executable workflow services and accounting handoff.
-- Apply after 009_wave2_vertical_marathon_1_3.sql. Disposable POC only.
SET search_path = wave2_option_a, public;

CREATE TABLE workflow_transition_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES division(id),
  aggregate_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  from_state text,
  to_state text NOT NULL,
  actor_id uuid,
  idempotency_key text NOT NULL UNIQUE,
  payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_workflow_transition_aggregate
  ON workflow_transition_event(division_id, aggregate_type, aggregate_id, occurred_at);

ALTER TABLE workflow_transition_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE workflow_transition_event FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_workflow_transition ON workflow_transition_event
  USING (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE','READ_ONLY']::text[], false))
  WITH CHECK (can_access_division(division_id, ARRAY['OPERATIONS','FINANCE']::text[], true));

CREATE OR REPLACE FUNCTION reject_workflow_event_mutation()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
BEGIN
  RAISE EXCEPTION 'workflow transition history is append-only' USING ERRCODE='55000';
END;
$fn$;
CREATE TRIGGER trg_workflow_transition_immutable
  BEFORE UPDATE OR DELETE ON workflow_transition_event
  FOR EACH ROW EXECUTE FUNCTION reject_workflow_event_mutation();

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
    (OLD.status='PART_PAID' AND NEW.status IN ('PAID','VOID'))
  ) THEN
    RAISE EXCEPTION 'invalid invoice status transition: % -> %',OLD.status,NEW.status USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$fn$;
CREATE TRIGGER trg_invoice_issue_immutable
  BEFORE UPDATE ON finance_invoice
  FOR EACH ROW EXECUTE FUNCTION protect_issued_invoice();

CREATE OR REPLACE FUNCTION protect_invoice_lines_while_draft()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE v_status text;
BEGIN
  SELECT status INTO v_status FROM finance_invoice
   WHERE id = CASE WHEN TG_OP='DELETE' THEN OLD.invoice_id ELSE NEW.invoice_id END
     AND division_id = CASE WHEN TG_OP='DELETE' THEN OLD.division_id ELSE NEW.division_id END
   FOR UPDATE;
  IF v_status IS DISTINCT FROM 'DRAFT' THEN
    RAISE EXCEPTION 'invoice lines can only change while invoice is DRAFT' USING ERRCODE='55000';
  END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
END;
$fn$;
CREATE TRIGGER trg_invoice_line_draft_only
  BEFORE INSERT OR UPDATE OR DELETE ON finance_invoice_line
  FOR EACH ROW EXECUTE FUNCTION protect_invoice_lines_while_draft();

CREATE OR REPLACE FUNCTION issue_finance_invoice(p_invoice uuid, p_division uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE v_invoice finance_invoice%ROWTYPE; v_lines numeric(18,2); v_company uuid; v_actor uuid;
BEGIN
  v_actor := NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division, ARRAY['FINANCE']::text[], true) THEN
    RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_invoice FROM finance_invoice
   WHERE id=p_invoice AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_invoice.status <> 'DRAFT' THEN
    RAISE EXCEPTION 'invoice missing or not DRAFT' USING ERRCODE='23514';
  END IF;
  SELECT COALESCE(sum(line_total),0) INTO v_lines FROM finance_invoice_line
   WHERE invoice_id=p_invoice AND division_id=p_division;
  IF v_lines <> v_invoice.subtotal THEN
    RAISE EXCEPTION 'invoice line sum % does not match subtotal %',v_lines,v_invoice.subtotal USING ERRCODE='23514';
  END IF;
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  UPDATE finance_invoice SET status='ISSUED' WHERE id=p_invoice AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'FINANCE_INVOICE',p_invoice,'DRAFT','ISSUED',v_actor,
      'invoice-issued:'||p_invoice::text,jsonb_build_object('invoice_no',v_invoice.invoice_no,'total',v_invoice.total));
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
    VALUES(v_company,p_division,'FINANCE_INVOICE',p_invoice,'INVOICE_ISSUED',
      'invoice-issued:'||p_invoice::text,
      jsonb_build_object('invoice_id',p_invoice,'invoice_no',v_invoice.invoice_no,'total',v_invoice.total,'currency','IDR'),
      md5(jsonb_build_object('invoice_id',p_invoice,'invoice_no',v_invoice.invoice_no,'total',v_invoice.total,'currency','IDR')::text),
      'PENDING');
  RETURN p_invoice;
END;
$fn$;

CREATE OR REPLACE FUNCTION record_qc_disposition(
  p_lot uuid, p_division uuid, p_result text, p_disposition text, p_evidence jsonb DEFAULT '{}'::jsonb
) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE v_product uuid; v_case uuid := gen_random_uuid(); v_actor uuid; v_company uuid;
BEGIN
  v_actor := NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division, ARRAY['OPERATIONS']::text[], true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  IF p_result NOT IN ('PASS','FAIL') OR p_disposition NOT IN ('RELEASE','REJECT','REWORK','RETURN_TO_SUPPLIER')
     OR (p_result='PASS' AND p_disposition NOT IN ('RELEASE','REWORK'))
     OR (p_result='FAIL' AND p_disposition='RELEASE') THEN
    RAISE EXCEPTION 'invalid QC result/disposition combination' USING ERRCODE='23514';
  END IF;
  SELECT product_id INTO v_product FROM inventory_lot
   WHERE id=p_lot AND division_id=p_division AND status='QUARANTINE' FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'lot missing or not in quarantine' USING ERRCODE='23514'; END IF;
  INSERT INTO qc_case(id,division_id,lot_id,result,disposition,inspected_at,evidence)
    VALUES(v_case,p_division,p_lot,p_result,p_disposition,now(),COALESCE(p_evidence,'{}'::jsonb));
  UPDATE inventory_lot SET status=CASE WHEN p_disposition='RELEASE' THEN 'RELEASED'
    WHEN p_disposition='RETURN_TO_SUPPLIER' THEN 'BLOCKED' ELSE 'QUARANTINE' END
   WHERE id=p_lot AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'INVENTORY_LOT',p_lot,'QUARANTINE',
      CASE WHEN p_disposition='RELEASE' THEN 'RELEASED' WHEN p_disposition='RETURN_TO_SUPPLIER' THEN 'BLOCKED' ELSE 'QUARANTINE' END,
      v_actor,'qc-disposition:'||v_case::text,jsonb_build_object('qc_case_id',v_case,'result',p_result,'disposition',p_disposition));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
    VALUES(v_company,p_division,'INVENTORY_LOT',p_lot,'QC_DISPOSITION','qc-disposition:'||v_case::text,
      jsonb_build_object('lot_id',p_lot,'qc_case_id',v_case,'result',p_result,'disposition',p_disposition),
      md5(jsonb_build_object('lot_id',p_lot,'qc_case_id',v_case,'result',p_result,'disposition',p_disposition)::text),'PENDING');
  RETURN v_case;
END;
$fn$;

CREATE OR REPLACE FUNCTION claim_accounting_outbox(p_division uuid, p_limit integer DEFAULT 25)
RETURNS SETOF accounting_outbox LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
BEGIN
  IF p_limit < 1 OR p_limit > 100 THEN RAISE EXCEPTION 'claim limit must be 1..100' USING ERRCODE='22023'; END IF;
  IF NOT can_access_division(p_division, ARRAY['FINANCE','OPERATIONS']::text[], true) THEN
    RAISE EXCEPTION 'division accounting access not authorized' USING ERRCODE='42501';
  END IF;
  RETURN QUERY
  WITH picked AS (
    SELECT id FROM accounting_outbox
     WHERE division_id=p_division AND status IN ('PENDING','FAILED','REPLAY')
       AND (next_attempt_at IS NULL OR next_attempt_at <= now())
     ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT p_limit
  )
  UPDATE accounting_outbox o
     SET status='SENT',attempt_count=o.attempt_count+1,sent_at=now(),updated_at=now(),last_error=NULL
    FROM picked WHERE o.id=picked.id RETURNING o.*;
END;
$fn$;

CREATE OR REPLACE FUNCTION acknowledge_accounting_outbox(p_event uuid,p_division uuid,p_receiver_ref text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, wave2_option_a
AS $fn$
DECLARE v_rows integer;
BEGIN
  IF NOT can_access_division(p_division, ARRAY['FINANCE','OPERATIONS']::text[], true) THEN
    RAISE EXCEPTION 'division accounting access not authorized' USING ERRCODE='42501';
  END IF;
  UPDATE accounting_outbox SET status='ACKNOWLEDGED',acknowledged_at=now(),receiver_ref=p_receiver_ref,updated_at=now()
   WHERE id=p_event AND division_id=p_division AND status='SENT';
  GET DIAGNOSTICS v_rows=ROW_COUNT;
  RETURN v_rows=1;
END;
$fn$;

GRANT EXECUTE ON FUNCTION issue_finance_invoice(uuid,uuid) TO wave2_app_test;
GRANT EXECUTE ON FUNCTION record_qc_disposition(uuid,uuid,text,text,jsonb) TO wave2_app_test;
GRANT EXECUTE ON FUNCTION claim_accounting_outbox(uuid,integer) TO wave2_app_test;
GRANT EXECUTE ON FUNCTION acknowledge_accounting_outbox(uuid,uuid,text) TO wave2_app_test;
