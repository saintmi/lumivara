BEGIN;

-- 0026_finance_subledger_billing.sql
--
-- Additive migration: AP/AR subledger documents, payments, allocations,
-- cash/bank accounts, bank statement lines with reconciliation, and
-- Owner-configured account mappings. Every row is bound to one division and one
-- legal entity by composite foreign keys and FORCED row-level security.
--
-- This migration creates structure only. It does NOT create a chart of accounts,
-- account mappings, legal/tax identity, tax rates, opening balances, cash/bank
-- accounts or any accounting posting. Those are supplied by the Owner through
-- the authenticated UI after login. Journals created from subledger records stay
-- drafts until an explicit audited posting action.
--
-- Rollback (only with Owner approval, in a maintenance window):
--   DROP TABLE finance.bank_statement_lines, finance.payment_allocations,
--   finance.payments, finance.subledger_lines, finance.subledger_documents,
--   finance.accounting_mappings, finance.bank_accounts;
--   DELETE FROM core.schema_migrations WHERE version='0026_finance_subledger_billing';
-- The widened journal entry_kind/status constraints are forward-compatible and
-- are left in place so no existing journal row is ever rewritten.

CREATE TABLE IF NOT EXISTS finance.bank_accounts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
  legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
  bank_account_code text NOT NULL CHECK (length(trim(bank_account_code)) BETWEEN 1 AND 40),
  bank_name text NOT NULL CHECK (length(trim(bank_name)) BETWEEN 1 AND 200),
  account_number_masked text NOT NULL CHECK (length(account_number_masked) BETWEEN 4 AND 40),
  currency_code text NOT NULL DEFAULT 'IDR' CHECK (currency_code ~ '^[A-Z]{3}$'),
  gl_account_id uuid NOT NULL,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, bank_account_code),
  UNIQUE (division_id, id),
  UNIQUE (division_id, legal_entity_id, id),
  UNIQUE (division_id, gl_account_id),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, gl_account_id)
    REFERENCES finance.accounts(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, gl_account_id)
    REFERENCES finance.accounts(division_id, id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS finance.accounting_mappings (
  division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
  legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
  mapping_key text NOT NULL
    CHECK (mapping_key IN ('receivable_control','payable_control','input_tax','output_tax')),
  account_id uuid NOT NULL,
  updated_by_subject text NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (division_id, mapping_key),
  UNIQUE (division_id, legal_entity_id, mapping_key),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, account_id)
    REFERENCES finance.accounts(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, account_id)
    REFERENCES finance.accounts(division_id, id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS finance.subledger_documents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
  legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
  document_number text NOT NULL CHECK (length(trim(document_number)) BETWEEN 1 AND 40),
  direction text NOT NULL CHECK (direction IN ('payable','receivable')),
  kind text NOT NULL CHECK (kind IN ('invoice','credit_note')),
  party_kind text NOT NULL CHECK (party_kind IN ('supplier','customer','student')),
  party_id uuid NOT NULL,
  party_name text NOT NULL CHECK (length(trim(party_name)) BETWEEN 1 AND 200),
  source_type text NOT NULL CHECK (
    source_type IN ('purchase_order','grn','sales_order','delivery_run','enrollment','manual')),
  source_id uuid,
  issue_date date NOT NULL,
  due_date date NOT NULL,
  currency_code text NOT NULL DEFAULT 'IDR' CHECK (currency_code ~ '^[A-Z]{3}$'),
  subtotal_amount numeric(18,2) NOT NULL DEFAULT 0 CHECK (subtotal_amount > 0),
  tax_amount numeric(18,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
  total_amount numeric(18,2) NOT NULL DEFAULT 0,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','issued','cancelled')),
  journal_entry_id uuid,
  idempotency_key text NOT NULL,
  notes text,
  created_by_subject text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, document_number),
  UNIQUE (division_id, id),
  UNIQUE (division_id, legal_entity_id, id),
  UNIQUE (division_id, idempotency_key),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, journal_entry_id)
    REFERENCES finance.journal_entries(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (journal_entry_id)
    REFERENCES finance.journal_entries(id) ON DELETE RESTRICT,
  CHECK (total_amount = subtotal_amount + tax_amount),
  CHECK (due_date >= issue_date),
  CHECK (status <> 'issued' OR journal_entry_id IS NOT NULL),
  CHECK ((source_type = 'manual') = (source_id IS NULL)),
  CHECK (direction <> 'payable' OR party_kind <> 'student')
);

CREATE TABLE IF NOT EXISTS finance.subledger_lines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
  legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
  document_id uuid NOT NULL,
  line_no integer NOT NULL CHECK (line_no > 0),
  description text NOT NULL CHECK (length(trim(description)) BETWEEN 1 AND 500),
  quantity numeric(18,4) NOT NULL CHECK (quantity > 0),
  unit_price numeric(18,4) NOT NULL CHECK (unit_price >= 0),
  line_amount numeric(18,2) NOT NULL CHECK (line_amount >= 0),
  tax_amount numeric(18,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
  source_line_id uuid,
  account_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, document_id, line_no),
  UNIQUE (division_id, legal_entity_id, id),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, document_id)
    REFERENCES finance.subledger_documents(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, account_id)
    REFERENCES finance.accounts(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (account_id) REFERENCES finance.accounts(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS finance.payments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
  legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
  payment_number text NOT NULL CHECK (length(trim(payment_number)) BETWEEN 1 AND 40),
  direction text NOT NULL CHECK (direction IN ('receipt','payment')),
  party_kind text NOT NULL CHECK (party_kind IN ('supplier','customer','student')),
  party_id uuid NOT NULL,
  party_name text NOT NULL CHECK (length(trim(party_name)) BETWEEN 1 AND 200),
  payment_date date NOT NULL,
  amount numeric(18,2) NOT NULL CHECK (amount > 0),
  method text NOT NULL CHECK (method IN ('bank_transfer','cash','cheque','other')),
  bank_account_id uuid NOT NULL,
  reference_number text CHECK (reference_number IS NULL OR length(trim(reference_number)) <= 120),
  period_id uuid NOT NULL,
  journal_entry_id uuid NOT NULL,
  status text NOT NULL DEFAULT 'recorded' CHECK (status IN ('recorded','reversed')),
  reconciled_at timestamptz,
  reconciled_by_subject text,
  idempotency_key text NOT NULL,
  notes text,
  created_by_subject text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, payment_number),
  UNIQUE (division_id, id),
  UNIQUE (division_id, legal_entity_id, id),
  UNIQUE (division_id, idempotency_key),
  UNIQUE (division_id, journal_entry_id),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, bank_account_id)
    REFERENCES finance.bank_accounts(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, period_id)
    REFERENCES finance.fiscal_periods(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, journal_entry_id)
    REFERENCES finance.journal_entries(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (period_id) REFERENCES finance.fiscal_periods(id) ON DELETE RESTRICT,
  FOREIGN KEY (journal_entry_id) REFERENCES finance.journal_entries(id) ON DELETE RESTRICT,
  CHECK (direction <> 'payment' OR party_kind <> 'student'),
  CHECK ((reconciled_at IS NULL) = (reconciled_by_subject IS NULL)),
  CHECK (status <> 'reversed' OR reconciled_at IS NULL)
);

