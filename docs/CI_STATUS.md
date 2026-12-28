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

## Exact current-main evidence — 2026-12-29

Audited commit: `f248b161130721e20e739462ac456eb1256a8482`.

| Workflow | Run | Result | Interpretation |
|---|---:|---|---|
| [Lumivara app CI](https://github.com/saintmi/lumivara/actions/runs/52352694037) | 52352694037 | **SUCCESS** — both jobs | Python 3.14 static/import/browser checks, Ruff, PostgreSQL 18 migrations and integration tests passed on the exact audited SHA. |
| [Synthetic backup/restore CI](https://github.com/saintmi/lumivara/actions/runs/52352693978) | 52352693978 | **SUCCESS** | Synthetic PostgreSQL 18 dump/encryption/decryption/restore only; not proof of production backup destination or production restore. |
| [Legacy Odoo bridge acceptance](https://github.com/saintmi/lumivara/actions/runs/52352693966) | 52352693966 | **SUCCESS** | Compatibility test only; Odoo remains legacy and is not an active runtime/ledger. |

No failing job was present in these exact-SHA runs; therefore no auto-fix/retest cycle was triggered. The latest Vercel Production deployments for both `lumivara-erp` and `lumivara-api` are READY at the same SHA. Live `/healthz` and `/readyz` on `lumivara-api.vercel.app` both returned HTTP 200. Vercel runtime-error queries returned no error clusters in the selected seven-day window.

The active backup workflow still requires a configured independent S3-compatible destination, age recipient/identity and isolated restore target. Those production settings and a zero-cost independent restore proof remain unverified; keep F12 BLOCKED. The Odoo scheduled worker remains legacy and must be disabled; its gate is controlled by the `LUMIVARA_ODOO_WORKER_ENABLED` repository variable or manual force input, whose current value was not inspected.


## UI/authentication correction — exact-SHA retest 2026-12-29

| Commit | Workflow | Run | Result | Finding / resolution |
|---|---|---:|---|---|
| `91fac4d` | App CI | 52354525611 | **FAIL** | Browser fixture assumed the public email field remained prefilled. Removed that privacy-risking prefill and changed the fixture to an explicit synthetic test identity. |
| `c8c6d7b` | App CI | 52355047041 | **FAIL** | Enabling the previously skipped static assertions exposed an over-broad assertion that prohibited the Bearer scheme itself. The assertion now permits dynamic JWT header construction and rejects hard-coded JWT text. |
| `60e3fdc` | [App CI](https://github.com/saintmi/lumivara/actions/runs/52355218718) | 52355218718 | **SUCCESS** | Both jobs completed: package/static/browser acceptance and PostgreSQL 18 migrations/integration. |
| `60e3fdc` | [Synthetic backup/restore](https://github.com/saintmi/lumivara/actions/runs/52355218880) | 52355218880 | **SUCCESS** | Synthetic fixture only; does not prove production backup. |
| `60e3fdc` | [Legacy Odoo bridge](https://github.com/saintmi/lumivara/actions/runs/52355219117) | 52355219117 | **SUCCESS** | Compatibility test only; not an active runtime or ledger. |

The static UI helper is now invoked by the script run in CI. Browser acceptance uses `owner@example.test`, fills email explicitly for OTP and Owner login, and verifies password visibility controls. No production user credentials were used.

Production frontend `lumivara-erp` commit `c8c6d7b` is READY; `/` and `/owner` return HTTP 200 and stale Odoo/login-disabled copy and prefilled email are absent. API project `lumivara-api` commit `91fac` remains READY; `/healthz` and `/readyz` return HTTP 200. Vercel runtime-error queries returned no error clusters for either project in the selected one-hour window. Real account login, email verification, password reset and authenticated live business workflows remain unverified.
