\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE sa uuid; cd uuid; le_sa uuid; le_cd uuid; a_sa uuid; je_sa uuid; n integer;
BEGIN
 SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
 SELECT id INTO cd FROM core.divisions WHERE code='cadas';
 SELECT id INTO le_sa FROM core.legal_entities WHERE division_id=sa;
 SELECT id INTO le_cd FROM core.legal_entities WHERE division_id=cd;
 SELECT id INTO a_sa FROM finance.accounts WHERE division_id=sa LIMIT 1;
 SELECT id INTO je_sa FROM finance.journal_entries WHERE division_id=sa LIMIT 1;
 IF sa IS NULL OR cd IS NULL OR le_sa IS NULL OR le_cd IS NULL THEN
   RAISE EXCEPTION 'test legal-entity fixture unavailable';
 END IF;
 IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='auth'
   AND table_name='owner_mfa_credentials' AND column_name='enforcement_enabled') THEN
   RAISE EXCEPTION 'MFA enforcement state column missing';
 END IF;
 -- Composite FK must reject a CADAS legal entity attached to Alkes.
 BEGIN
   INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
   VALUES(sa,le_cd,'CI-CROSS-ENTITY','invalid','asset','debit');
   RAISE EXCEPTION 'cross-entity account was accepted';
 EXCEPTION WHEN foreign_key_violation THEN NULL;
 END;
 -- A line cannot reference an account from another division.
 IF a_sa IS NOT NULL AND je_sa IS NOT NULL THEN
   BEGIN
     INSERT INTO finance.journal_lines(journal_entry_id,division_id,legal_entity_id,account_id,debit,credit)
     VALUES(je_sa,cd,le_cd,a_sa,1,0);
     RAISE EXCEPTION 'cross-division journal line was accepted';
   EXCEPTION WHEN foreign_key_violation THEN NULL;
   END;
 END IF;
 SELECT count(*) INTO n FROM pg_constraint WHERE conname IN
 ('fk_finance_accounts_legal_entity','fk_finance_journals_legal_entity',
  'fk_finance_lines_journal','fk_finance_lines_account','fk_tax_transactions_category',
  'fk_knowledge_versions_document');
 IF n <> 6 THEN RAISE EXCEPTION 'expected composite constraints, found %',n; END IF;
END $$;
ROLLBACK;
