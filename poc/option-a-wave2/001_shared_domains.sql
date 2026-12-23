-- Disposable Wave 2 schema prototype for Neon PostgreSQL 18.
-- NOT a production migration. Run only in an isolated database/schema.
CREATE SCHEMA wave2_option_a;

CREATE TABLE wave2_option_a.company (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  legal_name text NOT NULL,
  tax_id text UNIQUE,
  currency char(3) NOT NULL DEFAULT 'IDR'
);
CREATE TABLE wave2_option_a.division (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id uuid NOT NULL REFERENCES wave2_option_a.company(id),
  code text NOT NULL,
  name text NOT NULL,
  UNIQUE(company_id, code),
  UNIQUE(id, company_id)
);
CREATE TABLE wave2_option_a.cost_center (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  code text NOT NULL,
  name text NOT NULL,
  UNIQUE(division_id, code),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.actor (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text NOT NULL UNIQUE,
  display_name text NOT NULL,
  owner_scope boolean NOT NULL DEFAULT false,
  active boolean NOT NULL DEFAULT true
);
CREATE TABLE wave2_option_a.actor_division_access (
  actor_id uuid NOT NULL REFERENCES wave2_option_a.actor(id),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  access_level text NOT NULL CHECK(access_level IN ('OPERATIONS','FINANCE','READ_ONLY')),
  PRIMARY KEY(actor_id, division_id, access_level)
);
CREATE TABLE wave2_option_a.supplier (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  supplier_code text NOT NULL,
  legal_name text NOT NULL,
  UNIQUE(division_id, supplier_code),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.product (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  sku text NOT NULL,
  name text NOT NULL,
  tracking_mode text NOT NULL CHECK(tracking_mode IN ('NONE','LOT','SERIAL','LOT_AND_SERIAL')),
  uom text NOT NULL,
  min_remaining_shelf_days integer NOT NULL DEFAULT 0 CHECK(min_remaining_shelf_days >= 0),
  UNIQUE(division_id, sku),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.warehouse (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  code text NOT NULL,
  name text NOT NULL,
  role text NOT NULL CHECK(role IN ('RECEIVING','QUARANTINE','RELEASED','RETURNS','SERVICE')),
  UNIQUE(division_id, code),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.inventory_lot (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  product_id uuid NOT NULL,
  supplier_id uuid,
  lot_code text NOT NULL,
  manufactured_on date,
  expires_on date,
  status text NOT NULL CHECK(status IN ('QUARANTINE','RELEASED','BLOCKED','RECALLED','EXPIRED')),
  received_qty numeric(18,4) NOT NULL CHECK(received_qty > 0),
  available_qty numeric(18,4) NOT NULL DEFAULT 0 CHECK(available_qty >= 0 AND available_qty <= received_qty),
  UNIQUE(division_id, product_id, lot_code),
  UNIQUE(id, division_id),
  FOREIGN KEY(product_id, division_id) REFERENCES wave2_option_a.product(id, division_id),
  FOREIGN KEY(supplier_id, division_id) REFERENCES wave2_option_a.supplier(id, division_id),
  CHECK(expires_on IS NULL OR manufactured_on IS NULL OR expires_on >= manufactured_on)
);
CREATE TABLE wave2_option_a.serial_asset (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  serial_number text NOT NULL,
  lifecycle_status text NOT NULL CHECK(lifecycle_status IN ('RECEIVED','QUARANTINE','AVAILABLE','DELIVERED','INSTALLED','IN_SERVICE','RETURNED','RETIRED','RECALLED')),
  UNIQUE(division_id, product_id, serial_number),
  UNIQUE(id, division_id),
  FOREIGN KEY(product_id, division_id) REFERENCES wave2_option_a.product(id, division_id),
  FOREIGN KEY(lot_id, division_id) REFERENCES wave2_option_a.inventory_lot(id, division_id)
);
CREATE TABLE wave2_option_a.qc_case (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  lot_id uuid NOT NULL,
  result text NOT NULL CHECK(result IN ('PENDING','PASS','FAIL')),
  disposition text CHECK(disposition IN ('RELEASE','REJECT','REWORK','RETURN_TO_SUPPLIER')),
  inspected_at timestamptz,
  evidence jsonb NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE(id, division_id),
  FOREIGN KEY(lot_id, division_id) REFERENCES wave2_option_a.inventory_lot(id, division_id),
  CHECK((result = 'PENDING' AND disposition IS NULL) OR (result <> 'PENDING' AND disposition IS NOT NULL))
);
CREATE TABLE wave2_option_a.stock_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  product_id uuid NOT NULL,
  lot_id uuid,
  serial_id uuid,
  event_type text NOT NULL CHECK(event_type IN ('RECEIPT_STAGED','QC_RELEASE','QC_REJECT','TRANSFER','PICK','DELIVERY','RETURN','RECALL_BLOCK','ADJUSTMENT')),
  source_ref text NOT NULL,
  quantity_delta numeric(18,4) NOT NULL,
  idempotency_key text NOT NULL UNIQUE,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  FOREIGN KEY(product_id, division_id) REFERENCES wave2_option_a.product(id, division_id),
  FOREIGN KEY(lot_id, division_id) REFERENCES wave2_option_a.inventory_lot(id, division_id),
  FOREIGN KEY(serial_id, division_id) REFERENCES wave2_option_a.serial_asset(id, division_id)
);
CREATE TABLE wave2_option_a.recall_case (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  recall_code text NOT NULL,
  reason text NOT NULL,
  status text NOT NULL CHECK(status IN ('OPEN','INVESTIGATING','ACTION_REQUIRED','CLOSED')),
  UNIQUE(division_id, recall_code),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.recall_lot (
  division_id uuid NOT NULL,
  recall_id uuid NOT NULL,
  lot_id uuid NOT NULL,
  PRIMARY KEY(recall_id, lot_id),
  FOREIGN KEY(recall_id, division_id) REFERENCES wave2_option_a.recall_case(id, division_id),
  FOREIGN KEY(lot_id, division_id) REFERENCES wave2_option_a.inventory_lot(id, division_id)
);
CREATE TABLE wave2_option_a.student (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  student_code text NOT NULL,
  display_name text NOT NULL,
  status text NOT NULL CHECK(status IN ('ACTIVE','PAUSED','ALUMNI','INACTIVE')),
  UNIQUE(division_id, student_code),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.guardian (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  display_name text NOT NULL,
  phone text,
  email text,
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.student_guardian (
  division_id uuid NOT NULL,
  student_id uuid NOT NULL,
  guardian_id uuid NOT NULL,
  relationship text NOT NULL,
  is_primary boolean NOT NULL DEFAULT false,
  PRIMARY KEY(student_id, guardian_id),
  FOREIGN KEY(student_id, division_id) REFERENCES wave2_option_a.student(id, division_id),
  FOREIGN KEY(guardian_id, division_id) REFERENCES wave2_option_a.guardian(id, division_id)
);
CREATE TABLE wave2_option_a.service_package (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  code text NOT NULL,
  name text NOT NULL,
  UNIQUE(division_id, code),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.enrollment (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  student_id uuid NOT NULL,
  package_id uuid NOT NULL,
  starts_on date NOT NULL,
  ends_on date,
  status text NOT NULL CHECK(status IN ('ACTIVE','PAUSED','ENDED')),
  FOREIGN KEY(student_id, division_id) REFERENCES wave2_option_a.student(id, division_id),
  FOREIGN KEY(package_id, division_id) REFERENCES wave2_option_a.service_package(id, division_id),
  CHECK(ends_on IS NULL OR ends_on >= starts_on)
);
CREATE TABLE wave2_option_a.finance_invoice (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  invoice_no text NOT NULL,
  student_id uuid,
  issued_on date NOT NULL,
  due_on date NOT NULL,
  status text NOT NULL CHECK(status IN ('DRAFT','ISSUED','PART_PAID','PAID','VOID')),
  subtotal numeric(18,2) NOT NULL CHECK(subtotal >= 0),
  discount_total numeric(18,2) NOT NULL DEFAULT 0 CHECK(discount_total >= 0),
  tax_total numeric(18,2) NOT NULL DEFAULT 0 CHECK(tax_total >= 0),
  total numeric(18,2) NOT NULL CHECK(total = subtotal - discount_total + tax_total),
  UNIQUE(division_id, invoice_no),
  UNIQUE(id, division_id),
  FOREIGN KEY(student_id, division_id) REFERENCES wave2_option_a.student(id, division_id),
  CHECK(due_on >= issued_on)
);
CREATE TABLE wave2_option_a.finance_invoice_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  invoice_id uuid NOT NULL,
  description text NOT NULL,
  quantity numeric(18,4) NOT NULL CHECK(quantity > 0),
  unit_price numeric(18,2) NOT NULL CHECK(unit_price >= 0),
  line_total numeric(18,2) NOT NULL CHECK(line_total = round(quantity * unit_price, 2)),
  cost_center_id uuid,
  FOREIGN KEY(invoice_id, division_id) REFERENCES wave2_option_a.finance_invoice(id, division_id),
  FOREIGN KEY(cost_center_id, division_id) REFERENCES wave2_option_a.cost_center(id, division_id)
);
CREATE TABLE wave2_option_a.payment_receipt (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  receipt_no text NOT NULL,
  payer_ref text NOT NULL,
  amount numeric(18,2) NOT NULL CHECK(amount > 0),
  received_at timestamptz NOT NULL,
  status text NOT NULL CHECK(status IN ('CONFIRMED','REVERSED')),
  idempotency_key text NOT NULL UNIQUE,
  UNIQUE(division_id, receipt_no),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.payment_allocation (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  receipt_id uuid NOT NULL,
  invoice_id uuid NOT NULL,
  amount numeric(18,2) NOT NULL CHECK(amount > 0),
  FOREIGN KEY(receipt_id, division_id) REFERENCES wave2_option_a.payment_receipt(id, division_id),
  FOREIGN KEY(invoice_id, division_id) REFERENCES wave2_option_a.finance_invoice(id, division_id),
  UNIQUE(receipt_id, invoice_id)
);
CREATE TABLE wave2_option_a.scholarship_award (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  student_id uuid NOT NULL,
  award_type text NOT NULL CHECK(award_type IN ('PERCENT','FIXED')),
  award_value numeric(18,2) NOT NULL CHECK(award_value > 0),
  starts_on date NOT NULL,
  ends_on date,
  FOREIGN KEY(student_id, division_id) REFERENCES wave2_option_a.student(id, division_id),
  CHECK(ends_on IS NULL OR ends_on >= starts_on),
  CHECK(award_type <> 'PERCENT' OR award_value <= 100)
);
CREATE TABLE wave2_option_a.tutor_contract (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  tutor_ref text NOT NULL,
  compensation_basis text NOT NULL CHECK(compensation_basis IN ('PER_SESSION','PER_TASK','FIXED_PERIOD','PERCENT_REVENUE')),
  rate numeric(18,2) NOT NULL CHECK(rate >= 0),
  starts_on date NOT NULL,
  ends_on date,
  UNIQUE(id, division_id),
  CHECK(ends_on IS NULL OR ends_on >= starts_on)
);
CREATE TABLE wave2_option_a.tutor_worklog (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  contract_id uuid NOT NULL,
  work_ref text NOT NULL,
  work_date date NOT NULL,
  quantity numeric(18,4) NOT NULL CHECK(quantity > 0),
  status text NOT NULL CHECK(status IN ('DRAFT','VERIFIED','PAYABLE','PAID','VOID')),
  FOREIGN KEY(contract_id, division_id) REFERENCES wave2_option_a.tutor_contract(id, division_id),
  UNIQUE(division_id, work_ref),
  UNIQUE(id, division_id)
);
CREATE TABLE wave2_option_a.tutor_payable (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  worklog_id uuid NOT NULL,
  gross_amount numeric(18,2) NOT NULL CHECK(gross_amount >= 0),
  withholding_amount numeric(18,2) NOT NULL DEFAULT 0 CHECK(withholding_amount >= 0),
  net_amount numeric(18,2) NOT NULL CHECK(net_amount = gross_amount - withholding_amount AND net_amount >= 0 AND withholding_amount <= gross_amount),
  status text NOT NULL CHECK(status IN ('DRAFT','APPROVED','PAID','VOID')),
  FOREIGN KEY(worklog_id, division_id) REFERENCES wave2_option_a.tutor_worklog(id, division_id),
  UNIQUE(worklog_id)
);
CREATE TABLE wave2_option_a.operating_expense (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES wave2_option_a.division(id),
  cost_center_id uuid,
  expense_ref text NOT NULL,
  expense_date date NOT NULL,
  category text NOT NULL,
  amount numeric(18,2) NOT NULL CHECK(amount >= 0),
  evidence_ref text,
  status text NOT NULL CHECK(status IN ('DRAFT','SUBMITTED','RECORDED','VOID')),
  FOREIGN KEY(cost_center_id, division_id) REFERENCES wave2_option_a.cost_center(id, division_id),
  UNIQUE(division_id, expense_ref)
);
CREATE TABLE wave2_option_a.accounting_outbox (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  company_id uuid NOT NULL,
  division_id uuid NOT NULL,
  source_type text NOT NULL,
  source_id uuid NOT NULL,
  event_type text NOT NULL,
  idempotency_key text NOT NULL UNIQUE,
  payload jsonb NOT NULL,
  status text NOT NULL CHECK(status IN ('PENDING','SENT','ACKNOWLEDGED','FAILED','REPLAY')),
  created_at timestamptz NOT NULL DEFAULT now(),
  acknowledged_at timestamptz,
  FOREIGN KEY(division_id, company_id) REFERENCES wave2_option_a.division(id, company_id)
);


-- Serialize receipt/invoice allocation and enforce hard ceilings at the DB boundary.
-- Allocation rows are immutable and corrections must be represented by explicit reversal events.
CREATE OR REPLACE FUNCTION wave2_option_a.enforce_payment_allocation_limits()
RETURNS trigger
LANGUAGE plpgsql
AS $wave2_fn$
DECLARE
  v_receipt_amount numeric(18,2);
  v_receipt_status text;
  v_invoice_total numeric(18,2);
  v_invoice_status text;
  v_receipt_allocated numeric(18,2);
  v_invoice_allocated numeric(18,2);
BEGIN
  IF TG_OP <> 'INSERT' THEN
    RAISE EXCEPTION 'payment allocations are immutable; create an auditable reversal instead'
      USING ERRCODE = '23514';
  END IF;

  SELECT amount, status INTO v_receipt_amount, v_receipt_status
    FROM wave2_option_a.payment_receipt
    WHERE id = NEW.receipt_id AND division_id = NEW.division_id
    FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'payment receipt not found in allocation division'
      USING ERRCODE = '23503';
  END IF;
  IF v_receipt_status <> 'CONFIRMED' THEN
    RAISE EXCEPTION 'only confirmed receipts may be allocated'
      USING ERRCODE = '23514';
  END IF;

  SELECT total, status INTO v_invoice_total, v_invoice_status
    FROM wave2_option_a.finance_invoice
    WHERE id = NEW.invoice_id AND division_id = NEW.division_id
    FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'invoice not found in allocation division'
      USING ERRCODE = '23503';
  END IF;
  IF v_invoice_status IN ('DRAFT','VOID') THEN
    RAISE EXCEPTION 'draft or void invoices may not receive payment allocations'
      USING ERRCODE = '23514';
  END IF;

  SELECT COALESCE(SUM(amount),0) INTO v_receipt_allocated
    FROM wave2_option_a.payment_allocation WHERE receipt_id = NEW.receipt_id;
  SELECT COALESCE(SUM(amount),0) INTO v_invoice_allocated
    FROM wave2_option_a.payment_allocation WHERE invoice_id = NEW.invoice_id;

  IF v_receipt_allocated + NEW.amount > v_receipt_amount THEN
    RAISE EXCEPTION 'allocation exceeds confirmed receipt balance'
      USING ERRCODE = '23514';
  END IF;
  IF v_invoice_allocated + NEW.amount > v_invoice_total THEN
    RAISE EXCEPTION 'allocation exceeds invoice outstanding balance'
      USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END;
$wave2_fn$;

CREATE TRIGGER trg_wave2_payment_allocation_limits
BEFORE INSERT OR UPDATE OR DELETE ON wave2_option_a.payment_allocation
FOR EACH ROW EXECUTE FUNCTION wave2_option_a.enforce_payment_allocation_limits();

CREATE INDEX ix_wave2_fefo ON wave2_option_a.inventory_lot(division_id, product_id, expires_on)
  WHERE status = 'RELEASED' AND available_qty > 0;
CREATE INDEX ix_wave2_invoice_aging ON wave2_option_a.finance_invoice(division_id, status, due_on);
CREATE INDEX ix_wave2_outbox_pending ON wave2_option_a.accounting_outbox(status, created_at)
  WHERE status IN ('PENDING','FAILED','REPLAY');