CREATE TABLE IF NOT EXISTS finance.payment_allocations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
  legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
  payment_id uuid NOT NULL,
  document_id uuid NOT NULL,
  amount numeric(18,2) NOT NULL CHECK (amount > 0),
  allocated_by_subject text NOT NULL,
  allocated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, payment_id, document_id),
  UNIQUE (division_id, legal_entity_id, id),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, payment_id)
    REFERENCES finance.payments(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, document_id)
    REFERENCES finance.subledger_documents(division_id, legal_entity_id, id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS finance.bank_statement_lines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
  legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
  bank_account_id uuid NOT NULL,
  statement_date date NOT NULL,
  amount numeric(18,2) NOT NULL CHECK (amount <> 0),
  reference_number text NOT NULL CHECK (length(trim(reference_number)) BETWEEN 1 AND 120),
  memo text,
  source text NOT NULL DEFAULT 'manual' CHECK (source IN ('manual')),
  reconciled_payment_id uuid,
  reconciled_at timestamptz,
  reconciled_by_subject text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id, bank_account_id, statement_date, reference_number, amount),
  UNIQUE (division_id, id),
  UNIQUE (division_id, legal_entity_id, id),
  FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id, legal_entity_id, bank_account_id)
    REFERENCES finance.bank_accounts(division_id, legal_entity_id, id) ON DELETE RESTRICT,
  CHECK ((reconciled_payment_id IS NULL) = (reconciled_at IS NULL)
         AND (reconciled_payment_id IS NULL) = (reconciled_by_subject IS NULL))
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_finance_statement_payment
  ON finance.bank_statement_lines(division_id, reconciled_payment_id)
  WHERE reconciled_payment_id IS NOT NULL;

