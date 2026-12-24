# Lumivara — Standalone Application

<aside>
**Migration status: DATABASE FOUNDATION APPLIED; APPLICATION RUNTIME FINALIZATION IN PROGRESS.** Lumivara's required database is Neon PostgreSQL 18. The eight ordered migrations are applied to the dedicated Neon project and the six live SQL acceptance suites pass. The API hosting, JWT provider, division login credentials, Odoo live integration and full product UI/runtime acceptance are still open. MariaDB, ERPNext and Frappe are not target runtime dependencies.
</aside>

## Target architecture

- Frontend: Vercel.
- Backend/API: server-side Vercel functions or a separately deployed API service when required.
- Operational database: Neon PostgreSQL 18.
- Database migrations: versioned SQL in GitHub, applied to Neon `main`.
- Business divisions: Supplier Alkes and CADAS, with separate operational access and owner cross-division inspection.
- Accounting: Odoo is the sole official GL/AR/AP ledger. Lumivara stores Odoo references, handoff state and reconciliation evidence only.

## Database authority

Neon project: `lumivara-standalone` (`silent-tree-90780174`)  
Database: `lumivara`  
PostgreSQL: `18.7`, Singapore (`aws-ap-southeast-1`)  
Authoritative branch: `main` (`br-sparkling-cell-bipuumhs`) — exactly one branch

**Absolute Neon branch policy: exactly one branch named `main`; never create or use another branch for any reason.** Do not use MariaDB for local development, CI, staging or production.

## Migration status and acceptance

The existing code in this repository was pinned to Frappe `v16.66.0` and ERPNext `v16.63.0`, with a MariaDB-based install workflow. That stack cannot be moved to Neon by changing a connection string. It is legacy reference material and is not an accepted Neon runtime.

The standalone replacement must implement PostgreSQL schema, row-level security, server-side authorization, division isolation, transactional inventory lifecycles, idempotent Odoo handoff, audit lineage, and backup/restore. Do not claim completion until the new application and migrations pass PostgreSQL 18 acceptance against Neon.

See [NeonDB standalone migration plan](docs/NEONDB_STANDALONE_MIGRATION.md) and the [authoritative roadmap](ROADMAP.md).
