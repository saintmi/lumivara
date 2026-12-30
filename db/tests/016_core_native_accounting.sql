\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE sa uuid; cd uuid; le_sa uuid; le_cd uuid; a_sa uuid; a_cd uuid;
        a_ap uuid; a_rev uuid; a_exp uuid; je uuid; je_pl uuid; je_draft uuid;
        n integer; total_debit numeric; total_credit numeric;
        asset_balance numeric; liability_balance numeric; revenue_amount numeric; expense_amount numeric;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  SELECT id INTO le_sa FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO le_cd FROM core.legal_entities WHERE division_id=cd;
  IF sa IS NULL OR cd IS NULL OR le_sa IS NULL OR le_cd IS NULL THEN
    RAISE EXCEPTION 'division or legal entity seed invalid';
  END IF;
  SELECT id INTO a_sa FROM finance.accounts WHERE division_id=sa AND code='1100';
  IF a_sa IS NULL THEN
    INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(sa,le_sa,'1100','Kas','asset','debit') RETURNING id INTO a_sa;
  END IF;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  VALUES(sa,le_sa,'2100','Utang Usaha','liability','credit');
  SELECT id INTO a_cd FROM finance.accounts WHERE division_id=cd AND code='1100';
  IF a_cd IS NULL THEN
    INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(cd,le_cd,'1100','Kas','asset','debit') RETURNING id INTO a_cd;
  END IF;
  BEGIN
    INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(sa,le_sa,'1100','Duplikat','asset','debit');
    RAISE EXCEPTION 'duplicate account code unexpectedly accepted';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,status,idempotency_key,created_by_subject)
  VALUES(sa,le_sa,'JE-TEST-001',CURRENT_DATE,'draft','je-test-001','ci-tester')
  RETURNING id INTO je;
  INSERT INTO finance.journal_lines(journal_entry_id,division_id,legal_entity_id,account_id,debit,credit)
  VALUES(je,sa,le_sa,a_sa,100,0),
        (je,sa,le_sa,(SELECT id FROM finance.accounts WHERE division_id=sa AND code='2100'),0,100);
  UPDATE finance.journal_entries SET status='posted' WHERE id=je;

  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  VALUES(sa,le_sa,'4100','CI revenue','revenue','credit') RETURNING id INTO a_rev;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  VALUES(sa,le_sa,'5100','CI expense','expense','debit') RETURNING id INTO a_exp;
  INSERT INTO finance.journal_entries(
    division_id,legal_entity_id,journal_number,entry_date,status,idempotency_key,created_by_subject
  ) VALUES(sa,le_sa,'JE-TEST-PL',CURRENT_DATE,'draft','je-test-pl','ci-tester')
  RETURNING id INTO je_pl;
  INSERT INTO finance.journal_lines(
    journal_entry_id,division_id,legal_entity_id,account_id,debit,credit
  ) VALUES(je_pl,sa,le_sa,a_exp,50,0),(je_pl,sa,le_sa,a_rev,0,50);
  UPDATE finance.journal_entries SET status='posted' WHERE id=je_pl;

  INSERT INTO finance.journal_entries(
    division_id,legal_entity_id,journal_number,entry_date,status,idempotency_key,created_by_subject
  ) VALUES(sa,le_sa,'JE-TEST-DRAFT',CURRENT_DATE,'draft','je-test-draft','ci-tester')
  RETURNING id INTO je_draft;
  INSERT INTO finance.journal_lines(
    journal_entry_id,division_id,legal_entity_id,account_id,debit,credit
  ) VALUES(je_draft,sa,le_sa,a_sa,900,0),(je_draft,sa,le_sa,
    (SELECT id FROM finance.accounts WHERE division_id=sa AND code='2100'),0,900);

  -- Posted-report aggregates must exclude draft lines, even though their parent
  -- journal is a LEFT JOIN so accounts with no posted activity remain visible.
  SELECT COALESCE(sum(jl.debit) FILTER (WHERE je2.id IS NOT NULL),0),
         COALESCE(sum(jl.credit) FILTER (WHERE je2.id IS NOT NULL),0)
    INTO total_debit,total_credit
  FROM finance.accounts a
  LEFT JOIN finance.journal_lines jl
    ON jl.division_id=a.division_id AND jl.account_id=a.id
  LEFT JOIN finance.journal_entries je2
    ON je2.id=jl.journal_entry_id AND je2.division_id=jl.division_id AND je2.status='posted'
  WHERE a.division_id=sa;
  IF total_debit<>150 OR total_credit<>150 THEN
    RAISE EXCEPTION 'posted-only trial balance expected 150/150, found %/%',total_debit,total_credit;
  END IF;

  SELECT COALESCE(sum(CASE WHEN a.type='asset' THEN jl.debit-jl.credit
                           ELSE jl.credit-jl.debit END) FILTER (WHERE je2.id IS NOT NULL),0)
    INTO asset_balance
  FROM finance.accounts a
  LEFT JOIN finance.journal_lines jl
    ON jl.division_id=a.division_id AND jl.account_id=a.id
  LEFT JOIN finance.journal_entries je2
    ON je2.id=jl.journal_entry_id AND je2.division_id=jl.division_id AND je2.status='posted'
  WHERE a.division_id=sa AND a.type='asset';
  SELECT COALESCE(sum(jl.credit-jl.debit) FILTER (WHERE je2.id IS NOT NULL),0)
    INTO liability_balance
  FROM finance.accounts a
  LEFT JOIN finance.journal_lines jl
    ON jl.division_id=a.division_id AND jl.account_id=a.id
  LEFT JOIN finance.journal_entries je2
    ON je2.id=jl.journal_entry_id AND je2.division_id=jl.division_id AND je2.status='posted'
  WHERE a.division_id=sa AND a.type='liability';
  IF asset_balance<>100 OR liability_balance<>100 OR asset_balance<>liability_balance THEN
    RAISE EXCEPTION 'balance-sheet normal-side reconciliation failed: assets %, liabilities %',
      asset_balance,liability_balance;
  END IF;

  SELECT COALESCE(sum(CASE WHEN a.type='revenue' THEN jl.credit-jl.debit
                           ELSE 0 END) FILTER (WHERE je2.id IS NOT NULL),0),
         COALESCE(sum(CASE WHEN a.type='expense' THEN jl.debit-jl.credit
                           ELSE 0 END) FILTER (WHERE je2.id IS NOT NULL),0)
    INTO revenue_amount,expense_amount
  FROM finance.accounts a
  LEFT JOIN finance.journal_lines jl
    ON jl.division_id=a.division_id AND jl.account_id=a.id
  LEFT JOIN finance.journal_entries je2
    ON je2.id=jl.journal_entry_id AND je2.division_id=jl.division_id AND je2.status='posted'
  WHERE a.division_id=sa AND a.type IN ('revenue','expense');
  IF revenue_amount<>50 OR expense_amount<>50 THEN
    RAISE EXCEPTION 'profit/loss normal-side calculation failed: revenue %, expense %',
      revenue_amount,expense_amount;
  END IF;

  BEGIN
    UPDATE finance.journal_entries SET description='tampered' WHERE id=je;
    RAISE EXCEPTION 'posted journal mutation unexpectedly accepted';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM = 'posted journal mutation unexpectedly accepted' THEN RAISE; END IF;
  END;
  BEGIN
    INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,status,idempotency_key,created_by_subject)
    VALUES(sa,le_sa,'JE-TEST-UNBALANCED',CURRENT_DATE,'posted','je-test-unbalanced','ci-tester');
    RAISE EXCEPTION 'unbalanced posted journal unexpectedly accepted';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM = 'unbalanced posted journal unexpectedly accepted' THEN RAISE; END IF;
  END;
  SELECT count(*) INTO n FROM finance.journal_entries WHERE division_id=sa;
  IF n <> 3 THEN RAISE EXCEPTION 'unexpected Supplier Alkes journal count %',n; END IF;
END $$;
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM finance.accounts;
  IF n <> 4 THEN RAISE EXCEPTION 'alkes role sees % finance account rows',n; END IF;
END $$;
RESET ROLE;
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM finance.journal_entries;
  IF n <> 0 THEN RAISE EXCEPTION 'cadas role sees % Alkes journal rows',n; END IF;
END $$;
RESET ROLE;
ROLLBACK;
