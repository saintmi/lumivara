# CI Status and Interpretation

**Authority:** [../ROADMAP.md](../ROADMAP.md).  
**Runtime target:** Vercel serverless + Neon PostgreSQL 18.  
**Source branch:** existing GitHub main only; never create or use another branch.

## Active application CI

The application workflow validates Python package/static checks, imports the FastAPI runtime, auth and owner authorization primitives, frontend/browser flows, catalog API, workflow API, Ruff lint/format, and PostgreSQL 18 migrations and business integration tests.

The PostgreSQL 18 job applies ordered migrations to an empty disposable CI database and runs security/RLS, procurement, CADAS tutoring operations, inventory/QC/recall/FEFO, distribution/equipment, import, workflow and idempotency tests. CI database services are ephemeral test fixtures, not production dependencies.

## Legacy workflows

- Odoo 18 bridge acceptance: LEGACY/test-only evidence. Odoo is not an active runtime or finance dependency under the 2026-12-29 strict-free architecture decision. Do not enable live Odoo delivery.
- Odoo outbox scheduled worker: LEGACY and must remain disabled. It is not part of the target architecture.
- Encrypted backup workflow: scaffolding/synthetic test only until a zero-cost independent destination and isolated restore target are verified. Do not treat synthetic CI as production backup evidence.

## CI release rules

- Every code or migration change must pass the relevant jobs on the exact resulting main SHA.
- A green CI run proves only the tests it executed.
- A Vercel READY deployment proves build/publication, not live authentication, database readiness, business workflow acceptance, finance/tax correctness or recoverability.
- No production migration, destructive DDL, real finance posting, restore or paid service activation without explicit owner authorization.
- Never expose secrets in logs, docs, commits or chat.