-- Journal kinds and statuses: subledger documents/payments own linked journals;
-- a draft journal may be voided so an erroneously issued record can be corrected.
ALTER TABLE finance.journal_entries DROP CONSTRAINT IF EXISTS journal_entries_entry_kind_check;
ALTER TABLE finance.journal_entries
  ADD CONSTRAINT journal_entries_entry_kind_check
  CHECK (entry_kind IN ('general','opening_balance','subledger_document','payment'));

ALTER TABLE finance.journal_entries DROP CONSTRAINT IF EXISTS journal_entries_status_check;
ALTER TABLE finance.journal_entries
  ADD CONSTRAINT journal_entries_status_check
  CHECK (status IN ('draft','posted','reversed','voided'));

-- Posted and reversed journals stay immutable exactly as before; a voided
-- (never-posted) journal is terminal as well.
CREATE OR REPLACE FUNCTION finance.prevent_posted_mutation()
RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
  IF OLD.status IN ('reversed','voided') THEN
    RAISE EXCEPTION 'Reversed or voided journal entry % is immutable', OLD.id;
  END IF;
  IF OLD.status='posted' THEN
    IF NEW.status <> 'reversed'
       OR NEW.reversed_by IS NULL
       OR (NEW.division_id,NEW.legal_entity_id,NEW.journal_number,NEW.entry_date,
           NEW.period_id,NEW.description,NEW.entry_kind,NEW.idempotency_key,
           NEW.created_by_subject,NEW.created_at,NEW.reversal_of,NEW.posted_at,
           NEW.posted_by_subject)
          IS DISTINCT FROM
          (OLD.division_id,OLD.legal_entity_id,OLD.journal_number,OLD.entry_date,
           OLD.period_id,OLD.description,OLD.entry_kind,OLD.idempotency_key,
           OLD.created_by_subject,OLD.created_at,OLD.reversal_of,OLD.posted_at,
           OLD.posted_by_subject) THEN
      RAISE EXCEPTION 'Posted journal entry % is immutable; only a linked reversal is allowed', OLD.id;
    END IF;
  END IF;
  RETURN NEW;
END;
$body$;

-- Subledger-linked journals are voided/reversed only through the subledger
-- endpoint, which proves allocations and reconciliation are clear first and
-- marks the transaction with a transaction-local flag.
CREATE OR REPLACE FUNCTION finance.guard_subledger_journal()
RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
  IF NEW.status IN ('voided','reversed') AND NEW.status IS DISTINCT FROM OLD.status
     AND coalesce(current_setting('lumivara.subledger_flow', true), 'off') <> 'on'
     AND (EXISTS (SELECT 1 FROM finance.subledger_documents d
                  WHERE d.division_id=OLD.division_id AND d.journal_entry_id=OLD.id)
          OR EXISTS (SELECT 1 FROM finance.payments p
                     WHERE p.division_id=OLD.division_id AND p.journal_entry_id=OLD.id)) THEN
    RAISE EXCEPTION 'Subledger-linked journal % must be voided or reversed through the subledger endpoint',
      OLD.id USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_journal_entries_subledger_guard ON finance.journal_entries;
CREATE TRIGGER trg_journal_entries_subledger_guard
BEFORE UPDATE OF status ON finance.journal_entries
FOR EACH ROW EXECUTE FUNCTION finance.guard_subledger_journal();

-- Cash/bank account must point at an asset (debit-normal) account of the same
-- division and legal entity.
CREATE OR REPLACE FUNCTION finance.validate_bank_account_gl()
RETURNS trigger LANGUAGE plpgsql AS $body$
DECLARE account_type text; normal_side text;
BEGIN
  SELECT a.type,a.normal_side INTO account_type,normal_side
  FROM finance.accounts a
  WHERE a.division_id=NEW.division_id AND a.legal_entity_id=NEW.legal_entity_id AND a.id=NEW.gl_account_id;
  IF account_type IS NULL THEN
    RAISE EXCEPTION 'Cash/bank account % must reference an account of the same legal entity', NEW.gl_account_id
      USING ERRCODE='23514';
  END IF;
  IF account_type <> 'asset' OR normal_side <> 'debit' THEN
    RAISE EXCEPTION 'Cash/bank account % must reference an asset account with debit normal side',
      NEW.gl_account_id USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_bank_accounts_gl ON finance.bank_accounts;
