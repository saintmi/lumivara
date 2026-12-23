-- Additional fixtures created after RLS is enabled, using trusted transaction-local actor context.
DO $seed$
DECLARE
  alkes uuid := '21000000-0000-0000-0000-000000000001';
  cadas uuid := '21000000-0000-0000-0000-000000000002';
  actor_a uuid := '41000000-0000-0000-0000-000000000001';
  actor_c uuid := '41000000-0000-0000-0000-000000000002';
  co uuid := '11000000-0000-0000-0000-000000000001';
  package_c uuid := 'a1000000-0000-0000-0000-000000000001';
  enrollment_c uuid := 'b1000000-0000-0000-0000-000000000001';
  invoice_c uuid := 'c1000000-0000-0000-0000-000000000001';
  supplier_a uuid := '51000000-0000-0000-0000-000000000001';
  product_a uuid := '61000000-0000-0000-0000-000000000001';
  warehouse_a uuid := '71000000-0000-0000-0000-000000000001';
  lot_a uuid := '81000000-0000-0000-0000-000000000001';
  po_a uuid := 'f1000000-0000-0000-0000-000000000001';
  po_line_a uuid := 'f2000000-0000-0000-0000-000000000001';
  grn_a uuid := 'f3000000-0000-0000-0000-000000000001';
  program_c uuid := 'e1000000-0000-0000-0000-000000000001';
  fee_id uuid := 'e2000000-0000-0000-0000-000000000001';
  run_id uuid := 'e3000000-0000-0000-0000-000000000001';
BEGIN
  PERFORM set_config('search_path','wave2_option_a,public',true);
  PERFORM set_config('app.actor_id',actor_a::text,true);
  INSERT INTO warehouse_balance(division_id,warehouse_id,product_id,lot_id,on_hand_qty,reserved_qty)
    VALUES(alkes,warehouse_a,product_a,lot_a,10,0);
  INSERT INTO purchase_order(id,division_id,supplier_id,po_number,ordered_on,status,idempotency_key)
    VALUES(po_a,alkes,supplier_a,'PO-TEST',CURRENT_DATE,'APPROVED','w2-acceptance-po');
  INSERT INTO purchase_order_line(id,division_id,purchase_order_id,product_id,line_no,ordered_qty,unit_price)
    VALUES(po_line_a,alkes,po_a,product_a,1,10,100);
  INSERT INTO goods_receipt(id,division_id,purchase_order_id,grn_number,received_at,status,idempotency_key)
    VALUES(grn_a,alkes,po_a,'GRN-TEST',now(),'STAGED','w2-acceptance-grn');

  PERFORM set_config('app.actor_id',actor_c::text,true);
  INSERT INTO scholarship_program(id,division_id,program_code,name,starts_on,quota_amount,status)
    VALUES(program_c,cadas,'SCH-TEST','Test Scholarship',CURRENT_DATE,100,'ACTIVE');
  INSERT INTO fee_schedule(id,division_id,package_id,version_no,effective_from,amount)
    VALUES(fee_id,cadas,package_c,1,CURRENT_DATE,1000);
  INSERT INTO billing_run(id,division_id,billing_period,run_key,status)
    VALUES(run_id,cadas,date_trunc('month',CURRENT_DATE)::date,'CADAS-TEST-2026-12','STARTED');
  INSERT INTO billing_run_item(division_id,billing_run_id,enrollment_id,invoice_id,fee_schedule_id,billing_period,deterministic_key,status)
    VALUES(cadas,run_id,enrollment_c,invoice_c,fee_id,date_trunc('month',CURRENT_DATE)::date,'CADAS-TEST-ENROLLMENT-PERIOD','INVOICED');
END;
$seed$;
