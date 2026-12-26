# Lumivara — Runtime Credential and Readiness Verification

**Date:** 2026-12-27  
**Repository:** saintmi/lumivara  
**Branch:** main  
**Neon project:** lumivara-standalone (silent-tree-90780174)  
**Neon branch:** main (br-sparkling-cell-bipuumhs)  
**Database:** lumivara / PostgreSQL 18.7

## 1. Neon branch safety

The Neon branch inventory was checked before role provisioning. It contains exactly one branch: main, and it is the default branch. No Neon branch was created.

## 2. Runtime login verification

| Runtime | Login | Effective role | Result |
|---|---|---|---|
| Supplier Alkes | lumivara_alkes_login | lumivara_supplier_alkes_runtime | PASS |
| CADAS | lumivara_cadas_login | lumivara_cadas_runtime | PASS |
| Owner inspection | lumivara_owner_login | lumivara_owner_readonly | PASS |

All three logins were tested using Neon-authenticated database sessions, followed by SET ROLE and real SELECT checks. PostgreSQL reported version_num 180007.

- Alkes login can SELECT Alkes records and cannot SELECT CADAS records.
- CADAS login can SELECT CADAS records and cannot SELECT Alkes records.
- Owner login can SELECT both Alkes and CADAS records.
- Owner login inherits lumivara_owner_readonly. It has SELECT on all 47 application tables and both views, with no INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, or TRIGGER table/view privileges.
- Owner has no schema CREATE or database CREATE privileges. The role is configured with default_transaction_read_only=on as defense in depth.
- Owner and runtime roles have no superuser or BYPASSRLS privilege. The existing lumivara_owner administrative login is not used as an application credential.

## 3. RLS verification

Live catalog inspection confirms:
- alkes: 28 tables, RLS enabled and FORCE RLS on all 28.
- cadas: 7 tables, RLS enabled and FORCE RLS on all 7.
- integration: 7 tables, RLS enabled and FORCE RLS on all 7.
- core: 5 global identity/audit/schema metadata tables; these are intentionally not division-scoped by RLS.

## 4. API code and CI changes

The /readyz implementation is updated to:
1. Require all three DSNs.
2. Require PostgreSQL 18 or newer.
3. Verify that each login is not superuser/BYPASSRLS and is a member of its designated runtime role.
4. Execute SET ROLE and verify the effective role.
5. Verify schema USAGE and FORCE RLS on division-scoped tables.
6. Verify owner SELECT-only privileges across application tables and views, with no schema/database CREATE.
7. Return non-secret connection names, roles, server version, and RLS table counts; never return DSNs or passwords.

A PostgreSQL-backed TestClient test was added to CI. The same test can run against real Neon DSNs by supplying all three environment variables and leaving LUMIVARA_TEST_MODE unset/0. CI's test-mode exception is restricted to its disposable PostgreSQL superuser connection.

## 5. Production API deployment and runtime verification

**PASS — standalone API deployed and connected to the intended Neon database.**

- Vercel project: `lumivara-api` (project ID `prj_p8dkIfrmSgdUrAs4GKw0ALJvuQPB`).
- Git source: `saintmi/lumivara`, branch `main`.
- Production deployment: `dpl_J9RhQymvEHUENmjthHttvMGtUPKc`, state READY.
- Deployed commit: `bc0663a090d9460d6b2c73f7656f8392c194b7fd`.
- Production URL: https://lumivara-api-appmi.vercel.app
- Runtime variables `DATABASE_URL_ALKES`, `DATABASE_URL_CADAS`, and `DATABASE_URL_OWNER_READONLY` are configured as encrypted Production environment variables. Their values are intentionally omitted from this report.
- The three variables were sourced from Neon project `lumivara-standalone`, sole branch `main`, database `lumivara`, using their respective least-privilege logins.

Production HTTP verification against the latest deployment:
- `GET /healthz`: HTTP 200, `{"status":"ok","service":"lumivara-api"}`.
- `GET /readyz`: HTTP 200, `{"status":"ready"}`.
- The readiness check authenticates all three configured database connections and verifies PostgreSQL 18, least-privilege login/runtime-role assumptions, schema access, forced RLS, and owner read-only privileges.
- No DSN, password, login name, PostgreSQL role name, server version, or RLS inventory is returned by the public readiness endpoint.

## 6. Public readiness endpoint hardening

- `api/main.py` now keeps all detailed database checks server-side and returns only `{"status":"ready"}` when all checks pass.
- Any failed readiness probe returns HTTP 503 with the generic response `{"detail":"Database readiness checks failed"}`. Environment variable names, database login/role names, and internal diagnostics are not included in the public response.
- Server-side warning logs identify only the failed configured connection variable; they do not log DSNs or passwords.
- `scripts/test_readyz.py` now asserts the exact minimal success response and tests that simulated failures do not disclose database variable names or role/login identities.
- `scripts/test_api_http.py` verifies that missing configuration also produces only the generic failure response.

## 7. CI, deployment and safety evidence

- GitHub Actions CI run #716: SUCCESS, 2/2 jobs, exact main commit `bc0663a090d9460d6b2c73f7656f8392c194b7fd`.
- Package/static job: PASS.
- PostgreSQL 18 migration/integration job: PASS, including all nine ordered migrations, six SQL acceptance suites, master-data import integration, and PostgreSQL-backed HTTP/readiness tests.
- Vercel production deployment from the same commit: READY.
- Production `/healthz` and `/readyz`: HTTP 200.
- No Git or Neon branch was created. All source and test changes were committed directly to GitHub `main`.
- No production Neon schema, migration, or business data was changed during this hardening task.
- No DSNs, passwords, or secret values are stored in Git or this report.

**Scope status:** the standalone API service and its database readiness/security checks are deployed and verified. This does not certify the entire Lumivara ERP product as production-ready; outstanding frontend, workflow coverage, Odoo live E2E/reconciliation, backup/restore and full release gates remain separate roadmap items.
