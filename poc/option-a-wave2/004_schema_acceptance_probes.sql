-- Executable disposable acceptance probes for Wave 2 schema.
-- Run only on a temporary Neon branch after 001_shared_domains.sql.
-- Every fixture is rolled back. Expected constraint violations are asserted.

BEGIN;
SET LOCAL search_path = wave2_option_a, public;

DO $wave2$
DECLARE
  company_id uuid := '11000000-0000-0000-0000-000000000001';
  alkes_id uuid := '21000000-0000-0000-0000-000000000001';
  cadas_id uuid := '21000000-0000-0000-0000-000000000002';
  alkes_cc uuid := '31000000-0000-0000-0000-000000000001';
  cadas_cc uuid := '31000000-0000-0000-0000-000000000002';
  supplier_id uuid := '41000000-0000-0000-0000-000000000001';
  product_id uuid := '51000000-0000-0000-0000-000000000001';
  lot_release uuid := '61000000-0000-0000-0000-000000000001';
  lot_quarantine uuid := '61000000-0000-0000-0000-000000000002';
  student_id uuid := '71000000-0000-0000-0000-000000000001';
  invoice_id uuid := '91000000-0000-0000-0000-000000000001';
  receipt_id uuid := 'a1000000-0000-0000-0000-000000000001';
  actor_id uuid := 'b1000000-0000-0000-0000-000000000001';
  package_id uuid := 'c1000000-0000-0000-0000-000000000001';
  tutor_contract_id uuid := 'd1000000-0000-0000-0000-000000000001';
  worklog_id uuid := 'e1000000-0000-0000-0000-000000000001';
  recall_id uuid := 'f1000000-0000-0000-0000-000000000001';
  got_count integer;
