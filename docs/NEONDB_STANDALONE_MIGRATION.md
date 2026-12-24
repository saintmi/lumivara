# Lumivara — NeonDB Standalone Migration

Status: **MIGRATION REQUIRED — not yet complete**
Target: Neon PostgreSQL 18, Singapore region
Neon project: `lumivara-balaka-poc-20261223` (`flat-water-93355684`)
Database: `lumivara_poc`
Authoritative Neon branch: `main` (`br-young-field-bi6gp0wg`)

## 1. Binding architecture decision

Lumivara's operational database is NeonDB PostgreSQL. MariaDB is not an active, supported, staging, local-development, CI, or production database dependency. The standalone Lumivara application replaces the prior ERPNext/Frappe runtime; ERPNext v16 must not remain the production application tier because its supported v16 database baseline is MariaDB, not Neon PostgreSQL.

The application target is a standalone web application:
- Frontend: Vercel.
- API/backend: Vercel server-side functions or a separately deployed API service only where runtime requirements justify it.
- Database: Neon PostgreSQL 18.
- Source of truth for schema: versioned SQL migrations in GitHub.
- Odoo: sole official GL/AR/AP/accounting ledger. Lumivara owns operational workflows and references/reconciliation integration; never duplicate ledger postings.

## 2. Current-state facts and blockers

- The current `saintmi/lumivara` main branch is still a Frappe app pinned to Frappe `v16.66.0` and ERPNext `v16.63.0`.
- Its current CI workflow provisions MariaDB 11.8 and runs `bench init`, `bench new-site`, ERPNext installation and Frappe app tests. This is legacy CI and is not valid NeonDB acceptance.
- The current Frappe/ERPNext DocTypes and business rules are migration source/reference material, not a deployable Neon runtime.
- The Neon project is a POC project, not yet proven to be the complete production database. Its default branch is `main`; existing named POC branches are historical evidence only. Do not create, use, or depend on additional branches.
- Neon read/query attempts on 2026-12-24 returned HTTP 402: account/project quota exceeded. The recorded free-tier active-time quota is 3,600 seconds and project usage is 6,384 seconds; reset is 2027-01-01T00:00Z. No SQL inspection, DDL, data writes, or migration was completed in this session.
- Prior Wave 2/Wave 3 PostgreSQL 18 schema, RLS, lifecycle and concurrency checks passed in GitHub Actions; this is CI evidence, not proof that the live Neon `main` schema is complete or synchronized.

## 3. Database ownership model

- `owner`: cross-division visibility and global configuration, with audited access.
- `supplier_alkes`: operational users and records scoped to Supplier Alkes.
- `cadas`: operational users and records scoped to CADAS.
- Each business record must carry a stable division/tenant scope where applicable. Do not rely on client-supplied division IDs.
- Enforce tenant isolation in PostgreSQL using RLS and a non-owner application runtime role. Owner cross-division access must be an explicit, audited policy path.
- Keep authentication identity, user-to-division membership, role grants, and audit actor identity separate from mutable business payloads.
- Use foreign keys, unique constraints, CHECK constraints, idempotency keys, and append-only audit events for critical state transitions.
- Keep financial ledger records out of Lumivara. Store Odoo external IDs, posting state, payload hashes and reconciliation references only.

## 4. Migration workstreams

### A. Inventory and data classification
1. Inventory every existing Lumivara DocType, field, workflow, hook, report, scheduled job, attachment and integration.
2. Classify each as operational master, transactional event, workflow evidence, derived projection, Odoo reference, audit record, or obsolete.
3. Define the canonical PostgreSQL model and data dictionary before writing production DDL.
4. Do not migrate Frappe framework/system tables or MariaDB internals.

### B. PostgreSQL schema and RLS
1. Create versioned, ordered SQL migrations under a dedicated `db/migrations/` directory.
2. Implement core identity/division membership, supplier/customer/principal, product/catalog, warehouse/location, lot/batch/serial, procurement receipt, stock movement, sales/dispatch, QC/recall, equipment/service, Odoo handoff/reference, tax artifact metadata and audit/event tables as approved bounded modules.
3. Apply least-privilege grants; application runtime must not own tables or bypass RLS.
4. Test each role against positive and negative cross-division cases, including owner visibility and non-owner isolation.
5. Add safe rollback/forward-fix strategy; never use destructive `DROP` or truncate as a migration shortcut.

### C. Data transfer
1. MariaDB is no longer an active source. Do not attempt to connect to or revive the retired local MariaDB environment.
2. If historical business data is required, import only from an owner-supplied verified export/backup with a manifest and checksums. Otherwise initialize clean Neon data and seed only approved reference/master data.
3. Stage imports in idempotent batches; preserve source IDs as external references, timestamps, actor/source provenance and relationships.
4. Reconcile per-table counts, totals, foreign-key orphans, duplicate natural keys, stock quantities and batch/serial lineage before cutover.
5. Never fabricate opening balances, stock lots, serials, invoices, payments or tax evidence.

### D. Application replatform
1. Replace Frappe ORM, DocType controllers, hooks, permission checks and background jobs with standalone API/domain services using PostgreSQL.
2. Keep business logic server-side and validate every transition in the service layer and database.
3. Replace Desk UI with the standalone Vercel frontend.
4. Implement transactional outbox/inbox and idempotent Odoo handoff; Odoo remains sole GL/AR/AP ledger.
5. Remove MariaDB, Bench, ERPNext and Frappe from runtime, local setup and CI once the replacement test suite covers the migrated domains.

### E. CI, acceptance and cutover
1. CI must use PostgreSQL 18 only for Lumivara database acceptance; no MariaDB service or ERPNext clean-site install.
2. Run migration-from-empty, migration-upgrade, RLS role matrix, constraint tests, concurrent stock allocation, idempotency/replay, audit lineage, backup/restore and API integration tests.
3. Run the same migration chain against the live Neon `main` only after Neon quota/access is restored and the reviewed SQL is ready.
4. Verify Neon main schema version, object inventory, RLS policies, grants, row counts and data checksums.
5. Update Vercel runtime environment to Neon pooled connection settings using secrets; never commit credentials.
6. Cut over only after end-to-end acceptance and owner authorization. Keep rollback plan and verified export.

## 5. Non-negotiable safety rules

- Neon `main` is the only working database branch. Do not create or use preview, disposable, test, feature or other Neon branches.
- Do not use MariaDB for development, CI, staging or production.
- Do not deploy ERPNext v16 against Neon by changing only a connection string.
- Do not claim migration complete until schema, data (if any), RLS, application runtime, CI and recovery evidence all pass.
- Do not post or mirror accounting ledger entries into Lumivara; Odoo remains the single official ledger.
- No production cutover, destructive DDL, or data import without verified target, manifest and owner authorization.

## 6. Immediate execution gate

The live Neon project is currently quota-blocked (HTTP 402). Until the quota is restored or the project plan is upgraded, live SQL inspection and writes cannot run. Work can continue on GitHub source inventory, schema design, migration SQL review and PostgreSQL-only CI, but the live Neon migration must remain marked BLOCKED rather than simulated or claimed complete.