CREATE TRIGGER trg_bank_accounts_gl
BEFORE INSERT OR UPDATE OF gl_account_id, division_id, legal_entity_id ON finance.bank_accounts
FOR EACH ROW EXECUTE FUNCTION finance.validate_bank_account_gl();

-- Control mappings must point at an account of the right type in the same entity.
CREATE OR REPLACE FUNCTION finance.validate_accounting_mapping()
RETURNS trigger LANGUAGE plpgsql AS $body$
DECLARE account_type text; normal_side text;
BEGIN
  SELECT a.type,a.normal_side INTO account_type,normal_side
  FROM finance.accounts a
  WHERE a.division_id=NEW.division_id AND a.legal_entity_id=NEW.legal_entity_id AND a.id=NEW.account_id;
  IF account_type IS NULL THEN
    RAISE EXCEPTION 'Mapping % must reference an account of the same legal entity', NEW.mapping_key
      USING ERRCODE='23514';
  END IF;
  IF NEW.mapping_key='receivable_control' AND (account_type<>'asset' OR normal_side<>'debit') THEN
    RAISE EXCEPTION 'Receivable control mapping requires an asset account with debit normal side'
      USING ERRCODE='23514';
  END IF;
  IF NEW.mapping_key='payable_control' AND (account_type<>'liability' OR normal_side<>'credit') THEN
    RAISE EXCEPTION 'Payable control mapping requires a liability account with credit normal side'
      USING ERRCODE='23514';
  END IF;
  IF NEW.mapping_key IN ('input_tax','output_tax') AND account_type NOT IN ('asset','liability') THEN
    RAISE EXCEPTION 'Tax mapping requires an asset or liability account' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_accounting_mappings_validate ON finance.accounting_mappings;
CREATE TRIGGER trg_accounting_mappings_validate
BEFORE INSERT OR UPDATE ON finance.accounting_mappings
FOR EACH ROW EXECUTE FUNCTION finance.validate_accounting_mapping();

-- Lines can only change while the parent document is a draft.
CREATE OR REPLACE FUNCTION finance.protect_subledger_lines()
RETURNS trigger LANGUAGE plpgsql AS $body$
DECLARE document_status text;
BEGIN
  SELECT d.status INTO document_status FROM finance.subledger_documents d
  WHERE d.division_id=(CASE WHEN TG_OP='DELETE' THEN OLD.division_id ELSE NEW.division_id END)
    AND d.id=(CASE WHEN TG_OP='DELETE' THEN OLD.document_id ELSE NEW.document_id END)
    FOR UPDATE;
  IF document_status IS DISTINCT FROM 'draft' THEN
    RAISE EXCEPTION 'Subledger lines can only change while the document is a draft'
      USING ERRCODE='23514';
  END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_subledger_lines_protect ON finance.subledger_lines;
CREATE TRIGGER trg_subledger_lines_protect
BEFORE INSERT OR UPDATE OR DELETE ON finance.subledger_lines
FOR EACH ROW EXECUTE FUNCTION finance.protect_subledger_lines();

