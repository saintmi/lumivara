#!/usr/bin/env bash
set -euo pipefail

# Run after Wave 2 SQL acceptance under a disposable PostgreSQL 18 database.
# The script opens independent psql sessions to force row-lock contention.
psql -X -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000001',false);
INSERT INTO wave2_option_a.inventory_lot(
  id,division_id,product_id,supplier_id,lot_code,expires_on,status,received_qty,available_qty
) VALUES (
  '82000000-0000-0000-0000-000000000009',
  '21000000-0000-0000-0000-000000000001',
  '61000000-0000-0000-0000-000000000001',
  '51000000-0000-0000-0000-000000000001',
  'LOT-M9-CONCURRENCY',CURRENT_DATE+300,'RELEASED',10,10
);
INSERT INTO wave2_option_a.warehouse_balance(
  division_id,warehouse_id,product_id,lot_id,on_hand_qty,reserved_qty
) VALUES (
  '21000000-0000-0000-0000-000000000001',
  '71000000-0000-0000-0000-000000000001',
  '61000000-0000-0000-0000-000000000001',
  '82000000-0000-0000-0000-000000000009',10,0
);
SQL

reserve_a() {
  psql -X -q -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000001',false);
SELECT wave2_option_a.create_stock_reservation(
 '21000000-0000-0000-0000-000000000001','RSV-M9-A','CONCURRENCY-A',
 '71000000-0000-0000-0000-000000000001','61000000-0000-0000-0000-000000000001',
 '82000000-0000-0000-0000-000000000009',6,'reservation-m9-concurrency-a',now()+interval '1 day'
);
SQL
}
reserve_b() {
  psql -X -q -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000001',false);
SELECT wave2_option_a.create_stock_reservation(
 '21000000-0000-0000-0000-000000000001','RSV-M9-B','CONCURRENCY-B',
 '71000000-0000-0000-0000-000000000001','61000000-0000-0000-0000-000000000001',
 '82000000-0000-0000-0000-000000000009',6,'reservation-m9-concurrency-b',now()+interval '1 day'
);
SQL
}
reserve_a >/tmp/w2-m9-stock-a.log 2>&1 & STOCK_A=$!
reserve_b >/tmp/w2-m9-stock-b.log 2>&1 & STOCK_B=$!
set +e
wait "$STOCK_A"; STOCK_A_STATUS=$?
wait "$STOCK_B"; STOCK_B_STATUS=$?
set -e
if [[ "$STOCK_A_STATUS" -eq "$STOCK_B_STATUS" ]]; then
  cat /tmp/w2-m9-stock-a.log /tmp/w2-m9-stock-b.log
  echo "Expected exactly one stock reservation success and one ceiling rejection" >&2
  exit 1
fi
STOCK_RESERVED=$(psql -X -qAt -v ON_ERROR_STOP=1 -c "SELECT reserved_qty FROM wave2_option_a.warehouse_balance WHERE lot_id='82000000-0000-0000-0000-000000000009'")
[[ "$STOCK_RESERVED" == "6.0000" ]] || { echo "Unexpected concurrent stock reservation total: $STOCK_RESERVED" >&2; exit 1; }

# Two independent allocations compete for the same confirmed receipt ceiling.
psql -X -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false);
INSERT INTO wave2_option_a.finance_invoice(id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total)
VALUES
 ('c9000000-0000-0000-0000-000000000009','21000000-0000-0000-0000-000000000002','INV-M9-A','91000000-0000-0000-0000-000000000001',CURRENT_DATE,CURRENT_DATE+7,'ISSUED',100,0,0,100),
 ('c9000000-0000-0000-0000-000000000010','21000000-0000-0000-0000-000000000002','INV-M9-B','91000000-0000-0000-0000-000000000001',CURRENT_DATE,CURRENT_DATE+7,'ISSUED',100,0,0,100);
INSERT INTO wave2_option_a.payment_receipt(id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key)
VALUES('d9000000-0000-0000-0000-000000000009','21000000-0000-0000-0000-000000000002','RCPT-M9','M9-PAYER',100,now(),'CONFIRMED','receipt-m9-concurrency-0001');
SQL
allocation_a() {
  psql -X -q -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false);
INSERT INTO wave2_option_a.payment_allocation(division_id,receipt_id,invoice_id,amount)
VALUES('21000000-0000-0000-0000-000000000002','d9000000-0000-0000-0000-000000000009','c9000000-0000-0000-0000-000000000009',80);
SQL
}
allocation_b() {
  psql -X -q -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false);
