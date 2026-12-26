# Lumivara — Standalone Application

<aside>
**Migration status: DATABASE MIGRATIONS 0001–0009 APPLIED TO NEON `main`; 48 APPLICATION TABLES VERIFIED.** Live Neon PostgreSQL 18.7 now records all nine ordered migrations, including `0009_api_idempotency`, with 46 forced-RLS tables and 94 policies. CI #723 passed 2/2 on the currently deployed commit, and Vercel Production is READY. The frontend remains a workspace shell. Neon EdDSA JWT verification is configured in the API, but browser sign-in/session restoration and secure Owner TOTP MFA are not complete; Managed Auth does not expose a Two-Factor plugin. Read-only workflow catalog endpoints and an Odoo outbox worker have been added, but Odoo live E2E/reconciliation, transactional UI, browser E2E and backup/restore acceptance remain open. MariaDB, ERPNext and Frappe are not target runtime dependencies.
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

See the [NeonDB standalone migration plan](docs/NEONDB_STANDALONE_MIGRATION.md), [API endpoint inventory](docs/API_ENDPOINT_INVENTORY.md) and the [authoritative roadmap](ROADMAP.md).
