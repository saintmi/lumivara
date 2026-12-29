# F7 — Native Finance & Accounting Implementation Blueprint

**Status:** Architecture approved for implementation design; no Finance/Accounting schema or API is implemented yet.  
**Decision:** Supplier Alkes and CADAS are two independent legal entities.  
**Authority:** [ROADMAP.md](../ROADMAP.md) and [ADR-001](ADR-001-LEGAL-ENTITY-ACCOUNTING-BOUNDARY.md).

## 1. Non-negotiable boundaries

- One Lumivara application and one existing Neon PostgreSQL project/database; two independent legal-entity books.
- Existing `core.divisions` is operational isolation, not legal identity. Map each division to one verified legal entity.
- Every finance and tax row has non-null `legal_entity_id`; enforce same-entity composite references at the database boundary.
- No shared COA, fiscal period, journal sequence, bank account, AP/AR balance, fixed-asset book, inventory valuation or statutory report.
- Resolve entity server-side from persisted operational source records. Reject mismatched entity values submitted by clients.
- Posted journal history is immutable. Corrections use linked reversals. No AI-generated direct posting.
- No cross-entity netting or consolidated statutory reporting in initial release.

## 2. Delivery slices

### F7.0 Legal-entity master (F3 dependency)
- `core.legal_entities`: stable code, registered legal name, active state, timestamps.
- `core.division_legal_entities`: unique division and unique legal-entity mapping with effective dates and approval evidence.
- `core.legal_entity_registrations`: registration type, jurisdiction, value, validity dates, verification state and private evidence reference.
- Seed exactly two entity records for the existing operational divisions only after registered identity is verified. The owner decision establishes the count and boundary, not the actual legal names or identifiers.

### F7.1 General ledger foundation
- `finance.accounts`: entity-scoped COA, account type/class, normal balance, control-account flags, active dates and parent hierarchy.
- `finance.fiscal_years` and `finance.fiscal_periods`: entity-scoped periods with explicit open/soft-close/closed states.
- `finance.journals`: entity, journal type, source identity, date, currency, sequence, status, idempotency key, creator/approver, posting timestamp and reversal linkage.
- `finance.journal_lines`: entity, journal, account, debit, credit, dimensions and description. Same-entity composite FKs; positive amounts; exactly one of debit/credit per line.
- Atomic posting validates entity mapping, source state, open period, currency precision, balanced debit/credit totals, authorization and idempotency.
- Posted headers and lines cannot be updated/deleted by runtime roles. Corrections are linked reversals.

### F7.2 Subledgers and posting adapters
- AP: supplier invoice, matching evidence, due dates, payment allocation, debit/credit notes and aging.
- AR: customer invoice, receipt allocation, credit notes, collection and aging.
- Cash/bank: entity-specific cash/bank accounts, statement import, matching, reconciliation and audit.
- Inventory: entity-specific valuation, landed costs, COGS and stock-to-GL reconciliation.
- Fixed assets: acquisition, capitalization, depreciation, disposal and GL reconciliation.
- CADAS billing: tuition invoice, receipt, tutor compensation and service revenue. Must post only to CADAS entity.
- Supplier Alkes procurement/sales/stock must post only to Supplier Alkes entity.
- Every adapter is idempotent, source-linked and transactionally atomic. No double-posting from retries.

### F7.3 Reporting and close
- Separate entity trial balance, GL, P&L, balance sheet, cash flow, AP/AR aging and reconciliation schedules.
- Period close checks unposted documents, subledger-to-GL differences, suspense balances and required approvals.
- Reopening a closed period requires a separate permission, reason and immutable audit event.
- Consolidated management reports are out of first-release scope.

## 3. F8 interface

Each entity has its own verified tax profile and registrations. Tax documents, rule application, withholding evidence, returns, exports and tax-to-GL mappings are entity-bound and effective-dated. Official tax formats are versioned. Tax submission remains manual unless an official supported API is independently verified and authorized.

## 4. Required test matrix

- Cross-entity SELECT/INSERT/UPDATE/DELETE denial in DB/RLS and API.
- Journal line cannot reference another entity's account or period.
- Unbalanced journal rejected; exact decimal/rounding golden fixtures.
- Closed-period posting rejected; explicit reopen audited.
- Duplicate source/idempotency request creates one posting only, including concurrent retries.
- Posted journal mutation denied; linked reversal preserves original.
- Per-entity trial balance balanced; AP/AR/inventory/tax subledgers reconcile to the same entity's GL.
- Intercompany transaction cannot complete with one-sided entry or without reciprocal approval/reconciliation.
- Reports, exports, private attachments and RAG cannot cross entity boundary.
- Role tests for each division and owner/auditor read-only path.

## 5. Inputs required before production activation

- Verified registered legal name, NPWP/NITKU where applicable, NIB, registered address, tax status and effective dates for each entity.
- Approved COA template and account numbering for each entity.
- Fiscal year and period policy; functional/reporting currency; journal numbering policy.
- Opening trial balance and supporting schedules approved by finance owner.
- Authorized finance roles and maker-checker policy.
- Tax practitioner-reviewed entity-specific tax matrix and official golden export fixtures.

**Current gate:** F7 architecture is unblocked. Finance schema, API routes and posting engine remain NOT STARTED. No migration has been applied to production and no opening balance/live posting is authorized by this blueprint.
