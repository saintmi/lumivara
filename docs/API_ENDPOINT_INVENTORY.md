> **CURRENT SOURCE SNAPSHOT — 2026-12-29 (current main):** The old audit checkpoints and route tables below are historical evidence and must not be used as current route counts. Current source hashes: `api/main.py` `5003e99d3b85741276f561bcfd36809761231c98`, `api/workflows.py` `caee0b8ff9d6832665d3f3e0b87d14a4c2b61290`, `api/owner_mfa.py` `ddd1e175dd1f713a6d8b79fc9af21afc463bd42c`. Current declared route count is 50: 9 in `api/main.py` and 41 in `api/workflows.py`. Current main source has no Finance/Accounting or Tax API routes; live Neon also has no `finance` or `tax` schema. Owner MFA is not active (`enabled=false`, `second_factor_required=false`). The current route families and exact-SHA live/CI evidence are summarized in the latest checkpoint in [ROADMAP.md](../ROADMAP.md).

# Lumivara API Endpoint Inventory

## Current source snapshot — 2027-01-01 (main, migrations 0001–0026)

This section supersedes every route count or "no finance/tax routes" statement below it. Those older sections are retained as historical checkpoints only.

| Family | Router | Routes | Scope |
|---|---|---|---|
| Health | `api/main.py` | `GET /healthz`, `GET /readyz` | Public; `readyz` now also requires the `finance.accounting_mappings`, `bank_accounts`, `subledger_documents`, `subledger_lines`, `payments`, `payment_allocations` and `bank_statement_lines` relations with SELECT privilege. |
| Identity / catalog / imports / Owner MFA / tax ask | `api/main.py` | 14 | Unchanged; Neon JWT verified once per request through `api/jwks.py` (one cached JWKS client per issuer, identity-provider outage → 503, never 401). |
| Operational workflows | `api/workflows.py` | 59 | Procurement, GRN, inventory, QC, quarantine, FEFO, recalls, CADAS, sales, picklists, delivery, returns, equipment, reports, Owner legal-entity/tax configuration, knowledge, accounting reports, tax calculation. `GET /tax/calculate` requires `tax_category_code` + `rule_code`, accepts optional `as_of`, and uses only an approved source-backed effective-dated tax rule version; no applicable approved rule or no deterministic rate fails closed. `GET /owner/tax-configuration` returns rule-version provenance; `POST /owner/tax-rules/drafts` creates an Owner-only idempotent draft and never auto-approves it. Added: `POST /purchase-orders/{id}/cancel`, `POST /grn-staging/{id}/cancel`, `POST /picklists/{id}/cancel`. |
| Native accounting | `api/accounting.py` | 8 | Journals, opening balances, post, reverse, `POST /accounting/journals/{id}/void` (draft only), period close/reopen (Owner step-up), reconciliation. |
| Finance subledger | `api/finance.py` | 23 | Account mappings, cash/bank accounts, AP/AR documents and lines, issue/cancel/void-issue/reverse, payments and reversal, allocations, bank statement lines, reconciliation match/unmatch and report, aging. |

Behaviour corrections in this snapshot (each covered by an authenticated PostgreSQL 18 test):

- `POST /picklists/{id}/reserve`, `PATCH /picklists/{id}/lines/{line_id}`, `POST /delivery-runs/{id}/dispatch` and `POST /delivery-runs/{id}/complete` wrote an `updated_at` column that does not exist on `distribution_picklists`, `distribution_picklist_lines` or `delivery_runs`; every call failed with 409. They now complete; dispatch stamps `departed_at` and requires a reserved picklist; complete records `recipient_name` (required by the database).
- Pick quantities are cumulative (may only grow up to the allocation); reservation re-validates allocation against current stock; picklists require a confirmed sales order.
- GRN lines may not exceed the open ordered quantity; stock receipts may not exceed the GRN line; QC requires a submitted GRN; GRN/PO cancellation is blocked once stock is booked.
- Subledger journals (`entry_kind` `subledger_document` / `payment`) are voided or reversed only through `/finance/...` endpoints; `journal_entries.status` gained `voided`.
- `POST /knowledge/ingest` stores the request digest for idempotency, so an identical replay returns the cached response instead of 409.


Audit basis: GitHub `main` at commit `a90eca77eed063995c906df4ed6bcc1c97c6fce4` (2026-12-26). This document inventories routes declared by `api/index.py`, `api/main.py`, and `api/workflows.py`. It is a source-code inventory, not evidence of a live deployment or successful end-to-end execution.

