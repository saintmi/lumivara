\set ON_ERROR_STOP on
BEGIN;

DO $$
DECLARE
  sa uuid;
  cd uuid;
  le_sa uuid;
  le_cd uuid;
  cat_sa uuid;
  cat_cd uuid;
  period_sa uuid;
  period_cd uuid;
  doc_sa uuid;
  doc_cd uuid;
  rule_id uuid;
  n integer;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  SELECT id INTO le_sa FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO le_cd FROM core.legal_entities WHERE division_id=cd;
  IF sa IS NULL OR cd IS NULL OR le_sa IS NULL OR le_cd IS NULL THEN
    RAISE EXCEPTION 'two-entity fixture is incomplete';
  END IF;

  INSERT INTO tax.tax_categories(division_id,legal_entity_id,code,name,type)
  VALUES (sa,le_sa,'CI-RULE-PPN','Synthetic PPN category','output')
  RETURNING id INTO cat_sa;
  INSERT INTO tax.tax_categories(division_id,legal_entity_id,code,name,type)
  VALUES (cd,le_cd,'CI-RULE-PPN','Synthetic CADAS category','output')
  RETURNING id INTO cat_cd;

  INSERT INTO tax.tax_periods(division_id,legal_entity_id,period_code,start_date,end_date)
  VALUES (sa,le_sa,'CI-RULE-2026','2026-01-01','2026-12-31')
  RETURNING id INTO period_sa;
  INSERT INTO tax.tax_periods(division_id,legal_entity_id,period_code,start_date,end_date)
  VALUES (cd,le_cd,'CI-RULE-2026','2026-01-01','2026-12-31')
  RETURNING id INTO period_cd;

  INSERT INTO knowledge.documents(
    division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject
  ) VALUES (
    sa,le_sa,'Synthetic official-source fixture','regulasi','active','2026-01-01',
    repeat('a',64),'ci-tester'
  ) RETURNING id INTO doc_sa;
  INSERT INTO knowledge.document_versions(
    division_id,document_id,version_no,content_text,content_hash,effective_from
  ) VALUES (sa,doc_sa,1,'Synthetic source text; not a real tax rule.',repeat('b',64),'2026-01-01');

  INSERT INTO knowledge.documents(
    division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject
  ) VALUES (
    cd,le_cd,'Synthetic CADAS source fixture','regulasi','active','2026-01-01',
    repeat('c',64),'ci-tester'
  ) RETURNING id INTO doc_cd;
  INSERT INTO knowledge.document_versions(
    division_id,document_id,version_no,content_text,content_hash,effective_from
  ) VALUES (cd,doc_cd,1,'Synthetic source text; not a real tax rule.',repeat('d',64),'2026-01-01');

  INSERT INTO tax.tax_rule_versions(
    division_id,legal_entity_id,tax_category_id,rule_code,version_no,
    effective_from,effective_thru,rate,formula,source_document_id,source_version_no,
    source_locator,status,source_verified_at,source_verified_by,
    practitioner_reviewed_at,practitioner_reviewed_by,approved_at,approved_by,created_by_subject
  ) VALUES (
    sa,le_sa,cat_sa,'CI-SYNTHETIC-RULE',1,'2026-01-01','2026-12-31',NULL,'{}'::jsonb,
    doc_sa,1,'Synthetic fixture locator','approved',now(),'ci-source-reviewer',
    now(),'ci-practitioner-reviewer',now(),'ci-owner-approver','ci-tester'
  ) RETURNING id INTO rule_id;

  BEGIN
    INSERT INTO tax.tax_rule_versions(
      division_id,legal_entity_id,tax_category_id,rule_code,version_no,
      effective_from,effective_thru,source_document_id,source_version_no,source_locator,
      status,source_verified_at,source_verified_by,practitioner_reviewed_at,
      practitioner_reviewed_by,approved_at,approved_by,created_by_subject
    ) VALUES (
      sa,le_sa,cat_sa,'CI-SYNTHETIC-RULE',2,'2026-06-01',NULL,
      doc_sa,1,'Synthetic overlapping locator','approved',now(),'ci-source-reviewer',
      now(),'ci-practitioner-reviewer',now(),'ci-owner-approver','ci-tester'
    );
    RAISE EXCEPTION 'overlapping approved rule period unexpectedly accepted';
  EXCEPTION WHEN exclusion_violation THEN NULL;
  END;

  BEGIN
    UPDATE tax.tax_rule_versions SET status='rejected' WHERE id=rule_id;
    RAISE EXCEPTION 'approved tax rule mutation unexpectedly accepted';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM = 'approved tax rule mutation unexpectedly accepted' THEN RAISE; END IF;
  END;

  INSERT INTO tax.tax_transactions(
    division_id,legal_entity_id,tax_category_id,tax_period_id,source_schema,source_table,
    source_id,classification,dpp,tax_amount,idempotency_key,created_by_subject,
    rule_version_id,calculation_trace,rounding_mode
  ) VALUES (
    sa,le_sa,cat_sa,period_sa,'ci','synthetic_source','CI-TAX-1','taxable',
    1000,0,'ci-tax-rule-1','ci-tester',rule_id,
    '{"fixture":"synthetic-only","calculated":false}'::jsonb,'UNSPECIFIED'
  );

  BEGIN
    INSERT INTO tax.tax_transactions(
      division_id,legal_entity_id,tax_category_id,tax_period_id,source_schema,source_table,
      source_id,classification,dpp,tax_amount,idempotency_key,created_by_subject
    ) VALUES (
      sa,le_sa,cat_cd,period_sa,'ci','synthetic_source','CI-TAX-CROSS-CATEGORY',
      'taxable',1000,0,'ci-tax-cross-category','ci-tester'
    );
    RAISE EXCEPTION 'cross-entity tax category unexpectedly accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;

  BEGIN
    INSERT INTO tax.tax_transactions(
      division_id,legal_entity_id,tax_category_id,tax_period_id,source_schema,source_table,
      source_id,classification,dpp,tax_amount,idempotency_key,created_by_subject
    ) VALUES (
      sa,le_sa,cat_sa,period_cd,'ci','synthetic_source','CI-TAX-CROSS-PERIOD',
      'taxable',1000,0,'ci-tax-cross-period','ci-tester'
    );
    RAISE EXCEPTION 'cross-entity tax period unexpectedly accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;

  BEGIN
    INSERT INTO tax.tax_rule_versions(
      division_id,legal_entity_id,tax_category_id,rule_code,version_no,effective_from,
      source_document_id,source_version_no,source_locator,created_by_subject
    ) VALUES (
      sa,le_sa,cat_sa,'CI-CROSS-SOURCE',1,'2026-01-01',doc_cd,1,
      'Synthetic cross-entity locator','ci-tester'
    );
    RAISE EXCEPTION 'cross-entity tax source document unexpectedly accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;

  BEGIN
    INSERT INTO tax.tax_export_records(
      division_id,legal_entity_id,tax_period_id,format,format_version,created_by_subject
    ) VALUES (sa,le_sa,period_cd,'CI-SYNTHETIC','1','ci-tester');
    RAISE EXCEPTION 'cross-entity tax export period unexpectedly accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;

  SELECT count(*) INTO n
  FROM tax.tax_transactions
  WHERE division_id=sa AND rule_version_id=rule_id
    AND calculation_trace->>'calculated'='false';
  IF n <> 1 THEN RAISE EXCEPTION 'rule-version calculation trace was not persisted'; END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_class c JOIN pg_namespace nsp ON nsp.oid=c.relnamespace
    WHERE nsp.nspname='tax' AND c.relname='tax_rule_versions'
      AND c.relrowsecurity AND c.relforcerowsecurity
  ) THEN RAISE EXCEPTION 'tax rule versions must use ENABLE and FORCE RLS'; END IF;
END $$;

SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE sa uuid; n integer;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT count(*) INTO n FROM tax.tax_categories WHERE division_id=sa;
  IF n <> 0 THEN RAISE EXCEPTION 'CADAS runtime can see Supplier Alkes tax categories'; END IF;
  SELECT count(*) INTO n FROM tax.tax_rule_versions WHERE division_id=sa;
  IF n <> 0 THEN RAISE EXCEPTION 'CADAS runtime can see Supplier Alkes tax rules'; END IF;
  SELECT count(*) INTO n FROM tax.tax_transactions WHERE division_id=sa;
  IF n <> 0 THEN RAISE EXCEPTION 'CADAS runtime can see Supplier Alkes tax transactions'; END IF;
END $$;
RESET ROLE;

ROLLBACK;
