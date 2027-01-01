\set ON_ERROR_STOP on
BEGIN;
-- Subledger AP/AR, payments, allocations, bank reconciliation and journal
-- void lifecycle invariants enforced by PostgreSQL 18 itself, independent of
-- the API. All data is synthetic and rolled back.

DO $$
DECLARE
  sa uuid; le uuid; cd uuid; cle uuid; period_id uuid;
  cash_id uuid; ap_id uuid; ar_id uuid; exp_id uuid; rev_id uuid; cd_cash_id uuid;
  bank_id uuid; party uuid := gen_random_uuid();
  doc_id uuid; line_id uuid; journal_id uuid; journal2_id uuid;
  ar_doc_id uuid; pay_id uuid; pay_journal_id uuid; alloc_id uuid; stmt_id uuid; stmt2_id uuid;
  draft_pay_id uuid; n integer;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO le FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  SELECT id INTO cle FROM core.legal_entities WHERE division_id=cd;
  INSERT INTO finance.fiscal_periods(division_id,legal_entity_id,period_code,start_date,end_date)
  VALUES(sa,le,'CI-SUB-'||substr(gen_random_uuid()::text,1,8),DATE '2026-01-01',DATE '2026-12-31')
  RETURNING id INTO period_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(sa,le,'CI-SUB-CASH-'||substr(gen_random_uuid()::text,1,8),'CI cash','asset','debit')
  RETURNING id INTO cash_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(sa,le,'CI-SUB-AP-'||substr(gen_random_uuid()::text,1,8),'CI AP','liability','credit')
  RETURNING id INTO ap_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(sa,le,'CI-SUB-AR-'||substr(gen_random_uuid()::text,1,8),'CI AR','asset','debit')
  RETURNING id INTO ar_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(sa,le,'CI-SUB-EXP-'||substr(gen_random_uuid()::text,1,8),'CI expense','expense','debit')
  RETURNING id INTO exp_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(sa,le,'CI-SUB-REV-'||substr(gen_random_uuid()::text,1,8),'CI revenue','revenue','credit')
  RETURNING id INTO rev_id;
  INSERT INTO finance.accounts(division_id,legal_entity_id,code,name,type,normal_side)
    VALUES(cd,cle,'CI-SUB-CD-'||substr(gen_random_uuid()::text,1,8),'CI cadas cash','asset','debit')
  RETURNING id INTO cd_cash_id;

  -- Cash/bank account: wrong account type and other legal entity are rejected.
  BEGIN
    INSERT INTO finance.bank_accounts(division_id,legal_entity_id,bank_name,account_number_masked,gl_account_id)
    VALUES(sa,le,'CI Bank','****1111',ap_id);
    RAISE EXCEPTION 'cash/bank account accepted a liability account';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    INSERT INTO finance.bank_accounts(division_id,legal_entity_id,bank_name,account_number_masked,gl_account_id)
    VALUES(sa,le,'CI Bank','****1111',cd_cash_id);
    RAISE EXCEPTION 'cash/bank account accepted another legal entity''s account';
  EXCEPTION WHEN check_violation THEN NULL; END;
  INSERT INTO finance.bank_accounts(division_id,legal_entity_id,bank_account_code,bank_name,
    account_number_masked,gl_account_id)
  VALUES(sa,le,'CI-BANK-'||substr(gen_random_uuid()::text,1,8),'CI Bank','****1111',cash_id)
  RETURNING id INTO bank_id;
  BEGIN
    INSERT INTO finance.bank_accounts(division_id,legal_entity_id,bank_account_code,bank_name,
      account_number_masked,gl_account_id)
    VALUES(sa,le,'CI-BANK-2','CI Bank','****2222',cash_id);
    RAISE EXCEPTION 'two cash/bank accounts share one general ledger account';
  EXCEPTION WHEN unique_violation THEN NULL; END;

  -- Account mappings: control accounts must be of the right type and entity;
  -- tax mappings accept asset or liability accounts.
  INSERT INTO finance.accounting_mappings VALUES (sa,le,'payable_control',ap_id,'ci-tester',now());
  INSERT INTO finance.accounting_mappings VALUES (sa,le,'receivable_control',ar_id,'ci-tester',now());
  INSERT INTO finance.accounting_mappings VALUES (sa,le,'input_tax',ap_id,'ci-tester',now());
  IF NOT FOUND THEN RAISE EXCEPTION 'tax mapping must accept a liability account'; END IF;
  BEGIN
    UPDATE finance.accounting_mappings SET account_id=exp_id WHERE division_id=sa AND mapping_key='payable_control';
    RAISE EXCEPTION 'payable control mapping accepted an expense account';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.accounting_mappings SET account_id=exp_id WHERE division_id=sa AND mapping_key='receivable_control';
    RAISE EXCEPTION 'receivable control mapping accepted an expense account';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.accounting_mappings SET account_id=rev_id WHERE division_id=sa AND mapping_key='input_tax';
    RAISE EXCEPTION 'tax mapping accepted a revenue account';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.accounting_mappings SET account_id=cd_cash_id WHERE division_id=sa AND mapping_key='payable_control';
    RAISE EXCEPTION 'mapping accepted another legal entity''s account';
  EXCEPTION WHEN check_violation THEN NULL; END;

  -- Journal kinds are constrained.
  BEGIN
    INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
      idempotency_key,created_by_subject,entry_kind)
    VALUES(sa,le,'CI-SUB-K-'||substr(gen_random_uuid()::text,1,8),DATE '2026-03-01',period_id,
      'ci-sub-k-'||gen_random_uuid()::text,'ci-tester','bogus');
    RAISE EXCEPTION 'unknown journal kind accepted';
  EXCEPTION WHEN check_violation THEN NULL; END;

  -- Payable invoice: draft with one expense line.
  INSERT INTO finance.subledger_documents(division_id,legal_entity_id,document_number,direction,kind,
    party_kind,party_id,party_name,source_type,issue_date,due_date,subtotal_amount,tax_amount,total_amount,
    idempotency_key,created_by_subject)
  VALUES(sa,le,'CI-SUB-INV-'||substr(gen_random_uuid()::text,1,8),'payable','invoice',
    'supplier',party,'CI Supplier','manual',DATE '2026-03-01',DATE '2026-03-31',1000,110,1110,
    'ci-sub-'||gen_random_uuid()::text,'ci-tester')
  RETURNING id INTO doc_id;
  INSERT INTO finance.subledger_lines(division_id,legal_entity_id,document_id,line_no,description,quantity,
    unit_price,line_amount,tax_amount,account_id)
  VALUES(sa,le,doc_id,1,'CI goods',10,100,1000,110,exp_id)
  RETURNING id INTO line_id;
  BEGIN
    UPDATE finance.subledger_lines SET account_id=cd_cash_id WHERE id=line_id;
    RAISE EXCEPTION 'subledger line accepted another legal entity''s account';
  EXCEPTION WHEN foreign_key_violation THEN NULL; END;

  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    idempotency_key,created_by_subject,entry_kind)
  VALUES(sa,le,'CI-SUB-GL-'||substr(gen_random_uuid()::text,1,8),DATE '2026-03-01',period_id,
    'ci-sub-gl-'||gen_random_uuid()::text,'ci-tester','subledger_document')
  RETURNING id INTO journal_id;

  -- Issue invariants.
  BEGIN
    UPDATE finance.subledger_documents SET status='issued' WHERE id=doc_id;
    RAISE EXCEPTION 'issued document without a journal';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.subledger_documents SET total_amount=1050 WHERE id=doc_id;
    RAISE EXCEPTION 'document total accepted a value that differs from subtotal plus tax';
  EXCEPTION WHEN check_violation THEN NULL; END;
  -- While the document is a draft its line may change; the header totals then
  -- no longer match and the issue is refused until they are reconciled.
  UPDATE finance.subledger_lines SET line_amount=500 WHERE id=line_id;
  BEGIN
    UPDATE finance.subledger_documents SET status='issued',journal_entry_id=journal_id WHERE id=doc_id;
    RAISE EXCEPTION 'issued document with totals that differ from its lines';
  EXCEPTION WHEN check_violation THEN NULL; END;
  UPDATE finance.subledger_lines SET line_amount=1000 WHERE id=line_id;
  UPDATE finance.subledger_documents SET status='issued',journal_entry_id=journal_id WHERE id=doc_id;

  -- Issued documents and their lines are immutable.
  BEGIN
    UPDATE finance.subledger_lines SET line_amount=1 WHERE id=line_id;
    RAISE EXCEPTION 'line changed after issue';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    DELETE FROM finance.subledger_lines WHERE id=line_id;
    RAISE EXCEPTION 'line deleted after issue';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    INSERT INTO finance.subledger_lines(division_id,legal_entity_id,document_id,line_no,description,quantity,
      unit_price,line_amount,account_id)
    VALUES(sa,le,doc_id,2,'late line',1,1,1,exp_id);
    RAISE EXCEPTION 'line added after issue';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.subledger_documents SET party_name='Changed' WHERE id=doc_id;
    RAISE EXCEPTION 'issued document header changed';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.subledger_documents SET status='cancelled' WHERE id=doc_id;
    RAISE EXCEPTION 'issued document cancelled while its journal is a draft';
  EXCEPTION WHEN check_violation THEN NULL; END;

  -- Subledger-linked journals are voided/reversed only inside the subledger flow.
  BEGIN
    UPDATE finance.journal_entries SET status='voided' WHERE id=journal_id;
    RAISE EXCEPTION 'linked journal voided outside the subledger flow';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.journal_entries SET status='reversed',reversed_by=journal_id WHERE id=journal_id;
    RAISE EXCEPTION 'linked journal reversed outside the subledger flow';
  EXCEPTION WHEN check_violation THEN NULL; END;
  PERFORM set_config('lumivara.subledger_flow','on',true);
  UPDATE finance.journal_entries SET status='voided' WHERE id=journal_id;
  PERFORM set_config('lumivara.subledger_flow','off',true);
  UPDATE finance.subledger_documents SET status='draft',journal_entry_id=NULL WHERE id=doc_id;

  -- A voided journal is terminal.
  BEGIN
    UPDATE finance.journal_entries SET status='draft' WHERE id=journal_id;
    RAISE EXCEPTION 'voided journal returned to draft';
  EXCEPTION WHEN raise_exception THEN NULL; END;
  BEGIN
    UPDATE finance.journal_entries SET status='posted',posted_at=now() WHERE id=journal_id;
    RAISE EXCEPTION 'voided journal posted';
  EXCEPTION WHEN raise_exception THEN NULL; END;
  IF (SELECT status FROM finance.journal_entries WHERE id=journal_id) <> 'voided' THEN
    RAISE EXCEPTION 'voided journal must be terminal and must not count as an unposted draft';
  END IF;

  -- The un-issued document is editable again but can never reuse the voided journal.
  UPDATE finance.subledger_lines SET line_amount=1000 WHERE id=line_id;
  BEGIN
    UPDATE finance.subledger_documents SET status='issued',journal_entry_id=journal_id WHERE id=doc_id;
    RAISE EXCEPTION 'document re-issued with a voided journal';
  EXCEPTION WHEN check_violation THEN NULL; END;
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    idempotency_key,created_by_subject,entry_kind)
  VALUES(sa,le,'CI-SUB-GL2-'||substr(gen_random_uuid()::text,1,8),DATE '2026-03-01',period_id,
    'ci-sub-gl2-'||gen_random_uuid()::text,'ci-tester','subledger_document')
  RETURNING id INTO journal2_id;
  UPDATE finance.subledger_documents SET status='issued',journal_entry_id=journal2_id WHERE id=doc_id;
  IF (SELECT status FROM finance.subledger_documents WHERE id=doc_id) IS DISTINCT FROM 'issued' THEN
    RAISE EXCEPTION 'document must be re-issuable with a fresh draft journal';
  END IF;

  -- Receivable invoice for the same party, issued and posted.
  INSERT INTO finance.subledger_documents(division_id,legal_entity_id,document_number,direction,kind,
    party_kind,party_id,party_name,source_type,issue_date,due_date,subtotal_amount,tax_amount,total_amount,
    idempotency_key,created_by_subject)
  VALUES(sa,le,'CI-SUB-AR-'||substr(gen_random_uuid()::text,1,8),'receivable','invoice',
    'customer',party,'CI Customer','manual',DATE '2026-03-01',DATE '2026-03-31',500,0,500,
    'ci-sub-ar-'||gen_random_uuid()::text,'ci-tester')
  RETURNING id INTO ar_doc_id;
  INSERT INTO finance.subledger_lines(division_id,legal_entity_id,document_id,line_no,description,quantity,
    unit_price,line_amount,account_id)
  VALUES(sa,le,ar_doc_id,1,'CI service',1,500,500,rev_id);
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    idempotency_key,created_by_subject,entry_kind)
  VALUES(sa,le,'CI-SUB-ARGL-'||substr(gen_random_uuid()::text,1,8),DATE '2026-03-01',period_id,
    'ci-sub-argl-'||gen_random_uuid()::text,'ci-tester','subledger_document')
  RETURNING id INTO journal_id;
  UPDATE finance.subledger_documents SET status='issued',journal_entry_id=journal_id WHERE id=ar_doc_id;

  -- Receipt of 600 from the customer against the 500 invoice.
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    idempotency_key,created_by_subject,entry_kind)
  VALUES(sa,le,'CI-SUB-PAY-'||substr(gen_random_uuid()::text,1,8),DATE '2026-03-05',period_id,
    'ci-sub-pay-'||gen_random_uuid()::text,'ci-tester','payment')
  RETURNING id INTO pay_journal_id;
  INSERT INTO finance.payments(division_id,legal_entity_id,payment_number,direction,party_kind,party_id,
    party_name,payment_date,amount,method,bank_account_id,period_id,journal_entry_id,idempotency_key,
    created_by_subject)
  VALUES(sa,le,'CI-SUB-RCP-'||substr(gen_random_uuid()::text,1,8),'receipt','customer',party,'CI Customer',
    DATE '2026-03-05',600,'bank_transfer',bank_id,period_id,pay_journal_id,
    'ci-sub-rcp-'||gen_random_uuid()::text,'ci-tester')
  RETURNING id INTO pay_id;
  BEGIN
    INSERT INTO finance.payments(division_id,legal_entity_id,payment_number,direction,party_kind,party_id,
      party_name,payment_date,amount,method,bank_account_id,period_id,journal_entry_id,idempotency_key,
      created_by_subject)
    VALUES(sa,le,'CI-SUB-RCP2','receipt','customer',party,'CI Customer',DATE '2026-03-05',1,'cash',
      bank_id,period_id,pay_journal_id,'ci-sub-rcp2','ci-tester');
    RAISE EXCEPTION 'two payments share one journal';
  EXCEPTION WHEN unique_violation THEN NULL; END;

  -- Allocation caps and pairing rules.
  INSERT INTO finance.payment_allocations(division_id,legal_entity_id,payment_id,document_id,amount,allocated_by_subject)
  VALUES(sa,le,pay_id,ar_doc_id,400,'ci-tester') RETURNING id INTO alloc_id;
  -- An allocated payment keeps its amount, party and cash/bank account.
  BEGIN
    UPDATE finance.payments SET amount=399 WHERE id=pay_id;
    RAISE EXCEPTION 'allocated payment amount was reduced below its allocations';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.payments SET party_id=gen_random_uuid() WHERE id=pay_id;
    RAISE EXCEPTION 'allocated payment party changed';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.payment_allocations SET amount=501 WHERE id=alloc_id;
    RAISE EXCEPTION 'allocation exceeded the document total';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.payment_allocations SET document_id=doc_id WHERE id=alloc_id;
    RAISE EXCEPTION 'receipt allocated to a payable invoice';
  EXCEPTION WHEN check_violation THEN NULL; END;
  UPDATE finance.payment_allocations SET amount=500 WHERE id=alloc_id;
  BEGIN
    UPDATE finance.payments SET amount=499 WHERE id=pay_id;
    RAISE EXCEPTION 'payment reduced below its allocated total';
  EXCEPTION
    WHEN check_violation THEN NULL;
    WHEN foreign_key_violation THEN NULL;
  END;
  DELETE FROM finance.payment_allocations WHERE id=alloc_id;
  INSERT INTO finance.payment_allocations(division_id,legal_entity_id,payment_id,document_id,amount,allocated_by_subject)
  VALUES(sa,le,pay_id,ar_doc_id,500,'ci-tester');

  -- A payment cannot be reversed while allocated or reconciled.
  BEGIN
    UPDATE finance.payments SET status='reversed' WHERE id=pay_id;
    RAISE EXCEPTION 'allocated payment reversed';
  EXCEPTION WHEN check_violation THEN NULL; END;
  -- The payment journal needs balanced lines before it can be posted.
  INSERT INTO finance.journal_lines(journal_entry_id,division_id,legal_entity_id,account_id,debit,credit)
  VALUES (pay_journal_id,sa,le,cash_id,600,0),(pay_journal_id,sa,le,ar_id,0,600);
  UPDATE finance.journal_entries SET status='posted',posted_at=now() WHERE id=pay_journal_id;

  -- Bank reconciliation: sign, amount, bank account and posting state are enforced.
  INSERT INTO finance.bank_statement_lines(division_id,legal_entity_id,bank_account_id,statement_date,
    amount,reference_number)
  VALUES(sa,le,bank_id,DATE '2026-03-05',-600,'CI-REF-1')
  RETURNING id INTO stmt_id;
  BEGIN
    UPDATE finance.bank_statement_lines SET reconciled_payment_id=pay_id WHERE id=stmt_id;
    RAISE EXCEPTION 'outgoing statement line reconciled to a receipt';
  EXCEPTION WHEN check_violation THEN NULL; END;
  UPDATE finance.bank_statement_lines SET amount=599 WHERE id=stmt_id;
  BEGIN
    UPDATE finance.bank_statement_lines SET reconciled_payment_id=pay_id WHERE id=stmt_id;
    RAISE EXCEPTION 'statement amount differs from the payment amount';
  EXCEPTION WHEN check_violation THEN NULL; END;
  UPDATE finance.bank_statement_lines SET amount=600 WHERE id=stmt_id;
  UPDATE finance.bank_statement_lines
    SET reconciled_payment_id=pay_id,reconciled_at=now(),reconciled_by_subject='ci-tester'
  WHERE id=stmt_id;
  UPDATE finance.payments SET reconciled_at=now(),reconciled_by_subject='ci-tester' WHERE id=pay_id;
  BEGIN
    UPDATE finance.payments SET reconciled_at=NULL,reconciled_by_subject=NULL WHERE id=pay_id;
    RAISE EXCEPTION 'payment unreconciled while a statement line still references it';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE finance.payments SET status='reversed' WHERE id=pay_id;
    RAISE EXCEPTION 'reconciled payment reversed';
  EXCEPTION WHEN check_violation THEN NULL; END;
  -- Proper unreconciliation: clear the statement line first, then the payment.
  UPDATE finance.bank_statement_lines
    SET reconciled_payment_id=NULL,reconciled_at=NULL,reconciled_by_subject=NULL
  WHERE id=stmt_id;
  UPDATE finance.payments SET reconciled_at=NULL,reconciled_by_subject=NULL WHERE id=pay_id;

  -- Reconciliation requires a posted journal: a draft payment journal is rejected.
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    idempotency_key,created_by_subject,entry_kind)
  VALUES(sa,le,'CI-SUB-DRAFT-'||substr(gen_random_uuid()::text,1,8),DATE '2026-03-06',period_id,
    'ci-sub-draft-'||gen_random_uuid()::text,'ci-tester','payment')
  RETURNING id INTO journal2_id;
  INSERT INTO finance.payments(division_id,legal_entity_id,payment_number,direction,party_kind,party_id,
    party_name,payment_date,amount,method,bank_account_id,period_id,journal_entry_id,idempotency_key,
    created_by_subject)
  VALUES(sa,le,'CI-SUB-DRAFT-RCP','receipt','customer',party,'CI Customer',DATE '2026-03-06',50,'cash',
    bank_id,period_id,journal2_id,'ci-sub-draft-rcp','ci-tester')
  RETURNING id INTO draft_pay_id;
  INSERT INTO finance.bank_statement_lines(division_id,legal_entity_id,bank_account_id,statement_date,
    amount,reference_number)
  VALUES(sa,le,bank_id,DATE '2026-03-06',50,'CI-REF-2')
  RETURNING id INTO stmt2_id;
  BEGIN
    UPDATE finance.bank_statement_lines SET reconciled_payment_id=draft_pay_id WHERE id=stmt2_id;
    RAISE EXCEPTION 'statement line reconciled to a payment whose journal is not posted';
  EXCEPTION WHEN check_violation THEN NULL; END;
  -- Duplicate statement lines (same account, date, reference and amount) are rejected.
  BEGIN
    INSERT INTO finance.bank_statement_lines(division_id,legal_entity_id,bank_account_id,statement_date,
      amount,reference_number)
    VALUES(sa,le,bank_id,DATE '2026-03-06',50,'CI-REF-2');
    RAISE EXCEPTION 'duplicate statement line accepted';
  EXCEPTION WHEN unique_violation THEN NULL; END;

  -- After de-allocation and unreconciliation the payment can be reversed inside
  -- the subledger flow, which marks its journal reversed.
  DELETE FROM finance.payment_allocations WHERE payment_id=pay_id;
  PERFORM set_config('lumivara.subledger_flow','on',true);
  INSERT INTO finance.journal_entries(division_id,legal_entity_id,journal_number,entry_date,period_id,
    idempotency_key,created_by_subject,entry_kind,reversal_of)
  VALUES(sa,le,'CI-SUB-REVPAY-'||substr(gen_random_uuid()::text,1,8),DATE '2026-03-07',period_id,
    'ci-sub-revpay-'||gen_random_uuid()::text,'ci-tester','payment',pay_journal_id)
  RETURNING id INTO journal_id;
  UPDATE finance.payments SET status='reversed' WHERE id=pay_id;
  UPDATE finance.journal_entries SET status='reversed',reversed_by=journal_id WHERE id=pay_journal_id;
  PERFORM set_config('lumivara.subledger_flow','off',true);
  IF (SELECT status FROM finance.payments WHERE id=pay_id) <> 'reversed'
     OR (SELECT status FROM finance.journal_entries WHERE id=pay_journal_id) <> 'reversed' THEN
    RAISE EXCEPTION 'payment reversal flow must mark payment and journal reversed';
  END IF;
  BEGIN
    UPDATE finance.payments SET notes='changed after reversal' WHERE id=pay_id;
    RAISE EXCEPTION 'reversed payment mutated';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    INSERT INTO finance.payment_allocations(division_id,legal_entity_id,payment_id,document_id,amount,allocated_by_subject)
    VALUES(sa,le,pay_id,ar_doc_id,1,'ci-tester');
    RAISE EXCEPTION 'reversed payment allocated';
  EXCEPTION WHEN check_violation THEN NULL; END;