## Runtime contract

- ASGI application: `api.index:app`; it imports the FastAPI app from `api.main` and registers the operational router from `api.workflows`.
- API title/version: `Lumivara API` / `0.1.0`. Built-in OpenAPI and ReDoc routes are disabled.
- Protected endpoints validate a Bearer JWT using `JWT_JWKS_URL`, `JWT_ISSUER`, and `JWT_AUDIENCE`.
- Division-specific database connections are configured with `DATABASE_URL_ALKES` and `DATABASE_URL_CADAS`. The application explicitly executes `SET ROLE lumivara_supplier_alkes_runtime` or `SET ROLE lumivara_cadas_runtime` before division queries.
- Operational mutation endpoints in the workflow router require an `Idempotency-Key` header. The implementation rejects a reused key with a different request body.
- Runtime dependencies are declared in `requirements-runtime.txt`: FastAPI, psycopg, PyJWT with crypto support, and Uvicorn.

## Core and master-data routes

| Method | Route | Scope | Behavior |
|---|---|---|---|
| GET | `/healthz` | Public | Process health response; does not prove database readiness. |
| GET | `/readyz` | Public | Checks `DATABASE_URL_ALKES`, `DATABASE_URL_CADAS`, and `DATABASE_URL_OWNER_READONLY`; verifies PostgreSQL 18, login membership, `SET ROLE`, schema access, forced RLS, and owner SELECT-only privileges. |
| GET | `/v1/{division}/me` | Authenticated | Resolves JWT subject to an active user and membership in the requested division. |
| GET | `/v1/{division}/catalog/{resource}` | Authenticated | Read-only, server-allowlisted master-data catalog with limit/offset and optional inactive rows. |
| POST | `/v1/{division}/imports/preview` | Division administrator | Accepts base64-encoded UTF-8 CSV, stages and validates an allow-listed master-data import, and records row-level rejection evidence. |
| POST | `/v1/{division}/imports/{batch_id}/apply` | Division administrator | Applies rows from a previously validated import batch. |

### Catalog resources

- Supplier Alkes: `suppliers`, `products`, `warehouses`, `units`, `categories`.
- CADAS: `students`, `tutors`, `services`, `class_groups`.
- Catalog pagination is constrained to 1–200 rows per request and non-negative offset. Table and column identifiers come from server-side allowlists, not user-supplied SQL.

### Master-data import entities

- Supplier Alkes: `supplier`, `customer`, `unit_of_measure`, `product_category`, `product`, `warehouse`.
- CADAS: `student`, `tutor`, `service`, `class_group`.
- Source CSV is limited to 10 MiB after base64 decoding. The service records source SHA-256, row hashes, duplicate natural keys, validation rejections, and application reports. Exact source replay returns the existing batch.
- Supplier/customer master imports enqueue partner-master events for Odoo; they do not create accounting entries or opening stock.

## Operational workflow routes

All routes below are prefixed with `/v1/{division}`. Supplier Alkes routes are division-gated to `supplier_alkes`; CADAS routes are division-gated to `cadas`. Mutations use transactional PostgreSQL operations, audit events and idempotency keys.

| Method | Route suffix | Division | Behavior |
|---|---|---|---|
| POST | `/purchase-orders` | Supplier Alkes | Create purchase order and lines. |
| POST | `/purchase-orders/{po_id}/submit` | Supplier Alkes | Submit a draft purchase order. |
| POST | `/grn-staging` | Supplier Alkes | Create non-posting goods-receipt evidence and lines. |
| POST | `/grn-staging/{grn_id}/submit` | Supplier Alkes | Submit GRN staging evidence; response explicitly reports no inventory posting. |
| POST | `/inventory/batches` | Supplier Alkes | Register a batch identity and expiry. |
| POST | `/inventory/serials` | Supplier Alkes | Register a serial-unit identity. |
| POST | `/inventory/qc-inspections` | Supplier Alkes | Record QC inspection outcome/evidence. |
| GET | `/inventory/fefo` | Supplier Alkes | Query FEFO-available stock for a product, optionally filtered by warehouse. |
| POST | `/recalls` | Supplier Alkes | Open a recall case. |
| POST | `/recalls/{recall_id}/targets` | Supplier Alkes | Add an affected batch, serial, customer or quantity target. |
| POST | `/inventory/receipts` | Supplier Alkes | Record a stock receipt after QC release. |
| POST | `/enrollments` | CADAS | Create a student enrollment. |
| PATCH | `/enrollments/{enrollment_id}/status` | CADAS | Change enrollment status. |
| POST | `/class-sessions` | CADAS | Create a scheduled class session. |
| PUT | `/class-sessions/{session_id}/attendance` | CADAS | Record a batch of student attendance. |

