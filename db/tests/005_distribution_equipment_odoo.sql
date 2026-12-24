BEGIN;
DO $$
DECLARE div_id uuid;
DECLARE outbox_id uuid;
BEGIN
 SELECT id INTO div_id FROM core.divisions WHERE code='supplier_alkes';
 INSERT INTO integration.odoo_outbox(division_id,idempotency_key,event_type,source_schema,source_table,
  source_id,payload,payload_sha256)
 VALUES(div_id,'ci-idem-001','customer_master.upsert','alkes','sales_orders','ci-source',
  '{"customer":"CI Hospital","document":"SO-CI"}'::jsonb,repeat('e',64))
 RETURNING id INTO outbox_id;
 UPDATE integration.odoo_outbox SET state='sent',sent_at=now(),odoo_model='res.partner',odoo_record_id='CI-ODOO-1'
 WHERE id=outbox_id;
 BEGIN
  UPDATE integration.odoo_outbox SET payload='{"tampered":true}'::jsonb WHERE id=outbox_id;
  RAISE EXCEPTION 'Odoo outbox payload unexpectedly mutable';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='Odoo outbox payload unexpectedly mutable' THEN RAISE; END IF;
 END;
 INSERT INTO integration.odoo_sync_attempts(division_id,outbox_id,attempt_number,outcome,http_status)
 VALUES(div_id,outbox_id,1,'success',200);
 IF NOT EXISTS(SELECT 1 FROM integration.odoo_outbox WHERE id=outbox_id AND state='sent') THEN
  RAISE EXCEPTION 'Odoo outbox did not retain successful handoff state';
 END IF;
END $$;
ROLLBACK;
