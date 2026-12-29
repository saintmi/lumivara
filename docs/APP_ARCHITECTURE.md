# Lumivara — Active Serverless Architecture

**Status:** Target architecture; phased implementation and acceptance remain in progress.  
**Authority:** [../ROADMAP.md](../ROADMAP.md), especially the binding owner decisions and canonical F0–F12 / Wave 0–8 execution plan.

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

Lumivara is the intended sole finance/accounting ledger. Odoo is no longer an active target dependency. Supplier Alkes and CADAS are two separate legal entities served by one internal application and database. Build the legal-entity master and server-enforced division-to-entity mapping in F3, then native double-entry accounting with separate statutory books for each entity. Enforce balanced journals, immutable posted entries, reversal-based corrections, source idempotency, closed-period controls and AP/AR-to-GL reconciliation.

Tax calculations must be deterministic, versioned and effective-date-aware, with verified official source citations and golden test fixtures. Coretax/DJP submission is manual by default. Do not claim submitted or accepted without official evidence.

## 4. Security and database invariants

- Actor identity is derived from verified server-side authentication, never client-supplied division or role fields.
- Supplier Alkes and CADAS runtime roles are separate; owner inspection is read-only.
- Force RLS on every division/entity-scoped table, including finance and tax. This is internal two-legal-entity isolation, not external-customer tenancy.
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

---

## 8. Internal deployment and operations architecture

Lumivara is one internal application for exactly two owner-confirmed legal entities, Supplier Alkes and CADAS. It is not a commercial customer product. Do not implement customer onboarding, customer-isolated tenants, per-customer deployments, commercial licensing or SaaS entitlements. The authoritative scope and acceptance gates are in [ROADMAP.md](../ROADMAP.md).

### 8.1 Deployment topology
- One Vercel application topology and the existing single Neon PostgreSQL project/database/branch serve both legal entities.
- Do not create separate deployments or databases merely because the legal entities are distinct.
- Keep one maintained codebase, versioned migrations and validated internal configuration.
- Legal-entity records and division-to-entity mapping are authoritative server-side data; do not treat operational divisions as legal persons.
- No mandatory VPS, persistent worker, Redis, Odoo/ERPNext/Frappe, MariaDB or additional cloud runtime.

### 8.2 Serverless request/job contract
- HTTP handlers are bounded, stateless and safe to retry where idempotency is defined.
- Use pooled Neon connections and short transactions; never keep a transaction open during external network calls.
- Long-running ingestion, OCR, embedding and exports must be chunked/resumable and fit verified serverless quotas. Otherwise provide owner-operated local batch execution or mark blocked; do not add a permanent worker.
- Core ERP workflows must function with AI disabled and when provider/database quotas are exhausted, with explicit safe degradation.

### 8.3 AI and RAG boundaries
- RAG is retrieval-first: source registry, checksum/versioning, authority/status metadata, effective dates, structure-aware chunks, access-filtered retrieval and resolvable citations.
- PostgreSQL full-text search is the baseline. pgvector is optional only after extension and plan compatibility are tested against the actual Neon project.
- Embeddings and generation are optional provider adapters. No paid API, external model or third-party hosted AI is a mandatory dependency.
- Customer documents remain within the customer's isolated deployment/database by default. No external AI processing of confidential or personal data without explicit customer authorization and documented review.
- AI is read-only by default. It may draft or explain; deterministic business logic calculates amounts. No autonomous journal posting, inventory mutation, approval, payment, or tax filing.
- Retrieved documents and user-uploaded content are untrusted data; prompt injection must not change authorization or tool policy.
- Every answer shows source provenance and applicable dates, or explicitly abstains.

### 8.4 Internal configuration and lifecycle
- Maintain separate verified legal/tax profiles, COA, periods, numbering, AP/AR, bank accounts and statutory reporting for Supplier Alkes and CADAS within the one application.
- Operational divisions map to legal entities through controlled server-side records and authorization checks.
- Provide migration preflight/rehearsal, backup-before-upgrade, controlled configuration import/export and data export.
- Production data operations require explicit owner authorization.

### 8.5 Cost and operational truth
Serverless can reduce fixed infrastructure cost by removing always-on compute, but does not guarantee zero or lower total cost for every workload. Measure request volume, function duration, database compute/storage/egress, backup, email, domain and optional AI usage. Verify current Vercel and Neon terms before release. Do not promise unlimited free hosting or production-grade backup/SLA on a free plan without evidence.


## Legal-entity boundary (owner-confirmed 2026-12-29)

Supplier Alkes and CADAS are two separate legal entities. Existing `core.divisions` rows remain operational/security scopes, not legal-identity records. A controlled one-to-one division-to-legal-entity mapping must resolve the entity server-side for every finance/tax source. Maintain separate statutory books, COA, periods, journal sequences, AP/AR, cash/bank, fixed assets, inventory valuation, tax profile and statutory reports. Cross-entity posting and default consolidation are prohibited. Intercompany activity requires reciprocal independently approved and reconciled entries. Actual registered names and tax identifiers must be verified before activating finance/tax; never infer them from division labels. See [ADR-001](ADR-001-LEGAL-ENTITY-ACCOUNTING-BOUNDARY.md).