## Adjacent integration components

- `api/odoo.py` implements canonical JSON hashing, HMAC-signed webhook delivery, idempotency headers and response parsing.
- `scripts/dispatch_odoo_outbox.py` is a CLI worker for pending/retry outbox events. It records attempts, retries with backoff and moves repeated failures to dead-letter state.
- `odoo_addons/lumivara_bridge` exposes the Odoo webhook receiver and upserts supplier/customer records in `res.partner`. The inspected handler is restricted to `supplier_alkes` partner-master events.
- These components are not themselves evidence that an Odoo instance is configured, that the worker is scheduled, or that a live handoff has passed.

## Coverage gaps identified by source inspection

The repository has schema/domain foundations for more workflows than the standalone HTTP API currently exposes. The following are not present as routes in `api/workflows.py` at the audit commit:

1. Sales-order creation and lifecycle, picklist allocation/picking, dispatch/delivery runs, delivery confirmation and returns.
2. Equipment registry, installation/commissioning, warranty claims, preventive maintenance and service-visit lifecycle.
3. Stock transfer and adjustment workflows beyond the QC-released receipt route.
4. Operational list/detail/update endpoints for purchase orders, GRNs, batches, serials, QC inspections, recalls, enrollments and class sessions; the current API is predominantly create/submit plus the FEFO query.
5. Dedicated API views for Odoo outbox state, retry/dead-letter management and reconciliation evidence.
6. Owner cross-division read-only API access. The current division connection mapping uses the two division runtime DSNs; the owner read-only database role is not exposed through a separate owner API path.
7. A user-facing frontend. The repository tree contains no standalone React/Next.js, Vue, Svelte, HTML or CSS frontend. Existing `lumivara/` modules are legacy Frappe/ERPNext app structures and must not be treated as the accepted standalone runtime.

These are coverage findings, not authorization to implement accounting-ledger posting, tax intelligence, or other deferred scope. Odoo remains the sole official GL/AR/AP ledger. Tax Intelligence remains deferred by owner direction.

## Test evidence and limits

- `scripts/test_catalog_api.py` checks the catalog allowlist and route presence.
- `scripts/test_workflow_api.py` checks the 15 required workflow route declarations; it is a route-presence test, not a full HTTP/database end-to-end test.
- `scripts/test_master_import_api.py` exercises Alkes and CADAS import behavior against PostgreSQL, including exact-file replay, duplicate/rejected rows, upserts, Odoo outbox creation and clean-start constraints. The current CI workflow invokes this script using its isolated PostgreSQL 18 service.
- `db/tests/001_...` through `006_...` are six SQL acceptance suites run by CI.
- The latest owner-reported CI #676 passed its two required jobs. That evidence does not prove live Neon readiness, Odoo live integration, browser E2E, deployment, backup/restore or production acceptance.

## Next implementation order

1. Close the missing runtime DSN/JWT configuration and security acceptance without sharing secrets or using owner credentials as application runtime credentials.
2. Complete master-data import acceptance in isolated PostgreSQL 18 and preserve owner-approved clean-start rules.
3. Add and test missing Supplier Alkes transactional routes in dependency order: sales order → pick/allocate → dispatch/delivery → returns/recall; then equipment lifecycle.
4. Complete CADAS operational read/query/update coverage and role-scoped reporting.
5. Add owner read-only cross-division inspection endpoints without weakening division RLS.
6. Build the standalone Indonesian-first frontend against documented API contracts.
7. Verify scheduled Odoo outbox worker, live signed partner-master E2E and reconciliation; do not add GL/AP/AR, invoice, payment, journal or tax posting.
8. Run browser E2E, restore rehearsal and release acceptance before any production-ready claim.

No production database changes or deployment are performed by this inventory.



## Current source checkpoint — 2026-12-27

This addendum supersedes the earlier 21-route count above. The current `main` source was inspected at `api/main.py` and `api/workflows.py`:

