# Lumivara — Active Serverless Architecture

**Status:** Target architecture; phased implementation and acceptance remain in progress.  
**Authority:** [../ROADMAP.md](../ROADMAP.md), especially the active architecture decision and delivery plan v2.

## 1. Binding runtime constraints

- Vercel serverless frontend/API only.
- Existing Neon PostgreSQL 18 project and its sole main branch.
- GitHub main only for source, migrations and CI.
- Free recurring licence/service cost; open-source preferred.
- No VPS, always-on worker, persistent container, Odoo, ERPNext/Frappe, MariaDB or mandatory paid API/storage.
- Current Python/FastAPI API and static HTML/JavaScript frontend are the implementation baseline. Do not rewrite without measured justification.
- Validate current free-plan terms, limits, quota, region, cold starts, execution duration, connections and workload capacity before production claims.

## 2. Domain ownership

- core: identity, division membership, shared references, audit and platform controls.
- alkes: supplier/customer/product masters, procurement, receiving, QC, quarantine, stock ledger, batch/serial, FEFO, sales, dispatch, returns, recall and equipment lifecycle.
- cadas: tutoring operations—students/guardians, tutors, services, class groups, enrollments, sessions and attendance.
- finance: native chart of accounts, journals, GL, AP, AR, cash/bank, reconciliation, fixed assets and financial statements.
- tax: effective-dated deterministic tax rules, registers, tax artifacts, official format registry and manual Coretax handoff.
- integration: API/event contracts, outbox/inbox, external identifiers, idempotency, retry and reconciliation.

CADAS academic content, assessment, learning progress and learning intelligence remain in saintmi/cadas-cara-cerdas. FRTS remains independent. Cross-product communication must use versioned API/event contracts with least-privilege credentials and minimal data. No direct cross-product table writes.

## 3. Finance and tax

Lumivara is the intended sole finance/accounting ledger. Odoo is no longer an active target dependency. Build native double-entry accounting only after policy and entity scope are agreed. Enforce balanced journals, immutable posted entries, reversal-based corrections, source idempotency, closed-period controls and AP/AR-to-GL reconciliation.

Tax calculations must be deterministic, versioned and effective-date-aware, with verified official source citations and golden test fixtures. Coretax/DJP submission is manual by default. Do not claim submitted or accepted without official evidence.

## 4. Security and database invariants

- Actor identity is derived from verified server-side authentication, never client-supplied division or role fields.
- Supplier Alkes and CADAS runtime roles are separate; owner inspection is read-only.
- Force RLS on every tenant-scoped table, including finance and tax.
- Application roles must not be superuser, table owner or BYPASSRLS.
- Critical transitions are transactional, idempotent and audited.
- Stock movements are append-only and traceable. Expired, quarantined, recalled or blocked stock cannot be allocated or dispatched.
- Posted journals are immutable; corrections use linked reversals.
- Private file access must be division-scoped and verified; do not expose sensitive files through public URLs or CI artifacts.

## 5. Serverless execution model

Use bounded HTTP requests and short idempotent tasks compatible with Vercel execution constraints. Do not rely on a permanent worker or Redis queue. Use PostgreSQL-backed transactional outbox/inbox for durable event intent; dispatch only through a verified serverless/scheduled mechanism within free limits. Long-running or high-frequency processing is BLOCKED until a zero-cost compatible mechanism is proven.

Database connections must use pooled connections and short transactions. Avoid holding transactions across external calls. Retry only idempotent operations and record attempts/dead-letter state.

## 6. Backup and recovery

Independent encrypted backup is mandatory. The existing S3-compatible workflow is scaffolding only and requires a destination, credentials and dedicated restore runner. A suitable zero-cost independent destination has not been verified. GitHub artifacts and a manual Neon snapshot are not sufficient as the sole durable strategy. Do not enable a paid provider or upgrade without explicit owner decision.

## 7. Delivery gates

1. Inventory and reconcile routes, tables, roles, dependencies and contracts.
2. Complete authentication, RLS, audit and privilege acceptance.
3. Complete master data and private file boundary.
4. Complete procurement, receiving, QC, stock ledger and FEFO.
5. Complete sales, delivery, returns and equipment lifecycle.
6. Build and independently test native finance.
7. Build deterministic tax rules and official-format exports.
8. Complete CADAS tutoring operations and minimal cross-product contracts.
9. Prove backup/restore, observability, free-tier capacity and release readiness.

All migrations are versioned SQL, tested against disposable PostgreSQL 18 in CI, and applied to the existing Neon main only after explicit owner authorization. Never create another branch. A READY deployment or green CI is not by itself production acceptance.