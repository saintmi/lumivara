# ADR-001 — Two independent legal entities and accounting books

- **Status:** Accepted by owner for architecture and implementation design
- **Decision date:** 2026-12-29
- **Scope:** Lumivara F3 master data, F7 finance/accounting, F8 Indonesian tax
- **Repository:** `saintmi/lumivara`, branch `main`

## Context

The owner confirmed that Supplier Alkes and CADAS are two separate legal entities. The existing Neon database has two operational division rows:

| Operational division | Current division code | Legal-entity treatment |
|---|---|---|
| Supplier Alkes | `supplier_alkes` | Independent legal entity A |
| CADAS | `cadas` | Independent legal entity B |

The existing `core.divisions` table is a security and operational scope. It is not itself a legal registry. Existing operational records are scoped by `division_id`, and division runtime roles are already separated by RLS.

## Decision

1. Keep one Lumivara application, one Neon project/database and the existing main-only repository workflow.
2. Create two distinct legal-entity records in the product's master data and bind each existing division to exactly one legal entity. Enforce a unique one-to-one mapping.
3. Maintain two independent statutory books. All finance, tax and accounting records must be scoped by a non-null `legal_entity_id`; no record may span both entities.
4. Keep chart of accounts, fiscal periods, journal numbering, AP/AR, cash/bank, fixed assets, inventory valuation, tax profiles and statutory reporting independent per entity.
5. Source-to-GL posting must resolve legal entity from the persisted source record and the controlled mapping. Ignore or reject client-supplied legal entity values that disagree.
6. Inter-entity transactions require explicit reciprocal documents and entries, independent approvals and reconciliation in both books. No automatic cross-entity posting, netting or consolidated statutory reporting in the first release.
7. Management consolidation, if later requested, must be a distinct reporting layer with elimination entries and must not alter either statutory ledger.
8. Registration details and opening balances must never be inferred from division names. Require verified legal name, NPWP/NITKU where applicable, NIB, registered address, tax status, tax-office facts, effective dates and source evidence before enabling production posting or tax exports.

## Data model contract

Planned tables (names are proposals until migration review):

- `core.legal_entities`: immutable identity UUID, stable code, registered legal name, status and audit timestamps.
- `core.legal_entity_registrations`: registration type/value, jurisdiction, validity dates, verification status and evidence reference; sensitive identifiers must be masked in ordinary UI/logs.
- `core.division_legal_entities`: unique `division_id`, unique `legal_entity_id`, effective dates and approval/audit fields. Historical mapping changes must not rewrite posted journal identity.
- `finance.accounts`, `finance.fiscal_years`, `finance.fiscal_periods`, `finance.journals`, `finance.journal_lines`, `finance.posting_sources`, `finance.reversals`, `finance.ap_open_items`, `finance.ar_open_items`, `finance.cash_accounts`, `finance.bank_statement_lines`, `finance.reconciliations`, `finance.fixed_assets`, `finance.inventory_valuations`.
- `tax.entity_tax_profiles`, `tax.tax_rule_versions`, `tax.tax_documents`, `tax.tax_returns`, `tax.tax_export_runs`.

Every finance/tax table must include `legal_entity_id` and use composite foreign keys/unique constraints to prevent references to accounts, periods, sources or documents belonging to another entity. Journal posting is an atomic transaction: debits equal credits, source and entity agree, period is open, idempotency key is unique within the entity/operation, and posted rows are immutable. Corrections use linked reversals, never edits/deletes of posted history.

## Security and accounting invariants

- Runtime identity is authorized for one operational division and therefore one legal entity. No division runtime role inherits the other division's role.
- The owner may inspect both entities only through an explicitly privileged, audited read-only path; posting requires a separately authorized finance workflow.
- Cross-entity reads are denied by default across API, SQL, reports, exports, attachments, search and RAG.
- A journal header and every journal line must share the same legal entity. Account and fiscal-period references must be from that entity.
- Inventory valuation and AP/AR control accounts are entity-specific. Procurement, sales and CADAS billing cannot post to the other entity's book.
- Intercompany receivable/payable must be reciprocal and independently reconciled. No silent netting.
- Tax calculation uses the legal entity's verified profile and effective-dated rules; AI may explain/draft only and cannot calculate or post statutory values.

## Acceptance tests

1. Exactly two active legal entities are mapped one-to-one to the existing divisions.
2. Supplier Alkes runtime can neither read nor post CADAS finance/tax rows; CADAS runtime cannot read or post Supplier Alkes rows.
3. Attempting a journal line with an account from the other entity fails at the database boundary.
4. A journal cannot post unless total debits equal total credits at the required currency precision.
5. Closed periods reject posting; reopening is explicit, permissioned and audited.
6. Duplicate source/idempotency submissions do not create duplicate journals.
7. Posted journal lines cannot be updated/deleted; reversal preserves original and references it.
8. Each entity's trial balance balances independently; AP/AR/inventory/tax subledgers reconcile to that entity's GL.
9. Intercompany entries require reciprocal approval and reconciliation; no one-sided posting is accepted.
10. Reports, exports, attachments and RAG retrieval cannot leak data across entities.

## Not yet authorized / prerequisites

- No actual registered legal names or tax identifiers were supplied by this decision.
- No COA template, opening balance, tax status or bank account should be invented.
- This ADR does not apply a production migration or authorize live accounting/tax posting.
- F7/F8 implementation requires tests against the existing production-compatible schema and explicit migration/release gates.
