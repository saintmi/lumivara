# Lumivara — NeonDB Standalone Migration

Status: **MIGRATIONS 0001–0008 LAST RECORDED AS APPLIED TO DEDICATED NEON MAIN; REPOSITORY/CI NOW CONTAIN AND VALIDATE NINE MIGRATIONS; LIVE APPLICATION OF 0009 NOT YET VERIFIED; APPLICATION RELEASE IN PROGRESS**
Target: Neon PostgreSQL 18, Singapore region
Neon project: lumivara-standalone (silent-tree-90780174)
Database: lumivara
PostgreSQL: 18.7, Singapore (aws-ap-southeast-1)
Authoritative Neon branch: main (br-sparkling-cell-bipuumhs) — exactly one branch

## 1. Binding architecture and data decision

Lumivara is a standalone application using Neon PostgreSQL 18 as its only operational database. MariaDB is retired and must not be used in local development, CI, staging or production. ERPNext/Frappe is legacy business-rule/reference material, not the target runtime.

**Approved initial data state:** the operational database starts empty. The only initial rows permitted are the two required system division records (supplier_alkes, cadas) and subsequent owner-approved master data imports for Supplier Alkes and CADAS. No historical transactions, opening balances, stock quantities, batch/serial records, invoices, payments or ledger entries are imported.

Master data imports must be reviewed, normalized, deduplicated and traceable to an owner-provided source file. Every import must produce a manifest with source filename, SHA-256, timestamp, row counts, rejected rows and reconciliation results. Never fabricate missing fields or infer opening stock/financial positions.

## 2. Runtime architecture

- Frontend: Vercel.
- API/backend: authenticated server-side Vercel functions or a separately deployed API service if justified.
- Database: Neon PostgreSQL 18.
- Schema authority: ordered SQL migrations under db/migrations/.
- Odoo: sole official GL/AR/AP/accounting and tax ledger. Lumivara stores operational workflows and Odoo references/handoff/reconciliation metadata only.

## 3. Initial database foundation

Migration 0001_core_foundation.sql creates:
- core: divisions, application identities, memberships, audit events and migration catalog.
- alkes: units, suppliers, product categories, products and warehouses.
- cadas: students, tutors and tutoring service masters.
- integration: Odoo record references, never ledger postings.

The migration seeds exactly two division identity rows and no business master or transactional rows. Division-scoped tables enable and force RLS. Access uses three distinct non-login database roles: Supplier Alkes runtime, CADAS runtime, and owner read-only. Ordinary application logins must receive exactly one division role; never grant both division roles to an ordinary login. The owner role is SELECT-only. Policies use current_user, not client-editable session variables. Provision secret-bearing Neon login roles separately and grant only the matching non-login role.

The first migration is a foundation, not the complete operational schema. Follow-up migrations add procurement/GRN, inventory ledger, batches/serials, QC/recall, sales/dispatch, equipment/service, Odoo outbox/inbox, idempotency and reporting after domain contracts are reviewed.

## 4. Master data import scope

### Supplier Alkes
- Suppliers and approved contacts/addresses.
- Product catalog, categories, manufacturer/brand, SKU/barcode and units of measure.
- Warehouses and locations, without stock balances or opening quantities.

### CADAS
- Student and guardian contact master data.
- Tutor master data and expertise/compensation basis.
- Tutoring services, subjects/grade bands and approved price lists.
- No enrollment history, attendance, invoices, payments, receivables, tutor payables or accounting entries in initial import.

Import only columns supported by verified source files. Minimize sensitive student/guardian fields and restrict them to authorized CADAS roles.

## 5. CI acceptance

CI uses PostgreSQL 18 only. It applies all ordered migrations to an empty database and runs clean-start/RLS tests. The test verifies two required division rows, no business master data at bootstrap, division-specific runtime roles, cross-division write rejection, and owner read-only visibility. PostgreSQL connectivity smoke checks alone are not schema acceptance.

Further acceptance is required for upgrade paths, authenticated API actor context, owner cross-division read-only visibility, negative access matrix, concurrent stock reservations, idempotent receipts, audit lineage, Odoo outbox/reconciliation and backup/restore.

## 6. Neon live migration status

The dedicated project `lumivara-standalone` was created in the same Neon account after the previous project reached its active-time quota. Exactly one branch exists: `main` (`br-sparkling-cell-bipuumhs`). The last recorded live verification states that migrations 0001–0008 were applied directly to this existing branch and that their checksums were recorded in `core.schema_migrations`; it found 47 base tables and 2 views. Six SQL acceptance suites passed against live Neon using savepoint rollback; all 45 operational base tables were empty after those tests. Migration 0009 (`api_idempotency`) was added to the repository afterward and is included in current CI, but its application to live Neon `main` is not established by the evidence recorded here. Do not apply it automatically: first inspect the existing Neon migration catalog and schema using the approved read-only process, then obtain explicit owner authorization before any DDL. No business master data, opening stock, historic transactions or ledger history has been imported.

