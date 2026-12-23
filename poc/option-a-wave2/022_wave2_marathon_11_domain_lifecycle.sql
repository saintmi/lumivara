-- Wave 2 Marathon 11: supplier return/recall, CADAS finance lifecycle and dispatch safety.
-- Disposable POC only; never apply to production without migration review.
SET search_path = wave2_option_a, public;

-- Preserve original lot provenance while holding returned goods in a distinct quarantine lot.
ALTER TABLE wave2_option_a.return_line
  ADD COLUMN quarantine_lot_id uuid,
  ADD COLUMN warehouse_id uuid,
  ADD COLUMN idempotency_key text UNIQUE;
ALTER TABLE wave2_option_a.return_line
  ADD CONSTRAINT fk_return_line_quarantine_lot
    FOREIGN KEY (quarantine_lot_id,division_id) REFERENCES wave2_option_a.inventory_lot(id,division_id),
  ADD CONSTRAINT fk_return_line_warehouse
    FOREIGN KEY (warehouse_id,division_id) REFERENCES wave2_option_a.warehouse(id,division_id);

CREATE OR REPLACE FUNCTION wave2_option_a.record_qc_disposition(
  p_lot uuid,p_division uuid,p_result text,p_disposition text,p_evidence jsonb DEFAULT '{}'::jsonb
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_product uuid; v_case uuid:=gen_random_uuid(); v_actor uuid; v_company uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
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
    VALUES(p_division,'QC_CASE',v_case,'QUARANTINE',
      CASE WHEN p_disposition='RELEASE' THEN 'RELEASED' WHEN p_disposition='RETURN_TO_SUPPLIER' THEN 'BLOCKED' ELSE 'QUARANTINE' END,
      v_actor,'qc-disposition:'||v_case::text,jsonb_build_object('lot_id',p_lot,'result',p_result,'disposition',p_disposition));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  -- One outbox event per inspection, not per lot: multiple rework/retest cycles are valid.
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
    VALUES(v_company,p_division,'QC_CASE',v_case,'QC_DISPOSITION','qc-disposition:'||v_case::text,
      jsonb_build_object('lot_id',p_lot,'qc_case_id',v_case,'result',p_result,'disposition',p_disposition),
      md5(jsonb_build_object('lot_id',p_lot,'qc_case_id',v_case,'result',p_result,'disposition',p_disposition)::text),'PENDING');
  RETURN v_case;
END;
$fn$;

-- Delivery cannot be picked/dispatched if a lot has subsequently been recalled, blocked or quarantined.
CREATE OR REPLACE FUNCTION wave2_option_a.guard_delivery_lot_release()
RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog,wave2_option_a
AS $fn$
BEGIN
  IF NEW.status IN ('PICKED','DISPATCHED') AND NEW.status IS DISTINCT FROM OLD.status THEN
    IF EXISTS (
      SELECT 1 FROM delivery_line dl
      LEFT JOIN inventory_lot il ON il.id=dl.lot_id AND il.division_id=dl.division_id
      WHERE dl.delivery_id=NEW.id AND dl.division_id=NEW.division_id
        AND ((dl.lot_id IS NOT NULL AND il.status IS DISTINCT FROM 'RELEASED')
          OR (dl.lot_id IS NULL AND dl.serial_id IS NULL))
    ) THEN
      RAISE EXCEPTION 'delivery contains a non-released, recalled or untraceable lot/serial' USING ERRCODE='23514';
    END IF;
  END IF;
  RETURN NEW;
END;
$fn$;
DROP TRIGGER IF EXISTS trg_delivery_lot_release_guard ON wave2_option_a.delivery;
CREATE TRIGGER trg_delivery_lot_release_guard
  BEFORE UPDATE OF status ON wave2_option_a.delivery
  FOR EACH ROW EXECUTE FUNCTION wave2_option_a.guard_delivery_lot_release();

CREATE OR REPLACE FUNCTION wave2_option_a.open_recall_case(
  p_division uuid,p_recall_code text,p_reason text,p_lots uuid[]
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_id uuid; v_lot uuid; v_actor uuid; v_company uuid; v_existing recall_case%ROWTYPE;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  IF p_recall_code IS NULL OR length(btrim(p_recall_code))<3 OR p_reason IS NULL
     OR length(btrim(p_reason))=0 OR COALESCE(cardinality(p_lots),0)=0 THEN
    RAISE EXCEPTION 'recall code, reason and affected lots are required' USING ERRCODE='22023';
  END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended(p_division::text||':'||p_recall_code,0));
  SELECT * INTO v_existing FROM recall_case WHERE division_id=p_division AND recall_code=p_recall_code;
  IF FOUND THEN
    IF v_existing.reason<>p_reason OR
       (SELECT array_agg(rl.lot_id ORDER BY rl.lot_id) FROM recall_lot rl WHERE rl.recall_id=v_existing.id) IS DISTINCT FROM
       (SELECT array_agg(DISTINCT u.lot_id ORDER BY u.lot_id) FROM unnest(p_lots) AS u(lot_id)) THEN
      RAISE EXCEPTION 'recall code reused with different reason or affected lots' USING ERRCODE='23505';
    END IF;
    RETURN v_existing.id;
  END IF;
  IF cardinality(p_lots)<>(SELECT count(DISTINCT u.lot_id) FROM unnest(p_lots) AS u(lot_id)) THEN
    RAISE EXCEPTION 'recall lot list contains duplicates' USING ERRCODE='22023';
  END IF;
  v_id:=gen_random_uuid();
  INSERT INTO recall_case(id,division_id,recall_code,reason,status)
    VALUES(v_id,p_division,p_recall_code,p_reason,'ACTION_REQUIRED');
  FOREACH v_lot IN ARRAY p_lots LOOP
    PERFORM 1 FROM inventory_lot WHERE id=v_lot AND division_id=p_division FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'recall lot not found in requested division: %',v_lot USING ERRCODE='23503'; END IF;
    INSERT INTO recall_lot(division_id,recall_id,lot_id) VALUES(p_division,v_id,v_lot);
    UPDATE inventory_lot SET status='RECALLED' WHERE id=v_lot AND division_id=p_division;
  END LOOP;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'RECALL_CASE',v_id,NULL,'ACTION_REQUIRED',v_actor,
      'recall-opened:'||v_id::text,jsonb_build_object('recall_code',p_recall_code,'lots',p_lots));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
    VALUES(v_company,p_division,'RECALL_CASE',v_id,'INVENTORY_RECALL_OPENED','recall-opened:'||v_id::text,
      jsonb_build_object('recall_id',v_id,'recall_code',p_recall_code,'lots',p_lots),
      md5(jsonb_build_object('recall_id',v_id,'recall_code',p_recall_code,'lots',p_lots)::text),'PENDING');
  RETURN v_id;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.open_return_case(
  p_division uuid,p_return_no text,p_type text,p_source uuid,p_reason text,p_idempotency_key text
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_id uuid; v_actor uuid; v_existing return_case%ROWTYPE;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  IF p_type NOT IN ('CUSTOMER','SUPPLIER') OR p_return_no IS NULL OR length(btrim(p_return_no))<3
     OR p_reason IS NULL OR length(btrim(p_reason))=0
     OR p_idempotency_key IS NULL OR length(btrim(p_idempotency_key))<8 THEN
    RAISE EXCEPTION 'valid return type, reason and idempotency key are required' USING ERRCODE='22023';
  END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended(p_idempotency_key,0));
  SELECT * INTO v_existing FROM return_case WHERE idempotency_key=p_idempotency_key;
  IF FOUND THEN
    IF v_existing.division_id<>p_division OR v_existing.return_type<>p_type OR
       COALESCE(v_existing.delivery_id,v_existing.goods_receipt_id)<>p_source OR v_existing.reason<>p_reason THEN
      RAISE EXCEPTION 'return idempotency key reused with different payload' USING ERRCODE='23505';
    END IF;
    RETURN v_existing.id;
  END IF;
  IF p_type='CUSTOMER' THEN
    PERFORM 1 FROM delivery WHERE id=p_source AND division_id=p_division AND status IN ('DISPATCHED','DELIVERED') FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'customer return requires a dispatched/delivered source delivery' USING ERRCODE='23514'; END IF;
  ELSE
    PERFORM 1 FROM goods_receipt WHERE id=p_source AND division_id=p_division AND status='ACCEPTED' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'supplier return requires an accepted source receipt' USING ERRCODE='23514'; END IF;
  END IF;
  v_id:=gen_random_uuid();
  INSERT INTO return_case(id,division_id,delivery_id,goods_receipt_id,return_no,return_type,status,reason,idempotency_key)
  VALUES(v_id,p_division,CASE WHEN p_type='CUSTOMER' THEN p_source END,
    CASE WHEN p_type='SUPPLIER' THEN p_source END,p_return_no,p_type,'OPEN',p_reason,p_idempotency_key);
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'RETURN_CASE',v_id,NULL,'OPEN',v_actor,'return-opened:'||v_id::text,
      jsonb_build_object('return_no',p_return_no,'return_type',p_type,'source_id',p_source));
  RETURN v_id;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.receive_customer_return_line(
  p_return uuid,p_division uuid,p_product uuid,p_original_lot uuid,p_qty numeric,p_warehouse uuid,p_idempotency_key text
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE
  v_return return_case%ROWTYPE; v_delivery_line delivery_line%ROWTYPE;
  v_original inventory_lot%ROWTYPE; v_line uuid:=gen_random_uuid(); v_lot uuid:=gen_random_uuid();
  v_returned numeric(18,4); v_actor uuid; v_existing return_line%ROWTYPE;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  IF p_qty IS NULL OR p_qty<=0 OR p_idempotency_key IS NULL OR length(btrim(p_idempotency_key))<8 THEN RAISE EXCEPTION 'return quantity and idempotency key are required' USING ERRCODE='22023'; END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended(p_idempotency_key,0));
  SELECT * INTO v_existing FROM return_line WHERE idempotency_key=p_idempotency_key;
  IF FOUND THEN
    IF v_existing.return_id<>p_return OR v_existing.division_id<>p_division OR v_existing.product_id<>p_product
       OR v_existing.lot_id IS DISTINCT FROM p_original_lot OR v_existing.quantity<>p_qty OR v_existing.warehouse_id<>p_warehouse THEN
      RAISE EXCEPTION 'return line idempotency key reused with different payload' USING ERRCODE='23505';
    END IF;
    RETURN v_existing.id;
  END IF;
  SELECT * INTO v_return FROM return_case WHERE id=p_return AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_return.return_type<>'CUSTOMER' OR v_return.status NOT IN ('OPEN','RECEIVED_QUARANTINE','QC_PENDING') THEN
    RAISE EXCEPTION 'customer return is not open for receipt' USING ERRCODE='23514';
  END IF;
  PERFORM 1 FROM warehouse WHERE id=p_warehouse AND division_id=p_division AND role='RELEASED' FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'return quarantine warehouse must be released' USING ERRCODE='23514'; END IF;
  SELECT * INTO v_delivery_line FROM delivery_line
   WHERE delivery_id=v_return.delivery_id AND division_id=p_division
     AND product_id=p_product AND lot_id IS NOT DISTINCT FROM p_original_lot
   ORDER BY id LIMIT 1 FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'returned product/lot is not present on source delivery' USING ERRCODE='23514'; END IF;
  SELECT COALESCE(sum(rl.quantity),0) INTO v_returned
    FROM return_line rl JOIN return_case rc ON rc.id=rl.return_id AND rc.division_id=rl.division_id
   WHERE rc.delivery_id=v_return.delivery_id AND rl.product_id=p_product
     AND rl.lot_id IS NOT DISTINCT FROM p_original_lot;
  IF v_returned+p_qty>v_delivery_line.quantity THEN
    RAISE EXCEPTION 'cumulative customer return exceeds delivered quantity' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_original FROM inventory_lot WHERE id=p_original_lot AND division_id=p_division;
  INSERT INTO inventory_lot(id,division_id,product_id,supplier_id,lot_code,manufactured_on,expires_on,status,received_qty,available_qty)
  VALUES(v_lot,p_division,p_product,v_original.supplier_id,
    'RET-'||v_return.return_no||'-'||left(v_line::text,8),v_original.manufactured_on,v_original.expires_on,
    'QUARANTINE',p_qty,0);
  INSERT INTO return_line(id,division_id,return_id,product_id,lot_id,quantity,disposition,quarantine_lot_id,warehouse_id,idempotency_key)
  VALUES(v_line,p_division,p_return,p_product,p_original_lot,p_qty,'QUARANTINE',v_lot,p_warehouse,p_idempotency_key);
  -- Physical return is on-hand immediately, but remains unavailable while its new lot is quarantined.
  INSERT INTO warehouse_balance(division_id,warehouse_id,product_id,lot_id,on_hand_qty,reserved_qty)
  VALUES(p_division,p_warehouse,p_product,v_lot,p_qty,0)
  ON CONFLICT(division_id,warehouse_id,product_id,lot_id)
  DO UPDATE SET on_hand_qty=warehouse_balance.on_hand_qty+EXCLUDED.on_hand_qty,updated_at=now();
  INSERT INTO stock_ledger(division_id,warehouse_id,product_id,lot_id,source_type,source_id,event_type,
    quantity_delta,idempotency_key,payload_hash,actor_id,metadata)
  VALUES(p_division,p_warehouse,p_product,v_lot,'CUSTOMER_RETURN_LINE',v_line,'CUSTOMER_RETURN',p_qty,
    'customer-return-received:'||v_line::text,
    md5(jsonb_build_object('return_line_id',v_line,'quantity',p_qty)::text),v_actor,
    jsonb_build_object('return_id',p_return,'original_lot_id',p_original_lot,'quarantine_lot_id',v_lot));
  UPDATE return_case SET status='QC_PENDING' WHERE id=p_return AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'RETURN_LINE',v_line,'OPEN','QC_PENDING',v_actor,'customer-return-received:'||v_line::text,
      jsonb_build_object('return_id',p_return,'original_lot_id',p_original_lot,'quarantine_lot_id',v_lot,'quantity',p_qty));
  RETURN v_line;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.post_customer_return_restock(
  p_return_line uuid,p_division uuid
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE
  v_line return_line%ROWTYPE; v_lot inventory_lot%ROWTYPE; v_actor uuid; v_company uuid; v_return return_case%ROWTYPE;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_line FROM return_line WHERE id=p_return_line AND division_id=p_division FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'return line not found' USING ERRCODE='23503'; END IF;
  IF v_line.disposition='RESTOCK' THEN RETURN p_return_line; END IF;
  IF v_line.quarantine_lot_id IS NULL OR v_line.warehouse_id IS NULL THEN
    RAISE EXCEPTION 'customer return line has no quarantine lot or warehouse' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_return FROM return_case WHERE id=v_line.return_id AND division_id=p_division FOR UPDATE;
  SELECT * INTO v_lot FROM inventory_lot WHERE id=v_line.quarantine_lot_id AND division_id=p_division FOR UPDATE;
  IF v_lot.status<>'RELEASED' OR NOT EXISTS(
    SELECT 1 FROM qc_case WHERE lot_id=v_lot.id AND division_id=p_division
      AND result='PASS' AND disposition='RELEASE'
  ) THEN RAISE EXCEPTION 'customer return requires a passing QC release' USING ERRCODE='23514'; END IF;
  -- On-hand was booked on physical receipt; QC release only changes availability.
  UPDATE inventory_lot SET available_qty=available_qty+v_line.quantity
   WHERE id=v_lot.id AND division_id=p_division AND available_qty+v_line.quantity<=received_qty;
  IF NOT FOUND THEN RAISE EXCEPTION 'returned lot quantity exceeds received quantity' USING ERRCODE='23514'; END IF;
  UPDATE return_line SET disposition='RESTOCK' WHERE id=v_line.id AND division_id=p_division;
  IF NOT EXISTS(SELECT 1 FROM return_line WHERE return_id=v_line.return_id AND disposition IN ('QUARANTINE','REWORK')) THEN
    UPDATE return_case SET status='ACCEPTED' WHERE id=v_line.return_id AND division_id=p_division;
  END IF;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
    VALUES(p_division,'RETURN_LINE',v_line.id,'QUARANTINE','RESTOCK',v_actor,
      'customer-return-restocked:'||v_line.id::text,jsonb_build_object('quarantine_lot_id',v_lot.id,'quantity',v_line.quantity));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
    VALUES(v_company,p_division,'CUSTOMER_RETURN',v_line.id,'CUSTOMER_RETURN_RESTOCKED',
      'customer-return-restocked:'||v_line.id::text,
      jsonb_build_object('return_line_id',v_line.id,'quantity',v_line.quantity,'lot_id',v_lot.id),
      md5(jsonb_build_object('return_line_id',v_line.id,'quantity',v_line.quantity,'lot_id',v_lot.id)::text),'PENDING');
  RETURN p_return_line;
END;
$fn$;



CREATE OR REPLACE FUNCTION wave2_option_a.post_supplier_return_line(
  p_return uuid,p_division uuid,p_product uuid,p_lot uuid,p_qty numeric,p_warehouse uuid,p_idempotency_key text
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE
  v_return return_case%ROWTYPE; v_grn_line goods_receipt_line%ROWTYPE;
  v_balance warehouse_balance%ROWTYPE; v_inventory_lot inventory_lot%ROWTYPE;
  v_line uuid:=gen_random_uuid(); v_existing return_line%ROWTYPE;
  v_returned numeric(18,4); v_actor uuid; v_company uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['OPERATIONS']::text[],true) THEN
    RAISE EXCEPTION 'division operations not authorized' USING ERRCODE='42501';
  END IF;
  IF p_qty IS NULL OR p_qty<=0 OR p_idempotency_key IS NULL OR length(btrim(p_idempotency_key))<8 THEN
    RAISE EXCEPTION 'supplier return quantity and idempotency key are required' USING ERRCODE='22023';
  END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended(p_idempotency_key,0));
  SELECT * INTO v_existing FROM return_line WHERE idempotency_key=p_idempotency_key;
  IF FOUND THEN
    IF v_existing.return_id<>p_return OR v_existing.division_id<>p_division OR v_existing.product_id<>p_product
       OR v_existing.lot_id IS DISTINCT FROM p_lot OR v_existing.quantity<>p_qty OR v_existing.warehouse_id<>p_warehouse THEN
      RAISE EXCEPTION 'supplier return idempotency key reused with different payload' USING ERRCODE='23505';
    END IF;
    RETURN v_existing.id;
  END IF;
  SELECT * INTO v_return FROM return_case WHERE id=p_return AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_return.return_type<>'SUPPLIER' OR v_return.status NOT IN ('OPEN','RECEIVED_QUARANTINE') THEN
    RAISE EXCEPTION 'supplier return is not open' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_grn_line FROM goods_receipt_line
   WHERE goods_receipt_id=v_return.goods_receipt_id AND division_id=p_division
     AND product_id=p_product AND lot_id=p_lot AND warehouse_id=p_warehouse
   ORDER BY id LIMIT 1 FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'supplier return product/lot is not on source receipt' USING ERRCODE='23514'; END IF;
  SELECT COALESCE(sum(rl.quantity),0) INTO v_returned
    FROM return_line rl JOIN return_case rc ON rc.id=rl.return_id AND rc.division_id=rl.division_id
   WHERE rc.goods_receipt_id=v_return.goods_receipt_id AND rl.product_id=p_product
     AND rl.lot_id=p_lot AND rl.disposition='SUPPLIER_RETURN';
  IF v_returned+p_qty>v_grn_line.accepted_qty THEN
    RAISE EXCEPTION 'cumulative supplier return exceeds accepted receipt quantity' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_inventory_lot FROM inventory_lot WHERE id=p_lot AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_inventory_lot.status<>'RELEASED' THEN RAISE EXCEPTION 'supplier return lot must be released' USING ERRCODE='23514'; END IF;
  SELECT * INTO v_balance FROM warehouse_balance
   WHERE division_id=p_division AND warehouse_id=p_warehouse AND product_id=p_product AND lot_id=p_lot FOR UPDATE;
  IF NOT FOUND OR v_balance.on_hand_qty-v_balance.reserved_qty<p_qty OR v_inventory_lot.available_qty<p_qty THEN
    RAISE EXCEPTION 'supplier return exceeds unreserved available stock' USING ERRCODE='23514';
  END IF;
  INSERT INTO return_line(id,division_id,return_id,product_id,lot_id,quantity,disposition,warehouse_id,idempotency_key)
  VALUES(v_line,p_division,p_return,p_product,p_lot,p_qty,'SUPPLIER_RETURN',p_warehouse,p_idempotency_key);
  UPDATE warehouse_balance SET on_hand_qty=on_hand_qty-p_qty,updated_at=now() WHERE id=v_balance.id;
  UPDATE inventory_lot SET available_qty=available_qty-p_qty WHERE id=p_lot AND division_id=p_division;
  INSERT INTO stock_ledger(division_id,warehouse_id,product_id,lot_id,source_type,source_id,event_type,
    quantity_delta,idempotency_key,payload_hash,actor_id,metadata)
  VALUES(p_division,p_warehouse,p_product,p_lot,'SUPPLIER_RETURN_LINE',v_line,'SUPPLIER_RETURN',
    -p_qty,'supplier-return:'||v_line::text,
    md5(jsonb_build_object('return_line_id',v_line,'quantity',p_qty)::text),v_actor,
    jsonb_build_object('return_id',p_return,'goods_receipt_id',v_return.goods_receipt_id));
  UPDATE return_case SET status='ACCEPTED' WHERE id=p_return AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
  VALUES(p_division,'RETURN_LINE',v_line,'OPEN','SUPPLIER_RETURN',v_actor,'supplier-return-posted:'||v_line::text,
    jsonb_build_object('return_id',p_return,'quantity',p_qty,'lot_id',p_lot));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
  VALUES(v_company,p_division,'SUPPLIER_RETURN',v_line,'SUPPLIER_RETURN_POSTED','supplier-return-posted:'||v_line::text,
    jsonb_build_object('return_id',p_return,'return_line_id',v_line,'quantity',p_qty,'lot_id',p_lot),
    md5(jsonb_build_object('return_id',p_return,'return_line_id',v_line,'quantity',p_qty,'lot_id',p_lot)::text),'PENDING');
  RETURN v_line;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.generate_tutor_payable(
  p_worklog uuid,p_division uuid,p_withholding numeric DEFAULT 0
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_work tutor_worklog%ROWTYPE; v_contract tutor_contract%ROWTYPE; v_existing tutor_payable%ROWTYPE;
  v_gross numeric(18,2); v_id uuid; v_company uuid; v_actor uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN
    RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501';
  END IF;
  SELECT * INTO v_work FROM tutor_worklog WHERE id=p_worklog AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_work.status NOT IN ('VERIFIED','PAYABLE') THEN
    RAISE EXCEPTION 'tutor worklog must be verified before payable generation' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_contract FROM tutor_contract WHERE id=v_work.contract_id AND division_id=p_division;
  IF v_work.work_date<v_contract.starts_on OR (v_contract.ends_on IS NOT NULL AND v_work.work_date>v_contract.ends_on) THEN
    RAISE EXCEPTION 'tutor contract is not effective on work date' USING ERRCODE='23514';
  END IF;
  IF v_contract.compensation_basis='PERCENT_REVENUE' THEN
    RAISE EXCEPTION 'percent-revenue payable requires a separately reconciled revenue base' USING ERRCODE='0A000';
  ELSIF v_contract.compensation_basis IN ('PER_SESSION','PER_TASK') THEN
    v_gross:=round(v_contract.rate*v_work.quantity,2);
  ELSE
    v_gross:=round(v_contract.rate,2);
  END IF;
  IF p_withholding IS NULL OR p_withholding<0 OR p_withholding>v_gross THEN
    RAISE EXCEPTION 'withholding must be between zero and gross payable' USING ERRCODE='22023';
  END IF;
  SELECT * INTO v_existing FROM tutor_payable WHERE worklog_id=p_worklog;
  IF FOUND THEN
    IF v_existing.gross_amount<>v_gross OR v_existing.withholding_amount<>p_withholding THEN
      RAISE EXCEPTION 'existing tutor payable differs from requested calculation' USING ERRCODE='23505';
    END IF;
    RETURN v_existing.id;
  END IF;
  INSERT INTO tutor_payable(division_id,worklog_id,gross_amount,withholding_amount,net_amount,status)
  VALUES(p_division,p_worklog,v_gross,p_withholding,v_gross-p_withholding,'DRAFT') RETURNING id INTO v_id;
  UPDATE tutor_worklog SET status='PAYABLE' WHERE id=p_worklog AND division_id=p_division;
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
  VALUES(v_company,p_division,'TUTOR_PAYABLE',v_id,'TUTOR_PAYABLE_CREATED','tutor-payable-created:'||v_id::text,
    jsonb_build_object('tutor_payable_id',v_id,'worklog_id',p_worklog,'gross',v_gross,'withholding',p_withholding,'net',v_gross-p_withholding),
    md5(jsonb_build_object('tutor_payable_id',v_id,'worklog_id',p_worklog,'gross',v_gross,'withholding',p_withholding,'net',v_gross-p_withholding)::text),'PENDING');
  RETURN v_id;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.approve_tutor_payable(p_payable uuid,p_division uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_payable tutor_payable%ROWTYPE; v_actor uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501'; END IF;
  SELECT * INTO v_payable FROM tutor_payable WHERE id=p_payable AND division_id=p_division FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'tutor payable not found' USING ERRCODE='23503'; END IF;
  IF v_payable.status='APPROVED' THEN RETURN p_payable; END IF;
  IF v_payable.status<>'DRAFT' THEN RAISE EXCEPTION 'only DRAFT tutor payables can be approved' USING ERRCODE='23514'; END IF;
  UPDATE tutor_payable SET status='APPROVED' WHERE id=p_payable AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
  VALUES(p_division,'TUTOR_PAYABLE',p_payable,'DRAFT','APPROVED',v_actor,'tutor-payable-approved:'||p_payable::text,'{}'::jsonb);
  RETURN p_payable;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.mark_tutor_payable_paid(p_payable uuid,p_division uuid,p_payment_ref text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_payable tutor_payable%ROWTYPE; v_company uuid;
BEGIN
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501'; END IF;
  IF p_payment_ref IS NULL OR length(btrim(p_payment_ref))=0 THEN RAISE EXCEPTION 'payment reference is required' USING ERRCODE='22023'; END IF;
  SELECT * INTO v_payable FROM tutor_payable WHERE id=p_payable AND division_id=p_division FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'tutor payable not found' USING ERRCODE='23503'; END IF;
  IF v_payable.status='PAID' THEN RETURN p_payable; END IF;
  IF v_payable.status<>'APPROVED' THEN RAISE EXCEPTION 'only APPROVED tutor payables can be marked paid' USING ERRCODE='23514'; END IF;
  UPDATE tutor_payable SET status='PAID' WHERE id=p_payable AND division_id=p_division;
  UPDATE tutor_worklog SET status='PAID' WHERE id=v_payable.worklog_id AND division_id=p_division;
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
  VALUES(v_company,p_division,'TUTOR_PAYABLE',p_payable,'TUTOR_PAYABLE_PAID',
    'tutor-payable-paid:'||p_payable::text,
    jsonb_build_object('tutor_payable_id',p_payable,'payment_ref',p_payment_ref,'net_amount',v_payable.net_amount),
    md5(jsonb_build_object('tutor_payable_id',p_payable,'payment_ref',p_payment_ref,'net_amount',v_payable.net_amount)::text),'PENDING');
  RETURN p_payable;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.submit_operating_expense(p_expense uuid,p_division uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_expense operating_expense%ROWTYPE; v_actor uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501'; END IF;
  SELECT * INTO v_expense FROM operating_expense WHERE id=p_expense AND division_id=p_division FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'expense not found' USING ERRCODE='23503'; END IF;
  IF v_expense.status='SUBMITTED' THEN RETURN p_expense; END IF;
  IF v_expense.status<>'DRAFT' THEN RAISE EXCEPTION 'only DRAFT expenses can be submitted' USING ERRCODE='23514'; END IF;
  IF COALESCE(v_expense.evidence_ref,'')='' AND NOT EXISTS(SELECT 1 FROM expense_evidence WHERE expense_id=p_expense AND division_id=p_division) THEN
    RAISE EXCEPTION 'expense evidence is required before submission' USING ERRCODE='23514';
  END IF;
  UPDATE operating_expense SET status='SUBMITTED' WHERE id=p_expense AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
  VALUES(p_division,'OPERATING_EXPENSE',p_expense,'DRAFT','SUBMITTED',v_actor,'expense-submitted:'||p_expense::text,'{}'::jsonb);
  RETURN p_expense;
END;
$fn$;

CREATE OR REPLACE FUNCTION wave2_option_a.record_operating_expense(p_expense uuid,p_division uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_expense operating_expense%ROWTYPE; v_actor uuid; v_company uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501'; END IF;
  SELECT * INTO v_expense FROM operating_expense WHERE id=p_expense AND division_id=p_division FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'expense not found' USING ERRCODE='23503'; END IF;
  IF v_expense.status='RECORDED' THEN RETURN p_expense; END IF;
  IF v_expense.status<>'SUBMITTED' THEN RAISE EXCEPTION 'only SUBMITTED expenses can be recorded' USING ERRCODE='23514'; END IF;
  UPDATE operating_expense SET status='RECORDED' WHERE id=p_expense AND division_id=p_division;
  INSERT INTO workflow_transition_event(division_id,aggregate_type,aggregate_id,from_state,to_state,actor_id,idempotency_key,payload)
  VALUES(p_division,'OPERATING_EXPENSE',p_expense,'SUBMITTED','RECORDED',v_actor,'expense-recorded:'||p_expense::text,
    jsonb_build_object('amount',v_expense.amount,'category',v_expense.category));
  SELECT company_id INTO v_company FROM division WHERE id=p_division;
  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
  VALUES(v_company,p_division,'OPERATING_EXPENSE',p_expense,'OPERATING_EXPENSE_RECORDED',
    'expense-recorded:'||p_expense::text,
    jsonb_build_object('expense_id',p_expense,'expense_ref',v_expense.expense_ref,'amount',v_expense.amount,'category',v_expense.category),
    md5(jsonb_build_object('expense_id',p_expense,'expense_ref',v_expense.expense_ref,'amount',v_expense.amount,'category',v_expense.category)::text),'PENDING');
  RETURN p_expense;
END;
$fn$;

-- Scholarship application is an auditable discount allocation against a DRAFT invoice.
ALTER TABLE wave2_option_a.scholarship_award ADD CONSTRAINT uq_scholarship_award_id_division UNIQUE(id,division_id);
CREATE TABLE wave2_option_a.scholarship_application(
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  award_id uuid NOT NULL,
  invoice_id uuid NOT NULL,
  amount numeric(18,2) NOT NULL CHECK(amount>0),
  idempotency_key text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(award_id,invoice_id),
  FOREIGN KEY(award_id,division_id) REFERENCES wave2_option_a.scholarship_award(id,division_id),
  FOREIGN KEY(invoice_id,division_id) REFERENCES wave2_option_a.finance_invoice(id,division_id)
);
ALTER TABLE wave2_option_a.scholarship_application ENABLE ROW LEVEL SECURITY;
ALTER TABLE wave2_option_a.scholarship_application FORCE ROW LEVEL SECURITY;
CREATE POLICY w2_rls_scholarship_application ON wave2_option_a.scholarship_application
  USING(can_access_division(division_id,ARRAY['FINANCE','READ_ONLY']::text[],false))
  WITH CHECK(can_access_division(division_id,ARRAY['FINANCE']::text[],true));

CREATE OR REPLACE FUNCTION wave2_option_a.apply_scholarship_award(
  p_award uuid,p_invoice uuid,p_division uuid,p_idempotency_key text
) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog,wave2_option_a
AS $fn$
DECLARE v_award scholarship_award%ROWTYPE; v_invoice finance_invoice%ROWTYPE;
  v_existing scholarship_application%ROWTYPE; v_amount numeric(18,2); v_actor uuid;
BEGIN
  v_actor:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
  IF NOT can_access_division(p_division,ARRAY['FINANCE']::text[],true) THEN RAISE EXCEPTION 'division finance not authorized' USING ERRCODE='42501'; END IF;
  IF p_idempotency_key IS NULL OR length(btrim(p_idempotency_key))<8 THEN RAISE EXCEPTION 'scholarship idempotency key required' USING ERRCODE='22023'; END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended(p_idempotency_key,0));
  SELECT * INTO v_existing FROM scholarship_application WHERE idempotency_key=p_idempotency_key;
  IF FOUND THEN
    IF v_existing.award_id<>p_award OR v_existing.invoice_id<>p_invoice OR v_existing.division_id<>p_division THEN
      RAISE EXCEPTION 'scholarship idempotency key reused with different payload' USING ERRCODE='23505';
    END IF;
    RETURN v_existing.id;
  END IF;
  SELECT * INTO v_award FROM scholarship_award WHERE id=p_award AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_award.approved_at IS NULL OR v_award.starts_on>CURRENT_DATE OR (v_award.ends_on IS NOT NULL AND v_award.ends_on<CURRENT_DATE) THEN
    RAISE EXCEPTION 'scholarship award is not approved or currently effective' USING ERRCODE='23514';
  END IF;
  SELECT * INTO v_invoice FROM finance_invoice WHERE id=p_invoice AND division_id=p_division FOR UPDATE;
  IF NOT FOUND OR v_invoice.status<>'DRAFT' THEN RAISE EXCEPTION 'scholarship can only be applied to a DRAFT invoice' USING ERRCODE='23514'; END IF;
  v_amount:=CASE WHEN v_award.award_type='PERCENT'
    THEN round(v_invoice.subtotal*v_award.award_value/100,2)
    ELSE v_award.award_value END;
  v_amount:=LEAST(v_amount,v_invoice.subtotal-v_invoice.discount_total);
  IF v_amount<=0 THEN RAISE EXCEPTION 'invoice has no remaining discountable subtotal' USING ERRCODE='23514'; END IF;
  IF v_award.program_id IS NOT NULL AND NOT reserve_scholarship_quota(v_award.program_id,p_division,v_amount) THEN
    RAISE EXCEPTION 'scholarship program quota is exhausted' USING ERRCODE='23514';
  END IF;
  INSERT INTO scholarship_application(division_id,award_id,invoice_id,amount,idempotency_key)
  VALUES(p_division,p_award,p_invoice,v_amount,p_idempotency_key) RETURNING id INTO v_existing.id;
  UPDATE finance_invoice SET discount_total=discount_total+v_amount,
    total=subtotal-(discount_total+v_amount)+tax_total
   WHERE id=p_invoice AND division_id=p_division;
  RETURN v_existing.id;
END;
$fn$;

-- Reconciliation view keeps awards and their applied amounts visible without a second ledger.
CREATE OR REPLACE VIEW wave2_option_a.scholarship_award_reconciliation WITH (security_invoker=true) AS
SELECT a.id AS award_id,a.division_id,a.student_id,a.award_type,a.award_value,
       COALESCE(sum(sa.amount),0)::numeric(18,2) AS applied_amount,
       CASE WHEN a.award_type='FIXED' THEN greatest(0,a.award_value-COALESCE(sum(sa.amount),0))
            ELSE NULL END AS remaining_fixed_amount,
       count(sa.id)::integer AS application_count
FROM wave2_option_a.scholarship_award a
LEFT JOIN wave2_option_a.scholarship_application sa
  ON sa.award_id=a.id AND sa.division_id=a.division_id
GROUP BY a.id,a.division_id,a.student_id,a.award_type,a.award_value;
