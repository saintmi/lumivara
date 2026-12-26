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

## 5. Deployment and runtime environment status

**BLOCKED — no verified backend service target.**

The only Vercel project visible to the connected account is lumivara-finance-dashboard-preview. Its environment-variable list is empty, its deployment does not expose /readyz, and its Git source was not established as the standalone Lumivara API. No Railway Lumivara project was found. It is unsafe to store database DSNs in that unverified frontend/preview project.

Therefore:
- Neon login roles and credentials are provisioned and verified directly against the actual Neon database.
- The three DSNs are not yet installed in a confirmed production API service.
- The updated /readyz has not yet been executed over HTTP in the production backend using those actual DSNs.
- No production deployment was performed.

Do not mark Lumivara production-ready until the correct API service is identified, the three encrypted runtime variables are configured there, and the deployed /readyz returns ready with all three checks.

## 6. Changes and safety

- No secrets or connection strings are included in this report or Git.
- No production table data, schema, or migrations were changed.
- One database login role was created: lumivara_owner_login; it is scoped read-only and inherits lumivara_owner_readonly.
- The owner login's password is never written into Git or reports.
- No Git or Neon branch was created.
- No deployment was performed.


## 7. Final CI and deployment verification

- CI run #711: SUCCESS, 2/2 jobs, exact main commit b73c7c844096dbf5f8c4ad5248dc684aa68ad798.
- Package/static job: Ruff lint, Ruff format, package/import and route checks all PASS.
- PostgreSQL 18.7 job: all nine migrations, 48-table inventory, six SQL suites, and PostgreSQL-backed integration tests PASS.
- New HTTP TestClient readiness test: 1/1 PASS. It executes the updated /readyz implementation against the disposable PostgreSQL 18 CI service. This is CI endpoint proof, not a production Neon HTTP request.
- Separate live Neon verification: each of the three actual login roles authenticated, assumed its runtime role using SET ROLE, and completed real SELECT checks against Neon PostgreSQL 18.7. Alkes/CADAS cross-division SELECT is denied; owner can read both divisions and cannot write.
- Deployment target search: no Vercel project is linked to saintmi/lumivara. The only project named for Lumivara is lumivara-finance-dashboard-preview; it has no environment variables and /readyz returns 404. The available Railway projects are cadas-video-production-e2e and APPMI, not Lumivara.
- Consequently no production runtime variables were set and no deployment was made. The deployed HTTP /readyz test using actual Neon DSNs remains BLOCKED until the owner identifies or authorizes creation of the correct backend service.
