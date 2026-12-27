# Lumivara — Standalone Application

<aside>
**Current acceptance status — 2026-12-27: NEON MAIN MIGRATIONS 0001–0012 APPLIED; 50 TABLES, 48 FORCED-RLS TABLES, 98 POLICIES VERIFIED.** CI #771 and #772 passed, including PostgreSQL 18 integration tests for quarantine release/rejection, recall closure, equipment service lifecycle and Chromium browser E2E. Owner login uses the verified Neon Auth email/password session; server-side Owner identity and both active division memberships are checked against Neon PostgreSQL before read-only cross-division inspection is granted. Owner identity and both division memberships are provisioned. The READY Production deployment includes the /owner page and its Neon Auth session-JWT flow; access it at https://lumivara-api.vercel.app/owner. Owner login acceptance still requires a real browser test using the owner's Neon Auth password. The deployed commit is behind current main, so the newest workflow changes are not live. Odoo delivery still requires the real webhook URL and secret. A pre-marathon manual Neon snapshot exists; scheduled backups are disabled for this project and a restore drill is blocked by the main-only branch rule. **Overall status: NOT PRODUCTION-READY.**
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