-- Document lifecycle invariants, independent of the API.
CREATE OR REPLACE FUNCTION finance.validate_document_transition()
RETURNS trigger LANGUAGE plpgsql AS $body$
DECLARE totals record; journal_kind text; journal_status text;
BEGIN
  IF OLD.status <> 'draft' AND
     (NEW.division_id,NEW.legal_entity_id,NEW.document_number,NEW.direction,NEW.kind,
      NEW.party_kind,NEW.party_id,NEW.party_name,NEW.source_type,NEW.source_id,
      NEW.issue_date,NEW.due_date,NEW.currency_code,NEW.subtotal_amount,NEW.tax_amount,
      NEW.total_amount,NEW.idempotency_key,NEW.created_by_subject,NEW.created_at)
     IS DISTINCT FROM
     (OLD.division_id,OLD.legal_entity_id,OLD.document_number,OLD.direction,OLD.kind,
      OLD.party_kind,OLD.party_id,OLD.party_name,OLD.source_type,OLD.source_id,
      OLD.issue_date,OLD.due_date,OLD.currency_code,OLD.subtotal_amount,OLD.tax_amount,
      OLD.total_amount,OLD.idempotency_key,OLD.created_by_subject,OLD.created_at) THEN
    RAISE EXCEPTION 'Issued or cancelled subledger documents are immutable' USING ERRCODE='23514';
  END IF;
  IF NEW.status='issued' AND OLD.status='draft' THEN
    IF NEW.journal_entry_id IS NULL THEN
      RAISE EXCEPTION 'Issued document requires a linked journal' USING ERRCODE='23514';
    END IF;
    SELECT count(*) AS line_count, coalesce(sum(line_amount),0) AS line_total,
           coalesce(sum(tax_amount),0) AS tax_total INTO totals
    FROM finance.subledger_lines WHERE division_id=NEW.division_id AND document_id=NEW.id;
    IF totals.line_count = 0 OR totals.line_total <> NEW.subtotal_amount
       OR totals.tax_total <> NEW.tax_amount THEN
      RAISE EXCEPTION 'Subledger document totals do not match its lines' USING ERRCODE='23514';
    END IF;
    SELECT entry_kind,status INTO journal_kind,journal_status FROM finance.journal_entries
    WHERE division_id=NEW.division_id AND id=NEW.journal_entry_id;
    -- Only a fresh draft journal may back an issued document; a voided,
    -- posted or reversed journal can never be attached again.
    IF journal_kind IS DISTINCT FROM 'subledger_document' OR journal_status IS DISTINCT FROM 'draft' THEN
      RAISE EXCEPTION 'Subledger document must link a draft subledger_document journal'
        USING ERRCODE='23514';
    END IF;
  END IF;
  IF NEW.status='cancelled' AND OLD.status='issued' THEN
    IF NOT EXISTS (SELECT 1 FROM finance.journal_entries j
                   WHERE j.division_id=NEW.division_id AND j.id=OLD.journal_entry_id
                     AND j.status IN ('reversed','voided')) THEN
      RAISE EXCEPTION 'An issued document can only be cancelled after its journal is reversed or voided'
        USING ERRCODE='23514';
    END IF;
  END IF;
  IF NEW.status='draft' AND OLD.status='issued' THEN
    IF NEW.journal_entry_id IS NOT NULL THEN
      RAISE EXCEPTION 'An un-issued document must detach its journal' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM finance.journal_entries j
                   WHERE j.division_id=NEW.division_id AND j.id=OLD.journal_entry_id
                     AND j.status='voided') THEN
      RAISE EXCEPTION 'An issued document can only return to draft after its journal is voided'
        USING ERRCODE='23514';
    END IF;
    IF EXISTS (SELECT 1 FROM finance.payment_allocations a
               WHERE a.division_id=NEW.division_id AND a.document_id=NEW.id) THEN
      RAISE EXCEPTION 'An issued document with allocations cannot return to draft'
        USING ERRCODE='23514';
    END IF;
  END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_subledger_documents_validate ON finance.subledger_documents;
CREATE TRIGGER trg_subledger_documents_validate
BEFORE UPDATE ON finance.subledger_documents
FOR EACH ROW EXECUTE FUNCTION finance.validate_document_transition();

-- Allocations never exceed the payment amount or the document total, pair a
-- receipt with receivables and a payment with payables for the same party, and
-- only touch recorded payments and issued invoices.
CREATE OR REPLACE FUNCTION finance.validate_allocation()
RETURNS trigger LANGUAGE plpgsql AS $body$
DECLARE payment_row finance.payments; document_row finance.subledger_documents;
        payment_used numeric; document_used numeric;
