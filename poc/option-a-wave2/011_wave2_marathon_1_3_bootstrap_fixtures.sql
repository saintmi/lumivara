-- Bootstrap fixtures inserted before the Wave 2 RLS migration is enabled.
-- Disposable acceptance branch only.
INSERT INTO wave2_option_a.company(id,legal_name,tax_id)
VALUES ('11000000-0000-0000-0000-000000000001','PT Lumivara Wave2 Acceptance','99.999.999.9-999.999');
INSERT INTO wave2_option_a.division(id,company_id,code,name) VALUES
 ('21000000-0000-0000-0000-000000000001','11000000-0000-0000-0000-000000000001','ALKES','Supplier Alkes'),
 ('21000000-0000-0000-0000-000000000002','11000000-0000-0000-0000-000000000001','CADAS','CADAS');
INSERT INTO wave2_option_a.cost_center(id,division_id,code,name) VALUES
 ('31000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','WH','Warehouse'),
 ('31000000-0000-0000-0000-000000000002','21000000-0000-0000-0000-000000000002','TUTOR','Tutor Operations');
INSERT INTO wave2_option_a.actor(id,email,display_name,owner_scope) VALUES
 ('41000000-0000-0000-0000-000000000001','alkes-ops@example.invalid','Alkes Operations',false),
 ('41000000-0000-0000-0000-000000000002','cadas-finance@example.invalid','CADAS Finance',false),
 ('41000000-0000-0000-0000-000000000003','owner@example.invalid','Owner Read Only',true);
INSERT INTO wave2_option_a.actor_division_access(actor_id,division_id,access_level) VALUES
 ('41000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','OPERATIONS'),
 ('41000000-0000-0000-0000-000000000002','21000000-0000-0000-0000-000000000002','FINANCE');
INSERT INTO wave2_option_a.supplier(id,division_id,supplier_code,legal_name) VALUES
 ('51000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','SUP-A','Supplier Alkes'),
 ('51000000-0000-0000-0000-000000000002','21000000-0000-0000-0000-000000000002','SUP-C','Cross Division Fixture');
INSERT INTO wave2_option_a.product(id,division_id,sku,name,tracking_mode,uom,min_remaining_shelf_days)
VALUES ('61000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','ALK-TEST','Test Product','LOT','box',30);
INSERT INTO wave2_option_a.warehouse(id,division_id,code,name,role)
VALUES ('71000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','REL','Released','RELEASED');
INSERT INTO wave2_option_a.inventory_lot(id,division_id,product_id,supplier_id,lot_code,expires_on,status,received_qty,available_qty)
VALUES ('81000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','61000000-0000-0000-0000-000000000001','51000000-0000-0000-0000-000000000001','LOT-TEST',CURRENT_DATE+180,'RELEASED',20,20);
INSERT INTO wave2_option_a.student(id,division_id,student_code,display_name,status)
VALUES ('91000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000002','STD-TEST','Student Test','ACTIVE');
INSERT INTO wave2_option_a.service_package(id,division_id,code,name)
VALUES ('a1000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000002','PKG-TEST','Monthly Test Package');
INSERT INTO wave2_option_a.enrollment(id,division_id,student_id,package_id,starts_on,status)
VALUES ('b1000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000002','91000000-0000-0000-0000-000000000001','a1000000-0000-0000-0000-000000000001',CURRENT_DATE,'ACTIVE');
INSERT INTO wave2_option_a.finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total)
VALUES ('c1000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000002','INV-TEST','91000000-0000-0000-0000-000000000001',CURRENT_DATE,CURRENT_DATE+7,'ISSUED',1000,0,0,1000);
INSERT INTO wave2_option_a.payment_receipt(id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key)
VALUES ('d1000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000002','RCPT-TEST','TEST-PAYER',1000,now(),'CONFIRMED','w2-acceptance-receipt');
