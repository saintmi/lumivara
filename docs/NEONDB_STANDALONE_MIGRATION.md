# Lumivara — NeonDB Standalone Migration

Status: **FOUNDATION IMPLEMENTED IN GITHUB; LIVE NEON APPLY BLOCKED BY QUOTA**
Target: Neon PostgreSQL 18, Singapore region
Neon project: lumivara-balaka-poc-20261223 (flat-water-93355684)
Database: lumivara_poc
Authoritative Neon branch: main (br-young-field-bi6gp0wg)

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

## 6. Neon live apply blocker

The Neon project previously returned HTTP 402 quota exceeded. Do not create any Neon branch to work around quota. Use only Neon main. The SQL migration is committed to GitHub and validated in GitHub Actions, but it must not be represented as applied to Neon until read-only inspection and a live migration succeed on actual Neon main.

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