BEGIN
  SELECT * INTO payment_row FROM finance.payments
    WHERE division_id=NEW.division_id AND legal_entity_id=NEW.legal_entity_id AND id=NEW.payment_id
    FOR UPDATE;
  SELECT * INTO document_row FROM finance.subledger_documents
    WHERE division_id=NEW.division_id AND legal_entity_id=NEW.legal_entity_id AND id=NEW.document_id
    FOR UPDATE;
  IF payment_row.id IS NULL OR document_row.id IS NULL THEN
    RAISE EXCEPTION 'Allocation must reference a payment and document of the same division and legal entity'
      USING ERRCODE='23503';
  END IF;
  IF payment_row.status <> 'recorded' OR document_row.status <> 'issued'
     OR document_row.kind <> 'invoice' THEN
    RAISE EXCEPTION 'Allocation requires a recorded payment and an issued invoice' USING ERRCODE='23514';
  END IF;
  IF (payment_row.direction='receipt') <> (document_row.direction='receivable') THEN
    RAISE EXCEPTION 'Payment direction does not match document direction' USING ERRCODE='23514';
  END IF;
  IF payment_row.party_kind <> document_row.party_kind OR payment_row.party_id <> document_row.party_id THEN
    RAISE EXCEPTION 'Payment and document parties differ' USING ERRCODE='23514';
  END IF;
  SELECT coalesce(sum(amount),0) INTO payment_used FROM finance.payment_allocations
    WHERE division_id=NEW.division_id AND payment_id=NEW.payment_id AND id IS DISTINCT FROM NEW.id;
  IF payment_used + NEW.amount > payment_row.amount THEN
    RAISE EXCEPTION 'Allocation exceeds the payment amount' USING ERRCODE='23514';
  END IF;
  SELECT coalesce(sum(amount),0) INTO document_used FROM finance.payment_allocations
    WHERE division_id=NEW.division_id AND document_id=NEW.document_id AND id IS DISTINCT FROM NEW.id;
  IF document_used + NEW.amount > document_row.total_amount THEN
    RAISE EXCEPTION 'Allocation exceeds the document total' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_payment_allocations_validate ON finance.payment_allocations;
CREATE TRIGGER trg_payment_allocations_validate
BEFORE INSERT OR UPDATE ON finance.payment_allocations
FOR EACH ROW EXECUTE FUNCTION finance.validate_allocation();

-- Payments cannot be reversed while allocated or reconciled, and a reconciled
-- payment stays reconciled while a statement line still points at it.
CREATE OR REPLACE FUNCTION finance.validate_payment_transition()
RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
  -- Allocated money keeps the payment amount and party immutable.
  IF (NEW.amount,NEW.party_kind,NEW.party_id,NEW.division_id,NEW.legal_entity_id,NEW.bank_account_id)
     IS DISTINCT FROM
     (OLD.amount,OLD.party_kind,OLD.party_id,OLD.division_id,OLD.legal_entity_id,OLD.bank_account_id)
     AND EXISTS (SELECT 1 FROM finance.payment_allocations a
                 WHERE a.division_id=OLD.division_id AND a.payment_id=OLD.id) THEN
    RAISE EXCEPTION 'An allocated payment keeps its amount, party and cash/bank account' USING ERRCODE='23514';
  END IF;
  IF NEW.status='reversed' AND OLD.status='recorded' THEN
    IF NEW.reconciled_at IS NOT NULL THEN
      RAISE EXCEPTION 'A reconciled payment must be unreconciled before reversal'
        USING ERRCODE='23514';
    END IF;
    IF EXISTS (SELECT 1 FROM finance.payment_allocations a
               WHERE a.division_id=NEW.division_id AND a.payment_id=NEW.id) THEN
      RAISE EXCEPTION 'An allocated payment must have its allocations removed before reversal'
        USING ERRCODE='23514';
    END IF;
  END IF;
  IF NEW.reconciled_at IS NULL AND OLD.reconciled_at IS NOT NULL
     AND EXISTS (SELECT 1 FROM finance.bank_statement_lines s
                 WHERE s.division_id=NEW.division_id AND s.reconciled_payment_id=NEW.id) THEN
    RAISE EXCEPTION 'A payment stays reconciled while a statement line references it'
      USING ERRCODE='23514';
  END IF;
  IF OLD.status='reversed' THEN
    RAISE EXCEPTION 'A reversed payment is immutable' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_payments_validate ON finance.payments;
CREATE TRIGGER trg_payments_validate
BEFORE UPDATE ON finance.payments
FOR EACH ROW EXECUTE FUNCTION finance.validate_payment_transition();