- Six core/master-data routes remain in `api/main.py`.
- `api/workflows.py` currently declares 34 routes, for 40 total declared routes.
- Added Supplier Alkes workflow coverage includes sales-order create/status, picklist create/reserve/line update, delivery-run create/dispatch/complete, returns creation, equipment asset/lifecycle/service-order creation.
- Added CADAS read endpoints include students, tutors, services, class groups, enrollment-by-service report and attendance-by-session report.
- Added Owner endpoint: `GET /v1/{division}/owner/inspect/catalog/{resource}`. It checks a signed JWT `role=owner` claim and uses `DATABASE_URL_OWNER_READONLY` with `SET ROLE lumivara_owner_readonly`. The database role was independently verified to read both divisions and not write to the new idempotency table. This does not prove a secure Owner login, session lifecycle or MFA implementation.
- The current route inventory still does not constitute complete ERP workflow coverage. Remaining gaps include complete procurement/RFQ lifecycle and transactional read/detail/update views; QC disposition and quarantine/release lifecycle; stock transfer/adjustment; complete delivery/returns lifecycle; equipment installation/commissioning, warranty and preventive maintenance; complete CADAS operational/financial reporting; and Odoo outbox/reconciliation monitoring APIs.
- `public/index.html` is a published navigation/workspace shell, not a transactional frontend. It only checks `/healthz`, displays no fabricated operational figures, and explicitly leaves login disabled pending identity-provider configuration.
- The current Vercel Production environment-variable inventory contains the three scoped database DSNs only; `JWT_JWKS_URL`, `JWT_ISSUER` and `JWT_AUDIENCE` were not present. Do not enable login until a secure identity provider and MFA design are configured and verified.
- CI #723 passed both required jobs on commit `f42c3e7ec2e4290b158b6359147ff615937f24cd`; Vercel Production deployment for the same commit is READY. Neither result proves full browser or business E2E acceptance.


## Workflow read API addendum — 2026-12-27

Added two division-scoped endpoints:
- `GET /v1/{division}/workflows/{resource}` — paginated read-only list with optional status filter.
- `GET /v1/{division}/workflows/{resource}/{record_id}` — read-only detail by UUID for resources with an ID.

Server-side allowlists currently cover 25 Supplier Alkes resources and 2 CADAS resources. Table names, columns and ordering keys are fixed in source; user input is bound as values. Access requires a verified Neon Managed Auth JWT, active division membership and an operational division role. Pagination is limited to 200 rows. These routes expand read coverage but do not replace the missing write/update lifecycle APIs or transactional UI.

The API verifier was updated to accept Neon Managed Auth's EdDSA JWTs only. Production Vercel has the exact Neon Auth JWKS, issuer and audience settings configured. Browser sign-in and session restoration are still unverified.

The Odoo outbox worker is implemented in `scripts/odoo_outbox_worker.py` with leased claims, signed delivery, retries and dead-letter handling. No live outbox rows or Odoo sync attempts currently exist, and Production Odoo webhook credentials are not configured; live delivery remains blocked.


## Owner authentication, workflow and import addendum — 2026-12-27

### Owner MFA (new)
- GET /v1/owner/mfa/status — checks the provisioned Owner identity and TOTP enrollment state. Requires a verified Neon Managed Auth JWT (first factor).
- POST /v1/owner/mfa/enroll — creates a TOTP secret and returns the otpauth:// URI. The secret is stored encrypted with AES-256-GCM.
- POST /v1/owner/mfa/confirm — verifies first enrollment, activates TOTP, and returns 10 single-use recovery codes (only hashes are persisted).
- POST /v1/owner/mfa/verify — verifies TOTP or a single-use recovery code and issues a 15-minute Owner-only HS256 token.
- Owner inspection routes require the Owner MFA token, not the first-factor Neon token. The token has a separate issuer/audience and signing key. Five failed TOTP attempts trigger a 15-minute lockout.
- Neon Managed Auth JWT retrieval uses GET {NEON_AUTH_BASE_URL}/get-session and reads the Set-Auth-Jwt response header. This is the documented Managed Better Auth flow; do not call a presumed /token endpoint.
- Private login page route: /owner (noindex). First-factor password reset and email verification controls use the Neon Auth API.

