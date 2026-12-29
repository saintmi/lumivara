BEGIN;
-- Division/legal-entity composite integrity. A row cannot pair one division
-- with another legal entity, account, journal, period, or knowledge document.
ALTER TABLE core.legal_entities ADD CONSTRAINT uq_legal_entities_division_id UNIQUE(division_id,id);
ALTER TABLE finance.accounts ADD CONSTRAINT fk_finance_accounts_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE finance.fiscal_periods ADD CONSTRAINT fk_finance_periods_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE finance.journal_entries ADD CONSTRAINT fk_finance_journals_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE finance.journal_entries ADD CONSTRAINT fk_finance_journals_period
  FOREIGN KEY(division_id,period_id) REFERENCES finance.fiscal_periods(division_id,id);
ALTER TABLE finance.journal_entries ADD CONSTRAINT fk_finance_journals_reversal
  FOREIGN KEY(division_id,reversal_of) REFERENCES finance.journal_entries(division_id,id);
ALTER TABLE finance.journal_lines ADD CONSTRAINT fk_finance_lines_journal
  FOREIGN KEY(division_id,journal_entry_id) REFERENCES finance.journal_entries(division_id,id);
ALTER TABLE finance.journal_lines ADD CONSTRAINT fk_finance_lines_account
  FOREIGN KEY(division_id,account_id) REFERENCES finance.accounts(division_id,id);

ALTER TABLE tax.tax_profiles ADD CONSTRAINT fk_tax_profiles_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE tax.tax_categories ADD CONSTRAINT fk_tax_categories_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE tax.tax_periods ADD CONSTRAINT fk_tax_periods_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE tax.tax_transactions ADD CONSTRAINT fk_tax_transactions_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE tax.tax_transactions ADD CONSTRAINT fk_tax_transactions_category
  FOREIGN KEY(division_id,tax_category_id) REFERENCES tax.tax_categories(division_id,id);
ALTER TABLE tax.tax_transactions ADD CONSTRAINT fk_tax_transactions_period
  FOREIGN KEY(division_id,tax_period_id) REFERENCES tax.tax_periods(division_id,id);
ALTER TABLE tax.tax_export_records ADD CONSTRAINT fk_tax_exports_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE tax.tax_export_records ADD CONSTRAINT fk_tax_exports_period
  FOREIGN KEY(division_id,tax_period_id) REFERENCES tax.tax_periods(division_id,id);

ALTER TABLE knowledge.documents ADD CONSTRAINT fk_knowledge_documents_legal_entity
  FOREIGN KEY(division_id,legal_entity_id) REFERENCES core.legal_entities(division_id,id);
ALTER TABLE knowledge.document_versions ADD CONSTRAINT fk_knowledge_versions_document
  FOREIGN KEY(division_id,document_id) REFERENCES knowledge.documents(division_id,id);
ALTER TABLE knowledge.document_chunks ADD CONSTRAINT fk_knowledge_chunks_document
  FOREIGN KEY(division_id,document_id) REFERENCES knowledge.documents(division_id,id);

-- Persist the explicit Owner choice to require step-up MFA for sensitive routes.
ALTER TABLE auth.owner_mfa_credentials
  ADD COLUMN enforcement_enabled boolean NOT NULL DEFAULT false;

GRANT UPDATE ON core.legal_entities TO lumivara_supplier_alkes_runtime,lumivara_cadas_runtime;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0020_entity_integrity_mfa_enforcement','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
