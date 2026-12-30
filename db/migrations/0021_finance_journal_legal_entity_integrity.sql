BEGIN;

-- Carry legal-entity identity onto every journal line so both parent journal
-- and selected account are constrained to the same division AND entity.
ALTER TABLE finance.accounts
  ADD CONSTRAINT uq_finance_accounts_division_entity_id
  UNIQUE(division_id,legal_entity_id,id);
ALTER TABLE finance.fiscal_periods
  ADD CONSTRAINT uq_finance_periods_division_entity_id
  UNIQUE(division_id,legal_entity_id,id);
ALTER TABLE finance.journal_entries
  ADD CONSTRAINT uq_finance_journals_division_entity_id
  UNIQUE(division_id,legal_entity_id,id);

ALTER TABLE finance.journal_entries
  ADD CONSTRAINT fk_finance_journals_period_entity
  FOREIGN KEY(division_id,legal_entity_id,period_id)
  REFERENCES finance.fiscal_periods(division_id,legal_entity_id,id);
ALTER TABLE finance.journal_entries
  ADD CONSTRAINT fk_finance_journals_reversal_entity
  FOREIGN KEY(division_id,legal_entity_id,reversal_of)
  REFERENCES finance.journal_entries(division_id,legal_entity_id,id);

ALTER TABLE finance.journal_lines ADD COLUMN legal_entity_id uuid;
UPDATE finance.journal_lines jl
SET legal_entity_id=je.legal_entity_id
FROM finance.journal_entries je
WHERE je.id=jl.journal_entry_id
  AND je.division_id=jl.division_id;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM finance.journal_lines WHERE legal_entity_id IS NULL) THEN
    RAISE EXCEPTION 'Cannot backfill finance.journal_lines.legal_entity_id: orphaned or cross-division journal line exists';
  END IF;
  IF EXISTS (
    SELECT 1
    FROM finance.journal_lines jl
    JOIN finance.accounts a ON a.id=jl.account_id
    WHERE a.division_id<>jl.division_id OR a.legal_entity_id<>jl.legal_entity_id
  ) THEN
    RAISE EXCEPTION 'Cannot enforce journal/account entity integrity: existing journal line references an account from another legal entity';
  END IF;
END $$;

ALTER TABLE finance.journal_lines
  ALTER COLUMN legal_entity_id SET NOT NULL;
ALTER TABLE finance.journal_lines
  ADD CONSTRAINT fk_finance_lines_journal_entity
  FOREIGN KEY(division_id,legal_entity_id,journal_entry_id)
  REFERENCES finance.journal_entries(division_id,legal_entity_id,id);
ALTER TABLE finance.journal_lines
  ADD CONSTRAINT fk_finance_lines_account_entity
  FOREIGN KEY(division_id,legal_entity_id,account_id)
  REFERENCES finance.accounts(division_id,legal_entity_id,id);

INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0021_finance_journal_legal_entity_integrity','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
