# Lumivara — Standalone Application

<aside>
**Current acceptance status — 2026-12-27: DATABASE MIGRATIONS 0001–0010 APPLIED TO NEON main; 50 TABLES AND 48 FORCED-RLS TABLES VERIFIED.** Neon PostgreSQL 18.7 now records 10 ordered migrations and 98 RLS policies. CI #761 passed both jobs, including PostgreSQL 18 workflow integration and Chromium browser E2E for Owner TOTP enrollment/login, division transactions, and import preview/apply. Owner MFA uses Neon email/password as first factor, encrypted TOTP, hashed single-use recovery codes, and a 15-minute Owner token. The Owner account and both division memberships are provisioned; the user still needs to set/verify the password and complete first TOTP enrollment. The /owner route, Owner dashboard, transactional workspace, and import UI are implemented. **Production deployment is not yet updated:** Vercel's daily free API deployment quota returned HTTP 402; the last deployed commit is older than the current main commit. Odoo delivery remains blocked until ODOO_WEBHOOK_URL and ODOO_WEBHOOK_SECRET are supplied. A manual Neon snapshot exists; a restore drill is not performed because the only allowed Neon branch is main. **Overall status: NOT PRODUCTION-READY.**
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