INSERT INTO wave2_option_a.payment_allocation(division_id,receipt_id,invoice_id,amount)
VALUES('21000000-0000-0000-0000-000000000002','d9000000-0000-0000-0000-000000000009','c9000000-0000-0000-0000-000000000010',80);
SQL
}
allocation_a >/tmp/w2-m9-payment-a.log 2>&1 & PAY_A=$!
allocation_b >/tmp/w2-m9-payment-b.log 2>&1 & PAY_B=$!
set +e
wait "$PAY_A"; PAY_A_STATUS=$?
wait "$PAY_B"; PAY_B_STATUS=$?
set -e
if [[ "$PAY_A_STATUS" -eq "$PAY_B_STATUS" ]]; then
  cat /tmp/w2-m9-payment-a.log /tmp/w2-m9-payment-b.log
  echo "Expected exactly one allocation success and one receipt-ceiling rejection" >&2
  exit 1
fi
ALLOCATED=$(psql -X -qAt -v ON_ERROR_STOP=1 -c "SELECT COALESCE(sum(amount),0) FROM wave2_option_a.payment_allocation WHERE receipt_id='d9000000-0000-0000-0000-000000000009'")
[[ "$ALLOCATED" == "80.00" ]] || { echo "Unexpected concurrent payment allocation total: $ALLOCATED" >&2; exit 1; }

# Scholarship quota update must allow one of two competing 60-unit awards against 100.
psql -X -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false);
INSERT INTO wave2_option_a.scholarship_program(id,division_id,program_code,name,starts_on,quota_amount,status)
VALUES('e9000000-0000-0000-0000-000000000009','21000000-0000-0000-0000-000000000002','SCH-M9','M9 concurrency',CURRENT_DATE,100,'ACTIVE');
SQL
scholarship_a() {
  psql -X -qAt -v ON_ERROR_STOP=1 -c "SET ROLE wave2_app_test; SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false); SELECT wave2_option_a.reserve_scholarship_quota('e9000000-0000-0000-0000-000000000009','21000000-0000-0000-0000-000000000002',60)"
}
scholarship_a >/tmp/w2-m9-scholarship-a.log 2>&1 & SCH_A=$!
scholarship_a >/tmp/w2-m9-scholarship-b.log 2>&1 & SCH_B=$!
wait "$SCH_A"
wait "$SCH_B"
SA=$(tail -n1 /tmp/w2-m9-scholarship-a.log)
SB=$(tail -n1 /tmp/w2-m9-scholarship-b.log)
if ! { [[ "$SA" == "t" && "$SB" == "f" ]] || [[ "$SA" == "f" && "$SB" == "t" ]]; }; then
  cat /tmp/w2-m9-scholarship-a.log /tmp/w2-m9-scholarship-b.log
  echo "Expected exactly one scholarship quota reservation success" >&2
  exit 1
fi
QUOTA_USED=$(psql -X -qAt -v ON_ERROR_STOP=1 -c "SELECT consumed_amount FROM wave2_option_a.scholarship_program WHERE id='e9000000-0000-0000-0000-000000000009'")
[[ "$QUOTA_USED" == "60.00" ]] || { echo "Unexpected scholarship quota consumption: $QUOTA_USED" >&2; exit 1; }

# Two concurrent SKIP LOCKED claims must return distinct outbox event ids.
psql -X -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000001',false);
INSERT INTO wave2_option_a.accounting_outbox(company_id,division_id,source_type,source_id,event_type,idempotency_key,payload,payload_hash,status)
VALUES
 ('11000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','M9_CONCURRENCY','a9000000-0000-0000-0000-000000000009','M9_TEST','m9-outbox-a','{"test":"a"}',md5('{"test": "a"}'),'PENDING'),
 ('11000000-0000-0000-0000-000000000001','21000000-0000-0000-0000-000000000001','M9_CONCURRENCY','a9000000-0000-0000-0000-000000000010','M9_TEST','m9-outbox-b','{"test":"b"}',md5('{"test": "b"}'),'PENDING');
