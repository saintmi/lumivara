# Option A — Wave 1 audit report

**Date:** 2026-12-23  
**Canonical roadmap:** [ROADMAP.md](../ROADMAP.md), §13.76–13.77  
**Evaluation scope:** A1 Balaka foundation audit, A2 NeonDB compatibility spike, A3 Supplier Alkes fit-gap, A4 CADAS finance baseline, A8 reuse/migration inventory.

## Executive decision

Option A remains the best candidate architecture to take into the next proof-of-concept stage:

- Evaluate Balaka as a possible Indonesian accounting/tax foundation.
- Build Lumivara-owned Supplier Alkes and CADAS finance domains for requirements Balaka does not natively cover.
- Keep one legal company and one official ledger, with explicit division dimensions and authorization.
- Keep NeonDB as a candidate PostgreSQL service; SQL-level compatibility has passed, but Balaka application-level Flyway/JPA compatibility is not yet proven.
- Preserve the existing ERPNext/Frappe implementation and Odoo ledger boundary until an owner-approved architecture/cutover decision.

**Balaka is not approved for production and this audit does not authorize migration.**

## A1 — Balaka foundation audit

### Source and license

- Upstream: [artivisi/balaka](https://github.com/artivisi/balaka)
- Audited main commit: \`2b7815864956331415f0891fc56f1006ca8e0b24\` (2026-12-17).
- License file: Apache License 2.0. This permits modification and redistribution subject to the license's notice, attribution and patent terms; retain all upstream notices and review the complete dependency/license inventory before distribution.
- Build manifest: Maven; Java 25; Spring Data JPA; Flyway; PostgreSQL JDBC driver; Flyway PostgreSQL database module.
- The deployment template uses a JDBC PostgreSQL URL, separate username/password, SSL mode and HikariCP. Neon can be configured with a JDBC URL and pooled endpoint, but the actual app connection is still an open test.

### Verified capabilities

- Double-entry accounting, chart of accounts, transaction/journal workflow, trial balance, general ledger, balance sheet, income statement and cash-flow reporting.
- Invoice/bill and payment workflows, receivables/payables, bank reconciliation.
- PPN and PPh workflows, tax-detail records, e-Faktur/e-Bupot/Coretax-oriented Excel exports, tax documents and filing registers.
- Payroll, BPJS/PPh 21 calculations, fixed assets and depreciation.
- Product master, purchase/sale/adjustment inventory transactions, FIFO/weighted-average valuation and basic BOM/production.

### Hard fit-gap findings

1. **Inventory is not a medical distributor inventory system.** \`Product\` and \`InventoryTransaction\` track product quantity, unit cost, transaction type and references. FIFO layers are cost layers, not batch/lot traceability. The inspected entity model does not provide distributor-grade warehouse/bin, lot/expiry, FEFO, quarantine/QC, recall or medical-device serial lifecycle. These remain custom modules.
2. **Single-tenant company model.** Architecture documentation describes one instance/database per company; \`CompanyConfig\` represents one company configuration. \`Project\` is project/client/budget/milestone tracking, not an organizational division dimension. For Lumivara's one legal entity with two divisions, use one accounting instance and design a first-class division/cost-centre dimension; do not split the official ledger by running one accounting instance per division.
3. **Education is primarily an accounting seed/template pack.** The campus seed contains 87 COA and 31 journal templates, and the test suite covers tuition billing, payment, scholarships and reports. The production entity inventory does not contain a dedicated Student/Guardian domain entity; student records appear in test fixtures and functional test data. The education manual describes student-management features while other feature documentation marks parts of campus as TBD. Treat the seed pack as reusable accounting setup, not a complete CADAS finance application.
4. **Tax exports are not blanket proof of tax compliance.** \`CoretaxExportService\` creates Excel workbooks for e-Faktur and e-Bupot workflows intended for the DJP converter/Coretax process. Its BP21 export method explicitly comments that the column layout is unverified. The asset-disposal PPN configuration is also explicitly marked unverified. The tax overview documentation contains older wording, while the updated user manual describes 12% nominal PPN with DPP Nilai Lain 11/12 and 11% effective for the specified general case. Each workflow/rate/template must be checked against current official DJP specifications and approved fixtures; no direct DJP API or automatic submission is assumed.
5. **Version documentation drift.** README describes Spring Boot 4.0.3, architecture documentation says 4.0, while the current \`pom.xml\` parent is Spring Boot 4.1.2. Pin and reconcile the exact release/commit and runtime before adopting it.

### Upstream CI evidence

At the audited commit above:

- [CI run #716](https://github.com/artivisi/balaka/actions/runs/49944898604): completed SUCCESS; Secret Detection, Deploy Secret-Debug Guard, SpotBugs SAST and Build & Test all passed.
- [Docker publish run #253](https://github.com/artivisi/balaka/actions/runs/49944898574): completed SUCCESS.
- Separate Automatic Dependency Submission run #49944896780 failed at its \`validate-project\` step before dependency submission. It is not the repository's main CI or Build & Test workflow. The upstream repository is read-only to this account, so no upstream patch/re-run was made; if Balaka is adopted through a maintained fork, investigate this supply-chain automation separately.

**A1 result:** source/license/feature fit-gap audit complete. Balaka is a credible accounting-core candidate, not a complete Supplier Alkes or CADAS solution.

## A2 — NeonDB compatibility spike

### Disposable environment

- Neon project: \`lumivara-balaka-poc-20261223\`
- Project ID: \`flat-water-93355684\`
- Region: \`aws-ap-southeast-1\` (Singapore)
- PostgreSQL server: 18.7
- Database: \`lumivara_poc\`
- Compute capped at 0.25 CU; project quotas capped at 3,600 active seconds, 3,600 compute seconds, 100 MiB data transfer, 100 MiB writes and 1 GiB logical size.
- The account did not permit configuring an automatic suspend interval. The POC endpoint was manually suspended after tests. Only synthetic POC records were created; no production data or credentials were added to the repository.

### SQL-level results

| Probe | Result |
|---|---|
| Connect and identify PostgreSQL 18.7 | PASS |
| Identity/sequence primary keys | PASS |
| Foreign key enforcement | PASS |
| Unique constraint / idempotent replay | PASS |
| CHECK constraint | PASS |
| JSONB storage/query | PASS |
| GIN index on JSONB | PASS |
| Transaction-scoped advisory lock function | PASS |
| Multi-statement transaction rollback on CHECK violation | PASS; earlier insert in same transaction was absent after rollback |

The POC schema and sample records are intentionally isolated under \`lumivara_poc_a2\`.

### Remaining application-level proof

Not yet tested: Balaka Flyway migrations against Neon, Hibernate/JPA startup and persistence, Hikari pool behavior, transaction pooling, scheduled jobs, connection retry/recovery, concurrent application transactions, and backup/restore. PostgreSQL SQL compatibility alone is not enough to accept Neon as Balaka's production database.

**A2 result:** Neon PostgreSQL SQL smoke test PASS; Balaka-on-Neon application compatibility remains OPEN.

## A3 — Supplier Alkes fit-gap and reuse

Balaka's basic inventory is insufficient for regulated medical distribution. The existing Lumivara implementation/specification already contains reusable domain work:

- external identifier and master-data mapping;
- PO-linked GRN staging and receipt-conversion contract;
- batch/expiry/serial capture;
- batch quality-control and quarantine/release model;
- FEFO eligibility selector and outbound QC guard;
- equipment lifecycle/Equipment 360;
- recall, collections and tax-operation references.

Important existing invariants to preserve: physical receipt is not saleable stock; GRN staging is not itself stock/GL; native stock documents remain the quantity authority in the current ERPNext implementation; QC release and warehouse transfer are separate transitions; FEFO must exclude expired, quarantined, recalled and otherwise blocked stock; retries must not duplicate receipts or postings.

The existing FEFO selector is read-only and does not itself reserve/allocate stock. The GRN/QC/FEFO contracts also record remaining concurrency, real-site and activation gates. These must be retained in the target design rather than treating the current implementation as a finished distributor ERP.

**A3 result:** baseline and reuse map complete; no platform migration or code port approved.

## A4 — CADAS finance baseline

Balaka's campus pack is useful for COA and accounting templates, but a production-grade CADAS domain still needs explicit entities and workflows.

Proposed custom finance domain:

- Student and Guardian reference records, consent/contact data and stable IDs.
- Finance-only service/package catalogue and effective-dated fee schedules; no LMS or academic delivery subsystem.
- Recurring/ad-hoc invoice generation and immutable invoice lines.
- Receipts, partial payments, payment allocation, unapplied cash, refunds and receivables aging.
- Scholarship/subsidy awards, eligibility period, percentage/fixed amount, approval evidence, quota and invoice allocation.
- Tutor contracts/fee rules, approved work/period references, payable calculation and applicable withholding classification.
- Operating expenses, budget/actual, bank/cash reconciliation and management reporting.
- Accounting event adapter with balanced journal mapping and idempotency.

Balaka's employee payroll can be evaluated for internal employees, but per-session/per-task tutor honoraria and non-employee withholding need a separate fit-gap; do not assume the payroll module solves tutor compensation.

**A4 result:** domain baseline defined; CADAS custom module is required.

## A8 — Existing Lumivara assets and migration/reuse inventory

- \`saintmi/lumivara\` is the active custom Frappe application repository and contains Distribution, Procurement, Sales Operations, Inventory Control, Equipment Service, Collections and Tax Operations modules plus focused tests.
- \`saintmi/lumivara-erp\` is the historical project-control/specification repository; its roadmap copy is superseded. The canonical roadmap remains \`ROADMAP.md\` in \`saintmi/lumivara\`.
- Preserve P1–P7 implementation, test fixtures, permission/security contracts, GRN/FEFO/QC state machines, Odoo handoff and tax-format registry as reusable evidence.
- Reuse business rules, data dictionaries, state machines, API contracts and tests conceptually. Do not mechanically port Frappe/MariaDB-specific code into Java/PostgreSQL.
- Odoo remains the sole official GL/AR/AP and accounting/tax ledger until an explicit owner decision changes it. No dual posting.
- No production database, production migration, stock posting, Odoo write, Coretax submission or destructive cleanup was performed.

### Lumivara app CI evidence

- [Workflow #456](https://github.com/saintmi/lumivara/actions/runs/51352279349)
- Exact HEAD: \`72e8a8673d284bab0c22695cc516b638ae6f32c3\`
- \`package-and-static\`: PASS.
- \`clean-site-install\`: PASS, including pinned Frappe/ERPNext install, Lumivara install/migrate, app tests and installed-app boundary.

**A8 result:** reuse inventory complete; existing work preserved.

## Wave 1 conclusion and next gate

| Workstream | Wave 1 status |
|---|---|
| A1 Balaka audit | COMPLETE — conditional candidate |
| A2 NeonDB | PARTIAL PASS — SQL smoke pass; app-level test open |
| A3 Supplier Alkes | COMPLETE — fit-gap/reuse baseline |
| A4 CADAS finance | COMPLETE — domain baseline |
| A8 reuse/migration | COMPLETE — preservation map |

**Recommended next execution:** run a disposable Balaka application against Neon using the exact upstream commit, apply all Flyway migrations, start Spring Boot with JPA validation, execute focused accounting/tax/inventory tests and capture a reproducible report. In parallel, freeze the shared Company/Division/security contract and write detailed Supplier Alkes and CADAS vertical POC scenarios. Do not select a production platform or migrate the official ledger until these gates pass and the owner approves the decision.