END $$;

-- Runtime roles: least-privilege grants and division-scoped RLS.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE sa uuid; le uuid; cd uuid; cd_entity uuid; n integer;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO le FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  -- Captured as superuser before the role switch (see the preceding block):
  -- the runtime role cannot read another division's legal entity under RLS.
  SELECT id INTO cd_entity FROM core.legal_entities WHERE division_id=cd;
  IF has_table_privilege('finance.subledger_documents','DELETE')
     OR has_table_privilege('finance.payments','DELETE')
     OR has_table_privilege('finance.bank_statement_lines','DELETE')
     OR has_table_privilege('finance.bank_accounts','DELETE')
     OR has_table_privilege('finance.accounting_mappings','DELETE') THEN
    RAISE EXCEPTION 'runtime role must not delete subledger documents, payments, lines, cash/bank accounts or mappings';
  END IF;
  IF NOT has_table_privilege('finance.payment_allocations','DELETE')
     OR NOT has_table_privilege('finance.subledger_lines','DELETE') THEN
    RAISE EXCEPTION 'runtime role must be able to remove allocations and draft lines';
  END IF;
  -- Draft lines may be deleted by the runtime role; issued lines may not.
  BEGIN
    DELETE FROM finance.subledger_lines WHERE line_no=1
      AND document_id=(SELECT id FROM finance.subledger_documents WHERE status='issued' LIMIT 1);
    RAISE EXCEPTION 'runtime role deleted a line of an issued document';
  EXCEPTION WHEN check_violation THEN NULL; END;
  SELECT count(*) INTO n FROM finance.subledger_documents WHERE division_id=cd;
  IF n <> 0 THEN RAISE EXCEPTION 'runtime role sees another division''s documents'; END IF;
  SELECT count(*) INTO n FROM finance.subledger_documents;
  IF n <> 2 THEN RAISE EXCEPTION 'runtime role must see both of its own documents, saw %', n; END IF;
  BEGIN
    INSERT INTO finance.subledger_documents(division_id,legal_entity_id,document_number,direction,kind,
      party_kind,party_id,party_name,source_type,issue_date,due_date,subtotal_amount,tax_amount,total_amount,
      idempotency_key,created_by_subject)
    VALUES (cd,cd_entity,'CI-SUB-X','payable','invoice','supplier',gen_random_uuid(),'X','manual',DATE '2026-03-01',
      DATE '2026-03-31',1,0,1,'ci-sub-x'||gen_random_uuid()::text,'ci-tester');
    RAISE EXCEPTION 'runtime role inserted another division''s document';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
  BEGIN
    INSERT INTO finance.subledger_documents(division_id,legal_entity_id,document_number,direction,kind,
      party_kind,party_id,party_name,source_type,issue_date,due_date,subtotal_amount,tax_amount,total_amount,
      idempotency_key,created_by_subject)
    VALUES(sa,le,'CI-SUB-Y','payable','invoice','supplier',gen_random_uuid(),'Y','manual',DATE '2026-03-01',
      DATE '2026-03-31',1,0,1,'ci-sub-y'||gen_random_uuid()::text,'ci-tester');
    DELETE FROM finance.subledger_documents WHERE document_number='CI-SUB-Y';
    RAISE EXCEPTION 'runtime role deleted a subledger document';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
  -- Runtime roles cannot bypass the subledger flow guard.
  BEGIN
    UPDATE finance.journal_entries SET status='voided'
    WHERE status='draft' AND entry_kind='subledger_document';
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n > 0 THEN RAISE EXCEPTION 'runtime role voided a subledger-linked journal'; END IF;
  EXCEPTION WHEN check_violation THEN NULL; END;
END $$;
RESET ROLE;

SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM finance.subledger_documents;
  IF n <> 0 THEN RAISE EXCEPTION 'cadas runtime role sees supplier_alkes subledger rows'; END IF;
  SELECT count(*) INTO n FROM finance.bank_statement_lines;
  IF n <> 0 THEN RAISE EXCEPTION 'cadas runtime role sees supplier_alkes bank statement lines'; END IF;
END $$;
RESET ROLE;

SET LOCAL ROLE lumivara_owner_readonly;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM finance.subledger_documents;
  IF n <> 2 THEN RAISE EXCEPTION 'owner readonly role must read both subledger documents, saw %', n; END IF;
  IF has_table_privilege('finance.subledger_documents','INSERT')
     OR has_table_privilege('finance.payments','UPDATE') THEN
    RAISE EXCEPTION 'owner readonly role must not write subledger tables';
  END IF;
END $$;
RESET ROLE;

ROLLBACK;
