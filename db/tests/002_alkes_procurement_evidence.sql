\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE uom uuid; supplier uuid; product uuid; po uuid; pol uuid; grn uuid; division uuid;
BEGIN
 SELECT id INTO division FROM core.divisions WHERE code='supplier_alkes';
 INSERT INTO alkes.units_of_measure(division_id,code,name) VALUES(division,'CI-EA','Each') RETURNING id INTO uom;
 INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name) VALUES(division,'CI-GRN-SUP','CI GRN Supplier') RETURNING id INTO supplier;
 INSERT INTO alkes.products(division_id,sku,name,base_uom_id,requires_batch) VALUES(division,'CI-GRN-PROD','CI Batch Product',uom,true) RETURNING id INTO product;
 INSERT INTO alkes.purchase_orders(division_id,po_number,supplier_id,status) VALUES(division,'CI-PO-001',supplier,'draft') RETURNING id INTO po;
 INSERT INTO alkes.purchase_order_lines(division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty) VALUES(division,po,1,product,uom,10) RETURNING id INTO pol;
 INSERT INTO alkes.grn_staging(division_id,grn_number,purchase_order_id,received_by_subject) VALUES(division,'CI-GRN-001',po,'ci:test') RETURNING id INTO grn;
 BEGIN
  INSERT INTO alkes.grn_staging_lines(division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,received_qty) VALUES(division,grn,po,pol,2);
  RAISE EXCEPTION 'batch tracking requirement was not enforced';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='batch tracking requirement was not enforced' THEN RAISE; END IF;
 END;
 INSERT INTO alkes.grn_staging_lines(division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,received_qty,supplier_batch_no,expiry_date)
 VALUES(division,grn,po,pol,2,'CI-BATCH-001',CURRENT_DATE+365);
 UPDATE alkes.purchase_orders SET status='submitted',submitted_at=now() WHERE id=po;
 BEGIN
  UPDATE alkes.purchase_order_lines SET ordered_qty=11 WHERE id=pol;
  RAISE EXCEPTION 'submitted PO line unexpectedly mutable';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='submitted PO line unexpectedly mutable' THEN RAISE; END IF;
 END;
 UPDATE alkes.grn_staging SET status='submitted',submitted_at=now(),
  delivery_note_object_key='ci/grn/delivery-note.pdf',
  delivery_note_sha256=repeat('a',64) WHERE id=grn;
 BEGIN
  UPDATE alkes.grn_staging_lines SET discrepancy_reason='tamper attempt' WHERE grn_staging_id=grn;
  RAISE EXCEPTION 'submitted GRN line unexpectedly mutable';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='submitted GRN line unexpectedly mutable' THEN RAISE; END IF;
 END;
 IF to_regclass('alkes.stock_movements') IS NOT NULL OR to_regclass('alkes.stock_balances') IS NOT NULL THEN
  RAISE EXCEPTION 'GRN staging must not create stock ledger/balance tables';
 END IF;
END $$;
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$ BEGIN
 IF (SELECT count(*) FROM alkes.purchase_orders WHERE po_number='CI-PO-001')<>1 THEN RAISE EXCEPTION 'Alkes role cannot read its PO'; END IF;
END $$;
RESET ROLE;
SET LOCAL ROLE lumivara_owner_readonly;
DO $$
BEGIN
 IF (SELECT count(*) FROM alkes.grn_staging WHERE grn_number='CI-GRN-001')<>1 THEN RAISE EXCEPTION 'owner cannot inspect GRN'; END IF;
 BEGIN
  UPDATE alkes.grn_staging SET discrepancy_notes='forbidden' WHERE grn_number='CI-GRN-001';
  RAISE EXCEPTION 'owner read-only unexpectedly updated GRN';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
RESET ROLE;
ROLLBACK;
