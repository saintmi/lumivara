BEGIN;

ALTER TABLE finance.journal_entries
  ADD COLUMN entry_kind text NOT NULL DEFAULT 'general'
    CHECK (entry_kind IN ('general','opening_balance')),
  ADD COLUMN posted_at timestamptz,
  ADD COLUMN posted_by_subject text,
  ADD COLUMN reversed_by uuid;

ALTER TABLE finance.journal_entries
  ADD CONSTRAINT fk_finance_journals_reversed_by_entity
  FOREIGN KEY (division_id,legal_entity_id,reversed_by)
  REFERENCES finance.journal_entries(division_id,legal_entity_id,id),
  ADD CONSTRAINT ck_finance_journals_reversal_state
  CHECK ((status='reversed') = (reversed_by IS NOT NULL));

CREATE UNIQUE INDEX uq_finance_journal_single_reversal
  ON finance.journal_entries(division_id,reversal_of)
  WHERE reversal_of IS NOT NULL;

CREATE UNIQUE INDEX uq_finance_opening_balance_per_period
  ON finance.journal_entries(division_id,period_id)
  WHERE entry_kind='opening_balance' AND status <> 'reversed';

ALTER TABLE finance.fiscal_periods
  ADD COLUMN close_reason text,
  ADD COLUMN reopened_at timestamptz,
  ADD COLUMN reopened_by_subject text,
  ADD COLUMN reopen_reason text,
  ADD CONSTRAINT ck_finance_period_reopen_evidence
  CHECK ((reopened_at IS NULL AND reopened_by_subject IS NULL AND reopen_reason IS NULL)
      OR (reopened_at IS NOT NULL AND reopened_by_subject IS NOT NULL AND reopen_reason IS NOT NULL AND length(trim(reopen_reason)) >= 20));

CREATE OR REPLACE FUNCTION finance.prevent_posted_mutation()
RETURNS trigger LANGUAGE plpgsql AS $body$
BEGIN
  IF OLD.status='reversed' THEN
    RAISE EXCEPTION 'Reversed journal entry % is immutable', OLD.id;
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

CREATE OR REPLACE FUNCTION finance.prevent_posted_line_mutation()
RETURNS trigger LANGUAGE plpgsql AS $func$
DECLARE old_status text; new_status text;
BEGIN
  IF TG_OP='UPDATE' THEN
    PERFORM 1 FROM finance.journal_entries
    WHERE id IN (OLD.journal_entry_id,NEW.journal_entry_id)
    ORDER BY id FOR UPDATE;
    SELECT status INTO old_status FROM finance.journal_entries WHERE id=OLD.journal_entry_id;
    SELECT status INTO new_status FROM finance.journal_entries WHERE id=NEW.journal_entry_id;
    IF old_status IN ('posted','reversed') OR new_status IN ('posted','reversed') THEN
      RAISE EXCEPTION 'Lines attached to posted or reversed journals are immutable';
    END IF;
    RETURN NEW;
  ELSIF TG_OP='DELETE' THEN
    SELECT status INTO old_status FROM finance.journal_entries
    WHERE id=OLD.journal_entry_id FOR UPDATE;
    IF old_status IN ('posted','reversed') THEN
      RAISE EXCEPTION 'Lines attached to posted or reversed journals are immutable';
    END IF;
    RETURN OLD;
  ELSE
    SELECT status INTO new_status FROM finance.journal_entries
    WHERE id=NEW.journal_entry_id FOR UPDATE;
    IF new_status IN ('posted','reversed') THEN
      RAISE EXCEPTION 'Lines attached to posted or reversed journals are immutable';
    END IF;
    RETURN NEW;
  END IF;
END;
$func$;

-- Runtime roles can perform only the controlled draft/post/reversal lifecycle.
-- RLS and composite FKs continue to bind every operation to one legal entity.
GRANT UPDATE ON finance.journal_entries
  TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
GRANT UPDATE ON finance.fiscal_periods
  TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;

INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0022_accounting_lifecycle','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
