# LUMIVARA — PRODUCT FINALIZATION MARATHON REPORT

**Tanggal:** 2026-12-27  
**Repository:** `saintmi/lumivara`  
**Branch:** `main`  
**Code commit verified:** `c39a380d60d41670d453c3f4c400146c03dbefe7`  
**CI:** Run #704 — SUCCESS (2/2 jobs)  
**CI URL:** https://github.com/saintmi/lumivara/actions/runs/52009102849  
**Database test target:** Disposable PostgreSQL 18.7 GitHub Actions service  
**NeonDB production:** Not used for integration testing  
**Deployment:** Not performed

---

## 1. Executive result

The requested PostgreSQL 18 integration gate is now enabled and passing in GitHub Actions. The test suite no longer depends on Docker running on the owner's laptop.

**Technical CI result: PASS.**  
**Full production readiness: NOT READY**, pending dedicated Neon runtime connection configuration and a real `/readyz` check against the intended runtime roles.

No production database schema/data writes, Neon branch creation, deployment, paid API usage, or Tax Intelligence work was performed.

## 2. CI #704 evidence

| Job / gate | Result |
|---|---|
| `package-and-static` | PASS |
| `ruff check api scripts odoo_addons` | PASS |
| `ruff format --check` | PASS |
| API package/import and route regression checks | PASS |
| `postgresql-18-migrations` | PASS |
| PostgreSQL 18 version check | PASS |
| Ordered migrations | 9/9 PASS |
| Schema inventory | 48 tables verified |
| SQL regression suites | 6/6 PASS |
| Master-data import API integration | PASS |
| PostgreSQL-backed Python integration suites | PASS |
| CI overall | SUCCESS (2/2 jobs) |

The PostgreSQL 18 service database is named `lumivara_test_ci`. The CI DSN uses a loopback host; the guard additionally checks `inet_server_addr()`. A private service-container bridge address is permitted only when both `GITHUB_ACTIONS=true` and `CI=true`; public/Neon addresses remain rejected. This exception is necessary because PostgreSQL reports its private container IP behind the GitHub Actions loopback port mapping.

## 3. Python integration test results

| Test suite | Result |
|---|---:|
| `test_sales_order_api.py` | 6/6 PASS |
| `test_picklist_delivery_returns_api.py` | 7/7 PASS |
| `test_equipment_api.py` | 4/4 PASS |
| `test_cadas_read_api.py` | 10/10 PASS |
| `test_owner_inspect_isolation.py` | 9/9 PASS |
| `test_idempotency_concurrency.py` | 5/5 PASS |
| `test_runtime_privileges.py` | 6/6 PASS |
| `test_api_db_http.py` | 2/2 PASS |
| `test_guard_unit.py` | 16/16 PASS |
| `test_api_http.py` | 19/19 PASS |
| **Total** | **84/84 PASS** |

### What these tests prove

- Picklist, delivery, and return tests create unique fixtures and only update rows identified by their own returned IDs. Broad division-wide UPDATE statements have been removed.
- Equipment serial fixtures follow the actual procurement → GRN → QC accepted → available lifecycle before asset registration.
- Missing RLS-protected tables now fail the test instead of silently skipping the assertion.
- Runtime division permissions and owner read-only privileges are exercised under the corresponding database roles.
- Idempotency uses real PostgreSQL transactions and two concurrent connections. The same key returns one committed response and persists one idempotency row.
- HTTP sales-order creation commits against PostgreSQL. Replaying the same idempotency key returns the original result. A forced line foreign-key failure returns an error and rolls back both the parent order and idempotency record.
- The 19-route HTTP regression suite verifies auth/routing/validation. It is separate from the DB-backed HTTP transaction tests.

### Test scope limitation

The DB-backed HTTP transaction/rollback proof currently covers sales-order creation and idempotent replay. The picklist, delivery, and returns suite verifies owned fixtures, table constraints, and relevant database triggers; it is not a complete HTTP E2E test for every one of those endpoints.

## 4. Correctness and security changes

- Sales-order product fixtures now use the schema's `base_uom_id` relationship and unique fixture values.
- Picklist tests no longer mutate all draft rows or arbitrary picklist lines in a division.
- Equipment serials enter quarantine and are released through an accepted QC inspection fixture; tests no longer bypass the lifecycle guard.
- RLS catalog assertions require every expected table to exist and have both RLS and FORCE RLS enabled.
- Cross-division access checks expect privilege denial.
- Owner read-only tests verify the role cannot perform DML or DDL.
- Idempotency uniqueness fixtures use valid 64-character SHA-256 values.
- A concurrent idempotency test uses two independent PostgreSQL connections and verifies one persisted record.
- Test connections validate the DSN, test database name, and actual PostgreSQL server address.

## 5. Production configuration still outstanding

The successful CI test uses a disposable database and test roles. It does **not** configure or validate the real Neon runtime credentials.

| Remaining item | Status |
|---|---|
| `DATABASE_URL_ALKES` dedicated runtime connection in Neon | NOT VERIFIED / owner configuration required |
| `DATABASE_URL_CADAS` dedicated runtime connection in Neon | NOT VERIFIED / owner configuration required |
| `DATABASE_URL_OWNER_READONLY` dedicated owner login | NOT VERIFIED / owner configuration required |
| `/readyz` against the actual Neon runtime connections | NOT RUN |
| Production deployment | NOT AUTHORIZED / NOT DONE |
| Frontend readiness | Outside this backend API CI gate |

The owner/read-only CI test uses the disposable database and switches to the owner role. This proves the role's effective privileges in the test database, but it does not prove the production owner login credential or Neon connection string.

## 6. Safety and scope

- All work and commits remain on `main`.
- No new Git or Neon branches were created.
- No Neon production database was used by CI tests.
- No production DDL, migrations, imports, seeds, or data mutations were run.
- No deployment was performed.
- No secrets were added to Git or printed in CI output.
- Tax Intelligence remains deferred until explicitly authorized.

## 7. Final verdict

**CI / PostgreSQL 18 integration gate: PASS.**  
**Backend production readiness: NOT READY until the dedicated Neon runtime DSNs are configured securely and `/readyz` is verified against those actual credentials.**

Next permitted operational step is to configure and validate the runtime connection strings without exposing secrets. Production deployment remains a separate action requiring explicit authorization.