BEGIN
  INSERT INTO company(id,legal_name,tax_id) VALUES(company_id,'PT Lumivara Wave2 SQL Test','99.999.999.9-999.999');
  INSERT INTO division(id,company_id,code,name) VALUES
    (alkes_id,company_id,'ALKES','Supplier Alkes'),
    (cadas_id,company_id,'CADAS','CADAS');
  INSERT INTO cost_center(id,division_id,code,name) VALUES
    (alkes_cc,alkes_id,'WH','Warehouse'),
    (cadas_cc,cadas_id,'TUTOR','Tutor Operations');

  INSERT INTO actor(id,email,display_name,owner_scope) VALUES
    (actor_id,'wave2-test@example.invalid','Wave2 Test Owner',true);
  INSERT INTO actor_division_access(actor_id,division_id,access_level) VALUES
    (actor_id,alkes_id,'OPERATIONS'),
    (actor_id,cadas_id,'FINANCE');

  INSERT INTO supplier(id,division_id,supplier_code,legal_name)
    VALUES(supplier_id,alkes_id,'SUP-001','Supplier Test');
  INSERT INTO product(id,division_id,sku,name,tracking_mode,uom,min_remaining_shelf_days)
    VALUES(product_id,alkes_id,'ALK-001','Consumable Test','LOT','box',90);
  INSERT INTO inventory_lot(id,division_id,product_id,supplier_id,lot_code,expires_on,status,received_qty,available_qty) VALUES
    (lot_release,alkes_id,product_id,supplier_id,'LOT-RELEASED',CURRENT_DATE+180,'RELEASED',100,100),
    (lot_quarantine,alkes_id,product_id,supplier_id,'LOT-QUARANTINE',CURRENT_DATE+200,'QUARANTINE',50,0);

  INSERT INTO qc_case(division_id,lot_id,result,disposition,inspected_at,evidence)
    VALUES(alkes_id,lot_release,'PASS','RELEASE',now(),'{"test":"passed"}');

  INSERT INTO stock_event(division_id,product_id,lot_id,event_type,source_ref,quantity_delta,idempotency_key)
    VALUES(alkes_id,product_id,lot_release,'QC_RELEASE','GRN-001',100,'wave2-stock-001');

  -- Duplicate stock event must fail on its unique idempotency key.
  BEGIN
    INSERT INTO stock_event(division_id,product_id,lot_id,event_type,source_ref,quantity_delta,idempotency_key)
      VALUES(alkes_id,product_id,lot_release,'QC_RELEASE','GRN-001',100,'wave2-stock-001');
    RAISE EXCEPTION 'ASSERTION FAILED: duplicate stock idempotency key was accepted';
  EXCEPTION WHEN unique_violation THEN
    NULL;
  END;

  -- FEFO candidate set must exclude quarantined stock and lots below shelf-life threshold.
  SELECT count(*) INTO got_count FROM inventory_lot l
    WHERE l.division_id=alkes_id AND l.product_id='51000000-0000-0000-0000-000000000001'
      AND l.status='RELEASED' AND l.available_qty>0
      AND l.expires_on >= CURRENT_DATE+90;
  IF got_count <> 1 THEN
    RAISE EXCEPTION 'ASSERTION FAILED: FEFO eligible lot count %, expected 1', got_count;
  END IF;
  IF EXISTS (SELECT 1 FROM inventory_lot WHERE id=lot_quarantine AND status='RELEASED') THEN
    RAISE EXCEPTION 'ASSERTION FAILED: quarantined lot appeared as released';
  END IF;

  INSERT INTO student(id,division_id,student_code,display_name,status)
    VALUES(student_id,cadas_id,'STD-001','Student Test','ACTIVE');
  INSERT INTO guardian(id,division_id,display_name,phone,email)
    VALUES('72000000-0000-0000-0000-000000000001',cadas_id,'Guardian Test','0800000000','guardian@example.invalid');
  INSERT INTO student_guardian(division_id,student_id,guardian_id,relationship,is_primary)
    VALUES(cadas_id,student_id,'72000000-0000-0000-0000-000000000001','PARENT',true);
  INSERT INTO service_package(id,division_id,code,name)
    VALUES(package_id,cadas_id,'PKG-01','Monthly Package');
  INSERT INTO enrollment(division_id,student_id,package_id,starts_on,status)
    VALUES(cadas_id,student_id,package_id,CURRENT_DATE,'ACTIVE');
  INSERT INTO finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total)
    VALUES(invoice_id,cadas_id,'INV-001',student_id,CURRENT_DATE,CURRENT_DATE+7,'ISSUED',500000,100000,0,400000);
  INSERT INTO finance_invoice_line(division_id,invoice_id,description,quantity,unit_price,line_total,cost_center_id)
    VALUES(cadas_id,invoice_id,'Valid CADAS line',1,400000,400000,cadas_cc);

  -- Cross-division cost center reference must fail at the database boundary.
  BEGIN
    INSERT INTO finance_invoice_line(division_id,invoice_id,description,quantity,unit_price,line_total,cost_center_id)
      VALUES(cadas_id,invoice_id,'Cross division line',1,100000,100000,alkes_cc);
    RAISE EXCEPTION 'ASSERTION FAILED: cross-division cost center reference was accepted';
  EXCEPTION WHEN foreign_key_violation THEN
    NULL;
  END;

  -- Student/guardian cross-division link must fail.
  BEGIN
    INSERT INTO guardian(id,division_id,display_name)
      VALUES('72000000-0000-0000-0000-000000000002',alkes_id,'Wrong Division Guardian');
    INSERT INTO student_guardian(division_id,student_id,guardian_id,relationship)
      VALUES(cadas_id,student_id,'72000000-0000-0000-0000-000000000002','PARENT');
    RAISE EXCEPTION 'ASSERTION FAILED: cross-division guardian link was accepted';
  EXCEPTION WHEN foreign_key_violation THEN
    NULL;
  END;

  INSERT INTO payment_receipt(id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key)
    VALUES(receipt_id,cadas_id,'RCPT-001','STD-001',250000,now(),'CONFIRMED','wave2-payment-001');
  INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
    VALUES(cadas_id,receipt_id,invoice_id,250000);


  -- A confirmed receipt may not be over-allocated across multiple invoices.
  INSERT INTO finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,total)
    VALUES('92000000-0000-0000-0000-000000000001',cadas_id,'INV-002',student_id,CURRENT_DATE,CURRENT_DATE+7,'ISSUED',100000,100000);
  BEGIN
    INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
      VALUES(cadas_id,receipt_id,'92000000-0000-0000-0000-000000000001',1);
    RAISE EXCEPTION 'ASSERTION FAILED: receipt over-allocation was accepted';
  EXCEPTION WHEN check_violation THEN
    NULL;
  END;

  -- An invoice may not be over-allocated by a second confirmed receipt.
  INSERT INTO payment_receipt(id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key)
    VALUES('a2000000-0000-0000-0000-000000000001',cadas_id,'RCPT-002','STD-001',200000,now(),'CONFIRMED','wave2-payment-002');
  BEGIN
    INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
      VALUES(cadas_id,'a2000000-0000-0000-0000-000000000001',invoice_id,150001);
    RAISE EXCEPTION 'ASSERTION FAILED: invoice over-allocation was accepted';
  EXCEPTION WHEN check_violation THEN
    NULL;
  END;

  INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
    VALUES(cadas_id,'a2000000-0000-0000-0000-000000000001','92000000-0000-0000-0000-000000000001',1000);

  -- Allocation rows cannot be edited or deleted; corrections are compensating events.
  BEGIN
    UPDATE payment_allocation pa SET amount=1 WHERE pa.receipt_id='a2000000-0000-0000-0000-000000000001' AND pa.invoice_id='92000000-0000-0000-0000-000000000001';
    RAISE EXCEPTION 'ASSERTION FAILED: payment allocation update was accepted';
  EXCEPTION WHEN check_violation THEN
    NULL;
  END;

  -- Duplicate receipt/invoice allocation must fail.
  BEGIN
    INSERT INTO payment_allocation(division_id,receipt_id,invoice_id,amount)
      VALUES(cadas_id,'a2000000-0000-0000-0000-000000000001','92000000-0000-0000-0000-000000000001',1000);
    RAISE EXCEPTION 'ASSERTION FAILED: duplicate payment allocation was accepted';
  EXCEPTION WHEN unique_violation THEN
    NULL;
  END;

  -- Scholarship percentage over 100 must fail.
  BEGIN
    INSERT INTO scholarship_award(division_id,student_id,award_type,award_value,starts_on)
      VALUES(cadas_id,student_id,'PERCENT',101,CURRENT_DATE);
    RAISE EXCEPTION 'ASSERTION FAILED: scholarship above 100 percent was accepted';
  EXCEPTION WHEN check_violation THEN
    NULL;
  END;

  INSERT INTO scholarship_award(division_id,student_id,award_type,award_value,starts_on)
    VALUES(cadas_id,student_id,'PERCENT',20,CURRENT_DATE);

  INSERT INTO tutor_contract(id,division_id,tutor_ref,compensation_basis,rate,starts_on)
    VALUES(tutor_contract_id,cadas_id,'TUTOR-001','PER_SESSION',75000,CURRENT_DATE);
  INSERT INTO tutor_worklog(id,division_id,contract_id,work_ref,work_date,quantity,status)
    VALUES(worklog_id,cadas_id,tutor_contract_id,'SESSION-001',CURRENT_DATE,1,'VERIFIED');
  INSERT INTO tutor_payable(division_id,worklog_id,gross_amount,withholding_amount,net_amount,status)
    VALUES(cadas_id,worklog_id,75000,0,75000,'DRAFT');

  -- Withholding cannot exceed gross tutor payable.
  BEGIN
    INSERT INTO tutor_payable(division_id,worklog_id,gross_amount,withholding_amount,net_amount,status)
      VALUES(cadas_id,worklog_id,75000,75001,-1,'DRAFT');
    RAISE EXCEPTION 'ASSERTION FAILED: negative tutor net payable was accepted';
  EXCEPTION WHEN check_violation THEN
    NULL;
  END;

  INSERT INTO operating_expense(division_id,cost_center_id,expense_ref,expense_date,category,amount,status)
    VALUES(cadas_id,cadas_cc,'EXP-001',CURRENT_DATE,'OFFICE',50000,'SUBMITTED');

  INSERT INTO recall_case(id,division_id,recall_code,reason,status)
    VALUES(recall_id,alkes_id,'RECALL-001','Test recall','OPEN');
  INSERT INTO recall_lot(division_id,recall_id,lot_id)
    VALUES(alkes_id,recall_id,lot_release);

  INSERT INTO accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,status)
    VALUES(company_id,cadas_id,'INVOICE',invoice_id,'INVOICE_ISSUED','wave2-outbox-001','{"invoice":"INV-001"}','PENDING');

  -- Count the complete fixture set; these rows are all rolled back at script end.
  SELECT count(*) INTO got_count FROM accounting_outbox
    WHERE idempotency_key='wave2-outbox-001' AND division_id=cadas_id;
  IF got_count <> 1 THEN
    RAISE EXCEPTION 'ASSERTION FAILED: accounting outbox event missing';
  END IF;
END
$wave2$;

ROLLBACK;
