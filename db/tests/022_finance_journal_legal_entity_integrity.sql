\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE
  sa uuid; cd uuid; le_sa uuid; le_cd uuid;
  account_sa uuid; account_sa2 uuid; journal_sa uuid; n integer;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  SELECT id INTO le_sa FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO le_cd FROM core.legal_entities WHERE division_id=cd;
  IF sa IS NULL OR cd IS NULL OR le_sa IS NULL OR le_cd IS NULL THEN
    RAISE EXCEPTION 'division/legal-entity fixture missing';
  END IF;

  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  VALUES(sa,le_sa,'CI-ENTITY-INTEGRITY','CI integrity test','asset','debit')
  RETURNING id INTO account_sa;

  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  VALUES(sa,le_sa,'CI-ENTITY-INTEGRITY-2','CI second integrity account','asset','debit')
  RETURNING id INTO account_sa2;

  INSERT INTO finance.journal_entries(
    division_id,legal_entity_id,journal_number,entry_date,status,idempotency_key,created_by_subject
  ) VALUES(sa,le_sa,'CI-ENTITY-INTEGRITY',CURRENT_DATE,'draft',
           'ci-entity-integrity','ci-tester')
  RETURNING id INTO journal_sa;

  -- Valid line must be accepted for the exact same division and legal entity.
  INSERT INTO finance.journal_lines(
    journal_entry_id,division_id,legal_entity_id,account_id,debit,credit
  ) VALUES(journal_sa,sa,le_sa,account_sa,1,0);

  -- Same division but wrong legal entity must be rejected by composite FK.
  BEGIN
    INSERT INTO finance.journal_lines(
      journal_entry_id,division_id,legal_entity_id,account_id,debit,credit
    ) VALUES(journal_sa,sa,le_cd,account_sa2,0,1);
    RAISE EXCEPTION 'journal line with mismatched legal entity was accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;

  -- Correct entity but another division must also be rejected.
  BEGIN
    INSERT INTO finance.journal_lines(
      journal_entry_id,division_id,legal_entity_id,account_id,debit,credit
    ) VALUES(journal_sa,cd,le_cd,account_sa,0,1);
    RAISE EXCEPTION 'cross-division journal line was accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;

  SELECT count(*) INTO n
  FROM pg_constraint
  WHERE conname IN (
    'fk_finance_journals_period_entity',
    'fk_finance_journals_reversal_entity',
    'fk_finance_lines_journal_entity',
    'fk_finance_lines_account_entity'
  );
  IF n<>4 THEN RAISE EXCEPTION 'expected four journal entity composite FKs, found %',n; END IF;
END $$;
ROLLBACK;