SQL
claim_outbox() {
  psql -X -qAt -v ON_ERROR_STOP=1 -c "SET ROLE wave2_app_test; SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000001',false); SELECT id FROM wave2_option_a.claim_accounting_outbox('21000000-0000-0000-0000-000000000001',1)"
}
claim_outbox >/tmp/w2-m9-outbox-a.log 2>&1 & OUT_A=$!
claim_outbox >/tmp/w2-m9-outbox-b.log 2>&1 & OUT_B=$!
wait "$OUT_A"
wait "$OUT_B"
OA=$(tail -n1 /tmp/w2-m9-outbox-a.log)
OB=$(tail -n1 /tmp/w2-m9-outbox-b.log)
if [[ -z "$OA" || -z "$OB" || "$OA" == "$OB" ]]; then
  cat /tmp/w2-m9-outbox-a.log /tmp/w2-m9-outbox-b.log
  echo "Expected two distinct SKIP LOCKED outbox claims" >&2
  exit 1
fi

echo "PASS: concurrent stock reservation ceiling (one success/one rejection)"
echo "PASS: concurrent payment receipt allocation ceiling (one success/one rejection)"
echo "PASS: concurrent scholarship quota ceiling (one success/one false)"
echo "PASS: concurrent outbox SKIP LOCKED claims returned distinct events"


# Concurrent reversals may not exceed the allocation balance.
psql -X -v ON_ERROR_STOP=1 <<'SQL'
SET ROLE wave2_app_test;
SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false);
INSERT INTO wave2_option_a.finance_invoice(
 id,division_id,invoice_no,student_id,issued_on,due_on,status,subtotal,discount_total,tax_total,total
) VALUES(
 'c9000000-0000-0000-0000-000000000012','21000000-0000-0000-0000-000000000002',
 'INV-M9-REVERSAL','91000000-0000-0000-0000-000000000001',
 CURRENT_DATE,CURRENT_DATE+7,'PAID',100,0,0,100
);
INSERT INTO wave2_option_a.payment_receipt(
 id,division_id,receipt_no,payer_ref,amount,received_at,status,idempotency_key
) VALUES(
 'd9000000-0000-0000-0000-000000000012','21000000-0000-0000-0000-000000000002',
 'RCPT-M9-REVERSAL','M9-REVERSAL',100,now(),'CONFIRMED','receipt-m9-reversal-0001'
);
INSERT INTO wave2_option_a.payment_allocation(division_id,receipt_id,invoice_id,amount)
VALUES(
 '21000000-0000-0000-0000-000000000002',
 'd9000000-0000-0000-0000-000000000012',
 'c9000000-0000-0000-0000-000000000012',100
);
SQL
reverse_a() {
  psql -X -q -v ON_ERROR_STOP=1 -c "SET ROLE wave2_app_test; SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false); SELECT wave2_option_a.reverse_payment_allocation((SELECT id FROM wave2_option_a.payment_allocation WHERE invoice_id='c9000000-0000-0000-0000-000000000012'),'21000000-0000-0000-0000-000000000002',70,'concurrent reversal A','m9-reversal-race-a-0001')"
}
reverse_b() {
  psql -X -q -v ON_ERROR_STOP=1 -c "SET ROLE wave2_app_test; SELECT set_config('app.actor_id','41000000-0000-0000-0000-000000000002',false); SELECT wave2_option_a.reverse_payment_allocation((SELECT id FROM wave2_option_a.payment_allocation WHERE invoice_id='c9000000-0000-0000-0000-000000000012'),'21000000-0000-0000-0000-000000000002',70,'concurrent reversal B','m9-reversal-race-b-0001')"
}
reverse_a >/tmp/w2-m9-reversal-a.log 2>&1 & REV_A=$!
reverse_b >/tmp/w2-m9-reversal-b.log 2>&1 & REV_B=$!
set +e
wait "$REV_A"; REV_A_STATUS=$?
wait "$REV_B"; REV_B_STATUS=$?
set -e
if [[ "$REV_A_STATUS" -eq "$REV_B_STATUS" ]]; then
  cat /tmp/w2-m9-reversal-a.log /tmp/w2-m9-reversal-b.log
  echo "Expected exactly one concurrent 70-unit reversal to succeed against allocation 100" >&2
  exit 1
fi
REVERSED=$(psql -X -qAt -v ON_ERROR_STOP=1 -c "SELECT COALESCE(sum(amount),0) FROM wave2_option_a.payment_allocation_reversal WHERE allocation_id=(SELECT id FROM wave2_option_a.payment_allocation WHERE invoice_id='c9000000-0000-0000-0000-000000000012')")
[[ "$REVERSED" == "70.00" ]] || { echo "Concurrent reversal exceeded allocation ceiling: $REVERSED" >&2; exit 1; }

echo "PASS: concurrent payment reversal ceiling (one success/one rejection)"
