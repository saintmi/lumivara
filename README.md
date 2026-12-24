# Lumivara — Standalone Application

<aside>
**Migration status: IN PROGRESS.** Lumivara's required database is NeonDB PostgreSQL 18. MariaDB, ERPNext and Frappe are not the target runtime. The current Frappe app code is retained temporarily as a business-rule and data-model reference while the standalone application is built.
</aside>

## Target architecture

- Frontend: Vercel.
- Backend/API: server-side Vercel functions or a separately deployed API service when required.
- Operational database: Neon PostgreSQL 18.
- Database migrations: versioned SQL in GitHub, applied to Neon `main`.
- Business divisions: Supplier Alkes and CADAS, with separate operational access and owner cross-division inspection.
- Accounting: Odoo is the sole official GL/AR/AP ledger. Lumivara stores Odoo references, handoff state and reconciliation evidence only.

## Database authority

Neon project: `lumivara-balaka-poc-20261223`  
Database: `lumivara_poc`  
Authoritative branch: `main`

Only Neon branch `main` is to be used. Do not create or use preview, disposable, testing, feature or other database branches. Do not use MariaDB for local development, CI, staging or production.

## Migration status and acceptance

The existing code in this repository was pinned to Frappe `v16.66.0` and ERPNext `v16.63.0`, with a MariaDB-based install workflow. That stack cannot be moved to Neon by changing a connection string. It is legacy reference material and is not an accepted Neon runtime.

The standalone replacement must implement PostgreSQL schema, row-level security, server-side authorization, division isolation, transactional inventory lifecycles, idempotent Odoo handoff, audit lineage, and backup/restore. Do not claim completion until the new application and migrations pass PostgreSQL 18 acceptance against Neon.

See [NeonDB standalone migration plan](docs/NEONDB_STANDALONE_MIGRATION.md) and the [authoritative roadmap](ROADMAP.md).
