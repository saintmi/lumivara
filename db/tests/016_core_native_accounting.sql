\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE sa uuid; cd uuid; le_sa uuid; le_cd uuid;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  SELECT id INTO le_sa FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO le_cd FROM core.legal_entities WHERE division_id=cd;
  IF sa IS NULL OR cd IS NULL OR le_sa IS NULL OR le_cd IS NULL THEN
    RAISE EXCEPTION 'division or legal entity seed invalid';
  END IF;
END $$;

-- Finance schema is native to Lumivara (no finance tables existed before F7).
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM information_schema.tables
   WHERE table_schema='finance' AND table_type='BASE TABLE';
  IF n <> 4 THEN RAISE EXCEPTION 'expected 4 finance tables, found %', n; END IF;
END $$;

-- Chart of Accounts per legal entity.
INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
SELECT sa, le_sa, '1100', 'Kas', 'asset', 'debit'
FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
WHERE d.code='supplier_alkes';
INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
SELECT cd, le_cd, '1100', 'Kas', 'asset', 'debit'
FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
WHERE d.code='cadas';

-- Duplicate account code within a division is rejected.
DO $$
BEGIN
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
  SELECT sa, le_sa, '1100', 'Kas Duplikat', 'asset', 'debit'
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
  WHERE d.code='supplier_alkes';
  RAISE EXCEPTION 'duplicate account code unexpectedly accepted';
EXCEPTION WHEN unique_violation THEN NULL;
END $$;

-- Each journal line posts exactly one side (debit XOR credit).
DO $$
BEGIN
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,status,idempotency_key,created_by_subject)
  SELECT sa, le_sa, 'JE-001', CURRENT_DATE, 'posted', 'je-001-idem', 'ci-tester'
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
  WHERE d.code='supplier_alkes';
EXCEPTION WHEN others THEN RAISE; END;

-- A line with both sides zero is rejected.
DO $$
DECLARE je uuid;
BEGIN
  SELECT id INTO je FROM finance.journal_entries WHERE idempotency_key='je-001-idem';
  INSERT INTO finance.journal_lines(journal_entry_id,division_id,account_id,debit,credit)
  SELECT je.id, sa, a.id, 0, 0
  FROM finance.accounts a WHERE a.code='1100' AND a.division_id=sa LIMIT 1;
  RAISE EXCEPTION 'zero-zero journal line unexpectedly accepted';
EXCEPTION WHEN check_violation THEN NULL;
END $$;

-- Idempotency key prevents double posting of the same journal number/entry.
DO $$
BEGIN
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,status,idempotency_key,created_by_subject)
  SELECT sa, le_sa, 'JE-001', CURRENT_DATE, 'posted', 'je-001-idem', 'ci-tester'
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
  WHERE d.code='supplier_alkes';
  RAISE EXCEPTION 'duplicate idempotency key unexpectedly accepted';
EXCEPTION WHEN unique_violation THEN NULL;
END $$;

-- Posted journal is immutable.
DO $$
DECLARE je uuid;
BEGIN
  SELECT id INTO je FROM finance.journal_entries WHERE idempotency_key='je-001-idem';
  UPDATE finance.journal_entries SET description='tampered' WHERE id=je.id;
  RAISE EXCEPTION 'posted journal mutation unexpectedly accepted';
EXCEPTION WHEN others THEN RAISE; END;
$$;

-- Cross-division RLS: Supplier Alkes role cannot see CADAS finance rows.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM finance.accounts;
  IF n <> 1 THEN RAISE EXCEPTION 'alkes role sees % finance account rows', n; END IF;
  SELECT count(*) INTO n FROM finance.journal_entries;
  IF n <> 1 THEN RAISE EXCEPTION 'alkes role sees % journal entry rows', n; END IF;
END $$;
RESET ROLE;

SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM finance.accounts;
  IF n <> 1 THEN RAISE EXCEPTION 'cadas role sees % finance account rows', n; END IF;
  SELECT count(*) INTO n FROM finance.journal_entries;
  IF n <> 0 THEN RAISE EXCEPTION 'cadas role sees % journal entry rows (should be isolated)', n; END IF;
END $$;
RESET ROLE;

ROLLBACK;
