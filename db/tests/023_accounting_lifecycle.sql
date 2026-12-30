\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE
  sa uuid; le uuid; period_id uuid; cash_id uuid; equity_id uuid;
  original_id uuid; reversal_id uuid; opening_id uuid; n integer;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO le FROM core.legal_entities WHERE division_id=sa;
  INSERT INTO finance.fiscal_periods(division_id,legal_entity_id,period_code,start_date,end_date)
  VALUES(sa,le,'CI-LIFECYCLE-'||substr(gen_random_uuid()::text,1,8),DATE '2026-01-01',DATE '2026-12-31')
  RETURNING id INTO period_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  VALUES(sa,le,'CI-LIFE-CASH-'||substr(gen_random_uuid()::text,1,8),'CI cash','asset','debit')
  RETURNING id INTO cash_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  VALUES(sa,le,'CI-LIFE-EQUITY-'||substr(gen_random_uuid()::text,1,8),'CI equity','equity','credit')
  RETURNING id INTO equity_id;

  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    description,status,idempotency_key,created_by_subject)
  VALUES(sa,le,'CI-LIFE-ORIG-'||substr(gen_random_uuid()::text,1,8),DATE '2026-02-01',period_id,
    'CI lifecycle original','draft','ci-life-'||gen_random_uuid()::text,'ci-tester')
  RETURNING id INTO original_id;
  INSERT INTO finance.journal_lines(journal_entry_id,division_id,legal_entity_id,account_id,debit,credit)
  VALUES(original_id,sa,le,cash_id,125,0),(original_id,sa,le,equity_id,0,125);
  UPDATE finance.journal_entries SET status='posted',posted_at=now(),posted_by_subject='ci-tester'
  WHERE id=original_id;

  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    description,status,idempotency_key,created_by_subject,reversal_of)
  VALUES(sa,le,'CI-LIFE-REV-'||substr(gen_random_uuid()::text,1,8),DATE '2026-02-02',period_id,
    'CI lifecycle reversal','draft','ci-life-rev-'||gen_random_uuid()::text,'ci-tester',original_id)
  RETURNING id INTO reversal_id;
  INSERT INTO finance.journal_lines(journal_entry_id,division_id,legal_entity_id,account_id,debit,credit)
  VALUES(reversal_id,sa,le,equity_id,125,0),(reversal_id,sa,le,cash_id,0,125);
  UPDATE finance.journal_entries SET status='reversed',reversed_by=reversal_id WHERE id=original_id;
  UPDATE finance.journal_entries SET status='posted',posted_at=now(),posted_by_subject='ci-tester'
  WHERE id=reversal_id;

  -- Reports must include the immutable source and its posted reversal; net effect is zero.
  SELECT count(*) INTO n FROM finance.journal_entries
  WHERE id IN (original_id,reversal_id) AND status IN ('posted','reversed');
  IF n<>2 THEN RAISE EXCEPTION 'reversal pair missing from finalized journal history'; END IF;
  IF (SELECT coalesce(sum(jl.debit-jl.credit),0)
      FROM finance.journal_lines jl JOIN finance.journal_entries je
        ON je.id=jl.journal_entry_id AND je.division_id=jl.division_id
      WHERE jl.journal_entry_id IN (original_id,reversal_id)
        AND je.status IN ('posted','reversed') AND jl.account_id=cash_id) <> 0 THEN
    RAISE EXCEPTION 'reversal pair does not net to zero in cash account';
  END IF;

  BEGIN
    UPDATE finance.journal_entries SET description='tampered' WHERE id=original_id;
    RAISE EXCEPTION 'reversed journal was mutable';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM='reversed journal was mutable' THEN RAISE; END IF;
  END;
  BEGIN
    UPDATE finance.journal_lines SET debit=126 WHERE journal_entry_id=original_id AND account_id=cash_id;
    RAISE EXCEPTION 'reversed journal line was mutable';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM='reversed journal line was mutable' THEN RAISE; END IF;
  END;

  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    description,status,idempotency_key,created_by_subject,entry_kind)
  VALUES(sa,le,'CI-LIFE-OPEN-'||substr(gen_random_uuid()::text,1,8),DATE '2026-01-01',period_id,
    'CI opening balance','draft','ci-open-'||gen_random_uuid()::text,'ci-tester','opening_balance')
  RETURNING id INTO opening_id;
  BEGIN
    INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
      description,status,idempotency_key,created_by_subject,entry_kind)
    VALUES(sa,le,'CI-LIFE-OPEN-DUP-'||substr(gen_random_uuid()::text,1,8),DATE '2026-01-01',period_id,
      'duplicate opening balance','draft','ci-open-'||gen_random_uuid()::text,'ci-tester','opening_balance');
    RAISE EXCEPTION 'duplicate opening balance accepted';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  BEGIN
    UPDATE finance.journal_lines SET journal_entry_id=opening_id
    WHERE journal_entry_id=original_id AND account_id=cash_id;
    RAISE EXCEPTION 'posted journal line moved into a draft journal';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM='posted journal line moved into a draft journal' THEN RAISE; END IF;
  END;
  SELECT count(*) INTO n FROM finance.journal_entries
  WHERE id IN (original_id,reversal_id,opening_id);
  IF n<>3 THEN RAISE EXCEPTION 'accounting lifecycle fixture incomplete'; END IF;
END $$;
ROLLBACK;