### Division workflow and import API
- GET /v1/{division}/workflows/{resource} — paginated list; optional status filter.
- GET /v1/{division}/workflows/{resource}/{record_id} — read-only detail.
- POST /v1/{division}/imports/preview — validates a CSV and creates a preview batch.
- POST /v1/{division}/imports/{batch_id}/apply — applies a validated batch.
- GET /v1/{division}/imports — paginated batch history.
- GET /v1/{division}/imports/{batch_id} — batch detail, rows and rejection report.
- Workflow read allowlist covers 25 Supplier Alkes resources and 2 CADAS resources. The transaction workspace exposes the existing write lifecycle routes through division-scoped controls; it does not invent routes outside the backend allowlist.

### UI and acceptance
- /owner routes to the authenticated private login, then Owner dashboard after TOTP.
- Division admins receive the transaction workspace and CSV import preview/apply/history. The Owner dashboard remains read-only.
- CI #761 passed PostgreSQL 18 integration and Chromium browser E2E. Browser E2E uses mocked auth/backend; it is not a substitute for live production login, data acceptance or Odoo delivery.
- Current main commit is 41770cfe0b27c439adb0aa451f190e7eab959480. Production deployment is blocked by Vercel's daily free API deployment quota (HTTP 402, 24-hour retry window). The current Production deployment is on an older commit; do not claim production acceptance.


## Lifecycle API addendum — 2026-12-27 (CI #771 PASS)

### Inventory quarantine and QC disposition
- POST /v1/{division}/inventory/quarantine-events — opens a quarantine event for one released batch or eligible serial unit; database trigger moves the target into quarantine and stores prior state.
- POST /v1/{division}/inventory/quarantine-events/{event_id}/release — requires an accepted QC inspection after the event opened and no active recall containment. Database trigger restores the prior state.
- QC result accepted releases an unquarantined batch/serial; accepted QC does not bypass an open quarantine. QC result quarantined automatically opens an event. QC result rejected closes an active event with rejected disposition.
- Quarantine events expose prior_state and disposition in the workflow read API. Forced RLS remains enabled.

### Recall containment and closure
- PATCH /v1/{division}/recalls/{recall_id}/targets/{target_id} — updates containment_state and notes for an open recall.
- POST /v1/{division}/recalls/{recall_id}/close — closes only when at least one target exists and no target remains pending or located.

### Equipment service lifecycle
- PATCH /v1/{division}/equipment/service-orders/{service_order_id}/status — supports valid open/scheduled/in_progress transitions to completed or cancelled. Completion requires findings and actions_taken; completed/cancelled orders are terminal.

### Browser and PostgreSQL acceptance
- Transaction workspace templates now match the backend Pydantic models for PO lines, GRN lines, QC, receipts, recall, picklists, delivery, returns, equipment and CADAS attendance.
- PostgreSQL-backed integration tests cover quarantine release gating, QC state transitions, recall target containment/closure, serial QC and equipment service-order completion.
- CI #771 passed PostgreSQL 18 migration/integration and Chromium browser E2E. The browser test uses mocked auth/backend; production live login and Odoo receiver acceptance remain separate gates.
- Current main commit: 0eea4dfa19122e7bb5a136d88cc7970ac1c94d7d. Vercel production deployment remains blocked by the daily free API deployment quota (HTTP 402, 24-hour retry window).


## Production Owner route verification — 2026-12-27

- Latest READY Production deployment: dpl_DfXmxtmwZC8djHPPy2v4b2dT1NTu, commit 386237a44dc52289ff33bf18b8b085bac277f58e.
- That deployed commit contains the /owner SPA rewrite, Owner MFA API routes, and Neon Managed Auth GET /get-session / Set-Auth-Jwt flow. Owner MFA Production environment variables were created before this deployment.
- Production Owner URL: https://lumivara-api.vercel.app/owner. The route is deployed, but live password reset/email verification, first TOTP enrollment and a complete authenticated sign-in have not yet been verified.
- Current main is newer (code commit 0eea4dfa19122e7bb5a136d88cc7970ac1c94d7d plus documentation checkpoint 69c10772d77841dc0771f38a718cc09b7623b9c7). The deployed release therefore does not yet contain the latest quarantine, recall and equipment lifecycle changes.


## Current main route inventory snapshot — 2026-12-29

Exact source revision: GitHub `main` audited at `f248b161130721e20e739462ac456eb1256a8482`.

### Core routes — 9 in `api/main.py`

