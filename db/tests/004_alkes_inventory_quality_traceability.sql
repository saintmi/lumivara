BEGIN;
DO $$
DECLARE div_id uuid;
DECLARE uom_id uuid;
DECLARE supplier_id uuid;
DECLARE product_id uuid;
DECLARE warehouse_id uuid;
DECLARE po_id uuid;
DECLARE po_line_id uuid;
DECLARE grn_id uuid;
DECLARE grn_line_id uuid;
DECLARE v_batch_id uuid;
DECLARE qc_id uuid;
DECLARE movement_id uuid;
DECLARE recall_id uuid;
BEGIN
 SELECT id INTO div_id FROM core.divisions WHERE code='supplier_alkes';
 INSERT INTO alkes.units_of_measure(division_id,code,name) VALUES(div_id,'CI-UNIT','CI Unit') RETURNING id INTO uom_id;
 INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name) VALUES(div_id,'CI-SUP','CI Supplier') RETURNING id INTO supplier_id;
 INSERT INTO alkes.products(division_id,sku,name,base_uom_id,requires_batch)
 VALUES(div_id,'CI-BATCH','CI Batch Product',uom_id,true) RETURNING id INTO product_id;
 INSERT INTO alkes.warehouses(division_id,code,name) VALUES(div_id,'CI-WH','CI Warehouse') RETURNING id INTO warehouse_id;
 INSERT INTO alkes.purchase_orders(division_id,po_number,supplier_id) VALUES(div_id,'CI-PO',supplier_id) RETURNING id INTO po_id;
 INSERT INTO alkes.purchase_order_lines(division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty)
 VALUES(div_id,po_id,1,product_id,uom_id,10) RETURNING id INTO po_line_id;
 UPDATE alkes.purchase_orders SET status='submitted',submitted_at=now() WHERE id=po_id;
 INSERT INTO alkes.grn_staging(division_id,grn_number,purchase_order_id,delivery_note_object_key,
  delivery_note_sha256,received_by_subject)
 VALUES(div_id,'CI-GRN',po_id,'ci/delivery-note',repeat('a',64),'ci-test') RETURNING id INTO grn_id;
 INSERT INTO alkes.grn_staging_lines(division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,
  received_qty,supplier_batch_no,expiry_date)
 VALUES(div_id,grn_id,po_id,po_line_id,5,'LOT-CI',CURRENT_DATE+180) RETURNING id INTO grn_line_id;
 UPDATE alkes.grn_staging SET status='submitted',submitted_at=now() WHERE id=grn_id;
 INSERT INTO alkes.inventory_batches(division_id,product_id,warehouse_id,batch_number,expiry_date)
 VALUES(div_id,product_id,warehouse_id,'LOT-CI',CURRENT_DATE+180) RETURNING id INTO v_batch_id;
 INSERT INTO alkes.qc_inspections(division_id,grn_line_id,v_batch_id,inspection_number,result,inspected_by_subject)
 VALUES(div_id,grn_line_id,v_batch_id,'CI-QC','accepted','ci-inspector') RETURNING id INTO qc_id;
 IF (SELECT quality_state FROM alkes.inventory_batches WHERE id=v_batch_id)<>'released' THEN
  RAISE EXCEPTION 'Accepted QC did not release batch';
 END IF;
 INSERT INTO alkes.inventory_ledger(division_id,movement_number,product_id,warehouse_id,v_batch_id,
  movement_type,quantity_delta,source_type,source_id,qc_inspection_id,recorded_by_subject)
 VALUES(div_id,'CI-MOVE',product_id,warehouse_id,v_batch_id,'receipt',5,'ci_test','ci-receipt',qc_id,'ci-test')
 RETURNING id INTO movement_id;
 IF NOT EXISTS(SELECT 1 FROM alkes.fefo_available_stock WHERE v_batch_id=v_batch_id AND on_hand_quantity=5) THEN
  RAISE EXCEPTION 'Released, unexpired stock missing from FEFO availability';
 END IF;
 BEGIN
  UPDATE alkes.inventory_ledger SET quantity_delta=4 WHERE id=movement_id;
  RAISE EXCEPTION 'Inventory ledger unexpectedly allowed mutation';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='Inventory ledger unexpectedly allowed mutation' THEN RAISE; END IF;
 END;
 INSERT INTO alkes.recall_cases(division_id,recall_number,source_type,reason,opened_by_subject)
 VALUES(div_id,'CI-RECALL','manufacturer','CI recall test','ci-test') RETURNING id INTO recall_id;
 INSERT INTO alkes.recall_targets(division_id,recall_case_id,v_batch_id,containment_state)
 VALUES(div_id,recall_id,v_batch_id,'blocked');
 IF (SELECT quality_state FROM alkes.inventory_batches WHERE id=v_batch_id)<>'recalled' THEN
  RAISE EXCEPTION 'Recall did not block the batch';
 END IF;
 IF EXISTS(SELECT 1 FROM alkes.fefo_available_stock WHERE v_batch_id=v_batch_id) THEN
  RAISE EXCEPTION 'Recalled stock remains in FEFO availability';
 END IF;
END $$;
ROLLBACK;
