BEGIN;
DO $$
#variable_conflict use_variable
DECLARE div_id uuid;
DECLARE uom_id uuid;
DECLARE supplier_id uuid;
DECLARE warehouse_id uuid;
DECLARE product_id uuid;
DECLARE po_id uuid;
DECLARE po_line_id uuid;
DECLARE grn_id uuid;
DECLARE grn_line_id uuid;
DECLARE qc_id uuid;
DECLARE order_id uuid;
DECLARE order_line_id uuid;
DECLARE picklist_id uuid;
DECLARE picklist_line_id uuid;
DECLARE serial_product_id uuid;
DECLARE serial_unit_id uuid;
DECLARE serial_po_id uuid;
DECLARE serial_po_line_id uuid;
DECLARE serial_grn_id uuid;
DECLARE serial_grn_line_id uuid;
DECLARE serial_qc_id uuid;
DECLARE asset_id uuid;
DECLARE outbox_id uuid;
DECLARE v_batch_product_id uuid;
DECLARE v_batch_po_id uuid;
DECLARE v_batch_po_line_id uuid;
DECLARE v_batch_grn_id uuid;
DECLARE v_grn_early_line_id uuid;
DECLARE v_grn_late_line_id uuid;
DECLARE v_early_batch_id uuid;
DECLARE v_late_batch_id uuid;
DECLARE v_early_qc_id uuid;
DECLARE v_late_qc_id uuid;
DECLARE v_batch_order_id uuid;
DECLARE v_batch_order_line_id uuid;
DECLARE v_batch_picklist_id uuid;
BEGIN
 SELECT id INTO div_id FROM core.divisions WHERE code='supplier_alkes';
 INSERT INTO alkes.units_of_measure(division_id,code,name) VALUES(div_id,'CI-EA','Each') RETURNING id INTO uom_id;
 INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name) VALUES(div_id,'CI-SUP2','CI Supplier') RETURNING id INTO supplier_id;
 INSERT INTO alkes.warehouses(division_id,code,name) VALUES(div_id,'CI-WH2','CI Warehouse') RETURNING id INTO warehouse_id;
 INSERT INTO alkes.products(division_id,sku,name,base_uom_id)
 VALUES(div_id,'CI-NONTRACK','CI Non-tracked',uom_id) RETURNING id INTO product_id;
 INSERT INTO alkes.purchase_orders(division_id,po_number,supplier_id) VALUES(div_id,'CI-PO2',supplier_id) RETURNING id INTO po_id;
 INSERT INTO alkes.purchase_order_lines(division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty)
 VALUES(div_id,po_id,1,product_id,uom_id,5) RETURNING id INTO po_line_id;
 UPDATE alkes.purchase_orders SET status='submitted',submitted_at=now() WHERE id=po_id;
 INSERT INTO alkes.grn_staging(division_id,grn_number,purchase_order_id,delivery_note_object_key,
  delivery_note_sha256,received_by_subject)
 VALUES(div_id,'CI-GRN2',po_id,'ci/dn2',repeat('f',64),'ci-test') RETURNING id INTO grn_id;
 INSERT INTO alkes.grn_staging_lines(division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,received_qty)
 VALUES(div_id,grn_id,po_id,po_line_id,5) RETURNING id INTO grn_line_id;
 UPDATE alkes.grn_staging SET status='submitted',submitted_at=now() WHERE id=grn_id;
 INSERT INTO alkes.qc_inspections(division_id,grn_line_id,inspection_number,result,inspected_by_subject)
 VALUES(div_id,grn_line_id,'CI-QC2','accepted','ci-inspector') RETURNING id INTO qc_id;
 INSERT INTO alkes.inventory_ledger(division_id,movement_number,product_id,warehouse_id,movement_type,
  quantity_delta,source_type,source_id,qc_inspection_id,recorded_by_subject)
 VALUES(div_id,'CI-RECEIPT2',product_id,warehouse_id,'receipt',5,'ci_test','ci-receipt2',qc_id,'ci-test');

 INSERT INTO alkes.sales_orders(division_id,order_number,customer_name,created_by_subject)
 VALUES(div_id,'CI-SO','CI Hospital','ci-test') RETURNING id INTO order_id;
 INSERT INTO alkes.sales_order_lines(division_id,sales_order_id,line_no,product_id,ordered_qty)
 VALUES(div_id,order_id,1,product_id,4) RETURNING id INTO order_line_id;
 INSERT INTO alkes.distribution_picklists(division_id,picklist_number,sales_order_id,created_by_subject)
 VALUES(div_id,'CI-PICK',order_id,'ci-picker') RETURNING id INTO picklist_id;
 INSERT INTO alkes.distribution_picklist_lines(division_id,picklist_id,sales_order_line_id,warehouse_id,allocated_qty)
 VALUES(div_id,picklist_id,order_line_id,warehouse_id,4) RETURNING id INTO picklist_line_id;
 UPDATE alkes.distribution_picklists SET status='reserved' WHERE id=picklist_id;
 UPDATE alkes.distribution_picklist_lines SET picked_qty=2 WHERE id=picklist_line_id;
 IF (SELECT sum(l.quantity_delta) FROM alkes.inventory_ledger l
   WHERE l.division_id=div_id AND l.product_id=product_id AND l.warehouse_id=warehouse_id)<>3 THEN
  RAISE EXCEPTION 'Picking did not post the expected inventory issue';
 END IF;
 BEGIN
  UPDATE alkes.distribution_picklist_lines SET picked_qty=1 WHERE id=picklist_line_id;
  RAISE EXCEPTION 'Picked quantity was allowed to decrease';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='Picked quantity was allowed to decrease' THEN RAISE; END IF;
 END;

 INSERT INTO alkes.products(division_id,sku,name,base_uom_id,requires_batch)
 VALUES(div_id,'CI-BATCH-FEFO','CI FEFO Product',uom_id,true) RETURNING id INTO v_batch_product_id;
 INSERT INTO alkes.purchase_orders(division_id,po_number,supplier_id)
 VALUES(div_id,'CI-PO-FEFO',supplier_id) RETURNING id INTO v_batch_po_id;
 INSERT INTO alkes.purchase_order_lines(division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty)
 VALUES(div_id,v_batch_po_id,1,v_batch_product_id,uom_id,10) RETURNING id INTO v_batch_po_line_id;
 UPDATE alkes.purchase_orders SET status='submitted',submitted_at=now() WHERE id=v_batch_po_id;
 INSERT INTO alkes.grn_staging(division_id,grn_number,purchase_order_id,delivery_note_object_key,
  delivery_note_sha256,received_by_subject)
 VALUES(div_id,'CI-GRN-FEFO',v_batch_po_id,'ci/dn-fefo',repeat('2',64),'ci-test')
 RETURNING id INTO v_batch_grn_id;
 INSERT INTO alkes.grn_staging_lines(division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,
  received_qty,supplier_batch_no,expiry_date)
 VALUES(div_id,v_batch_grn_id,v_batch_po_id,v_batch_po_line_id,5,'LOT-EARLY',CURRENT_DATE+60)
 RETURNING id INTO v_grn_early_line_id;
 INSERT INTO alkes.grn_staging_lines(division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,
  received_qty,supplier_batch_no,expiry_date)
 VALUES(div_id,v_batch_grn_id,v_batch_po_id,v_batch_po_line_id,5,'LOT-LATE',CURRENT_DATE+120)
 RETURNING id INTO v_grn_late_line_id;
 UPDATE alkes.grn_staging SET status='submitted',submitted_at=now() WHERE id=v_batch_grn_id;
 INSERT INTO alkes.inventory_batches(division_id,product_id,warehouse_id,batch_number,expiry_date)
 VALUES(div_id,v_batch_product_id,warehouse_id,'LOT-EARLY',CURRENT_DATE+60)
 RETURNING id INTO v_early_batch_id;
 INSERT INTO alkes.inventory_batches(division_id,product_id,warehouse_id,batch_number,expiry_date)
 VALUES(div_id,v_batch_product_id,warehouse_id,'LOT-LATE',CURRENT_DATE+120)
 RETURNING id INTO v_late_batch_id;
 INSERT INTO alkes.qc_inspections(division_id,grn_line_id,batch_id,inspection_number,result,inspected_by_subject)
 VALUES(div_id,v_grn_early_line_id,v_early_batch_id,'CI-QC-EARLY','accepted','ci-inspector')
 RETURNING id INTO v_early_qc_id;
 INSERT INTO alkes.qc_inspections(division_id,grn_line_id,batch_id,inspection_number,result,inspected_by_subject)
 VALUES(div_id,v_grn_late_line_id,v_late_batch_id,'CI-QC-LATE','accepted','ci-inspector')
 RETURNING id INTO v_late_qc_id;
 INSERT INTO alkes.inventory_ledger(division_id,movement_number,product_id,warehouse_id,batch_id,
  movement_type,quantity_delta,source_type,source_id,qc_inspection_id,recorded_by_subject)
 VALUES(div_id,'CI-FEFO-EARLY',v_batch_product_id,warehouse_id,v_early_batch_id,'receipt',5,
  'ci_test','ci-fefo-early',v_early_qc_id,'ci-test');
 INSERT INTO alkes.inventory_ledger(division_id,movement_number,product_id,warehouse_id,batch_id,
  movement_type,quantity_delta,source_type,source_id,qc_inspection_id,recorded_by_subject)
 VALUES(div_id,'CI-FEFO-LATE',v_batch_product_id,warehouse_id,v_late_batch_id,'receipt',5,
  'ci_test','ci-fefo-late',v_late_qc_id,'ci-test');
 INSERT INTO alkes.sales_orders(division_id,order_number,customer_name,created_by_subject)
 VALUES(div_id,'CI-SO-FEFO','CI Hospital','ci-test') RETURNING id INTO v_batch_order_id;
 INSERT INTO alkes.sales_order_lines(division_id,sales_order_id,line_no,product_id,ordered_qty)
 VALUES(div_id,v_batch_order_id,1,v_batch_product_id,5) RETURNING id INTO v_batch_order_line_id;
 INSERT INTO alkes.distribution_picklists(division_id,picklist_number,sales_order_id,created_by_subject)
 VALUES(div_id,'CI-PICK-FEFO',v_batch_order_id,'ci-picker') RETURNING id INTO v_batch_picklist_id;
 BEGIN
  INSERT INTO alkes.distribution_picklist_lines(division_id,picklist_id,sales_order_line_id,
   warehouse_id,batch_id,allocated_qty)
  VALUES(div_id,v_batch_picklist_id,v_batch_order_line_id,warehouse_id,v_late_batch_id,1);
  RAISE EXCEPTION 'FEFO allocation unexpectedly allowed a later-expiry batch first';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='FEFO allocation unexpectedly allowed a later-expiry batch first' THEN RAISE; END IF;
 END;
 INSERT INTO alkes.distribution_picklist_lines(division_id,picklist_id,sales_order_line_id,
  warehouse_id,batch_id,allocated_qty)
 VALUES(div_id,v_batch_picklist_id,v_batch_order_line_id,warehouse_id,v_early_batch_id,5);

 INSERT INTO alkes.products(division_id,sku,name,base_uom_id,requires_serial)
 VALUES(div_id,'CI-SERIAL','CI Serial Equipment',uom_id,true) RETURNING id INTO serial_product_id;
 INSERT INTO alkes.purchase_orders(division_id,po_number,supplier_id) VALUES(div_id,'CI-PO3',supplier_id)
 RETURNING id INTO serial_po_id;
 INSERT INTO alkes.purchase_order_lines(division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty)
 VALUES(div_id,serial_po_id,1,serial_product_id,uom_id,1) RETURNING id INTO serial_po_line_id;
 UPDATE alkes.purchase_orders SET status='submitted',submitted_at=now() WHERE id=serial_po_id;
 INSERT INTO alkes.grn_staging(division_id,grn_number,purchase_order_id,delivery_note_object_key,
  delivery_note_sha256,received_by_subject)
 VALUES(div_id,'CI-GRN3',serial_po_id,'ci/dn3',repeat('1',64),'ci-test') RETURNING id INTO serial_grn_id;
 INSERT INTO alkes.grn_staging_lines(division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,
  received_qty,serial_numbers)
 VALUES(div_id,serial_grn_id,serial_po_id,serial_po_line_id,1,ARRAY['CI-SERIAL-001'])
 RETURNING id INTO serial_grn_line_id;
 UPDATE alkes.grn_staging SET status='submitted',submitted_at=now() WHERE id=serial_grn_id;
 INSERT INTO alkes.serial_units(division_id,product_id,serial_number)
 VALUES(div_id,serial_product_id,'CI-SERIAL-001') RETURNING id INTO serial_unit_id;
 INSERT INTO alkes.qc_inspections(division_id,grn_line_id,serial_unit_id,inspection_number,result,inspected_by_subject)
 VALUES(div_id,serial_grn_line_id,serial_unit_id,'CI-QC3','accepted','ci-inspector')
 RETURNING id INTO serial_qc_id;
 INSERT INTO alkes.inventory_ledger(division_id,movement_number,product_id,warehouse_id,serial_unit_id,
  movement_type,quantity_delta,source_type,source_id,qc_inspection_id,recorded_by_subject)
 VALUES(div_id,'CI-SERIAL-RECEIPT',serial_product_id,warehouse_id,serial_unit_id,'receipt',1,
  'ci_test','ci-serial-receipt',serial_qc_id,'ci-test');
 INSERT INTO alkes.equipment_assets(division_id,product_id,serial_unit_id,asset_tag,customer_name)
 VALUES(div_id,serial_product_id,serial_unit_id,'CI-ASSET-001','CI Hospital') RETURNING id INTO asset_id;
 INSERT INTO alkes.equipment_lifecycle_events(division_id,asset_id,event_type,performed_by)
 VALUES(div_id,asset_id,'installed','ci-technician');
 IF (SELECT e.lifecycle_state FROM alkes.equipment_assets e WHERE e.id=asset_id)<>'installed' THEN
  RAISE EXCEPTION 'Equipment lifecycle event did not update asset state';
 END IF;
 BEGIN
  UPDATE alkes.equipment_lifecycle_events e SET notes='tamper' WHERE e.asset_id=asset_id;
  RAISE EXCEPTION 'Equipment lifecycle event was mutable';
 EXCEPTION WHEN raise_exception THEN
  IF SQLERRM='Equipment lifecycle event was mutable' THEN RAISE; END IF;
 END;

 INSERT INTO integration.odoo_outbox(division_id,idempotency_key,event_type,source_schema,source_table,
  source_id,payload,payload_sha256)
 VALUES(div_id,'ci-idem-001','customer.partner.upsert','alkes','customers','ci-customer',
  '{"code":"CI-CUST","name":"CI Hospital"}'::jsonb,repeat('e',64)) RETURNING id INTO outbox_id;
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
END $$;
ROLLBACK;