The old project `lumivara-balaka-poc-20261223` remains untouched and must not be deleted until application runtime, external integrations, backup/restore and final release gates pass. Do not create any branch to work around quota or for testing.

## 7. Non-negotiable controls

- No MariaDB dependency anywhere.
- No Neon branches other than the existing main.
- No Frappe/ERPNext runtime on Neon.
- No production cutover, destructive DDL, import or Odoo ledger posting without explicit owner authorization.
- Teacher/student review is not a technical development blocker.
- CADAS-Cara-Cerdas Stage 6 remains future scope and cannot block Lumivara.


## 8. Supplier Alkes procurement and evidence slice

Migration 0002 adds purchase orders/lines, non-posting GRN staging/lines, customer qualification evidence, and sales-document intake. GRN staging captures physical receipt evidence, supplier batch/expiry/serial details, and a delivery-note object reference/hash. Batch/serial requirements are enforced by a database trigger. Inspection remains pending; this migration does not release stock, create stock balances/movements, create invoices, or post to Odoo.

Sales evidence registers are review-first. Extracted document payloads are stored as JSON for review and never auto-submitted into an order or accounting workflow. Attachments remain in object storage; PostgreSQL stores object keys and SHA-256 metadata.


Procurement lifecycle guards enforce draft-only PO line edits, immutable submitted PO commercial fields, submitted-PO prerequisite for GRN submission, a delivery-note object/hash, at least one GRN line, and immutability of receipt facts/lines after submission. GRN staging remains evidence-only; it does not post inventory.


## 9. CADAS learning operations

Migration 0003 adds class groups, student enrollments, scheduled sessions and attendance. Composite foreign keys keep students, tutors, services, class groups and sessions within CADAS. Attendance requires an active enrollment in the session's class group on the session date. These are operational records only; no historical enrollments, attendance, invoices, payments, receivables, tutor payables or ledger records are imported at clean start.


## 10. Inventory ledger, distribution and equipment

Migration 0004 introduces the append-only stock ledger, batch/serial identities, QC dispositions, quarantine events, recall targets and FEFO availability views. Stock leaving a warehouse is checked against on-hand quantity under a transaction advisory lock. Expired, unreleased, recalled and quarantine stock is not eligible for outbound movement. Batch/serial identity is required according to the product master tracking flags.

Migration 0005 adds sales orders, picklists, delivery runs, equipment assets, immutable lifecycle events, service orders and Odoo outbox/retry records. Picklist allocation checks FEFO or serial availability; confirming picked quantities posts an inventory issue. GRN staging remains non-posting until QC and a controlled stock movement. Equipment lifecycle state changes must be represented by append-only lifecycle events.

## 11. Master-data import contract

Migrations 0006 and 0008 provide the import staging/rejection/report tables and Alkes customer master. The standalone API accepts base64-encoded UTF-8 CSV for an allow-listed entity per division, including Supplier Alkes suppliers/customers/UOM/categories/products/warehouses and CADAS students/tutors/services/class groups. It computes a source SHA-256, canonical row SHA-256, validates headers/required fields/types/dependencies, detects duplicate natural keys within a file and returns an idempotent existing batch for an exact source replay. Rejected rows are persisted with code, field and message; validation and application reports have their own SHA-256.

Only validated rows may be applied, using division-scoped upserts. Supplier/customer imports enqueue signed/idempotent Odoo partner-master events. No opening stock, balances, historical transactions, enrollments, attendance, invoices, payments or ledger history are part of the clean-start import contract. The business import remains empty until owner-supplied source files are available.

## 12. Standalone backend and Odoo handoff

The FastAPI application in `api/main.py` validates JWT signatures through configured JWKS, issuer and audience, then resolves the token subject to a division membership in PostgreSQL. It uses separate Alkes and CADAS database connection strings, each inheriting only its corresponding runtime role, and explicitly sets that role before querying. Import preview/apply is restricted to division administrators.

The Odoo bridge addon is in `odoo_addons/lumivara_bridge`. It accepts HMAC-signed partner master events with the event type, division, idempotency key and payload hash included in the signed envelope. It only upserts `res.partner` supplier/customer master data. The Lumivara outbox worker retries failures with backoff, dead-letters repeated failures and recovers stale processing claims. It does not post GL, AR, AP, invoices, payments or tax entries.

## 13. Acceptance and live configuration

CI uses PostgreSQL 18, applies all nine ordered migration files to an empty database, records actual migration-file SHA-256 checksums, verifies nine migration-catalog rows and 48 base tables, and runs six SQL acceptance tests. This is not a Neon live migration. The latest CI run must be checked against the exact current `main` SHA before any acceptance claim.

