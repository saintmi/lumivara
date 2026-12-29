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

-- Tax schema is native to Lumivara.
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM information_schema.tables
   WHERE table_schema='tax' AND table_type='BASE TABLE';
  IF n <> 5 THEN RAISE EXCEPTION 'expected 5 tax tables, found %', n; END IF;
END $$;

-- One tax profile per legal entity; identity fields not prefilled.
DO $$
DECLARE n integer; np text;
BEGIN
  SELECT count(*), max(tax_id), max(tax_name) INTO n, np FROM tax.tax_profiles;
  IF n <> 2 THEN RAISE EXCEPTION 'expected 2 tax profiles, found %', n; END IF;
  IF np IS NOT NULL THEN RAISE EXCEPTION 'tax identifier must not be prefilled'; END IF;
END $$;

-- Tax category rate not prefilled (verified against official source only).
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM tax.tax_categories WHERE rate IS NOT NULL;
  IF n <> 0 THEN RAISE EXCEPTION 'tax rate must not be prefilled'; END IF;
END $$;

-- Duplicate tax category code within a division is rejected.
DO $$
BEGIN
  INSERT INTO tax.tax_categories(division_id,legal_entity_id,code,name,type,rate)
  SELECT sa, le_sa, 'PPN', 'Pajak Pertambahan Nilai', 'output', NULL
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
  WHERE d.code='supplier_alkes';
  INSERT INTO tax.tax_categories(division_id,legal_entity_id,code,name,type,rate)
  SELECT sa, le_sa, 'PPN', 'Pajak Pertambahan Nilai Duplikat', 'output', NULL
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
  WHERE d.code='supplier_alkes';
  RAISE EXCEPTION 'duplicate tax category code unexpectedly accepted';
EXCEPTION WHEN unique_violation THEN NULL;
END $$;

-- Tax transaction idempotency prevents duplicate classification/posting.
DO $$
DECLARE cat uuid;
BEGIN
  SELECT id INTO cat FROM tax.tax_categories WHERE code='PPN' LIMIT 1;
  INSERT INTO tax.tax_transactions(division_id,legal_entity_id,tax_category_id,tax_period_id,source_schema,source_table,source_id,classification,dpp,tax_amount,idempotency_key,created_by_subject)
  SELECT sa, le_sa, cat, NULL, 'alkes','sales_orders','SO-001','taxable',1000000,110000,'tx-001-idem','ci-tester'
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id WHERE d.code='supplier_alkes';
  INSERT INTO tax.tax_transactions(division_id,legal_entity_id,tax_category_id,tax_period_id,source_schema,source_table,source_id,classification,dpp,tax_amount,idempotency_key,created_by_subject)
  SELECT sa, le_sa, cat, NULL, 'alkes','sales_orders','SO-001','taxable',1000000,110000,'tx-001-idem','ci-tester'
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id WHERE d.code='supplier_alkes';
  RAISE EXCEPTION 'duplicate tax transaction idempotency key unexpectedly accepted';
EXCEPTION WHEN unique_violation THEN NULL;
END $$;

-- Export record default status is prepared, not submitted/accepted.
DO $$
DECLARE per uuid; n integer;
BEGIN
  SELECT id INTO per FROM tax.tax_periods LIMIT 1;
  IF per IS NULL THEN
    INSERT INTO tax.tax_periods(division_id,legal_entity_id,period_code,start_date,end_date)
    SELECT sa, le_sa, '202612', '2026-12-01', '2026-12-31'
    FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
    WHERE d.code='supplier_alkes'
    RETURNING id INTO per;
  END IF;
  INSERT INTO tax.tax_export_records(division_id,legal_entity_id,tax_period_id,format,format_version,status,validation_report,created_by_subject)
  SELECT sa, le_sa, per, 'XML', '1.0', 'prepared', '{}'::jsonb, 'ci-tester'
  FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id WHERE d.code='supplier_alkes';
  SELECT count(*) INTO n FROM tax.tax_export_records WHERE status='submitted';
  IF n <> 0 THEN RAISE EXCEPTION 'export record must not be marked submitted without evidence'; END IF;
END $$;

-- Cross-division RLS: CADAS role cannot see Supplier Alkes tax rows.
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM tax.tax_profiles;
  IF n <> 1 THEN RAISE EXCEPTION 'cadas role sees % tax profile rows', n; END IF;
  SELECT count(*) INTO n FROM tax.tax_transactions;
  IF n <> 0 THEN RAISE EXCEPTION 'cadas role sees % tax transaction rows', n; END IF;
END $$;
RESET ROLE;

ROLLBACK;
