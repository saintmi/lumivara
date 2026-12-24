# Lumivara — Standalone NeonDB Architecture

Status: **Target architecture; implementation migration in progress.**

## Runtime boundary

Lumivara is being replatformed as a standalone application. It must not depend on ERPNext/Frappe or MariaDB at runtime. The prior Frappe v16/ERPNext v16 app is retained only as a temporary reference for business rules, field semantics and workflow inventory.

- Frontend: Vercel.
- API: server-side Vercel functions or a dedicated API service if long-running work requires it.
- Database: Neon PostgreSQL 18.
- Schema source of truth: ordered, versioned SQL migrations in GitHub.
- Odoo: sole official GL/AR/AP and accounting ledger.

## Division and authorization model

- Supplier Alkes and CADAS have separate operational workspaces and access boundaries.
- Every tenant-owned row is scoped to a stable division identifier.
- Actor identity is derived from verified server-side authentication, never from request payloads.
- PostgreSQL RLS enforces division isolation using a non-owner runtime role.
- Owner cross-division visibility is explicit, least-privilege and audited.
- Application runtime must not own tables, bypass RLS, or use superuser credentials.

## Domain ownership

Lumivara owns operational master data and workflows for supplier/principal/customer qualification, procurement and receiving, products, warehouses, batches/serials, stock movement, quality control, recalls, sales/dispatch, collections follow-up, equipment/service lifecycle, tax artifact preparation, audit events and Odoo handoff references.

Odoo owns official GL/AR/AP, payment accounting and accounting/tax ledger state. Lumivara must not create a parallel accounting ledger or infer posted status without Odoo evidence.

## Data and transaction invariants

- Use foreign keys, unique constraints, CHECK constraints and idempotency keys for critical records.
- Stock mutations are transactional and append traceable stock-movement events; no direct balance-only updates.
- Batch/serial lineage, expiry, quarantine, recall and disposition gates must be enforced server-side.
- Critical transitions record actor, timestamp, source, prior/new state, reason and idempotency key.
- External handoffs use a transactional outbox/inbox, payload hash, schema version, retry/dead-letter handling and reconciliation.
- Files are stored outside PostgreSQL; the database stores metadata, access policy and immutable object references.

## Migration and deployment gates

1. Inventory the prior Frappe DocTypes, hooks, reports, jobs, permissions and integrations as source material.
2. Define canonical PostgreSQL models and data dictionary before production DDL.
3. Add versioned SQL migrations and migration-from-empty/upgrade tests.
4. Implement RLS and positive/negative role matrix for owner, Supplier Alkes and CADAS.
5. Port domain services and frontend incrementally; do not copy Frappe system tables.
6. Validate lifecycle, concurrency, idempotency, audit, Odoo boundary, backup/restore and recovery.
7. Apply reviewed migrations only to Neon `main`; do not create any other Neon branch.
8. Move Vercel runtime to Neon pooled connections through secret configuration.
9. Cut over only after exact schema/data reconciliation and owner authorization.

## Current blockers

- Neon live SQL currently returns HTTP 402 due to account/project quota exhaustion. The live Neon schema cannot presently be inspected or changed.
- Existing app source and old CI still contain Frappe/ERPNext assumptions. The old CI must not be treated as Neon acceptance.
- No MariaDB data source is active. Import historical records only from an owner-supplied, checksummed export; otherwise seed clean Neon data from approved master data.

See [NEONDB_STANDALONE_MIGRATION.md](NEONDB_STANDALONE_MIGRATION.md).
