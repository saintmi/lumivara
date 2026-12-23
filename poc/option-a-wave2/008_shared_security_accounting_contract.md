# Shared security and accounting boundary — implementation contract

## Company/division model
- One legal company identity for the PT and two operational divisions: Supplier Alkes and CADAS.
- Each operational record carries a division key. Composite foreign keys protect referential integrity, but they do not authorize reads.
- Owner can inspect consolidated and per-division views. Division admins and finance/operations roles receive only their authorized division and function.
- Shared master data must be explicitly classified as company-wide; division-owned masters must never be linked across divisions.

## Authorization design for Neon transaction pooling
1. Authenticate actor server-side. Never trust a browser-provided actor ID, division ID, role or owner flag.
2. Resolve allowed divisions and permissions from trusted server-side membership records.
3. Begin one DB transaction and set actor/division/role context with transaction-local `set_config(..., true)`.
4. Execute all protected reads and writes in that same transaction. Do not set session-persistent variables on Neon's transaction pooler.
5. RLS policies must fail closed when actor/division context is missing. Explicit table grants must prevent app roles from bypassing RLS.
6. Test pooled connection reuse across alternating actors to prove no context leakage.
7. Background jobs must carry a signed/trusted execution context and fail closed if it is absent or ambiguous.

## RLS and role matrix
- Owner: read both divisions and consolidated management reports; write privileges remain action-specific.
- Alkes operations: procurement, GRN, QC, warehouse, delivery, recall; no CADAS student/finance visibility.
- Alkes finance: supplier/AP source documents and approved accounting handoff; no QC/stock mutation by default.
- CADAS operations: enrollment/service administration only where required; no Alkes stock/warehouse visibility.
- CADAS finance: invoices, receipts, allocations, scholarships, tutor payables and expenses; no Alkes supplier/stock visibility.
- Auditor/read-only: explicit read-only scope, no mutation, no exports beyond granted data scope.

## Accounting outbox contract
Each source event must include company, division, source type/id, event type, stable idempotency key, immutable payload version/hash, created timestamp, attempt count, retry schedule, last error, sent/acknowledged timestamp and Odoo reconciliation reference. A unique source-event key prevents duplicate handoff. Outbox delivery is at-least-once with idempotent receiver handling; it is not a second ledger.

Odoo remains the official GL/AR/AP and tax platform. A POC event is not reconciled until Odoo read-back totals and source totals match. No production credentials or production writes are used.

## Current prototype gaps
- actor and actor_division_access tables exist, but no RLS policies, grants, API authorization middleware or trusted transaction-context implementation exists yet.
- accounting_outbox is a starter table; payload hash/version, attempt/error/retry and reconciliation columns are missing.
- SQL-level cross-division foreign keys are not a substitute for role-based row visibility.
- no RLS bypass-role negative test has been run.

## Required executable tests
- Every role × division × resource read/write/export matrix, including attachment and linked-record traversal.
- Missing actor context denies all protected access.
- Transaction-local context is cleared on commit/rollback and cannot leak through pooled connection reuse.
- Owner consolidation is read-only by default unless separately authorized.
- Duplicate outbox delivery creates one receiver-side effect; payload hash mismatch is quarantined.
- Odoo acknowledgement and read-back reconcile exactly; failed events remain retryable and auditable.
