\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE sa uuid; cd uuid; le_sa uuid; le_cd uuid; a_sa uuid; a_cd uuid;
        je uuid; n integer;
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
  IF n <> 1 THEN RAISE EXCEPTION 'unexpected Supplier Alkes journal count %',n; END IF;
END $$;
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM finance.accounts;
  IF n <> 2 THEN RAISE EXCEPTION 'alkes role sees % finance account rows',n; END IF;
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
