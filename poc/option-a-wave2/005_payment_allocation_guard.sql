-- Apply this as a single CREATE FUNCTION statement, then create its trigger separately.
-- Disposable Wave 2 prototype only.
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
    RAISE EXCEPTION 'payment allocations are immutable and must be corrected with auditable reversal events'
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
