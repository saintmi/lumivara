\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE sa uuid; cd uuid; le_sa uuid; le_cd uuid; cat uuid; per uuid; n integer;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  SELECT id INTO le_sa FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO le_cd FROM core.legal_entities WHERE division_id=cd;
  IF sa IS NULL OR cd IS NULL OR le_sa IS NULL OR le_cd IS NULL THEN RAISE EXCEPTION 'division/legal entity seed invalid'; END IF;
  SELECT count(*) INTO n FROM information_schema.tables WHERE table_schema='tax' AND table_type='BASE TABLE';
  IF n <> 5 THEN RAISE EXCEPTION 'expected 5 tax tables, found %',n; END IF;
  SELECT count(*) INTO n FROM tax.tax_profiles;
  IF n <> 0 THEN RAISE EXCEPTION 'tax profiles must remain owner-configured; found %',n; END IF;
  SELECT count(*) INTO n FROM tax.tax_categories WHERE rate IS NOT NULL;
  IF n <> 0 THEN RAISE EXCEPTION 'tax rates must not be prefilled'; END IF;
  INSERT INTO tax.tax_categories(division_id,legal_entity_id,code,name,type,rate)
  VALUES(sa,le_sa,'CI-PPN','CI category','output',NULL) RETURNING id INTO cat;
  BEGIN
    INSERT INTO tax.tax_categories(division_id,legal_entity_id,code,name,type,rate)
    VALUES(sa,le_sa,'CI-PPN','Duplicate','output',NULL);
    RAISE EXCEPTION 'duplicate tax category unexpectedly accepted';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;
  INSERT INTO tax.tax_transactions(division_id,legal_entity_id,tax_category_id,source_schema,source_table,source_id,classification,dpp,tax_amount,idempotency_key,created_by_subject)
  VALUES(sa,le_sa,cat,'alkes','sales_orders','CI-SO-1','taxable',100000,0,'ci-tax-idem','ci-tester');
  BEGIN
    INSERT INTO tax.tax_transactions(division_id,legal_entity_id,tax_category_id,source_schema,source_table,source_id,classification,dpp,tax_amount,idempotency_key,created_by_subject)
    VALUES(sa,le_sa,cat,'alkes','sales_orders','CI-SO-1','taxable',100000,0,'ci-tax-idem','ci-tester');
    RAISE EXCEPTION 'duplicate tax idempotency unexpectedly accepted';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;
  INSERT INTO tax.tax_periods(division_id,legal_entity_id,period_code,start_date,end_date)
  VALUES(sa,le_sa,'CI-2026-12',DATE '2026-12-01',DATE '2026-12-31') RETURNING id INTO per;
  INSERT INTO tax.tax_export_records(division_id,legal_entity_id,tax_period_id,format,format_version,created_by_subject)
  VALUES(sa,le_sa,per,'CSV','ci-1','ci-tester');
  SELECT count(*) INTO n FROM tax.tax_export_records WHERE status <> 'prepared';
  IF n <> 0 THEN RAISE EXCEPTION 'tax export must remain prepared until actual evidence'; END IF;
END $$;
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM tax.tax_categories;
  IF n <> 0 THEN RAISE EXCEPTION 'CADAS must not see Alkes tax category'; END IF;
END $$;
RESET ROLE;
ROLLBACK;