-- Statement reconciliation: same cash/bank account, exact amount, opposite
-- sign convention (receipt = money in, payment = money out), unreversed payment
-- with a posted journal, and each payment reconciled at most once.
CREATE OR REPLACE FUNCTION finance.validate_statement_reconciliation()
RETURNS trigger LANGUAGE plpgsql AS $body$
DECLARE payment_row finance.payments; journal_status text;
BEGIN
  IF NEW.reconciled_payment_id IS DISTINCT FROM OLD.reconciled_payment_id
     AND NEW.reconciled_payment_id IS NOT NULL THEN
    SELECT * INTO payment_row FROM finance.payments
      WHERE division_id=NEW.division_id AND legal_entity_id=NEW.legal_entity_id
        AND id=NEW.reconciled_payment_id FOR UPDATE;
    IF payment_row.id IS NULL THEN
      RAISE EXCEPTION 'Statement line must reference a payment of the same division and legal entity'
        USING ERRCODE='23503';
    END IF;
    IF payment_row.bank_account_id <> NEW.bank_account_id THEN
      RAISE EXCEPTION 'Statement line and payment belong to different cash/bank accounts'
        USING ERRCODE='23514';
    END IF;
    IF payment_row.status <> 'recorded' OR payment_row.reconciled_at IS NOT NULL THEN
      RAISE EXCEPTION 'Payment is reversed or already reconciled' USING ERRCODE='23514';
    END IF;
    IF (payment_row.direction='receipt' AND NEW.amount <= 0)
       OR (payment_row.direction='payment' AND NEW.amount >= 0) THEN
      RAISE EXCEPTION 'Statement amount sign does not match the payment direction' USING ERRCODE='23514';
    END IF;
    IF abs(NEW.amount) <> payment_row.amount THEN
      RAISE EXCEPTION 'Statement amount differs from the payment amount' USING ERRCODE='23514';
    END IF;
    SELECT status INTO journal_status FROM finance.journal_entries
      WHERE division_id=NEW.division_id AND id=payment_row.journal_entry_id;
    IF journal_status IS DISTINCT FROM 'posted' THEN
      RAISE EXCEPTION 'Only payments with a posted journal can be reconciled' USING ERRCODE='23514';
    END IF;
  END IF;
  RETURN NEW;
END;
$body$;
DROP TRIGGER IF EXISTS trg_bank_statement_lines_validate ON finance.bank_statement_lines;
CREATE TRIGGER trg_bank_statement_lines_validate
BEFORE UPDATE OF reconciled_payment_id ON finance.bank_statement_lines
FOR EACH ROW EXECUTE FUNCTION finance.validate_statement_reconciliation();

DO $$
DECLARE t text; p text;
BEGIN
  FOREACH t IN ARRAY ARRAY['finance.bank_accounts','finance.accounting_mappings',
                           'finance.subledger_documents','finance.subledger_lines',
                           'finance.payments','finance.payment_allocations',
                           'finance.bank_statement_lines'] LOOP
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', t);
    p := $policy$
        (
            (current_user = 'lumivara_supplier_alkes_runtime'
             AND division_id = (SELECT id FROM core.divisions WHERE code='supplier_alkes'))
            OR
            (current_user = 'lumivara_cadas_runtime'
             AND division_id = (SELECT id FROM core.divisions WHERE code='cadas'))
        )
        $policy$;
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname=split_part(t,'.',1)
                   AND tablename=split_part(t,'.',2) AND policyname='division_runtime_scope') THEN
      EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING %s WITH CHECK %s',
        t, p, p);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname=split_part(t,'.',1)
                   AND tablename=split_part(t,'.',2) AND policyname='owner_read_scope') THEN
      EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user = %L)',
        t, 'lumivara_owner_readonly');
    END IF;
  END LOOP;
END $$;

-- Runtime roles maintain subledger records. DELETE exists only for allocations
-- (de-allocation) and for draft document lines, which the immutability trigger
-- permits only while the parent document is a draft. Documents, payments,
-- statement lines, cash/bank accounts and mappings are never deletable.
GRANT SELECT,INSERT,UPDATE ON finance.bank_accounts, finance.accounting_mappings,
  finance.subledger_documents, finance.subledger_lines, finance.payments,
  finance.payment_allocations, finance.bank_statement_lines
  TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT DELETE ON finance.payment_allocations, finance.subledger_lines
  TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA finance TO lumivara_owner_readonly;

INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0026_finance_subledger_billing','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