- `GET /healthz`, `GET /readyz`.
- `GET /v1/{division}/me`.
- `GET /v1/{division}/catalog/{resource}`.
- `POST /v1/{division}/imports/preview`.
- `POST /v1/{division}/imports/{batch_id}/apply`.
- `GET /v1/{division}/imports`, `GET /v1/{division}/imports/{batch_id}`.
- `GET /v1/owner/mfa/status`.

### Operational routes — 41 in `api/workflows.py`

- Procurement/receiving: purchase orders, PO submit, GRN staging and submit.
- Inventory/quality: batches, serials, QC inspections, quarantine open/release, FEFO, QC-released receipts.
- Recall: create, add/update target, close.
- CADAS: enrollment create/status, class sessions, attendance, students, tutors, services, class groups, enrollment-by-service and attendance-by-session reports.
- Sales/distribution: sales orders/status, picklists/reserve/line-pick, delivery runs/dispatch/complete, returns.
- Equipment: asset create, lifecycle events, service orders/status.
- Owner/workflow reads: owner inspection catalog, workflow list and detail.

All operational routes are mounted under `/v1/{division}`; division authorization and database role selection remain server-side.

### Current gaps confirmed

- No finance/accounting routes, ledger posting routes, AP/AR, journal, bank reconciliation or financial statement routes.
- No tax calculation/register/export/Coretax routes.
- No finance/tax schemas or tables in the live Neon database.
- Owner MFA status endpoint explicitly reports no second factor required. This is not an accepted MFA control.
- Route declaration count and green CI do not prove full transaction-level business acceptance or production readiness.

This snapshot supersedes older route counts and statements below that assign the accounting ledger to Odoo. Odoo bridge references are legacy-only and do not authorize live Odoo delivery.


## Live Neon schema inventory and workflow gaps — 2026-12-29

Read-only source: Neon project `silent-tree-90780174`, branch `main`, database `lumivara`, PostgreSQL 18.7. No production data was changed.

| Schema | Tables | Current objects |
|---|---:|---|
| `alkes` | 28 | Procurement, GRN staging, batches/serials, QC/quarantine, stock ledger, recalls, sales/distribution, equipment/service. |
| `cadas` | 7 | Students, tutors, services, groups, enrollments, sessions, attendance. |
| `core` | 6 | Identity, memberships, divisions, audit, idempotency and migrations. |
| `integration` | 7 | Four import tables plus three empty legacy Odoo tables. |
| `auth` | 2 | Empty Owner MFA credential and recovery-code tables. |
| **Total** | **50** | No finance or tax schema. |

RLS is enabled and forced on 48/50 tables with 98 policies. `core.divisions` is the SELECT-only global lookup exception for runtime roles; `core.schema_migrations` is not granted to division runtime roles. Runtime division roles do not have BYPASSRLS.

### Operational gaps from the live schema

- Procurement/receiving exists, but supplier invoices, three-way match and AP do not.
- Inventory traceability/QC/FEFO/recall exists, but stock transfer, cycle count, valuation/costing and full warehouse reconciliation do not.
- Sales orders, picklists, delivery and returns exist, but customer invoices, AR, credit notes and payment allocation do not.
- Equipment assets/lifecycle/service orders exist, but PM schedules, calibration register and warranty claims do not.
- CADAS tutoring operations exist, but tuition billing and receipts/payment allocation do not.
- No native finance or tax tables/routes exist; F7/F8 remain not started.

The three legacy Odoo integration tables are empty. Current `api/workflows.py` has no Odoo outbox enqueue/delivery call site, and neither Vercel Production project has Odoo webhook endpoint/secret variables configured. Keep Odoo code/tables classified as legacy compatibility only; do not activate a second ERP runtime.


## Legal entity mapping note — 2026-12-29

Owner-confirmed: `supplier_alkes` and `cadas` represent two separate legal entities. Existing APIs and source tables currently scope operations by `division_id`; they do not yet implement legal-entity master data, Finance/Accounting routes or Tax routes. Do not treat `division_id` as a tax/legal registration. Future financial and tax APIs must derive `legal_entity_id` from the persisted source's division mapping, reject client-supplied mismatches, and enforce per-entity isolation in SQL/RLS, reports, exports, attachments and RAG. No production finance/tax API is claimed by this inventory. See [ADR-001](ADR-001-LEGAL-ENTITY-ACCOUNTING-BOUNDARY.md).