Live Neon remains blocked by the previously observed HTTP 402 quota limit. Do not create another Neon branch or use MariaDB as a workaround. After quota is restored, inspect the existing Neon `main` first, compare schema/migration catalog, then request explicit owner authorization before applying DDL. Provision one login per division runtime role and a read-only owner login; configure JWT issuer/JWKS/audience, Vercel runtime environment, Odoo webhook URL/secret and a scheduled outbox worker before live end-to-end testing.



## 14. CI acceptance record — 2026-12-24

GitHub Actions run #624 passed on the exact repository `main` SHA `1e54a0bc59a9f500fbd753d77c1398a6813482a9`:

- `package-and-static`: PASS, including Python source compilation, runtime dependency install, FastAPI/Vercel entrypoint import, Odoo adapter import, Ruff lint and format checks.
- `postgresql-18-migrations`: PASS, including PostgreSQL 18 clean-database migration apply, nine migration checksum records, 48 base tables, six SQL acceptance tests and the Python import-service integration test.
- The import-service integration test ran under both Supplier Alkes and CADAS runtime roles. It exercised source checksum, exact-file replay, duplicate natural keys, rejected rows, approved apply, Alkes master upserts, CADAS master upserts/class groups, Odoo partner outbox creation and the absence of opening stock/enrollments/attendance.
- The distribution/equipment SQL test verifies FEFO prevents allocation from a later-expiry batch while an earlier-expiry batch remains available, picked quantity posts an issue, serial equipment lifecycle events update state, and event/outbox payload history is immutable.

This PASS is CI evidence only. It does not represent a live Neon migration, a Vercel deployment or a successful connection to a production Odoo instance. Neon live SQL remains blocked by the current active-time quota (6,384 seconds used against 3,600 seconds; next reset 2027-01-01). Do not attempt a live write until quota is available and the owner authorizes the migration.



## 12. Current application runtime and release gaps (2026-12-24)

- Live Neon database foundation is schema-ready and acceptance-tested, but the API is not yet configured for hosted runtime.
- Current FastAPI routes include health/readiness, JWT/JWKS verification, division identity lookup and master-data import preview/apply. Operational CRUD/API workflows for all procurement, GRN, inventory, QC, sales, distribution, equipment and CADAS operations are not yet exposed in this API source. Database schema/SQL acceptance must not be represented as a complete user-facing product.
- Vercel team inspection found a project named `lumivara-finance-dashboard-preview` with one READY production deployment but no environment variables and no Git-linked Lumivara source. It is not currently configured as the standalone Lumivara API deployment.
- API runtime requires `DATABASE_URL_ALKES`, `DATABASE_URL_CADAS`, `JWT_JWKS_URL`, `JWT_ISSUER`, and `JWT_AUDIENCE`. The two database app-role placeholders are currently NOLOGIN until secure credentials are provisioned and stored in the intended hosting environment.
- Odoo adapter requires `ODOO_WEBHOOK_URL` and `ODOO_WEBHOOK_SECRET`. No actual Odoo endpoint or signing secret is configured; only source-level adapter/CI validation exists. Do not activate financial posting.
- No Vercel deployment, hosted /readyz, authenticated API E2E, Odoo live E2E, backup restore drill, or final cutover has been completed.
- Odoo remains the sole official GL/AR/AP and tax ledger. No financial posting is permitted from Lumivara.



## 11. Live Neon verification — 2026-12-27 (supersedes earlier pending-0009 statements)

- Preflight on the existing `main` branch confirmed that `core.schema_migrations` contained 0001–0008, `core.api_idempotency` did not exist, and there were 47 application tables.
- After inspecting `db/migrations/0009_api_idempotency.sql`, migration 0009 was applied transactionally to the existing Neon `main` branch. No temporary branch, clone, restore or additional Neon project was created.
- The recorded live checksum is `276e438f153fc1d00a3dbf77f1ad068fcf9c6c3dcb0c62a29cb429fa4bec61cb`; the live catalog now reports 9 migrations and 48 application tables.
- The new table has ENABLE RLS and FORCE RLS, a division-specific runtime policy, an owner SELECT policy, SELECT/INSERT grants for division runtime roles and SELECT-only grant for the owner role.
- Post-apply inventory reports 94 policies and 46 tables with forced RLS. Two core tables (`core.divisions`, `core.schema_migrations`) are intentionally not division-scoped.
- Authenticated Neon role checks verified Alkes and CADAS login-to-runtime-role assumptions, denied tested cross-division table access, and confirmed the Owner login can assume the read-only role and SELECT both divisions. The Owner role has no INSERT privilege on `core.api_idempotency`.
- No business master data, opening stock, historical transactions, invoices, payments or ledger entries were inserted or changed.
- This evidence supersedes the earlier §6/§10 text saying that live application of 0009 was pending. It does not establish complete application readiness: JWT/JWKS login configuration, operational UI, Odoo live E2E/reconciliation, browser E2E, backup/restore and full release gates remain outstanding.
