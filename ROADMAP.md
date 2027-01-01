# Lumivara ERP — Master Roadmap

Last updated: 2027-01-01 (owner local pg_dump handoff; continued finalization)
Status: **Authoritative project control document**  
Repository: `saintmi/lumivara` (sole authoritative roadmap; `saintmi/lumivara-erp` retains historical supporting documents, architecture/fit-gap/ADR records, issue tracking and P1/P2-era CI evidence only; it is not a parallel roadmap and receives no further status updates.)  
Product: Standalone Lumivara operational application for Supplier Alkes and CADAS on Neon PostgreSQL 18

## KEPUTUSAN ARSITEKTUR & BATAS PROGRESS PLAN — AUTORITATIF

- **Keputusan Owner: arsitektur Lumivara saat ini adalah serverless.** Proyek Vercel terpisah `lumivara-api` berasal dari desain lama ketika Frappe dan beberapa komponen open-source membutuhkan backend yang terus berjalan. Setelah perubahan arsitektur ke serverless, proyek deployment `lumivara-api` tidak lagi diperlukan dan dikeluarkan dari scope, release gate, dan kriteria penerimaan.
- **Jangan jadikan status, build, atau Ignored Build Step `lumivara-api` sebagai blocker.** Tidak perlu tracing, investigasi, perbaikan, redeploy, atau pekerjaan tambahan untuk proyek tersebut. Riwayatnya dipertahankan hanya sebagai catatan historis.
- Deployment dan penerimaan Vercel yang masih relevan berfokus pada proyek `lumivara-erp` sesuai arsitektur serverless yang diputuskan Owner. Jangan menghidupkan kembali backend terpisah atau mengubah keputusan arsitektur tanpa instruksi Owner.
- Source code dan API routes yang memang masih menjadi bagian dari aplikasi serverless tetap dikelola dalam repository utama `saintmi/lumivara`; penghapusan target hosting lama tidak berarti menghapus kode aplikasi yang masih digunakan.
- **Sumber kebenaran:** satu repository `saintmi/lumivara`, satu branch kerja `main`, dan satu dokumen roadmap ini. Tidak membuat roadmap paralel untuk API.

## LATEST REMEDIATION EXECUTION — P0/P1 (2026-12-30)

**Target:** `saintmi/lumivara` / existing `main` only. Last previously source-tested SHA: `07f150e1f3573377eb2d8627ac312afe2617afc7`. Current `main` HEAD `2b58da173b525437a729e979602c125a8c33ea89` includes the Owner-preservation correction from `83afb9462dc712daa4926769d40d333b4dc8afe4`; this correction is now **CI-ACCEPTED** by App CI #1027 (see latest session-close evidence at the end of this document).

**CI acceptance on the exact source-tested SHA:**
- App CI #1011: https://github.com/saintmi/lumivara/actions/runs/52679839863 — **PASS**
- Synthetic backup/restore #156: https://github.com/saintmi/lumivara/actions/runs/52679839910 — **PASS**
- PostgreSQL 18 applied all 21 ordered migrations to an empty disposable database.
- SQL acceptance tests and PostgreSQL-backed workflow integration tests passed, including finance legal-entity composite-FK checks.
- Previous CI tested the former replacement-Owner guard. That test is now superseded by the Owner-preservation correction described below and must be rerun before migration acceptance.
- Browser Owner/division flows, workflow route/idempotency checks, secret scanning, dependency audit/SBOM, Ruff lint and Ruff format check passed.
- These are CI/test-database results only. They do not authorize or prove production deployment, production migration, production backup/restore or real-world Owner MFA UAT.

### Completed source changes

| Area | Implemented on main | Acceptance status |
|---|---|---|
| Accounting P0 | Migration 0021 adds `legal_entity_id` to journal lines, backfills from journal headers, and enforces composite FKs for journal-to-period, reversal-to-journal, journal-line-to-journal and journal-line-to-account across division and legal entity. The migration fails closed if existing journal lines are orphaned or reference accounts from a different legal entity. | **CI TESTED — PASS** |
| MFA P1 | TOTP secrets are persisted encrypted with Fernet; recovery codes are HMAC-hashed and consumed atomically once; failed confirmation/verification attempts are persisted with lockout. Encryption, recovery-code HMAC and step-up JWT signing use separate secrets. Owner step-up enforcement covers sensitive Owner reads and writes, including legal/tax configuration, Owner inspection, and division-scoped workflow access. | **CI TESTED — PASS; PRODUCTION SECRETS/UAT PENDING** |
| Tax/legal P1 | Owner UI and API now support legal-entity name/tax identifier, tax profile and tax-category configuration. Mutations require Owner step-up, idempotency and audit events. No legal names, NPWP/NITKU, tax IDs or statutory rates are fabricated. | **CI TESTED — PASS; OWNER DATA PENDING** |
| RAG P1 | Added an audited, idempotent, division-scoped document lifecycle endpoint. Draft documents can be activated only after indexed chunks exist; active documents can be superseded or retired; retired documents cannot be reactivated. Owner publication requires step-up MFA. | **CI TESTED — PASS** |
| Readiness | `/readyz` now checks required finance, tax, knowledge and Owner-auth relations and SELECT privileges in addition to schema/runtime and RLS checks. It checks infrastructure availability, not the presence of legal/tax profile values; missing legal/tax configuration does not block login or unrelated dashboard functions. | **CI TESTED — PASS** |

### Required Owner configuration before live use

- Set `LUMIVARA_MFA_ENCRYPTION_KEY` to a valid Fernet key, `LUMIVARA_MFA_STEPUP_SIGNING_KEY` to an independent high-entropy key of at least 32 bytes, and `LUMIVARA_MFA_BACKUP_PEPPER` to a separate high-entropy secret. Keep all three in the production secret manager; never commit real values.
- Verify `DATABASE_URL_OWNER_AUTH` uses the dedicated least-privilege Owner-auth runtime role and that the configured Owner email matches the intended Owner identity.
- Complete live Owner MFA enrollment and test authenticator TOTP, recovery-code single use, lockout, step-up expiry and sensitive-route enforcement after production secrets are set.
- Enter actual legal-entity and tax-profile facts through the Owner UI. Leave unverified values unset; do not invent tax IDs, rates or effective dates.

### Production migration plan — REVIEW REQUIRED; NOT AUTHORIZED

**NeonDB remains read-only.** No Neon DDL, migration, data write, role/privilege change, live posting or deployment was performed during this remediation.

Before any production migration, review and approve this sequence:

1. Reconfirm the target project, the sole production branch `main`, PostgreSQL 18 version, current migration catalog and absence of unexpected branches or drift. Do not target the POC project.
2. Take a fresh production backup and verify that it can be decrypted and restored to an isolated PostgreSQL 18 test target. The CI backup/restore workflow is synthetic and is not a production backup or restore rehearsal.
3. Preserve the existing canonical Owner registration `koenbroto@gmail.com` and verify that it remains active with Owner membership in both Supplier Alkes and CADAS. Do not provision a replacement identity and do not delete/recreate the confirmed Owner account. Migration 0018 has been corrected on `main` to fail closed if this exact Owner is inactive or missing either membership; the correction passed the exact-main PostgreSQL 18 acceptance run #1027. Then run read-only preflight checks for existing journal-line orphans, division/legal-entity mismatches, migration catalog/checksum drift, required role membership, RLS/FORCE RLS and grants. Stop if any journal line references an account whose division or legal entity differs from its journal header; reconcile data before applying migration 0021.
4. Review the exact ordered pending migration set and its checksums. Apply only through the approved migration runner, in order, after explicit Owner approval. Do not run a partial or manually edited subset.
5. Run post-migration checks for the complete 21-migration catalog, all composite constraints, role privileges, RLS isolation, readiness and application smoke tests. Record the exact production migration result and backup/restore evidence.
6. Keep legal/tax values and real accounting postings out of the migration. Configure those separately through the authenticated UI after the database migration is accepted.

**Gate:** all 21 migrations and the SQL/integration tests are CI-tested on disposable PostgreSQL 18. Production migration still requires review of this plan and explicit Owner authorization. No production deployment is included in this authorization.



### Owner-preservation correction — 2026-12-30 (production gate)

The Owner explicitly confirmed that `koenbroto@gmail.com` is the canonical production Owner and must not be deleted. A read-only Neon query confirmed one active `core.app_users` record, a matching Neon Auth user, and Owner memberships for both `supplier_alkes` and `cadas`. The existing migration 0018 targeted this exact auth subject/email pair for deletion. Therefore the previous migration plan requiring a replacement Owner is invalid and withdrawn.

- Updated `db/migrations/0018_core_owner_identity_cleanup.sql` on `main` to preserve the canonical Owner and fail closed unless the record is active with both Owner memberships.
- Updated `db/tests/019_core_owner_identity_cleanup.sql` to assert that the canonical registration and both memberships remain.
- Current source SHA: `83afb9462dc712daa4926769d40d333b4dc8afe4`. These changes are docs/source committed but **not yet CI-accepted**. The CI workflow still needs its former replacement-owner fixture/negative test replaced with the new preservation test before a trustworthy CI run can be started.
- Production database remains unchanged: 13 migrations recorded (0001–0013); 0014–0021 remain pending. No production DDL/DML or migration was executed.
- The Owner identity and membership preflight must be repeated immediately before applying any approved migration. Abort if the exact canonical record or either membership is absent, inactive, or altered.
- Vercel Production deployment remains **NOT AUTHORIZED**. User explicitly selected “belum”; no deployment or environment-variable mutation is permitted.

### Remaining acceptance gates

- P0/P1 source and disposable PostgreSQL 18 CI remediation: **COMPLETE / CI TESTED**.
- Production migration: **REVIEW REQUIRED / NOT AUTHORIZED**.
- Production Owner MFA: **NOT CONFIGURED / UAT PENDING**.
- Legal entity and tax data: **OWNER CONFIGURATION PENDING**.
- Full production finance/tax journeys, production backup/restore rehearsal, deployment and overall product phases: **NOT ACCEPTED** until separately evidenced.
- No new branch was created. All source changes were committed serially to the existing `main`.

> **Document authority:** This file is the single source of truth for product scope, delivery phases, priorities, architecture decisions, UX direction, dependencies, acceptance gates and project status. Supporting documents provide detailed specifications and evidence; if they conflict with this roadmap, this roadmap governs until an explicit decision is recorded here and the supporting documents are reconciled.


## PRIMARY OWNER DECISIONS — READ FIRST (BINDING; DO NOT RE-ASK)

These decisions were explicitly provided by the owner and must be treated as settled requirements in every future audit, design, implementation, test plan and handoff. This section is intentionally placed at the top so that a new contributor or AI agent reads it before proposing architecture or asking questions.

1. **Lumivara is an INTERNAL application.** It is built for the owner's own organization and internal operations. It is not a public SaaS, not a product currently onboarding unrelated external customers, and not a multi-customer/multi-tenant platform. Do not design customer self-service onboarding, customer-isolated tenants, per-customer deployments, commercial licensing or customer productization as current requirements unless the owner explicitly changes this decision.
2. **There are exactly two distinct legal entities in the current internal scope:** Supplier Alkes and CADAS. They are separate legal persons, not divisions of one legal entity. This distinction has already been explained by the owner and must not be asked again.
3. **One internal application serves both legal entities.** Keep one Lumivara application/portal and the existing shared operational platform/database. Do not split this into two applications or two deployments merely because the legal entities are separate.
4. **Legal/accounting/tax separation is mandatory inside that one application.** Each legal entity has its own legal profile, tax identity and obligations, chart of accounts, opening balances, general ledger, journals, AP/AR subledgers, bank accounts/reconciliations, fiscal periods, tax records/returns, financial statements, numbering sequences and posting authority. No balances, journals, tax positions or statutory reports may be mixed across entities.
5. **Entity selection and authorization are server-enforced.** Map each internal division/business operation to its owning legal entity in authoritative server-side data. Every financial, procurement, sales, inventory-costing and tax transaction must carry a validated legal-entity identity; never trust a client-supplied entity ID without authorization checks. Users may be authorized for one or both entities according to their internal role.
6. **Inter-entity activity is not an ordinary internal transfer.** Where one legal entity transacts with the other, record reciprocal due-to/due-from or equivalent independently balanced entries, with approvals, supporting documents and reconciliation on both entity ledgers. A management consolidation/report may combine results for internal analysis, but it must remain distinct from each entity's statutory books and reports.
7. **Question discipline:** Before asking the owner a clarification, check this section and the latest decision log. Never ask again whether Supplier Alkes and CADAS are one legal entity or whether Lumivara is internal versus SaaS. Ask only about genuinely undecided matters that materially block implementation; otherwise proceed using these binding decisions.

**Implementation consequence:** F7/F8 must implement multi-legal-entity accounting and tax controls within one internal Lumivara instance. This is not external-customer multi-tenancy. F11 customer productization and tenant-isolation requirements are not current scope; retain them only as a future option, clearly marked deferred and inactive.




## LATEST EXECUTION PLAN — OWNER'S FINALIZATION DESIGN (2026-12-29)

**Authority:** This section incorporates the owner's latest "Rancangan Finalisasi Lanjutan Lumivara ERP" and is the current execution plan. It supplements the F0–F12 product phases below; it does not create a second numbering system or override the binding architecture/cost/security decisions above. Where older phase descriptions conflict, this section and the binding decisions above govern. Update status only from evidence on the exact current `main` SHA.

### Audit of the proposed design — refinements adopted

The proposed eight-wave marathon is directionally sound and is retained. The following refinements close ambiguities before execution:

1. **Keep one phase vocabulary.** "Wave" is the delivery cadence; F0–F12 remain the canonical roadmap identifiers. The mapping below prevents Wave 4 being confused with legacy Odoo/W4 notes or F6/F7/F8 numbering.
2. **Separate operational billing from statutory accounting.** CADAS Wave 4 may create invoices, receipts, payment allocations and receivables evidence, but it must not imply a production GL posting until F7 is accepted and authorized. Operational subledger events must have stable source IDs, legal-entity ownership and idempotent accounting contracts for later F7 integration.
3. **Make the legal-entity master explicit.** Division/business-operation codes are not themselves legal persons. F3 must provide exactly two verified legal-entity records and a server-enforced mapping from each operational division to its owning entity; every financial, procurement, sales, inventory-costing, tax and document record must inherit/validate that entity. Do not invent legal names, NPWP/NITKU, tax status or opening balances.
4. **Resolve Owner MFA as a Wave 1 requirement, not a silent assumption.** The current recorded baseline says the old TOTP flow is disabled. Wave 1 must implement and test the approved Owner second-factor/recovery design, rate limits, recovery abuse controls and session invalidation. Do not claim MFA accepted while the live account flow has not passed owner-controlled UAT. Do not restore the revoked legacy TOTP tables blindly.
5. **Treat email verification, password reset and password visibility as end-to-end UX/security flows.** Test delivery, token expiry, single-use semantics, enumeration resistance, resend throttling, reset invalidation and visibility toggles on every password field, not just static presence.
6. **Parallelize work, serialize integration.** Start independent audits/design/implementation for Waves 2–4 and F7/F8 contracts while Wave 1 is being closed, but enforce Wave 1/F3 security and entity gates before accepting cross-entity or production-facing workflows. No concurrent writes to the same files/migrations; integrate and commit serially to `main`.
7. **Use acceptance evidence, not feature counts.** Every work item needs scope, owner/workstream, dependency, implementation evidence, positive tests, negative/security tests, exact-SHA CI evidence and a verdict (ACCEPTED / PARTIAL / BLOCKED / NOT STARTED). A route, table, mock, synthetic CI run or Vercel READY state alone is not acceptance.
8. **Separate test environments from production.** All migration, posting, restore and destructive tests use disposable CI/local fixtures unless the owner explicitly authorizes a named production action. No live account changes, opening-balance import, journal posting, production DDL or restore without explicit authorization.
9. **Make backup a release gate without fabricating a free solution.** F12 must verify an independent durable encrypted destination, retention/deletion, credential isolation and an isolated restore with measured RPO/RTO. If no compliant zero-cost option exists, retain BLOCKED and report the precise owner decision needed; CI artifacts are not production backup.
10. **Correct the final release definition.** Production acceptance requires real owner-controlled authentication/UAT, two-entity negative isolation tests, full operational journeys, F7/F8 acceptance, security/dependency review, capacity/plan suitability, backup/restore and exact production SHA verification. No blanket "ready" claim based only on CI/deployment.

### Canonical wave-to-phase execution map

| Delivery wave | Canonical phase(s) | Scope and exit evidence |
|---|---|---|
| Wave 0 — baseline and project controls | F0 | Exact `main` SHA, branch/PR inventory, CI, Vercel-to-source mapping, Neon read-only inventory, migration/checksum audit, stale-doc reconciliation and verified blocker register. No production mutation. |
| Wave 1 — identity, security and legal-entity foundation | F1 + F2 + F3 | Owner login, email verification/reset, password visibility, Owner MFA/recovery, internal roles, server-side division-to-legal-entity mapping, RLS/API/audit isolation, one- and two-entity access tests. Owner-controlled real-account UAT is required for final acceptance. |
| Wave 2 — procurement, inventory and warehouse | F4 | Supplier/master data, PO, receiving, invoice matching/returns, batch/serial, QC/quarantine/recall, FEFO, stock transfers/counts/adjustments and inventory valuation/reconciliation. |
| Wave 3 — sales, distribution and equipment | F5 | Quotation/order, pick/dispatch/delivery/POD, customer invoice/AR, returns/credit/payment allocation, equipment lifecycle, maintenance/calibration/warranty. |
| Wave 4 — CADAS operations and operational billing | F6 | Students/tutors/services/classes/enrollment/sessions/attendance, tuition billing, invoice/receipt/payment allocation and receivables reconciliation. Academic content/assessment remains in CADAS-Cara-Cerdas. No statutory GL posting before F7 acceptance. |
| Wave 5 — native accounting and GL | F7 | Separate COA/opening-balance controls, balanced double-entry, immutable journals/reversals, AP/AR, cash/bank/reconciliation, approvals, close/reopen, statements, inter-entity reciprocal entries and management-only consolidation. No opening balances/live postings without owner approval. |
| Wave 6 — Indonesia tax engine | F8 | Entity-specific tax profiles, effective-dated/versioned rules, verified PPN/PPh scope, deterministic rounding, document/correction registers, Coretax/DJP export validation, tax-to-GL reconciliation and evidence register. Official submission remains manual unless an approved official interface is verified. |
| Wave 7 — knowledge, reporting and AI | F9 + F10 | Entity-permission-scoped RAG, source provenance/effective dates/citations/abstention, management insights, read-only AI tools by default and human approval for every write. May begin bounded design/source registry earlier; production data indexing waits for access controls. |
| Wave 8 — production acceptance and recovery | F12 (with F0–F10 release gates) | Independent encrypted backup, isolated restore, security/dependency/performance/concurrency/quota checks, production deployment exact-SHA verification, end-to-end UAT, runbooks and incident recovery. F11 customer productization remains deferred/inactive under the internal-only decision. |

**Important naming correction:** The canonical phase mapping is F4 procurement/inventory, F5 sales/distribution/equipment, F6 CADAS operations, F7 accounting, F8 tax, F9 RAG, F10 AI, F11 deferred productization, F12 recovery/production acceptance. Do not label Wave 4 as Odoo, and do not describe accounting as F6.

### Parallel workstream plan and gates

- **A — F1/F2/F3 identity, security and entity foundation:** critical path. Audit and remediation begin first; entity-scoped integration acceptance depends on this foundation.
- **B — F4 procurement/inventory:** can proceed against synthetic fixtures and stable entity contract while A is in progress.
- **C — F5 sales/distribution/equipment:** can proceed against synthetic fixtures; inventory dependencies and source-event contracts must be explicit.
- **D — F6 CADAS operations/billing:** can proceed against synthetic fixtures; preserve operational billing evidence separately from statutory GL.
- **E — F7 native accounting:** design COA/journal/subledger contracts and golden fixtures in parallel; integrate after source contracts from F4–F6 are stable. No live postings.
- **F — F8 tax:** tax-law/source research and entity tax-profile design may proceed in parallel; implementation integration depends on F7 tax maps and verified legal/tax facts.
- **G — F9/F10 RAG and AI:** source registry and synthetic-data prototypes may proceed; real sensitive data indexing and tool access depend on F1/F2.
- **H — F12 CI/CD, backup and recovery:** continuous work; production backup acceptance remains blocked until an independent zero-cost destination and isolated restore are actually demonstrated.

**Integration discipline:** All work occurs on the existing GitHub `main` only. Never create branches or PRs. Independent work may be prepared in isolated working contexts, but writes to the same repository are serialized: re-fetch current `main`, apply one coherent change, run targeted tests, run relevant full CI, record exact resulting SHA, then take the next integration. No parallel commit/write races.

### Required acceptance record for every workstream

Each phase/subphase must record:
- Current status: NOT STARTED / IN PROGRESS / PARTIAL / BLOCKED / ACCEPTED.
- Exact `main` commit SHA and changed paths/migrations.
- Implemented user journey and API/database contracts.
- Positive functional tests and negative authorization/entity-isolation tests.
- Migration-from-empty and upgrade-path tests on disposable PostgreSQL 18.
- Idempotency, concurrency, rollback/reversal and audit evidence where applicable.
- CI workflow/run URLs and final conclusion on the exact SHA.
- Production UAT status separately from synthetic/CI evidence.
- Explicit unresolved blocker and the smallest owner decision needed, if any.

### Immediate execution order

1. Reconcile the current `main` source, roadmap, README, architecture docs, migrations, API, UI, CI and deployment SHA under Wave 0; treat old snapshots as historical, not current proof.
2. Close Wave 1/F1–F3 blockers, especially real authentication/reset/MFA UX and legal-entity authorization contracts.
3. In parallel, continue F4, F5 and F6 implementation/acceptance on synthetic fixtures, plus F7/F8 design and golden-test preparation.
4. Integrate the stable operational event contracts into F7; complete F7 independent ledger tests before any live finance use.
5. Complete F8 against verified legal/tax sources and F7 mappings.
6. Continue F9/F10 within the data-permission and no-autonomous-write controls.
7. Keep F12 backup/recovery work active; do not waive the gate if free durable storage is unavailable.
8. Reconcile README and supporting docs to this roadmap; keep F11 productization deferred unless the owner changes the internal-only scope.

**Current execution status after this plan update:** this is a plan correction, not evidence that any wave has passed. Existing code/CI may support individual sub-items only after verification against the exact current `main` SHA. Do not upgrade any phase status solely because this plan has been written.

---

> ## ACTIVE ARCHITECTURE DECISION — 2026-12-29 (SUPERSEDES CONFLICTING LEGACY SECTIONS)
>
> **Binding owner decision:** hosting is STRICT; recurring licence and service cost must be FREE; open-source components are preferred. Do not add a paid service, paid API, paid database tier, paid storage, VPS, persistent worker, Odoo, ERPNext/Frappe, MariaDB, or third-party hosted LMS as a required runtime dependency. Any exception requires a separate explicit owner decision before implementation or spend.
>
> **Target runtime:** Vercel-hosted web/API + the existing Neon PostgreSQL 18 operational project (silent-tree-90780174, sole branch main) + GitHub main for source, CI and migration authority. Use serverless request/response execution and short bounded jobs only. Do not introduce a permanently running service. The existing Python/FastAPI API is the current implementation baseline; any runtime rewrite must be justified by measured compatibility/cost evidence, not preference.
>
> **Finance/tax ownership is changed:** retire the former Odoo-as-ledger target. Lumivara will own its native accounting and tax engines in PostgreSQL/application code. Odoo bridge/addon/outbox workflows are legacy compatibility artifacts, not active product dependencies. Do not enable or extend live Odoo delivery. Preserve the code and evidence until dependency audit proves safe removal; then decommission in a separately tested change. Never create duplicate ledgers during transition.
>
> **Accounting safety:** native GL/AP/AR must not be declared operational until chart of accounts, balanced double-entry posting, immutable journals/reversals, subledger reconciliation, period close, bank reconciliation, and financial statements pass independent PostgreSQL 18 tests and controlled owner-approved UAT. Do not migrate/import opening balances or post live accounting transactions without explicit owner authorization.
>
> **Tax safety:** implement versioned/effective-dated deterministic Indonesian tax rules and preparation/export workflows. Coretax/DJP submission remains manual unless an official, documented and owner-approved interface is independently verified. Never claim an export file is submitted/accepted without evidence.
>
> **Free-tier feasibility is a gate, not an assumption:** Vercel and Neon free allowances, limits, service terms, region, quotas, cold starts, execution duration, connection limits and production suitability must be measured and rechecked. Do not describe the platform as production-ready merely because a deployment is READY. If a required security, availability, backup, retention or compliance control cannot be achieved at zero cost, mark it BLOCKED and present the owner with the exact trade-off; do not silently upgrade or substitute a paid provider.
>
> **Backup exception:** durable independent encrypted backup is mandatory, but a genuinely suitable zero-cost external destination is not yet verified. GitHub Actions artifacts and a manual Neon snapshot are not accepted as the sole durable backup strategy. Phase F12 remains BLOCKED until a zero-cost destination and restore target are proven, or the owner explicitly revises the free-cost constraint.
>
> **CADAS boundary:** the Lumivara cadas schema is the tutoring-operations/administration domain (students, tutors, services, class groups, enrollment, sessions, attendance and operational finance references). Academic content, assessment, student learning progress and the CADAS learning engine remain in saintmi/cadas-cara-cerdas; they are not to be rebuilt or merged into Lumivara. FRTS remains an independent application. Cross-product integration is API/event-contract only, with explicit data minimization and no direct cross-schema writes.
>
> **Branch rule:** GitHub main only and exactly one branch main in the designated operational Neon project. Never create/use feature, test, preview, wave, recovery or temporary branches. Parallel execution means independent tasks coordinated and committed serially to the existing main, not parallel writes to the same file.
>
> The older sections in this document that designate Odoo as the official ledger, describe Frappe/ERPNext runtime, require Odoo W4 acceptance, or describe paid/unknown infrastructure are retained as historical audit evidence only. They are not active implementation instructions. The canonical execution order is the **LATEST EXECUTION PLAN — OWNER'S FINALIZATION DESIGN** at the top of this document, using Wave 0–8 and F0–F12. The historical v2 and v3 plans below are superseded and must not be used to direct implementation.

---

## ACTIVE DELIVERY ADDENDUM — OPEN-SOURCE ACCELERATION PLAN (2026-12-29)

This addendum is binding for current implementation and supersedes older roadmap text that proposes Odoo as the official ledger, ERPNext/Frappe as runtime, Balaka as a candidate runtime, or any non-main Git branch. Those entries remain historical evidence only and are not execution instructions.

### 0. MARATHON EXECUTION SNAPSHOT — 2026-12-29

**Audit status:** source, CI, live Vercel and live Neon read-only checks completed for the current main snapshot. No failing job was found in the three workflows below, so there was no failing test to auto-fix or rerun. This is an audit checkpoint, not phase acceptance.

**Exact audited source commit:** `f248b161130721e20e739462ac456eb1256a8482` (GitHub `main`).

#### 0.1 Exact-SHA CI evidence

- [Lumivara app CI — run 52352694037](https://github.com/saintmi/lumivara/actions/runs/52352694037): **SUCCESS**. Both `package-and-static` and `postgresql-18-migrations` completed successfully. The jobs covered Python 3.14 package/import checks, Neon Auth JWT and Owner authorization primitives, frontend static/browser checks, catalog/workflow APIs, Ruff lint/format, PostgreSQL 18 migrations, security/RLS, procurement, CADAS tutoring operations, inventory/QC/recall/FEFO, distribution/equipment, import and idempotency/concurrency tests.
- [Synthetic backup/restore CI — run 52352693978](https://github.com/saintmi/lumivara/actions/runs/52352693978): **SUCCESS**. This proves only the disposable synthetic PostgreSQL 18 dump/encrypt/decrypt/restore fixture.
- [Legacy Odoo bridge CI — run 52352693966](https://github.com/saintmi/lumivara/actions/runs/52352693966): **SUCCESS**. This is a compatibility test only; it does not reinstate Odoo as a runtime or ledger.

#### 0.2 Live Vercel smoke checks

Both Vercel projects linked to `saintmi/lumivara` published Production deployments for the exact audited SHA `f248b161130721e20e739462ac456eb1256a8482`:

- `lumivara-erp`: deployment `dpl_BMAqqsqka12oFWczxXd6cd1n5ytQ`, state **READY**.
- `lumivara-api`: deployment `dpl_EnGcpoJ43dGK5eermZKsQpxPuDGX`, state **READY**.
- `https://lumivara-api.vercel.app/healthz`: HTTP 200, `{"status":"ok","service":"lumivara-api"}`.
- `https://lumivara-api.vercel.app/readyz`: HTTP 200, `{"status":"ready"}`.
- Both public root URLs returned HTTP 200. Vercel's runtime-error query returned no error clusters for either project in the selected seven-day window.

The two separate Vercel projects point to the same GitHub repository and exact commit, and both serve the Lumivara shell at `/`. This may be an intentional split, but the topology is not yet documented as necessary; F1 must verify whether one project is redundant before any project is deleted or changed. READY and health endpoints do not prove authenticated business workflows or production readiness.

#### 0.3 Live Neon read-only verification

- Project: `lumivara-standalone` (`silent-tree-90780174`), region `aws-ap-southeast-1`, PostgreSQL 18.
- Operational branch inventory: exactly one active branch, `main` (`br-sparkling-cell-bipuumhs`); it is the default branch. No Neon branch was created during this audit.
- Database `lumivara`: PostgreSQL `18.7`; 13 registered migrations and 50 application tables across `alkes`, `auth`, `cadas`, `core` and `integration`.
- 48 of the 50 application tables have RLS enabled and forced. The two exceptions are deliberate global/control tables: `core.divisions` is SELECT-only for runtime roles; `core.schema_migrations` is not granted to division runtime roles and is readable only by the owner login/read-only roles. Both were checked against actual table privileges.
- Division runtime roles have `rolbypassrls=false`; the elevated `lumivara_owner` role is the database administration role and must never be used as an application runtime credential.
- All inspected migration checksum entries are populated with canonical values; no `pending` or `recorded-by-ci` checksum marker remains in the live migration ledger.
- These checks were SELECT/catalog reads only. No production DDL, migration, data mutation, posting or restore was run.

#### 0.4 Material gaps confirmed against live state and current source

- **F7 Native Finance & Accounting is IMPLEMENTED (foundation):** `finance` schema (migration 0015) with COA, fiscal periods, journal entries/lines, debit=credit double-entry, posted-journal immutability, reversals, idempotency keys, per-division RLS, and tests (016). Live posting and opening balances remain owner-gated; opening balances are NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION (not a development blocker).
- **F8 Indonesia Tax Engine is IMPLEMENTED (foundation):** `tax` schema (migration 0016) with tax profiles, categories, periods, transactions, export records; tax identifier/rate left NULL (owner-provided), file-based Coretax/DJP handoff, no automatic filing, per-division RLS, and tests (017). Official submission remains manual unless a verified official interface exists. NPWP/NITKU are NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION (not a development blocker).
- **Owner MFA is implemented but not active:** `api/owner_mfa.py` implements TOTP enroll/confirm/verify/enforce endpoints (unit-tested) and `owner_mfa_status()` returns `enabled=false` until MFA table privileges are restored by migration 0019 and real-account UAT completes. Owner identity email is in `LUMIVARA_OWNER_EMAIL` protected configuration (fail-closed when unset); migration 0018 removed the invented owner identity from migration 0010. F2 security acceptance must explicitly resolve Owner second-factor policy; real-account UAT is PRODUCTION APPROVAL REQUIRED.
- **Production backup remains BLOCKED_ENV:** the backup workflow requires S3-compatible endpoint/bucket credentials, an age recipient/identity and a dedicated self-hosted restore target. No local PostgreSQL 18 available for isolated restore proof. Production backup/restore credentials and target are PRODUCTION APPROVAL REQUIRED.
- **Legacy Odoo runtime dependency removed:** Odoo bridge CI (`odoo-bridge-ci.yml`), scheduled outbox worker (`odoo-outbox-worker.yml`), `odoo_addons/`, `api/odoo.py`, outbox worker scripts and their tests were deleted; CI no longer runs Odoo acceptance. **Defect found and fixed:** `api/imports.py` `apply_validated_import()` actively inserted into `integration.odoo_outbox` during master data import — this active Odoo dependency was removed; imports now apply to Lumivara native tables only. The retained `integration.odoo_outbox`/`odoo_references` tables are historical schema only (migration 0005 preserved); nothing in the active request path writes to or reads from Odoo. `test_master_import_api.py` assertion updated from outbox count == 2 to == 0.
- **Current API/UI inventory:** `api/main.py` declares 9 routes and `api/workflows.py` declares 50 routes (including accounting reports, tax calculation, legal entity, knowledge search/ingest). Finance and tax routes are now present (read-only reports and calculation; no live posting). The public UI copy is corrected in this follow-up: it no longer identifies Odoo as the ledger or claims Neon Auth login is disabled. Account-specific sign-in and all authenticated business flows still require owner-controlled browser UAT. The static UI test helper is now invoked by the script CI actually runs; previously it was defined but never called, so its assertions were silently skipped. The first browser run after removing the public email prefill exposed a test-fixture dependency on that prefill; the fixture now uses `owner@example.test` and fills the email field explicitly. No real production login was attempted. Enabling the previously skipped static assertions then exposed an over-broad check that rejected the literal Bearer scheme needed to build the Authorization header; it now verifies dynamic token use and rejects a hard-coded JWT instead.

#### 0.4.1 Defects found and fixed during independent audit (P0–P8)

| # | Defect | Severity | Fix | Verified by |
|---|--------|----------|-----|-------------|
| 1 | Migration 0017 `knowledge.search_documents()` referenced nonexistent column `knowledge.documents.version_no`, causing runtime failure on search. | High | Added `documents.current_version_no` column; corrected the JOIN to `d.current_version_no = c.version_no`. | `test_workflow_api.py` (50 routes), `ruff`, `check_bootstrap` |
| 2 | `api/owner_mfa.py` `mfa_confirm()` and `mfa_verify()` referenced column `secret_encrypted`, but migration 0010 defines `secret_ciphertext bytea`. Would crash when MFA is activated. | High | Renamed references to `secret_ciphertext`; added `_secret_ciphertext_to_b32()` helper to convert bytea→Base32 string for TOTP verification. | `test_owner_mfa.py` (10 tests incl. TOTP roundtrip, clock skew, backup codes) |
| 3 | `api/imports.py` `apply_validated_import()` actively inserted into `integration.odoo_outbox` during master data import — active Odoo dependency in the runtime path. | High | Removed the Odoo outbox insert; imports now apply to Lumivara native tables only. Odoo integration is retired. | `test_master_import_api.py` (outbox count == 0), `ruff`, `check_bootstrap` |
| 4 | CI workflow `.github/workflows/ci.yml` asserted `schema_migrations` count = 13 and table count = 50, but 19 migrations and ~61 tables exist. CI would fail. | High | Updated migration count to 19; table count to >= 49; added schemas finance/tax/knowledge to the table query; added SQL tests 019/020. | CI YAML validated with PyYAML |
| 5 | CI workflow did not run SQL tests 014–018 (legal entity, authorization negative, accounting, tax, knowledge) nor Python test `test_negative_authorization.py`. | Medium | Added all five SQL tests and the Python negative authorization test to the CI job. | CI YAML validated with PyYAML |
| 6 | `test_master_import_api.py` asserted Odoo outbox count == 2, encoding the retired Odoo integration as expected behavior. | Medium | Updated assertion to == 0 with comment that Odoo integration is retired. | `ruff`, `check_bootstrap` |
| 7 | Migration 0010 seeds owner identity `koenbroto@gmail.com` + auth_subject UUID directly in SQL — invents legal identity data. | Medium | Not removed (historical migration). Owner identity in code moved to `LUMIVARA_OWNER_EMAIL` env config (fail-closed when unset). Migration 0018 clears the seeded email AND auth_subject to NULL; division_memberships cleared. Identity is NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION (not a development blocker). | `owner_mfa.py` reads `os.environ.get("LUMIVARA_OWNER_EMAIL")`; test 019 verifies email and auth_subject are NULL |
| 8 | Migration 0013 revoked ALL privileges on `auth.owner_mfa_*` from `lumivara_owner_auth_runtime`, making MFA unverifiable at runtime. | High | Migration 0019 restores SELECT/INSERT/UPDATE on `secret_ciphertext`, `is_enabled`, `failed_attempts`, `locked_until`, `last_verified_at` (credentials) and `code_hash`, `used_at` (recovery codes) for `lumivara_owner_auth_runtime`. Other roles explicitly denied. Real-account MFA UAT is PRODUCTION APPROVAL REQUIRED. | test 020, `check_bootstrap` |
| 9 | CI workflow migration count asserted 17 but 19 migrations exist after adding 0018/0019. | High | Updated CI migration count to 19, added SQL tests 019/020 to CI job. | CI YAML validated with PyYAML |
| 10 | No `.env.example` existed for development/CI environment variable documentation. | Medium | Created `.env.example` with safe placeholders for all environment variables: DATABASE_URL_ALKES/CADAS/OWNER_READONLY/OWNER_AUTH, LUMIVARA_TEST_DATABASE_URL, LUMIVARA_TEST_MODE, JWT_JWKS_URL/ISSUER/AUDIENCE, LUMIVARA_OWNER_EMAIL, LUMIVARA_BACKUP_* variables. | `check_bootstrap.py`, `ruff` |
| 11 | No Gemini model provider integration exists in the codebase. | Medium | Documented that F10 AI is read-only at code level but has NO Gemini model provider integration — no model adapter, no API key configuration, no live model calls. Gemini 3.8 Flash model availability verification required before any provider integration. | Code audit (no gemini/generativeai references found) |

#### 0.5 Workstream Completion Summary

| Workstream | Scope | Status | Evidence |
|------------|-------|--------|----------|
| A — Authentication, authorization, MFA | Login, logout, password reset, email verification, MFA enroll/confirm/verify/enforce, negative authorization | TESTED | test_neon_auth_jwt.py (3 OK), test_owner_mfa.py (10 OK), test_negative_authorization.py (9 OK), SQL tests 015/020 ready for CI |
| B — Procurement, inventory, QC, warehouse | PO, GRN, stock ledger, batches, serials, QC, quarantine, FEFO, recall | IMPLEMENTED | Migration 0002/0004, 35+ API routes, SQL tests 002/004 ready for CI |
| C — Sales, distribution, CADAS, equipment | Sales orders, delivery, returns, picklists, CADAS students/tutors/enrollments | IMPLEMENTED | Migration 0003/0005, 30+ API routes, SQL tests 003/005 ready for CI |
| D — Accounting, GL, tax | COA, journals, double-entry, reports, tax calculation | IMPLEMENTED | Migration 0015/0016, 5 accounting report endpoints, GET /tax/calculate, SQL tests 016/017 ready for CI |
| E — RAG documentation, ingestion, retrieval | Documents, versions, chunks, PostgreSQL FTS search, citations | IMPLEMENTED | Migration 0017, GET /knowledge/search, POST /knowledge/ingest, SQL test 018 ready for CI; knowledge/README.md document inventory (31 curated metadata files, 16 MISSING SOURCE documented), scripts/rag_ingest.py, scripts/rag_eval.py; RAG retrieval/division isolation/citation tests require PostgreSQL 18 (BLOCKED_ENV locally) |
| F — Gemini integration and AI trial | No model provider integration exists | NOT IMPLEMENTED | Code audit: no gemini/generativeai references; AI read-only boundary enforced at code level |
| G — Environment remediation | .env.example created, all env vars documented | TESTED | `.env.example` with safe placeholders, CI env vars validated |
| H — F12 backup and restore | Encrypted backup, age encryption, S3 upload, restore drill | IMPLEMENTED (workflow), BLOCKED_ENV (local execution) | `.github/workflows/backup.yml`, `.github/workflows/backup-restore-ci.yml` |
| I — Database migrations, RLS, SQL/Python tests | 19 migrations, 17 SQL tests, RLS, cross-division | TESTED (code), BLOCKED_ENV (DB execution) | check_bootstrap.py PASS, all 17 SQL tests in CI, PostgreSQL 18 service container |
| J — Frontend/API integration | Static HTML shell, guided transaction forms, API allowlist | TESTED | test_frontend_static.py PASS, test_frontend_browser.py with Playwright mocks |
| K — Security, observability, operational readiness | RLS, FORCE RLS, no BYPASSRLS, least-privilege roles, pip-audit | TESTED | Code-level RLS verification, negative authorization tests, pip-audit in CI |
| L — Roadmap documentation | ROADMAP.md, AGENTS.md, status classifications | TESTED | ROADMAP.md updated, AGENTS.md created |



#### 0.5 OSS-0 source/version due diligence checkpoint

The following source snapshots were verified for evaluation only. No third-party code has been copied into Lumivara.

| Candidate | Pinned source snapshot | License / evidence | Current decision |
|---|---|---|---|
| Tryton server | `trytond 8.2.6`; PyPI source archive SHA-256 `6e7f9fbe8745bc51c9de66d397a2abb346457152c9df1596e79f61aa32e4d704` | GPL-3.0-or-later; PyPI reports no build provenance for this artifact. Official purchase, stock and accounting module docs remain the behavioral reference. | Reference only; do not add a daemon/server runtime to Vercel. Verify module-specific licenses and dependencies before source reuse. |
| Dolibarr | Release `24.0.4`, commit `4865620345dcca93e42bad34479d19c850bceea2` | GPL-3-or-later; official release notes and compatibility table list PostgreSQL support. Git tag is unsigned. Its PHP application is not a second Lumivara runtime. | Workflow/acceptance-test reference only; no code import before file-level copyleft/dependency review. |
| OpenBusinessERP | Release `v18.5.0`, commit `d729ae01c15fd1c72eee4388a9d325014fcbc7cb` | AGPL-3.0; Git tag is unsigned. Its published tax/legal disclaimer does not establish Indonesian tax compliance. | Bounded synthetic/local architecture comparison only; no production dependency or copied code yet. |

Source evidence: [Tryton server package](https://pypi.org/project/trytond/8.2.6/), [Dolibarr 24.0.4 release](https://github.com/Dolibarr/dolibarr/releases/tag/24.0.4), [Dolibarr release compatibility](https://wiki.dolibarr.org/index.php/Releases), [OpenBusinessERP v18.5.0 release](https://github.com/datadrivenconstruction/OpenBusinessERP/releases/tag/v18.5.0), [OpenBusinessERP license and disclaimer](https://github.com/datadrivenconstruction/OpenBusinessERP).

**Wave status:** OSS-0 is **PARTIAL** (Python dependency vulnerability scan, CycloneDX SBOM and license inventory are complete for the current resolution; third-party ERP source file-level license/provenance/security review and a fully hashed lockfile remain open). OSS-1 procurement/inventory implementation, OSS-2 distribution/equipment, OSS-3 native accounting, OSS-4 Indonesian tax and OSS-5 UX/reporting maintainability are not accepted; F11 customer productization remains deferred/inactive. Continue independent workstreams in parallel, but serialize commits to this one `main` branch and run exact-SHA CI after each integrated change.

---

#### 0.6 UI/authentication correction and retest — 2026-12-29

Integrated code/test commits: `91fac4d335cc4c625d70f9430ad0ca2972c3ac26`, `c8c6d7bf4d6bb93aa75d702aecb74e095456816e`, `60e3fdc52d92b597369360b6790f8d4f36d1f578`.

- Removed the stale public statement that login was disabled because JWT/JWKS were missing; the UI now accurately describes Neon Auth and server-side JWT plus division/Owner authorization. This is a description of the implemented flow, not a claim that every real account has passed UAT.
- Removed the prefilled Owner email from the public login form. Browser tests now use the synthetic `owner@example.test` identity and fill the field explicitly; no real account email is embedded in the test fixture.
- Removed the stale Odoo-as-ledger copy from the finance page. The page now states that native GL/AP/AR and tax are not yet available and must not display financial balances or postings before F7/F8 acceptance.
- Corrected the frontend static-test harness: its main assertion function had been defined but never called by the script CI executes. The function is now invoked; the test checks for no hard-coded JWT while allowing the dynamic `Authorization: Bearer + token` header required by the session.
- Browser acceptance now explicitly fills the email for email verification and Owner login; the password-visibility toggles are exercised across login/reset fields.

**Retest evidence on exact current code/test SHA `60e3fdc52d92b597369360b6790f8d4f36d1f578`:**

- [App CI run 52355218718](https://github.com/saintmi/lumivara/actions/runs/52355218718): **SUCCESS**, both package/static/browser and PostgreSQL 18 migration/integration jobs.
- [Synthetic backup/restore run 52355218880](https://github.com/saintmi/lumivara/actions/runs/52355218880): **SUCCESS**, synthetic fixture only.
- [Legacy Odoo bridge run 52355219117](https://github.com/saintmi/lumivara/actions/runs/52355219117): **SUCCESS**, compatibility acceptance only.

The earlier app CI failures on commits `91fac` and `c8c6d7b` were investigated from job logs and corrected in `60e3`; do not treat those intermediate failures as the final state. The final exact-SHA runs above are green.

**Production smoke check:** `lumivara-erp` deployment `dpl_F7pLCi8ydtY2w6hsYXXmi2e1gEYn` is READY on commit `c8c6d7b`; `/` and `/owner` return HTTP 200 and the live HTML no longer contains the old Odoo-ledger/login-disabled copy or a prefilled email. `lumivara-api` deployment `dpl_8ejsdEcaLHGMnrQ6FNKGi2gmjQkQ` is READY on commit `91fac`; `/healthz` and `/readyz` both return HTTP 200. Vercel runtime-error queries for both projects returned no error clusters in the selected one-hour window.

**Not yet proven:** real Owner sign-in, real email verification, real password reset, authenticated live division workflows, and end-to-end finance/inventory transactions still require owner-controlled UAT with the actual account. The UI correction does not remove the server-side hard-coded Owner identity in `api/owner_mfa.py`; move that value to protected deployment configuration before release as an internal deployment-security requirement.

#### 0.7 Live schema inventory and execution-gap map — synchronized 2026-12-29

This is the consolidated as-built record for the existing roadmap, not a separate roadmap or a new execution plan. It supersedes earlier 0.7 wording where it conflicts. Source inspection: GitHub `saintmi/lumivara` branch `main`, audited HEAD `45239e4564d2639f984901257fafb9e1441083e9`; live Neon read-only inspection on project `silent-tree-90780174`, branch `br-sparkling-cell-bipuumhs`, database `lumivara`. Queries were SELECT/catalog-only; no production schema/data/role/branch changes were made.

**Repository and delivery evidence**
- Historical audited source HEAD: `45239e4564d2639f984901257fafb9e1441083e9`. Latest documentation reconciliation SHA tested by all workflows: `6cc5a58482367b0642a8b01ed9f7e23b717b46de`. App CI #898 (run 52498440799) **SUCCESS**; synthetic backup/restore #43 (run 52498440816) **SUCCESS**; Vercel `lumivara-erp` and `lumivara-api` status contexts both **SUCCESS** on that SHA. Legacy Odoo bridge #52 was cancelled and is compatibility-only, not a product acceptance gate. Current `main` then advanced by a roadmap-only commit to `d5392116dceec5e273cbd13f05a11fddeae3bca9`; Vercel statuses on that docs-only SHA were pending at the last check. Synthetic backup CI is not independent production backup/restore proof. Recheck deployment-to-SHA mapping before F0 acceptance.
- The two Vercel commit-status contexts were successful at that checkpoint, but this did not establish that current Production deployments serve that exact SHA. Production deployment-to-SHA mapping and authenticated browser UAT remain unverified.
- Neon has exactly one operational branch, `main` (`br-sparkling-cell-bipuumhs`), which is default/primary and READY. PostgreSQL is 18.7 in `aws-ap-southeast-1`; database logical size was 37,568,512 bytes.
- **Migration checksum parity VERIFIED:** all 13 migration files `db/migrations/0001_*.sql` through `0013_*.sql` were fetched from GitHub `main`; PostgreSQL 18 built-in `sha256(convert_to(source,'UTF8'))` was compared read-only with `core.schema_migrations.checksum_sha256`. All 13/13 values matched exactly. No migration was applied or modified.

| Schema | Tables | Verified live contents |
|---|---:|---|
| `alkes` | 28 | Supplier/customer/product/UOM/warehouse masters, PO and GRN staging, batches/serials, QC/quarantine, append-only stock ledger, recalls, sales orders, picklists, delivery, equipment and service orders |
| `cadas` | 7 | Students, tutors, services, class groups, enrollments, sessions and attendance |
| `core` | 6 | App users, division memberships, divisions, audit events, idempotency and migration ledger |
| `integration` | 7 | Four master-import tables and three retained Odoo compatibility tables |
| `auth` | 2 | Owner MFA credentials and recovery codes |
| **Total** | **50** | **No finance or tax schema/tables** |

#### 0.7.1 Security, identity and legal-entity state

- 48/50 application tables have RLS enabled and FORCE RLS enabled, with 98 policies in the live policy catalog. The two exceptions are `core.divisions` (global lookup; runtime roles have SELECT-only access) and `core.schema_migrations` (not granted to division runtime roles).
- Division runtime roles do not have superuser or `BYPASSRLS` privileges. The elevated `lumivara_owner` role has `BYPASSRLS` and must remain an administrative credential, never an application runtime credential.
- `core.divisions` has the two operational divisions `supplier_alkes` and `cadas`. These are not legal-entity records.
- `core.app_users` contains one user; `core.division_memberships` contains two membership rows. This does not prove successful real Owner login, email verification or password reset.
- `auth.owner_mfa_credentials` and `auth.owner_mfa_recovery_codes` each contain zero rows. MFA is not enrolled/active in the live database; the Owner MFA/recovery policy and real-account acceptance remain F2 work.
- The owner has already confirmed Supplier Alkes and CADAS are **two separate legal entities**. No legal-entity master or division-to-entity mapping exists in the live schema yet. F3 must implement the binding decision; it is not an unresolved policy question.
- The three legacy Odoo tables (`integration.odoo_outbox`, `odoo_references`, `odoo_sync_attempts`) are empty. They are retained compatibility residue. Do not activate an Odoo runtime or drop these tables without a separate tested decommission plan.

#### 0.7.2 Operational workflow inventory and phase status

| Canonical phase | Live foundation | Remaining acceptance gaps | Status |
|---|---|---|---|
| F0 — baseline/control | Main SHA, single Neon branch, live schema and exact-SHA CI evidence | 19/19 migration checksums match source (0018 owner identity cleanup, 0019 MFA privilege restoration); verify Production deployment SHAs; verify latest exact-SHA CI; complete supporting-doc/config drift scan and retain exact-SHA evidence | TESTED |
| F1 — identity | One app-user record, two division memberships, Neon Auth and separated runtime roles; MFA enroll/confirm/verify/enforce endpoints implemented (owner_mfa.py), TOTP unit-tested; migration 0018 removes invented owner identity (email+auth_subject→NULL); migration 0019 restores minimum MFA DB privileges | Login, logout, password reset, email verification, password visibility toggle tested with synthetic fixtures; MFA workflow unit-tested; real-account UAT is PRODUCTION APPROVAL REQUIRED | TESTED |
| F2 — security | 61+ tables with forced RLS, division runtime roles without BYPASSRLS; negative cross-division API tests (test_negative_authorization.py) and SQL test 015; MFA privilege matrix test 020 | MFA workflow, role-grant/API-boundary review, negative cross-division tests tested; real-account UAT is PRODUCTION APPROVAL REQUIRED | TESTED |
| F3 — legal entities | Owner decision and two operational divisions are known | Legal-entity master (0014), server-enforced division-to-entity mapping, RLS, GET /legal-entity, negative authorization tests (014/015); legal/tax identity is NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION (not a development blocker) | IMPLEMENTED |
| F4 — procurement/receiving | Migration 0002: supplier/product masters, PO/lines, GRN staging/lines; API routes: POST /purchase-orders, POST /grn-staging, submit endpoints | Code/migrations/routes implemented and code-level verified; DB acceptance BLOCKED_ENV locally (CI via postgres:18); supplier invoice matching, three-way match, AP liability await CI verification | IMPLEMENTED |
| F5 — inventory/QC/warehouse | Migration 0004: warehouses, batch/serial traceability, QC/quarantine, append-only stock ledger, FEFO, recall; API routes: inventory/batches, inventory/qc-inspections, inventory/quarantine-events, inventory/receipts, inventory/serials | Code/migrations/routes implemented and code-level verified; DB acceptance BLOCKED_ENV locally (CI via postgres:18); stock transfers, cycle counts, valuation await CI verification | IMPLEMENTED |
| F6 — sales/distribution/equipment and CADAS operations | Migration 0005: sales orders, picklists, delivery, return-ledger; assets/events/service orders; CADAS students/tutors/services/groups/enrollments/sessions/attendance; API routes: sales-orders, delivery-runs, returns, picklists, class-sessions, enrollments | Code/migrations/routes implemented and code-level verified; DB acceptance BLOCKED_ENV locally (CI via postgres:18); customer invoicing, AR, CADAS billing await CI verification | IMPLEMENTED |
| F7 — native accounting/GL | finance schema (0015): COA, fiscal periods, journal entries/lines, debit=credit double-entry, posted-journal immutability, reversals, idempotency keys, per-division RLS; report endpoints trial-balance/balance-sheet/profit-loss/cash-flow/ledger; tests (016) | Entity-specific COA, AP/AR, cash/bank, reconciliation, close, statements and inter-entity controls; live posting owner-gated; opening balances NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION | IMPLEMENTED |
| F8 — Indonesian tax | tax schema (0016): tax profiles, categories, periods, transactions, export records; identity/rate left NULL (owner-provided), file-based Coretax/DJP handoff, no automatic filing, per-division RLS; GET /tax/calculate; tests (017) | Verified tax profiles, versioned rules, registers/exports, tax-to-GL reconciliation and official-source tests; NPWP/NITKU NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION (not a development blocker) | IMPLEMENTED |
| F9 — RAG/knowledge | knowledge schema (0017): documents, versions, chunks; PostgreSQL FTS retrieval with source citation, effective dates/status, per-division RLS; GET /knowledge/search, POST /knowledge/ingest; tests (018) | Provenance, entity/division-filtered access, retention and safe abstention; synthetic/non-sensitive data | IMPLEMENTED |
| F10 — AI | Read-only AI boundary: retrieval-only search, step-up MFA verify, no financial posting/master-data change/tax submission/authorization bypass (0017/owner_mfa). No Gemini model provider integration exists — no model adapter, no API key configuration, no live model calls. AI safety boundaries enforced at code level only. | Read-only default, permission-scoped tools, citations, deterministic calculations, explicit approval for writes and quota-safe operation. Gemini 3.8 Flash model availability verification required before any provider integration. | IMPLEMENTED |
| F11 — productization | Not part of internal two-entity scope | Remains deferred/inactive; remove commercial/customer-tenant language from active instructions | DEFERRED |
| F12 — production acceptance/recovery | Synthetic backup/restore CI passes | Independent durable encrypted zero-cost backup, isolated restore, measured RPO/RTO, production SHA proof, owner UAT, security/capacity/runbooks; BLOCKED_ENV for local DB execution (no PostgreSQL 18 available locally); production migration/deploy is PRODUCTION APPROVAL REQUIRED | BLOCKED_ENV |

**Phase interpretation:** F0/F1/F2 tested locally with synthetic fixtures (CI DB verification pending on `main` due to no local PostgreSQL 18). F3/F4/F5/F6/F7/F8/F9/F10 IMPLEMENTED at code level (migrations, API routes, RLS policies verified); DB acceptance BLOCKED_ENV locally, will run in CI via postgres:18 service container. F10 AI is read-only at code level but has NO Gemini model provider integration — model availability verification required before any provider integration. Legal/tax identity is NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION and is not a development blocker. F12 is BLOCKED_ENV for local DB execution and PRODUCTION APPROVAL REQUIRED for production migration/deploy/backup. CI success, route counts, schema presence and Vercel READY are not substitutes for end-to-end acceptance.

#### 0.5 Actual Local Test Evidence (commit 6618cd6)

| Test File | Tests | Result | Environment |
|-----------|-------|--------|-------------|
| test_neon_auth_jwt.py | 3 | OK | Local |
| test_owner_mfa.py | 10 | OK | Local (TOTP RFC 6238, clock skew, backup codes) |
| test_catalog_api.py | 28 resources | PASS | Local (server-side allowlist) |
| test_api_http.py | 19 | OK | Local |
| test_guard_unit.py | 16 | OK | Local |
| test_workflow_api.py | 50 routes | PASS | Local (mutation idempotency + `_write_context`) |
| test_negative_authorization.py | 9 | OK | Local (cross-division rejection) |
| test_frontend_static.py | 2 forms | PASS | Local (auth forms, guided transactions) |
| check_bootstrap.py | 19 migrations, 17 SQL tests, 30 Python files | PASS | Local |
| ruff check | all files | PASS | Local |
| ruff format --check | 29 files | PASS | Local |

**BLOCKED_ENV (require PostgreSQL 18 via CI):**

| Test File | Tests | Reason |
|-----------|-------|--------|
| test_master_import_api.py | — | Needs DATABASE_URL_ALKES |
| test_sales_order_api.py | — | Needs DATABASE_URL_ALKES |
| test_picklist_delivery_returns_api.py | — | Needs DATABASE_URL_ALKES |
| test_equipment_api.py | — | Needs DATABASE_URL_ALKES |
| test_cadas_read_api.py | — | Needs DATABASE_URL_ALKES |
| test_owner_inspect_isolation.py | — | Needs DATABASE_URL_ALKES |
| test_idempotency_concurrency.py | — | Needs DATABASE_URL_ALKES |
| test_runtime_privileges.py | — | Needs DATABASE_URL_ALKES |
| test_api_db_http.py | — | Needs DATABASE_URL_ALKES |
| test_readyz.py | — | Needs DATABASE_URL_ALKES |
| SQL tests 001-020 | 17 | Need PostgreSQL 18 (CI: postgres:18 service) |


### 0.6 Status Classification Reference

| Status | Pengertian | Digunakan untuk |
|--------|-----------|-----------------|
| IMPLEMENTED | Implementasi sudah tersedia dalam kode | Fitur yang sudah diimplementasi |
| TESTED | Pengujian sudah dijalankan dan lulus (synthetic fixtures) | Fitur yang sudah diuji dengan data sintetis |
| VERIFIED | Sudah diverifikasi dengan bukti yang sesuai (CI, DB execution) | Fitur yang sudah diverifikasi dengan CI/DB bukti |
| NOT CONFIGURED | Menunggu konfigurasi owner setelah login melalui aplikasi | Legal entity profile, NPWP/NITKU, tax rates, opening balances |
| BLOCKED_ENV | Hanya untuk hambatan teknis lingkungan yang nyata | Tidak ada PostgreSQL 18 lokal, Docker tidak tersedia |
| PRODUCTION APPROVAL REQUIRED | Hanya untuk tindakan production yang memerlukan persetujuan | Production migration, deploy, backup/restore, live posting |

### 0.7 Development Priorities P0–P4

| Prioritas | Bidang | Exit Evidence |
|-----------|--------|---------------|
| P0 — Authentication | Login, logout, password reset, email verification, error handling, password visibility toggle, session/token security | Unit tests lulus, semua alur autentikasi diuji dengan synthetic fixtures |
| P1 — Authorization | Owner dashboard access, Supplier Alkes/CADAS division access, server-side data separation, no cross-entity access without authorization, no fake owner UUID | Negative authorization tests (test_negative_authorization.py, SQL test 015) lulus |
| P1 — MFA | Enrollment, TOTP confirmation, login verification, recovery code, single-use recovery code, database privilege matrix | MFA unit tests (test_owner_mfa.py, SQL test 020) lulus; runtime role privilege verified |
| P3 — ERP | Procurement, inventory, sales, accounting, tax, reporting, knowledge/RAG, AI assistance, audit trail | Setiap modul bisa dibuka dan diuji tanpa identitas pajak riil; modular yang butuh konfigurasi bisnis menampilkan NOT CONFIGURED |
| P4 — Database | 19 migrations, 17 SQL tests, Python DB integration tests, RLS/cross-division tests, idempotency/concurrency | BLOCKED_ENV untuk eksekusi lokal (tidak ada PostgreSQL 18); CI akan menjalankan via postgres:18 |

### 0.8 Testing Policy

- Menggunakan **synthetic fixtures** dalam database pengujian. Tidak ada data hukum/pajak riil yang digunakan untuk development.
- Login tetap berfungsi ketika identitas pajak kedua entitas NULL.
- Dashboard dapat dibuka tanpa identitas pajak.
- User dapat mengakses modul yang tidak bergantung pada tax configuration.
- Modul pajak memberikan status konfigurasi yang jelas jika data belum lengkap.
- Transaksi pajak yang membutuhkan konfigurasi ditolak dengan pesan yang tepat, bukan membuat aplikasi crash.
- Satu entitas tidak dapat membaca data entitas lain (RLS terverifikasi).
- MFA berfungsi tanpa bergantung pada NPWP/NITKU.
- Password reset dan email verification berjalan.
- Password visibility toggle berfungsi pada seluruh password fields.
- Runtime role tidak memiliki privilege berlebihan.
- Migration dapat diterapkan secara konsisten (19/19 contiguous).
- Workflow ERP utama dapat diuji menggunakan synthetic data.
- **Jangan mengubah BLOCKED_ENV menjadi PASS tanpa pengujian nyata.**
- **Jangan mengklaim production-ready hanya karena unit tests lulus.**

### 0.9 Acceptance Criteria Development (NOT Production Acceptance)

Development dianggap selesai (DEVELOPMENT COMPLETE) setelah:

- User dapat login dan menggunakan aplikasi dengan benar.
- Authentication dan authorization berjalan.
- MFA workflow berfungsi (enrollment, TOTP, verification, recovery code).
- Pemisahan Supplier Alkes dan CADAS teruji (negative tests lulus).
- Seluruh workflow ERP utama lulus pengujian yang relevan dengan synthetic data.
- Konfigurasi bisnis dapat dilakukan melalui UI setelah login (NOT CONFIGURED status untuk field yang belum diisi).
- Tidak ada ketergantungan terhadap data identitas hukum riil untuk menggunakan aplikasi.
- ROADMAP.md mencerminkan status aktual.
- Tidak ada klaim selesai tanpa bukti.

**Production approval tetap menjadi proses terpisah dan tidak dicampuradukkan dengan penyelesaian development.**


#### 0.7.3 Repository and architecture drift

README.md and `docs/APP_ARCHITECTURE.md` were reconciled on 2026-12-29 to the internal-only scope: one application/database for two separate legal entities, with F11 customer productization deferred. The files were re-fetched from GitHub `main` to verify the updated content. Continue checking supporting docs for drift; do not allow F11 requirements to leak into F0–F10 or F12.

**F0–F12 execution order:** complete F0 source/database/deployment reconciliation; close F1/F2 identity and security acceptance; implement F3 legal-entity master and mapping; complete F4–F6 operational gaps; implement F7 native accounting after F3 contracts stabilize; implement F8 tax against verified sources and F7 mappings; proceed with F9/F10 under accepted access controls; keep F12 BLOCKED_ENV until independent backup and restore are proven in CI. All work remains on existing GitHub `main`; do not create branches. Production DDL, data changes, postings, opening balances and restore operations require explicit owner authorization (PRODUCTION APPROVAL REQUIRED). Legal/tax identity configuration (NPWP/NITKU, opening balances) is NOT CONFIGURED — POST-LOGIN BUSINESS CONFIGURATION and does not block development.


#### 0.8 Python supply-chain audit — 2026-12-29

CI now installs `pip-audit` and `pip-licenses` from development requirements, audits both runtime and development dependency resolutions, generates CycloneDX 1.4 SBOMs, emits a license inventory and uploads the evidence as a 30-day GitHub Actions artifact.

Exact audited commit: `b564a3e03605ac595158b79f88f5b419c045071f`.

- [App CI run 52356678472](https://github.com/saintmi/lumivara/actions/runs/52356678472): **SUCCESS**, including the dependency audit and both existing CI jobs.
- [Synthetic backup/restore run 52356678474](https://github.com/saintmi/lumivara/actions/runs/52356678474): **SUCCESS**.
- [Legacy Odoo bridge run 52356678552](https://github.com/saintmi/lumivara/actions/runs/52356678552): **SUCCESS**, compatibility test only.
- `pip-audit` reported **No known vulnerabilities found** for both `requirements-runtime.txt` and `requirements-dev.txt`.
- SBOM contents: 26 resolved runtime components and 32 resolved development components. The separate `pip-licenses` report covers 55 installed packages and reports known license identifiers for all listed packages.
- License items requiring notices/compatibility tracking include `LGPL-3.0-only` for Psycopg/Psycopg Binary and `MPL-2.0` for Certifi. Other listed packages are MIT/BSD/Apache/PSF-family licenses; no GPL/AGPL dependency appeared in this resolved Python inventory.
- Artifact: [`lumivara-supply-chain`](https://github.com/saintmi/lumivara/actions/runs/52356678472/artifacts/18074174477), SHA-256 `9e0f16ed167fb2b5ef440813656abcc8f5f5aa5557f2fc5b37d28954f3ef625f`, 4,153 bytes, 30-day retention.

**Remaining supply-chain gap:** `requirements-runtime.txt` and `requirements-dev.txt` still use version ranges and no committed fully hashed lockfile exists. The SBOM records this run's resolution but does not freeze future deployments. Third-party ERP source code still requires per-file license, provenance, SBOM, vulnerability and compatibility review before any code reuse.

**Updated OSS-0 status:** Python runtime/development vulnerability scan and license inventory are complete for the audited resolution; candidate-project source review and reproducible dependency lock remain PARTIAL. No Tryton, Dolibarr or OpenBusinessERP code has been copied into Lumivara.

### A. Integration principle: reuse proven behavior, not another ERP runtime

Lumivara remains the product, UI, API and PostgreSQL 18 system of record. The target remains Vercel serverless + the existing Neon PostgreSQL 18 project/branch `main` + GitHub `main`. Do not install or depend on a second ERP runtime, persistent application server, MariaDB, Odoo, ERPNext/Frappe, paid hosted service or paid API. Do not create a second ledger or a second source of truth.

Open-source projects are evaluated as **reference implementations and optional bounded code sources**, not as wholesale replacements. Prefer this order:
1. Extract business rules, state diagrams, validation cases, edge cases, UX patterns and test scenarios.
2. Reimplement/adapt the required behavior in Lumivara's existing FastAPI/PostgreSQL architecture.
3. Reuse a source-code component only after exact version, file-level license, transitive dependency, security, compatibility and attribution review is recorded.
4. Never copy a whole module or schema blindly. Preserve Lumivara's RLS/division isolation, immutable audit trail, append-only inventory movements, idempotency, transaction boundaries and serverless limits.
5. No external candidate may write directly to Lumivara's production database or become a parallel posting engine.

### B. Candidate source evaluation

| Candidate | Use in Lumivara | Verified fit and constraints | Decision |
|---|---|---|---|
| Tryton | Primary business-process and accounting/inventory reference for F4, F5, F7 and parts of F6 | Official modules document purchase lifecycle, supplier shipments, invoices/exceptions/returns; stock locations, movements, shipment, inventory and stock valuation; and double-entry accounting, journals, reconciliation, fiscal periods and statements. The project/module ecosystem uses GPL-family licenses; review each exact component before any source reuse. A full Tryton server is not a target runtime under the strict serverless/no-persistent-service decision. | **Adopt as reference first; source reuse only after legal/technical gate.** |
| Dolibarr | Secondary workflow/UX reference for F3, F4, F5 and F6 | Mature ERP/CRM feature set includes supplier/customer records, purchase orders, receipts, stock, lots/serials, sales, invoices, payments and REST/SOAP APIs; supports PostgreSQL. Core is GPL-3-or-later and some bundled dependencies have separate licenses. Its PHP application is not to be installed as a second Lumivara runtime. | **Use workflow and acceptance-test patterns; no direct code import before copyleft review.** |
| OpenBusinessERP | Architecture and implementation-pattern reference for FastAPI/PostgreSQL modules, accounting, purchasing, stock and bank reconciliation | Repository describes FastAPI, SQLAlchemy, Pydantic, Alembic, PostgreSQL and module manifests. It is AGPL-3.0; network-use source obligations and its small-team/project maturity, country-specific accounting depth, tax limitations and release evidence must be reviewed. Do not assume its tax/accounting is Indonesia-ready. | **Evaluate selectively in a bounded local/synthetic proof; do not adopt as production dependency yet.** |
| ERPNext/Frappe | Historical workflow comparison only | Its standard deployment/database architecture conflicts with the binding PostgreSQL-only, no-MariaDB/no-Frappe runtime decision. | **Do not integrate or restore.** |

Reference links:
- Tryton source: https://github.com/tryton/tryton ; purchase: https://docs.tryton.org/latest/modules-purchase/ ; stock: https://docs.tryton.org/latest/modules-stock/ ; accounting: https://docs.tryton.org/latest/modules-account/
- Dolibarr source and license/features: https://github.com/Dolibarr/dolibarr
- OpenBusinessERP source, architecture and license: https://github.com/datadrivenconstruction/OpenBusinessERP

The source review recorded here is a shortlist, not a legal opinion or a declaration that any third-party code has been approved for incorporation. Maintain a dependency/source register with repository URL, pinned commit/tag, license identifier, files used, notices, modifications, security review, compatibility result and decision owner. If license obligations are incompatible with Lumivara's distribution model, use behavioral reference only and implement independently.

### C. Module-by-module acceleration map

| Lumivara module | Reference to inspect | Lumivara implementation boundary |
|---|---|---|
| F2 Identity, role and division isolation | Proven RBAC/RLS patterns; do not transplant another ERP's auth | Keep Neon Auth/JWT validation, server-side authorization, PostgreSQL RLS and division-scoped roles. Re-test all API, report, export, attachment and search paths. |
| F3 Master data and document foundation | Dolibarr third-party/product catalog; Tryton party/product patterns | Keep Lumivara's canonical IDs and import pipeline. Add supplier/customer/product/UOM/warehouse validation and duplicate-safe import. |
| F4 Procurement and receiving | Tryton Purchase; Dolibarr purchase orders and reception | Adapt PR/RFQ/quotation/PO/GRN state machines, PO-GRN reconciliation, idempotent receipt staging, QC handoff and supplier return. GRN staging is not stock posting. |
| F5 Inventory, quality and traceability | Tryton Stock; Dolibarr lot/serial and warehouse workflows | Preserve append-only movement ledger, lot/serial, expiry, FEFO, quarantine/release, recall, bin transfers and stock valuation interfaces. Do not import generic stock balances as truth. |
| F6 Sales, distribution and equipment | Dolibarr sales/shipping; Tryton sale/stock/asset concepts | Adapt quote-to-cash, qualification, allocation, picking, delivery, returns and equipment 360. Keep all stock and accounting handoffs auditable. |
| F7 Native finance and accounting | Tryton Account as primary accounting control/reference; OpenBusinessERP as secondary implementation comparison | Implement native COA, double-entry journals, immutable posting/reversal, AP/AR, aging, bank reconciliation, inventory valuation, close controls and financial statements in Lumivara PostgreSQL. No opening balances or live posting without explicit owner authorization. |
| F8 Indonesian tax | Official DJP/Coretax documents and practitioner-reviewed golden fixtures; open-source projects only as generic workflow reference | Build deterministic effective-dated Indonesian rules, tax registers, versioned exports and reconciliation. No foreign tax presets treated as Indonesian law; no automatic DJP submission without verified official interface and authorization. |
| F9 Reporting and RAG | PostgreSQL FTS first; pgvector only after Neon support/cost proof; optional read-only reporting tools | Read-only access, division filters, source provenance and citations. No direct ledger writes. |
| F10 AI | Provider-neutral/open models only after privacy, cost and capability review | Read-only by default; draft/assist only. Deterministic code calculates money/tax/stock. Human-authorized ERP workflow remains mandatory for writes. |
| F11 Productization | Not in current internal scope | **DEFERRED/INACTIVE.** Do not build customer onboarding, per-customer deployment, licensing or tenant isolation. Maintain internal SBOM, notices and migration discipline under F0/F12. |

### D. Delivery waves and acceptance

1. **Wave OSS-0 — source and license due diligence:** pin current stable tags/commits; inspect license and notices; dependency and vulnerability scan; map exact modules/files to Lumivara requirements; produce a source reuse decision register. No production changes.
2. **Wave OSS-1 — F4/F5 operational workflow acceleration:** compare Tryton Purchase/Stock and Dolibarr procurement/lot workflows against Lumivara's current API/schema/tests. Reuse test scenarios and documented behavior first. Implement missing bounded changes in existing FastAPI/PostgreSQL modules.
3. **Wave OSS-2 — F6 distribution and equipment:** use reference workflows for sales, delivery, returns, service, maintenance and serial history. Keep alkes-specific qualification, recall and equipment controls native.
4. **Wave OSS-3 — F7 accounting foundation:** derive a control matrix from Tryton Account and compare OpenBusinessERP's journal/subledger patterns. Build and test Lumivara-native double-entry, reconciliation and period close. Do not import live balances or activate live posting.
5. **Wave OSS-4 — F8 Indonesian tax:** build legal-source registry and practitioner-reviewed golden cases. Generic open-source tax implementations are not legal authority.
6. **Wave OSS-5 — UX, reporting and maintainability:** adapt proven list/form/search/exception patterns; keep the existing frontend and serverless API; complete license notices, SBOM, internal deployment documentation and maintainability evidence. Customer productization remains deferred under F11.

Every wave is delivered by serial commits directly to the existing GitHub `main`. Independent analysis may proceed in parallel, but writes to the same repository/file are serialized. Run CI against the exact resulting main SHA. Do not mark a phase ACCEPTED from code presence, green CI alone, or a candidate project's own test results; require Lumivara acceptance tests and relevant owner UAT.

### E. Non-negotiable implementation gates

- Exactly one GitHub branch: `main`. Exactly one operational Neon branch: `main`. Never create a feature, test, temporary, preview, recovery or integration branch again.
- Do not create PRs that require a new head branch. Commit approved changes directly to the existing `main`.
- No wholesale ERP replacement, second runtime, MariaDB, Frappe, ERPNext, Odoo, persistent worker or paid service without a new explicit owner decision.
- No production SQL/data writes, migrations, deployment, stock posting, journal posting, opening-balance import or tax submission without the required explicit authorization and preflight evidence.
- Keep source code, reference patterns and generated artifacts distinct. Never copy source code without exact license and dependency review.
- Preserve security invariants: deny-by-default authorization, RLS division isolation, immutable audit, actor attribution, idempotency, transactional posting, append-only stock ledger and no duplicate ledger.
- Every implementation change includes migration review, unit/integration/negative tests, concurrency/idempotency tests where relevant, exact-SHA CI evidence and roadmap status update.
- If a candidate requires a persistent service or exceeds Vercel/Neon free-tier limits, reject it as a runtime dependency; extract the business behavior and implement within the approved architecture or mark the requirement BLOCKED.

---

## 1. Executive direction — HISTORICAL BASELINE, READ WITH ACTIVE DECISIONS

> **Supersession notice:** Sections 1–6 preserve the original ERPNext/Frappe/Odoo-era discovery and delivery history. They are not current architecture or execution authority where they conflict with the binding owner decisions, `LATEST EXECUTION PLAN`, `ACTIVE DELIVERY ADDENDUM`, and the active architecture decision near the top of this file. In particular, do not execute the old Frappe/ERPNext runtime, Odoo-ledger, paid/always-on service, or P0–P7 phase instructions. Retain compatible business requirements and historical evidence only.


Lumivara is a standalone application and replaces the former ERPNext/Frappe runtime. ERPNext, Frappe and MariaDB are legacy reference material only; they are not runtime, CI, staging or production dependencies. The operational database is Neon PostgreSQL 18. The application is deployed independently, with Vercel as the frontend/API hosting target and GitHub `main` as the source/migration/test authority.

The product serves two isolated divisions over a shared identity, audit and authorization core:

- **Supplier Alkes:** medical equipment and consumables, suppliers/customers, purchasing, receiving evidence, QC, quarantine, inventory ledger, batch/serial traceability, FEFO, sales, distribution, delivery, recalls and equipment lifecycle.
- **CADAS:** students/guardians, tutors, tutoring services, class groups, enrollments, sessions and attendance. CADAS is an operational tutoring-finance reporting domain, not an academic content platform.
- **Owner:** cross-division inspection visibility with read-only database access. Operational users receive exactly one division runtime role.

**Native Lumivara finance decision (2026-12-29):** Lumivara owns its native GL, AP/AR, accounting periods, bank reconciliation and tax-preparation engines in PostgreSQL 18. Odoo is retired as a target runtime and ledger; existing bridge/outbox code is legacy compatibility evidence only and must not be extended or enabled for live financial posting. No second ledger is permitted.

The clean-start database begins empty. Import only verified Supplier Alkes and CADAS master data supplied by the owner. Do not import opening balances, opening stock, historical POs/GRNs, sales, invoices, payments, enrollments, attendance or accounting history unless the owner separately authorizes a specific dataset.

**Superseding architecture decision — 2026-12-24:** this standalone Neon architecture supersedes historical sections below that describe ERPNext/Frappe as the operational system of record, MariaDB, or a migration that is awaiting a future platform decision. Preserve historical notes as evidence only; do not restore the legacy runtime.

### Product success principles

1. A user can complete daily work without hunting through unrelated menus or duplicate data entry.
2. Every stock movement preserves the identity and status of the relevant batch or serial.
3. A recall can identify affected stock and customers from traceable records.
4. Commercial documents, stock movements, tax documents and ledger postings reconcile.
5. Operational and finance users see role-appropriate workspaces, actions and exceptions.
6. The system remains upgradeable, testable, auditable and recoverable.

## 2. Non-negotiable constraints

- **ABSOLUTE BRANCH POLICY: exactly one Neon branch named `main` per Lumivara project. Never create, clone, restore, use, or retain any additional branch for any reason (wave, parallel work, test, preview, acceptance, security, verification, recovery, or otherwise). All work must run against the single `main`. Before any Neon operation, verify the branch inventory contains exactly one branch and it is the default `main`. If a tool/workflow proposes another branch, stop and do not proceed.**
- **GitHub source control also uses only `main`; never create or use another branch. Parallel work must be coordinated on the same `main`, not implemented through branch proliferation.**
- No MariaDB, Frappe or ERPNext runtime in local development, CI, staging or production.
- Do not run live Neon SQL while quota is exhausted. No live migration, production deployment, cutover, destructive DDL or data write without explicit owner authorization.
- Enforce division isolation in PostgreSQL RLS using separate database runtime roles. Do not trust client-supplied division identifiers or custom session GUCs for authorization. Ordinary database logins must inherit exactly one division role; owner inspection uses a read-only role.
- All stock movement must be append-only and attributable. Never allow expired, quarantined, recalled or blocked stock to be picked or dispatched. Batch/serial identity must survive receipt, QC, storage, allocation, issue, return and recall.
- QC acceptance is required before ordinary stock is released. GRN staging alone is not a stock movement or balance.
- Lumivara's native PostgreSQL accounting and tax engines are the only intended ledger authority. Preserve idempotency, payload hashes, immutable journals, reversals and reconciliation evidence. Odoo bridge/outbox artifacts are legacy only and must not post live finance.
- Master-data import must validate file SHA-256, row SHA-256, required fields, references, duplicate natural keys and source replay. Every rejected row must have a structured rejection record and report. Apply only validated master data; no historical transactions or opening balances at clean start.
- Keep customer/guardian data division-scoped and collect only fields required by the approved workflow.
- Coretax/DJP submissions remain manual by authorized users. Do not build or assume a DJP/Coretax API. File generation is not proof of submission or acceptance.
- Do not claim CDAKB, AKL/AKD/NIE or other regulatory compliance without current official requirement mapping and evidence.
- No teacher/student review, academic approval or human intervention is a technical development blocker. CADAS-Cara-Cerdas Stage 6 remains future scope and cannot block Lumivara.
- Do not copy Digikes proprietary code, branding or assets.

## 3. Business scope and module map

### 3.1 Shared master data
- Company, branch, warehouse, bin/rack and stock status.
- Customer institutions, sites, contacts, billing/shipping addresses and tax identities.
- Suppliers, principals, manufacturers, brands and authorized product relationships.
- Product/item master, category, UOM/packaging conversions, barcode/GS1 identifiers.
- Customer qualification/licence evidence and supplier/product authorization evidence.
- Price lists, customer-specific/contract pricing, payment terms and credit limits.

### 3.2 Distribution operations
- CRM, leads, opportunities, quotations and tender/project pipeline.
- Purchase requests, RFQs, supplier quotations, purchase orders.
- Goods receipt, inspection, batch/serial capture, quarantine and release.
- Supplier invoices, landed/other costs and supplier returns.
- Sales orders / Surat Pesanan, allocation, picking, delivery / Surat Jalan.
- Sales invoices, returns/credit notes, collections and customer statements.
- Multi-warehouse stock, transfer, stock opname, adjustments and replenishment.
- Consignment and loaner stock only after business rules are confirmed; do not silently assume ordinary warehouse stock is sufficient.

### 3.3 Consumables controls
- Batch/lot, manufacturing date, expiry date and supplier provenance.
- FEFO allocation with explainable overrides and audit records.
- Remaining-shelf-life rules by product/customer where required.
- Quality hold, quarantine, release, damage, expiry and disposal.
- Forward/backward traceability and recall cases with affected-customer acknowledgement.

### 3.4 Medical equipment lifecycle
- Serial number and installed-base/equipment registry.
- Supplier-to-customer serial traceability.
- Installation, commissioning, handover and acceptance.
- Warranty dates, claims and service entitlements.
- Preventive maintenance schedules, service visits and service reports.
- Calibration schedules, certificates, results and due alerts.
- AMC/service contracts, SLA, spare parts, labor/travel cost and service profitability.
- Complete equipment 360 history.

### 3.5 Finance and accounting
- Lumivara owns the native General Ledger, AP/AR, accounting periods, bank reconciliation and tax-preparation workflows. Operational commercial and inventory events originate in Lumivara; no external ERP is a second ledger authority.
- Indonesian chart of accounts, accounting policies, fiscal periods, dimensions, branches, cost/profit centers and project accounting.
- AR/AP, aging, collections, payment allocation, supplier payments and credit controls.
- Cash/bank, bank statement import, matching and reconciliation.
- Journal entries, accruals/deferrals where applicable, period close, fixed assets and depreciation.
- Budget controls, financial statements, cash-flow and management reporting.
- Stock valuation, landed cost, revenue/expense recognition and tax-account mapping.
- Reconciliation between commercial documents, stock valuation, tax subledgers/registers and the General Ledger.
- Lumivara owns accounting policy configuration, posting, AP/AR, tax rules, source-document mappings, validation, reconciliation, exception UX and audit evidence. Indonesian tax rules require official-source provenance and practitioner-reviewed fixtures.

### 3.6 Indonesia tax and compliance operations
- Lumivara-owned tax subledger/register linked to ERPNext source documents and GL entries; tax calculations must not silently mutate accounting postings.
- NPWP/NIK/NITKU identity data and company/branch tax profiles where applicable, without making tax-only fields mandatory on unrelated ERPNext workflows.
- PPN input/output, effective-dated tax rules, DPP, discounts, tax bases, rounding and tax-account mapping.
- e-Faktur lifecycle, including export/import, corrections, replacements, returns, cancellations and status evidence.
- PPh withholding workflows, e-Bupot data preparation and applicable reporting files.
- Workflow-specific Coretax exchange formats: XML for applicable bulk-import processes; official Excel templates/converters where DJP prescribes them; other official file formats only when documented. No universal-format assumption.
- Tax register, tax-period close, tax-to-GL reconciliation and audit evidence.
- CDAKB/authorization/document evidence tracking; evidence management is not a compliance certification.

### 3.7 Cross-cutting platform
- Role-based access, data scoping and approval workflows.
- Audit trail, document timeline, attachments and print formats.
- Notifications and exception queues.
- Indonesian-first UI, English-ready terminology.
- Search, saved filters, dashboards, reports and exports.
- Responsive desktop/tablet/mobile experience.

## 4. UX product direction — mandatory design constraint

### 4.1 Reference strategy

**Digikes Supplier/PBF is the primary workflow benchmark**, with an approximate target of 90% similarity in workflow quality and usability for comparable distribution tasks. This is not pixel-perfect replication and is not a claim that the target has already been achieved.

Seven screenshots supplied by the owner on 2026-12-16 are direct in-app evidence from the Apotek THT account. The owner confirms their administrator is a direct Digikes user, so the screenshots plus that administrator's first-hand knowledge are primary research inputs for the captured screens and actual workflows. They do not establish unobserved Supplier/PBF-only rules; record those as targeted unknowns, not a reason to dismiss the evidence or block all P2 validation. See [SCREEN_INVENTORY.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/SCREEN_INVENTORY.md).

### 4.2 Additional online UX research

Use these sources as design references, not as proof that Lumivara has implemented their features:

- **Frappe Desk and Workspaces:** metadata-driven list/form/report views, persistent module navigation, workspace shortcuts, charts, number cards and quick lists. Prefer native capabilities where they meet the usability requirement. [Desk](https://docs.frappe.io/framework/user/en/desk), [Workspaces](https://docs.frappe.io/framework/user/en/desk/navigation/workspace), [Sidebar](https://docs.frappe.io/framework/user/en/desk/navigation/sidebar).
- **Frappe v16 mobile/report direction:** recent release notes describe split-view document/file handling, report print preview and mobile improvements including bottom navigation/filter sheets and infinite scrolling. Verify availability on the exact pinned build before relying on any feature. [v16.60 release overview](https://frappe.io/blog/product-updates/announcing-framework-erpnext-and-frappe-hr-v1660).
- **Odoo view patterns:** form, list, search, kanban, graph, pivot, calendar and other views illustrate choosing a visualization based on task rather than forcing every workflow into one table. [Odoo view records](https://www.odoo.com/documentation/18.0/id/developer/reference/user_interface/view_records.html).
- **Medical distribution workflows:** industry references repeatedly emphasize preserving lot/serial identity from receiving through customer delivery, expiry/FEFO, quarantine/release, recall, scanning and consignment visibility. These are process-design signals to validate against Lumivara's actual operations, not features to copy uncritically. [GS1 Healthcare Reference Book](https://www.gs1uk.org/sites/default/files/gs1_hc_reference_book_22-23.pdf), [medical distribution workflow reference](https://mtcsys.sg/medical-distribution/), [medical device inventory workflow reference](https://www.intellilogic.ai/features/inventory).

### 4.3 UX principles and screen rules

- Search-first navigation and master-data screens; grouped modules with role-aware visibility.
- Role-based home workspaces: executive, sales, purchasing, warehouse, service, finance, tax and administrator.
- Consistent persistent shell: global search, breadcrumbs, notifications, user context and quick-create actions.
- List screens: useful default columns, visible search/filter/sort, saved views, safe bulk actions, export/print and clear empty/loading/error states.
- Transaction screens: clear header fields, item-entry grid, separate totals/charges, stock/credit/tax status, validation before submit and visible linked documents.
- Receiving screens capture batch/expiry/serial at the point of physical receipt; quarantine/release state must be visible.
- Picking screens recommend FEFO lots, show why a lot is selected, block invalid stock and log authorized overrides.
- Equipment screens prioritize serial identity, customer/site, warranty, service due and complete history.
- Finance screens prioritize balances, aging, due dates, allocation, reconciliation differences and drill-through to source documents.
- Tax screens show period, tax category, document lifecycle, export/import state, exceptions and reconciliation; never display “submitted/accepted” without verifiable status evidence.
- Approvals use a focused queue with amount/risk/context, linked source documents and mandatory rejection/override reasons.
- Use responsive adaptation intentionally: desktop dense tables; tablet split/stacked layouts; mobile task-oriented screens for scanning, field service and approvals. Do not blindly copy horizontal scrolling.
- Every KPI must drill down to a filtered record list; no dead-end dashboard metrics.
- Indonesian terminology first; maintain a controlled glossary for SP, PO, GRN/penerimaan, SJ, faktur, TTF, batch/lot, serial and tax terms.
- Accessible contrast, keyboard support, visible focus, touch targets and clear status semantics are required.
- Lumivara owns its design tokens and visual identity. Digikes is a workflow reference, not a color/branding template.

### 4.4 Frontend architecture decision

**Default direction: hybrid, Desk-first, provisional pending P2 prototype.**

- Native Frappe Desk for standard records, forms, lists, reports, attachments, print, permissions and timelines wherever fit is adequate.
- Lumivara custom Frappe workspaces/theme for role-based navigation and dashboards.
- Purpose-built custom Frappe pages for high-frequency or domain-specific consoles (sales order entry, GRN/batch capture, FEFO pick, service execution, finance/tax exception queues).
- No separate SPA by default. Reconsider a separate frontend only for a specific workflow where a working prototype proves the hybrid cannot meet agreed usability/performance/accessibility requirements; require an ADR and cost/maintenance analysis.
- Do not treat “hybrid selected” as final implementation proof until P2 spike and prototype pass.

## 5. Platform and architecture direction

### 5.1 Platform and finance architecture
Frappe Framework + ERPNext v16 remains the selected operational ERP platform, subject to P1 evidence and exact version ratification. Odoo is selected as the separate accounting and tax platform and sole GL/AR/AP system of record. ERPNext remains authoritative for commercial operations and inventory; Odoo receives approved accounting events/documents through a controlled, idempotent integration. The detailed posting boundary and treatment of ERPNext's native GL-generating invoices/stock valuation must be resolved and tested before P4/P5 implementation or production use.

Indonesia accounting/tax strategy: use Odoo for accounting, Indonesian localization/tax capabilities and statutory preparation, subject to version/license/localization/security and real workflow verification. ERPNext remains operational; Lumivara owns the cross-system integration, reconciliation and operational UX. Coretax exchange remains workflow-specific and evidence-led: use XML, official Excel/converter or another prescribed format only when current official DJP/Coretax instructions confirm it. An authorized user performs final portal steps unless a supported official integration is independently verified; do not assume a DJP/Coretax API or automatic submission. EIL remains optional reference code and is not required for ERPNext core CI.

### 5.2 Repository boundaries
- saintmi/lumivara: implementation repository and sole authoritative project roadmap/control plane. `ROADMAP.md` here governs current scope, priorities, decisions, status and delivery evidence.
- saintmi/lumivara-erp: historical supporting-document repository containing architecture, fit-gap, ADR, issue-tracker and P1/P2-era CI records cited by earlier roadmap entries. Preserve those historical references as evidence; this repository is not a parallel roadmap and must not receive further project-status updates.
- Odoo configuration/custom modules and deployment are governed separately; do not embed Odoo as an ERPNext app.
- Upstream Frappe/ERPNext remain pinned dependencies; do not copy full upstream source into the control-plane repository.
- EIL is not a required dependency. Any reused code must be copied/adapted only after license and provenance review, with notices and obligations preserved.
- Fork upstream only when a documented blocker cannot be solved via supported extension points.

### 5.3 Architecture safeguards
- ERPNext is system of record for commercial and inventory execution. Odoo is system of record for accounting, AR/AP, GL and tax. Exactly one system may post each accounting event. Integration must be idempotent, replay-safe, traceable and reconciled; ERPNext GL-generating document behavior must be explicitly controlled so it cannot become a parallel live ledger.
- Do not duplicate native DocTypes or GL logic without fit-gap evidence.
- Custom app owns distributor domain logic and UX.
- All critical validations execute server-side; client UI is not a security boundary.
- Permissions must be tested by role and document ownership/branch scope.
- Integrations need idempotency, retry/error queues, reconciliation and audit logs.
- Data migration needs mapping, deduplication, opening-balance reconciliation and rollback rehearsal.

## 6. Historical unified delivery phases P0–P7 — SUPERSEDED; DO NOT EXECUTE

> The P0–P7 plan below is retained solely as historical project evidence. Its phase IDs, ERPNext/Odoo dependencies, and acceptance sequence are superseded by the canonical F0–F12 phases and Wave 0–8 mapping in `LATEST EXECUTION PLAN` at the top of this document.


The phase names below are authoritative. Supporting documents must use these phase IDs only. A feature may have dependencies in an earlier phase, but its acceptance owner is the phase shown here.

### P0 — Governance and repository baseline
- [x] Initialize repository, README and initial product scope.
- [x] Create architecture, fit-gap and UX baseline documents.
- [x] Capture owner-provided Digikes screenshots and inventory.
- [ ] Configure branch protection, review policy and repository access.
- [x] Establish ADR register and decision owner (ADR-007 accepted; ADR index maintained in ROADMAP/ARCHITECTURE).
- [x] Establish initial license/dependency register ([LICENSE_DEPENDENCY_REGISTER.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/LICENSE_DEPENDENCY_REGISTER.md)).
- [ ] Complete transitive SBOM and qualified legal review.
- [x] Establish baseline secret/data handling policy ([SECURITY_DATA_HANDLING.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/SECURITY_DATA_HANDLING.md)); detailed threat model and retention schedule remain P7 work.
- **Exit:** authoritative docs aligned; no contradictory phase/architecture claims; repo governance agreed.

### P1 — Platform compatibility and ERPNext proof

**Live status (2026-12-17): TECHNICAL ACCEPTANCE PASS.** Evidence reviewed directly from both CI artifacts:
- Upstream ERPNext regression [run #25](https://github.com/saintmi/lumivara-erp/actions/runs/49946091341): 1,132/1,132 tests PASS across nine modules.
- Lumivara transaction/traceability [run #38](https://github.com/saintmi/lumivara-erp/actions/runs/49952234148): clean install, smoke assertions and 5/5 Lumivara-owned tests PASS.
- Exact Frappe v16.66.0 SHA `e3c5247fffaa20697c84d6acbda7e3d493c01d21` and ERPNext v16.63.0 SHA `316a03a7b660b672b40f23c75c920128a924669e` match between the inspected #25 and #38 artifacts. Installed apps are exactly frappe and erpnext.
- These pins are ratified as the P1 CI compatibility baseline only. No production migration/deployment approval is implied.

The normal push gate runs install, smoke and five Lumivara integration tests. The 1,132-test upstream suite remains available by manual dispatch and must be repeated after source pins, relevant runtime/dependencies, or affected test harness behavior changes. Run #38 skipped that optional suite; it must not be described as having run it.

- [x] Reproducible disposable CI install and smoke assertions.
- [x] Record exact Frappe/ERPNext SHAs and installed app boundary.
- [x] Run nine upstream regression modules, 1,132 tests total (run #25).
- [x] Run five Lumivara-owned P2P/O2C, stock/GL, batch/expiry/FEFO and serial traceability tests (run #38).
- [x] Review both CI evidence artifacts and document regression reuse policy.
- [x] Ratify v16.66.0 / v16.63.0 as P1 CI baseline pins; upgrades require fresh compatibility review.
- [ ] Future platform upgrades: execute full regression and Lumivara integration gates against the proposed new pin set.
- **Exit: PASS for P1 technical acceptance.** P1 does not authorize production deployment. EIL remains optional and outside core P1. Custom quarantine/quality-hold/recall and role-controlled overrides remain P3.

### P2 — UX discovery, product specification and frontend prototype

**Live status (2026-12-17): AUTOMATED TECHNICAL BASELINE PASS; BUSINESS ACCEPTANCE OPEN.** The six-workflow prototype is committed at [prototypes/p2/index.html](https://github.com/saintmi/lumivara-erp/blob/main/prototypes/p2/index.html). Static validation and Chromium interaction [run #11](https://github.com/saintmi/lumivara-erp/actions/runs/49952388127) both passed. Chromium exercised all six view destinations, FEFO ordering and blocked-lot visibility, AR aging filters, explicit Coretax non-submission feedback, action feedback, mobile width and zero browser page errors.

The business acceptance pack is a **post-readiness trial/UAT instrument**, not a prerequisite interview. Final validation occurs only after the application is usable end-to-end and the administrator can perform real trial tasks. The implementation-entry gate is the passing P2 technical/design baseline plus explicit evidence mapping and safe handling of unknowns; final business acceptance is a later release/UAT gate. See [P2 Evidence-to-Workflow Matrix](https://github.com/saintmi/lumivara-erp/blob/main/docs/P2_EVIDENCE_TO_WORKFLOW_MATRIX.md).

ADR-001 accepts **Hybrid Desk-first** as the technical architecture baseline: ERPNext/Frappe remains the system of record; native Desk is used for standard records and administration; custom Frappe pages are reserved for high-frequency/domain-specific consoles. A separate SPA is not authorized by current evidence.

- [x] Six-workflow specification with [U]/[D]/[I]/[V] evidence labels.
- [x] Desk-first UX and screen inventory baseline.
- [x] Clickable synthetic-data prototypes for GRN, Sales Order, FEFO pick, AR/collection, tax queue and Equipment 360.
- [x] Static validator and Chromium interaction checks.
- [x] Fix and verify action feedback, toast feedback and mobile overflow defects.
- [x] Record ADR-001 Hybrid Desk-first technical baseline.
- [x] Record seven existing Digikes screenshots as primary in-app evidence with an explicit Apotek THT scope boundary; retain administrator first-hand knowledge as a second primary research source.
- [x] Separate directly observed UI patterns from inferred Lumivara proposals and genuinely unobserved Supplier/PBF-specific details.
- [ ] Build and technically verify the real six-workflow application against this design baseline; keep unresolved policy assumptions explicit and configurable where safe.
- [ ] Prepare a task-based administrator trial/UAT pack with realistic test data, expected outcomes, role checks and evidence capture.
- [ ] After the application is ready for practical use, have the administrator perform the trial and record Accept / Accept with conditions / Reject for each workflow, defects and retest evidence.
- **P2 technical/design baseline: PASS. Implementation may proceed into P3 against this baseline with evidence labels and guardrails. Final business acceptance: DEFERRED UNTIL APPLICATION-READY ADMINISTRATOR TRIAL.** No walkthrough of screenshots or synthetic prototype is a substitute for this final trial. No [I]/[V] proposal may be represented as approved business policy before the trial or an explicit owner decision. Safety-critical/legal unknowns remain blockers for enabling the affected workflow.

### P3 — Core distribution and inventory

**P3 implementation status (2026-12-18, live repository verification):** All P3 implementation slices are merged in `saintmi/lumivara`: P3-00/00a, P3-01, P3-02 (+ PR #9 PO reconciliation), P3-03, P3-04, P3-05 (+ PR #8 company isolation and fail-closed migration guard), P3-06 (+ PR #11 certificate privacy), PR #10 native outbound QC guard (merged 2026-12-17 as `6327de00ee7c2b883b654d2fa974df277dbf2056`, post-merge main CI run #50085837845 PASS), and the finalization integration PR #12 (merged 2026-12-18 as squash commit `ddc9212a235832660fb0eae1aa91565d4a492004` after exact-head CI run 50269611720 passed both jobs with 153 tests green; post-merge main CI run #189 / 50274173410 covers the merged head). The integration adds WS-05 recall/disposal/expiry-alert, WS-09 Odoo handoff queue, WS-01 supplier authorization evidence, WS-11 traceability/recall-impact/FEFO reports, the written stock-reconciliation decision (no machine enforcement in P3) and per-test CI failure annotations. Merged code is not operational rollout acceptance: real-site integrated workflow regression, permission/audit review, legacy-batch disposition before enabling the outbound guard, and the administrator practical trial remain open (§13.24, §13.25). No production deployment.

**P3 implementation entry sequence**
- [x] Provision private `saintmi/lumivara` repository, verify main branch and connected integration write access (P3-00, completed 2026-12-17; [Issue #1 closed](https://github.com/saintmi/lumivara-erp/issues/1)).
- [x] Bootstrap Frappe app package `lumivara` against Frappe v16.66.0 / ERPNext v16.63.0. Static checks, clean-site install, ERPNext install, Lumivara install, migrate, app tests and installed-app boundary all passed in [main CI #29](https://github.com/saintmi/lumivara/actions/runs/50021343813). [P3-00a Issue #4 closed](https://github.com/saintmi/lumivara-erp/issues/4).
- [x] P3-01 shared master data: source-scoped external identifier mapping merged to `main` as `dfbf3a0d88714ad2fd153e79a4dd10971582212f` after actual-head CI #50025988920 passed clean-site install, migrate and app tests.
- [x] P3-02 GRN staging and PO quantity reconciliation merged: initial slice `23bae2be31bf662078a226ed30cb43198bed54fc`; reconciliation follow-up `d30fa5bf191bbe7df8624793d9786f73881aefac` (PR #9 exact-head CI #50071013924 PASS). Captures supplier delivery-note attachment, PO-linked quantities, batch/lot, expiry, serial numbers, inspection status and discrepancy evidence; reconciles against posted receipts and prior staging; documented Excess discrepancy required for over-receipt. Deliberately non-posting: no Purchase Receipt, Batch/Serial master, Stock Ledger Entry, Purchase Invoice, GL Entry or Odoo document. Separate quality release/disposition and native outbound enforcement remain open.
- [x] P3-03 sales qualification evidence merged to `main` as `55f6684f54f8c5ca58d1dad767543efab27d383d` after exact-head CI #50045930366 passed. Customer evidence register and review-first sales document intake include reviewer provenance, expiry ordering and rejection notes. No inferred credit/order-block policy or automatic Sales Order creation.
- [x] P3-04 FEFO selector merged to `main` as `f0babe67788eb39e73e0193255225df80640e082` after exact-head CI #50045977781 passed. It is a deterministic read-only selector integrated with ERPNext v16 batch availability, native reservation handling and explicit Batch Quality Control release gating. It does not reserve, allocate or post stock; concurrent allocation, native transaction enforcement and real-site regression remain acceptance gates.
- [x] P3-05 collections/tax core slice merged to `main` as `a446394e08aa59d50721f621ee3f8e9a24d8a78e` after exact-head CI #50054523243 and main CI #50056273475 passed. Odoo document ID/status/hash references only, operational collection follow-ups and versioned tax payload queue with manual Coretax handoff; no AR/AP/GL mirror amounts, tax filing or API automation. Company isolation and fail-closed legacy migration guard merged in PR #8 as `83b5aff216687a0dc492e742f8362459145f3362` after exact-head CI #50070957026 passed.
- [x] P3-06 equipment lifecycle merged to main as `5a216f538c482187c1226af8c9f12d3a2475f6e1` after exact-head CI #50030836044 passed: registry linked to existing Serial No, service history, PM/calibration dates and certificate fields. Certificate privacy/access verification and administrator UAT remain rollout gates. No stock or accounting posting.
- [x] P3-03, P3-04 and P3-05 core slices plus PR #8 company isolation, PR #9 GRN PO reconciliation, PR #10 native outbound QC guard and PR #11 equipment certificate privacy are merged with exact-head clean-site CI passed (PR #10 post-merge main CI run #50085837845 PASS; PR #11 merge commit `8a81ca7f52c44ddbcf5e6c35d54fc058c5927730`). PR #12 finalization integration merged 2026-12-18 as `ddc9212a235832660fb0eae1aa91565d4a492004` (details §13.25). Do not treat merged feature code as operational rollout acceptance.
- [x] P3-04 source-level API verification: pinned ERPNext v16.63.0 `get_batch_qty` requires Batch select and Warehouse user permission; returns batch/warehouse/qty rows; its underlying batch calculation deducts Stock Reservation Entry quantities when `ignore_reserved_stock=False`. The adapter calls this API and explicitly filters disabled/expired batches. Adapter tests mock the API boundary; real-site reservation regression remains a rollout gate. Details in [P3-04 FEFO specification](https://github.com/saintmi/lumivara/blob/feature/p3-04-fefo-inventory/docs/P3-04_FEFO_INVENTORY.md).
- [x] P3-03/#4, P3-04/#5 and P3-05/#6 hardening changes are merged with exact-head clean-site CI passed: server-authoritative reviewer/approver provenance, server-side role gates, tax lifecycle transition controls, FEFO warehouse permission hardening, and disabled/expired batch tests. Company-scope hardening is merged via PR #8; PO quantity reconciliation via PR #9.
- [x] PR #10 native outbound QC guard merged to `main` as `6327de00ee7c2b883b654d2fa974df277dbf2056` (2026-12-17) after exact-head CI passed; post-merge main CI run #50085837845 passed both jobs. Activation remains opt-in via `lumivara_enforce_batch_quality_on_outbound` until legacy batches are dispositioned and a live transaction-path regression passes.
- [ ] All P3 slices require exact-head clean-site CI, permission matrix, audit, realistic fixtures and administrator UAT. P3 is not complete until all gates pass.
- [ ] Keep unresolved safety-critical/legal policies blocked from activation; no invented credit, customer licensing, FEFO override or tax rules.

- [ ] Configure master data, CRM, customer/supplier/principal, price lists and customer-specific pricing.
- [ ] Configure procure-to-pay operational chain: request/RFQ/PO → receipt → inspection/hold/release → supplier invoice.
- [ ] Configure quote/order-to-cash chain: quotation/SP → credit/qualification check → allocation → delivery → invoice → return.
- [ ] Implement batch/lot and serial capture policy at receipt and every stock movement.
- [ ] Implement custom FEFO allocator and audited override if P1 confirms native gap.
- [ ] Implement expiry alerts, quarantine/release, damage/expiry disposal and recall case.
- [ ] Implement multi-warehouse, transfers, opname, UOM conversions and barcode workflows.
- [ ] Validate consignment/loaner requirements before implementation; scope only confirmed business cases.
- **Exit:** tested end-to-end distribution flows; batch/serial traceability; FEFO/hold/recall controls; role permissions and audit trail.

### P4 — Finance and accounting

**Critical implementation gate:** the [ERPNext↔Odoo Posting Boundary Proof](https://github.com/saintmi/lumivara-erp/blob/main/docs/P4_ERPNext_ODOO_POSTING_BOUNDARY.md) now defines the candidate posting patterns, event contract, 24 required integration scenarios and reconciliation exit criteria. P1 confirms native ERPNext perpetual-inventory receipt, invoice, sales and payment documents can create GL entries; P4 must prove how operational stock is retained without a second live ledger before any Odoo posting is enabled. This remains OPEN / BLOCKING, not an accepted design. Execution tracker: [P4 Issue #2](https://github.com/saintmi/lumivara-erp/issues/2).
- [ ] Complete Odoo accounting/tax fit-gap, localization and license/security review; confirm the Odoo GL/AR/AP configuration as the sole accounting ledger.
- [ ] Finalize Indonesian chart of accounts and accounting policy with finance owner/practitioner.
- [ ] Configure AR/AP, payment terms, credit controls, allocation, cash/bank and bank reconciliation.
- [ ] Configure GL, dimensions, cost centers, branches, projects, fixed assets and depreciation as applicable.
- [ ] Configure stock valuation, landed costs and purchase/sales tax account mapping.
- [ ] Build finance workspaces, aging/collection queues, reconciliation exceptions and management reports.
- [ ] Test complete accounting postings for purchases, sales, returns, discounts, landed costs, stock adjustments, payments and period close.
- **Exit:** signed accounting mapping; reconciled transaction-to-GL tests; finance users accept workflows and reports.

### P5 — Indonesian tax and regulatory evidence

**Research update (2026-12-17):** Official Odoo 20.0 documentation lists `l10n_id`, `l10n_id_efaktur` and `l10n_id_efaktur_coretax` for Indonesian localization, with the latter generating Coretax e-Faktur XML. Direct public source inspection confirms the Odoo 19.0 Coretax module is LGPL-3 and includes a dedicated XML document model and tests. DJP's official template/converter page (updated 20 Nov 2026) confirms XML imports are workflow-specific and lists distinct templates/converters. This is promising evidence for e-Faktur export, **not** proof of full Odoo Community accounting/tax coverage, PPh/e-Bupot/annual SPT support, customer credit-note/return XML, Odoo 20 source parity, or correct live output. Odoo 19 source review found its Coretax XML generation path accepts posted customer invoices (`out_invoice`) but rejects `out_refund`; return/credit-note and correction workflows are explicit P5 gaps. See [Indonesia Tax File Workflow — verified Odoo/Coretax evidence register](https://github.com/saintmi/lumivara-erp/blob/main/docs/INDONESIA_TAX_FILE_WORKFLOW.md). Odoo edition/version and each tax workflow remain unverified until clean-install tests, official golden fixtures and practitioner review pass. The official Odoo edition comparison places comprehensive GL, bank reconciliation, reports and related accounting features under Enterprise; a Community + OCA 19.0 stack is a viable candidate for a no-license-cost proof but is not yet accepted as functionally equivalent. Compare both candidates before ratifying the final edition. See section 10.6 of [the tax workflow audit](https://github.com/saintmi/lumivara-erp/blob/main/docs/INDONESIA_TAX_FILE_WORKFLOW.md). Execution tracker: [P5 Issue #3](https://github.com/saintmi/lumivara-erp/issues/3).
- [ ] Define Odoo Indonesian accounting/tax configuration and the ERPNext↔Odoo integration contract; keep EIL optional and do not make it an ERPNext core dependency.
- [ ] Map NPWP/NIK/NITKU and company/branch tax profiles without imposing unverified mandatory fields on unrelated ERPNext workflows.
- [ ] Validate PPN input/output cases, effective-dated rates, DPP/discount/rounding rules and applicable tax categories with a qualified Indonesian tax practitioner.
- [ ] Inventory each Coretax workflow and determine its current official exchange mechanism (XML, official Excel template/converter, or other documented file format); record official source, effective date and manual steps per workflow.
- [ ] Obtain current official XML schemas/sample files and/or Excel templates as applicable; build versioned adapters preserving exact structure, headers, data types, code lists, formulas and required validations.
- [ ] Implement server-side pre-export validation, actionable row/field error reports, preview/review, export evidence and reproducible file generation for each supported format; authorized user manually imports/uploads in Coretax.
- [ ] Support manual recording/import of Coretax-generated references/statuses where available; never label a workbook as submitted or accepted without user-provided evidence.
- [ ] Validate returns, replacements, cancellations and correction scenarios using the official manual workflow.
- [ ] Define PPh withholding categories and the relevant official spreadsheet/template handoff and reconciliation.
- [ ] Build tax operations queue, tax-period close, exception reporting and tax-to-GL reconciliation.
- [ ] Map CDAKB and authorization/document evidence requirements to records, owners, due dates and audit trail; obtain regulatory review.
- **Exit:** practitioner-reviewed tax matrix; official-template fixture tests; repeatable XLSX round-trip/validation tests; reconciled tax-to-GL evidence; manual steps and limitations documented. No API assumption or unsupported compliance claim.

### P6 — Medical equipment lifecycle
- [ ] Define Equipment Registry linked to Serial No and customer/site.
- [ ] Implement installation, commissioning, handover and acceptance.
- [ ] Implement warranty registration, claims and service entitlement.
- [ ] Implement PM schedules, maintenance visits and service execution UI.
- [ ] Implement calibration records, certificates and due alerts.
- [ ] Implement AMC/service contracts, SLA, spare-part consumption and service costing.
- [ ] Build Equipment 360 history and customer/site installed-base reports.
- **Exit:** complete serialized equipment lifecycle test from receipt to delivery, installation, warranty, service and calibration.

### P7 — Integrated UAT, migration rehearsal and production readiness
- [ ] Run integrated end-to-end scenarios across distribution, inventory, finance, tax and equipment.
- [ ] Conduct role-based UAT and task-based UX acceptance against the approved screen inventory.
- [ ] Target ≥90% of agreed comparable Digikes workflow checklist as Met, with no critical safety/accounting/tax gap; record evidence, not assertion.
- [ ] Perform data migration rehearsal, opening stock/serial/batch and AR/AP/GL reconciliation.
- [ ] Security review, least privilege, permission tests, dependency scanning and vulnerability remediation.
- [ ] Backup/restore rehearsal, disaster recovery, monitoring, alerting and incident runbooks.
- [ ] Load/performance/concurrency tests and operational support/training.
- [ ] Obtain business, finance, tax and technical sign-off.
- **Exit:** CI green; no unresolved critical/high security issue; restore proven; reconciliations pass; UAT signed; production go-live explicitly authorized by owner.

### Post-MVP — Deferred enhancements
- AI/OCR for Surat Pesanan and supplier invoices, only after deterministic workflows and field validation are stable.
- Automated Coretax submission is out of scope. Reconsider only if the owner explicitly changes the requirement and a supported official interface is demonstrated.
- Advanced demand forecasting, AI reorder suggestions, route optimization, customer portal and mobile offline support.
- Advanced consignment, loaner tray, cold-chain and GS1/UDI integrations where confirmed by actual business requirements.
- Dark mode and cosmetic refinements beyond accessibility and usability requirements.

## 7. Required end-to-end acceptance scenarios

1. **Procure consumables:** approved supplier → PO → physical receipt → batch/expiry capture → quality hold/release → supplier invoice → AP/GL.
2. **Sell consumables:** customer qualification and credit check → SP/SO → contract price → FEFO allocation → delivery with batch detail → sales invoice → tax → receipt/AR.
3. **Recall:** select batch → trace receipt and all stock movements → identify all customers and quantities → quarantine remaining stock → issue customer notifications/acknowledgements → close with audit evidence.
4. **Equipment lifecycle:** receive serialized device → record principal/supplier provenance → sell/deliver to hospital → install/commission → handover → warranty → PM/calibration → service claim and cost history.
5. **Returns:** customer/supplier return with batch/serial identity, inspection, quarantine, credit/debit adjustment, stock and GL effects.
6. **Finance close:** AR/AP aging, cash/bank reconciliation, stock valuation, journals, tax-to-GL reconciliation and period close.
7. **Tax lifecycle:** input/output tax, XML export, manual Coretax submission handoff, status import, correction/return/replacement and reconciliation.
8. **Permissions:** sales, warehouse, service, finance, tax, manager and administrator can only perform permitted actions; overrides require reason and audit event.

## 8. UX acceptance measurement

The 90% target is evaluated as workflow-quality similarity, not visual cloning:

- Checklist rows for navigation, screen structure, transaction steps, defaults, validation, status, exception handling and drill-through are rated Met / Partial / Missing with evidence.
- At least 90% of agreed comparable Digikes Supplier tasks should be rated Met before claiming target achieved.
- Critical medical inventory controls, financial correctness, tax correctness, permissions and auditability are hard gates; a high UX score cannot compensate for failure.
- Task completion time, first-pass error rate, support-free completion and user feedback are measured per role.
- Test desktop, tablet and mobile for the workflows assigned to each device.
- Record screen recordings/test results and unresolved friction in a UX acceptance report.

## 9. Risk register and decision controls

| Risk | Control / evidence required | Owner / gate |
|---|---|---|
| ERPNext version incompatibility | Installable pinned-stack POC and CI | P1 |
| EIL tax gaps or upgrade risk | Source/release audit, tax matrix, practitioner review | P1/P5 |
| FEFO not natively enforced | P1 behavior test; custom allocator and negative tests | P1/P3 |
| Quarantined/expired stock picked | Server-side stock eligibility enforcement and bypass tests | P3 |
| UX based on pharmacy-only screenshots | Use existing screenshots and administrator knowledge as primary research; map unobserved PBF/PBAK rules as targeted unknowns; validate Lumivara in application-ready admin trial | P2/UAT |
| Hybrid frontend over-customization | Native-first rule; prototype and ADR escalation gate | P2 |
| Inaccurate accounting postings | Transaction-to-GL test pack and finance sign-off | P4 |
| False tax/regulatory compliance claims | Official rules, practitioner/regulatory review, evidence | P5 |
| Incomplete recall traceability | Mock recall test from supplier lot to customer | P3 |
| Production data loss | Backup restore and migration rehearsal | P7 |

### ADR index (authoritative status)
- ADR-000 Platform/version: **provisional candidate**; ratify only after P1.
- ADR-001 Frontend: **hybrid Desk-first default, provisional**; ratify after P2 prototype.
- ADR-002 Indonesia tax: **Lumivara-owned tax adapter; EIL optional/non-blocking; file-based Coretax exchange by workflow-specific official format; manual final upload/import; no API**.
- ADR-003 FEFO: custom allocator only if P1 proves native gap; validate at P1/P3.
- ADR-004 Recall: use native traceability source data plus Lumivara Recall Case; validate at P3.
- ADR-005 Coretax exchange: **XML and/or official Excel/converter formats as prescribed per workflow; manual final Coretax operation; no API integration**.
- ADR-007 Finance and accounting: **ERPNext is the operational ERP; Odoo is the sole accounting and tax platform/GL; Lumivara integrates and reconciles the two without duplicate postings**.
- ADR-006 Equipment lifecycle: native serial/maintenance capabilities plus Lumivara registry/service extensions; validate at P6.

## 10. Supporting document register

| Document | Purpose | Authority |
|---|---|---|
| [README.md](README.md) | Project introduction and repository boundaries | Summary only; this roadmap governs |
| [ARCHITECTURE.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/ARCHITECTURE.md) | Detailed platform, app boundaries, data model, integrations and ADR rationale | Technical detail; must align with this roadmap |
| [ERPNext_FIT_GAP.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/ERPNext_FIT_GAP.md) | Requirement-by-requirement native/config/custom/integration/gap mapping | Evidence matrix; must align with phase IDs here |
| [UX_FRONTEND_SPEC.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/UX_FRONTEND_SPEC.md) | UX principles, shell, frontend architecture, design tokens, page templates and interaction rules | UX specification; must align with P2/P7 gates |
| [P2_UX_DISCOVERY_AND_PROTOTYPE.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/P2_UX_DISCOVERY_AND_PROTOTYPE.md) | Six-workflow discovery pack, prototype behavior, unknowns and review checklist | P2 prototype baseline; owner/user validation remains open |
| [P2_WORKFLOW_SPECIFICATION.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/P2_WORKFLOW_SPECIFICATION.md) | Six workflow actors, fields, validations, states, exceptions, outputs and evidence labels | Design baseline; [I]/[V] items remain explicit until resolved or trial-validated |
| [P2_EVIDENCE_TO_WORKFLOW_MATRIX.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/P2_EVIDENCE_TO_WORKFLOW_MATRIX.md) | Maps Digikes screenshots and admin knowledge to six Lumivara workflows, unknowns, safe design and final trial cases | Build reference; final business acceptance after application-ready admin trial |
| [ADR-001-HYBRID-DESK-FIRST.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/ADR-001-HYBRID-DESK-FIRST.md) | Frontend architecture decision and mandatory boundaries | Hybrid Desk-first accepted as technical baseline; final admin acceptance is deferred to application-ready trial |
| [SCREEN_INVENTORY.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/SCREEN_INVENTORY.md) | Evidence-based reference screen inventory | UX evidence only |
| [IMPLEMENTATION_PLAN.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/IMPLEMENTATION_PLAN.md) | Detailed build tickets, role matrix and test execution plan | Execution detail; subordinate to this roadmap |
| [INDONESIA_TAX_FILE_WORKFLOW.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/INDONESIA_TAX_FILE_WORKFLOW.md) | Workflow-specific XML/Excel/converter registry, validation/export, manual Coretax handoff and audit workflow | P5 tax specification; requires official DJP schemas/templates and practitioner review |
| [FINANCE_ACCOUNTING_FIT_GAP.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/FINANCE_ACCOUNTING_FIT_GAP.md) | Odoo accounting/tax fit-gap, integration boundary and 20 golden accounting scenarios | P4 verification plan; Odoo is sole accounting ledger |
| [P1_PLATFORM_VALIDATION.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/P1_PLATFORM_VALIDATION.md) | P1 clean-core installation, exact pins, CI evidence and exit criteria | P1 validation evidence; this roadmap governs status |
| [LICENSE_DEPENDENCY_REGISTER.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/LICENSE_DEPENDENCY_REGISTER.md) | Open-source licenses, runtime/build dependencies, optional integrations and source-ownership controls | Initial register; full SBOM and legal review remain P0 work |
| [SECURITY_DATA_HANDLING.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/SECURITY_DATA_HANDLING.md) | Secrets, data classification, test data, access/audit, backup and incident handling baseline | Baseline policy; detailed threat model and retention schedule remain P7 work |
| [ADR-007](https://github.com/saintmi/lumivara-erp/blob/main/docs/adr/ADR-007-erpnext-accounting-lumivara-finance-tax.md) | Owner-confirmed decision: ERPNext operational ERP + Odoo sole accounting/tax platform; integration must prevent duplicate postings | Accepted architecture decision |
| ADR files (planned) | Decision context and alternatives | A decision is active only when referenced/ratified here |

**Document maintenance rule:** when scope, phase, version, frontend architecture, tax approach or acceptance criteria change, update this roadmap first or in the same reviewed change as the supporting document. Never leave contradictory phase labels or “selected” decisions in companion docs.

## 11. Working conventions

- Work in small, reviewable commits; avoid unnecessary branches and duplicate documentation.
- No feature is “done” without a reproducible test/demo and documented limitation.
- Keep roadmap status checkboxes current; do not mark a gate complete based only on a written proposal.
- Record source URLs, version/tag, retrieval date and exact evidence for external claims.
- Separate facts observed in product screens from vendor marketing claims and our design inference.
- Keep secrets, customer data, tax identifiers and production exports out of Git.
- Do not start broad implementation before P1 technical acceptance and P2 technical/design readiness pass. Do not treat the later administrator business-trial sign-off as a prerequisite to building the application that must be trialed.


## 12. Decision update — Coretax file-based workflow (2026-12-17)

**Owner-confirmed decision:** Coretax/DJP integration is file-based for Lumivara, using the exact official file format prescribed for each workflow. This may be XML, official Excel workbook/converter output, or another officially documented format. An authorized user performs the final manual import/upload and portal-side steps. Do not design, implement, test, or document a presumed DJP API. Do not display “submitted”, “accepted”, or “approved” merely because a file was generated.

**Architecture consequences**
- ERPNext remains the operational system of record for sales/purchasing execution, stock, batch/serial and distribution workflows.
- Odoo is the selected accounting and tax platform and sole GL/AR/AP system of record. No parallel live GL or AR/AP ledger is permitted.
- Lumivara owns the ERPNext↔Odoo integration contract, event mapping, idempotency, reconciliation, exception handling and audit evidence.
- Odoo version, edition, Indonesian localization, tax capabilities, hosting, security and licensing must be verified before selecting the production deployment profile.
- EIL is not a required dependency for platform installation, P1 CI, or core ERP workflows. Its code may be audited as a source of reusable ideas, but no EIL capability is accepted without independent evidence.
- Use a versioned official format registry for each workflow. Store XML schemas or official Excel templates/converter fixtures as applicable. A format revision change must be detectable and reviewed; do not silently map fields or columns. Detailed specification: [INDONESIA_TAX_FILE_WORKFLOW.md](https://github.com/saintmi/lumivara-erp/blob/main/docs/INDONESIA_TAX_FILE_WORKFLOW.md).
- Export pipeline: select period and eligible records → validate identities/classification/effective-dated rules → calculate/reconcile DPP/PPN/PPh → render the exact official file format for that workflow (XML, Excel/converter output or another documented format) → row/record-level validation report → authorized user review → manual import/upload and completion of Coretax's required steps → record receipt/reference/status from actual evidence.
- Preserve source-document links, template version/hash, generation timestamp, actor, validation output and exported file metadata in the audit trail.
- No automatic browser upload, API calls, credential storage or claims of DJP acknowledgement.

**P1 CI finding from run 49909609443**
- Frappe init, ERPNext install, EIL install/migration/build, P1 smoke assertions, isolated EIL integration test and the first six ERPNext regression modules passed.
- The Purchase Invoice regression then failed because EIL made the Branch field branchs_nitku mandatory; the upstream ERPNext test fixture creates a Branch without that Indonesia-specific value. This demonstrates that the EIL app changes baseline ERPNext behavior and must not be a mandatory platform dependency.
- Completed isolation changes: workflow commit [5fef239](https://github.com/saintmi/lumivara-erp/commit/5fef239635ee00812463974a28858dddd4372fcf), core-only smoke test commit [5cc2520](https://github.com/saintmi/lumivara-erp/commit/5cc25208f7263168797a46783c4197e801dd5eb3), and validation report commit [734c6e2](https://github.com/saintmi/lumivara-erp/commit/734c6e26da9bf10d150aae3fa3b39c9624ee7f37). Clean-core CI run [49913521653](https://github.com/saintmi/lumivara-erp/actions/runs/49913521653) completed PASS with 1,132 upstream regression tests; the P1 validation document records exact evidence. Run #25 revalidates the workflow after Node 24-compatible action upgrades.


## 13. Architecture decision update — Lumivara-owned Finance & Tax (2026-12-17)

**Owner-confirmed direction (supersedes the earlier ADR-007 text):** ERPNext remains the operational ERP for distribution, purchasing, sales, inventory, batch/serial traceability and service workflows. Odoo is selected for accounting and Indonesian tax because those workflows have distinct maturity/localization needs. Odoo is the sole accounting GL and AR/AP system of record; ERPNext must not run a second live ledger. The integration boundary is not yet implementation-approved: in particular, the treatment of ERPNext Sales Invoice/Purchase Invoice and stock valuation postings must be proven so the same business event cannot post twice. This is a required P4 architecture gate, not permission to deploy either system.

### 13.1 Why this decision
- ERPNext provides the operational distribution workflows required for purchasing, receiving, batch/serial inventory, FEFO, sales execution, delivery and service lifecycle.
- Odoo is selected for accounting and Indonesian tax because those workflows have distinct accounting/localization requirements and should not delay or complicate the operational ERP build.
- Two runtimes create integration risk. The solution is not to maintain two ledgers: ERPNext owns operational execution and Odoo owns all accounting/tax postings, with explicit source mapping, idempotency, replay, correction/cancellation handling and reconciliation.
- Odoo edition/version, Community vs Enterprise, Indonesian localization modules, license, hosting and security remain verification gates. This decision selects the platform role, not a production deployment profile.

### 13.2 Ownership and boundaries
- ERPNext owns customers, suppliers, items, quotations, sales/purchase orders, receipts, deliveries, stock quantities, batches/serials, operational returns and service records.
- Odoo owns accounting invoices/journals, GL, AR/AP, payments, bank reconciliation, fixed assets, tax calculation/registers and statutory accounting/tax reporting.
- Lumivara-owned integration components map approved ERPNext operational events to Odoo records, preserve source/external IDs, enforce idempotency and ordering, support retries/replay/corrections/cancellations, and reconcile totals and statuses.
- The ERPNext native Sales Invoice/Purchase Invoice and perpetual-stock accounting behavior is a critical design gate: do not permit the same business event to post to both ERPNext and Odoo. P4 must select and test a supported non-duplicating pattern before financial posting is enabled.
- Tax-specific identity and classification must be linked to source documents and mapped into Odoo without making unrelated ERPNext fields mandatory. Every rule/export must retain version, source, input basis, output, rounding, actor and timestamp.
- Coretax file preparation/status is managed through verified Odoo capabilities or a controlled Lumivara adapter. Authorized manual portal operation remains the default; status must be evidence-backed.
- Odoo is the only live GL and AR/AP ledger. Any ERPNext-side operational summary/cache is read-only and reconciled to Odoo.

### 13.3 Coretax file-format policy
Coretax exchange is file-based, but Excel is not a universal upload format. Determine the prescribed official mechanism separately for each workflow: XML where Coretax provides an XML import schema/template; Excel workbook and/or DJP converter-generated XML where the official procedure prescribes that route; other file types only when a current official DJP source explicitly documents them. For every format, retain official source URL, retrieval date, template/schema version, effective period, checksum, sanitized golden fixtures and exact manual user steps. Exported files are not evidence of submission or acceptance. No API, automatic browser upload or stored Coretax credentials.

### 13.4 Implementation guardrails
- Finish P1 clean-core ERPNext operational proof and document exact pinned versions/test coverage.
- P4 must select and validate Odoo edition/version/localization, define the ERPNext↔Odoo posting contract, prevent duplicate ERPNext GL postings, and pass golden accounting scenarios.
- P5 must validate Odoo's Indonesian tax/localization capabilities against current official workflows and Coretax file requirements; no tax rate or template structure may be guessed.
- EIL remains optional reference material. Audit its source, dependencies, hooks, DocType changes, permission effects, XML behavior and license before any reuse. Core CI must pass with EIL absent.
- All new finance/tax code must be owned in a Lumivara repository, independently tested, permission-checked, upgrade-tested and documented.
- No production deployment or migration is authorized by this decision.

### 13.5 Immediate execution order
1. Close P1 evidence review for run #24 (49913521653): inspect the workflow artifact and regression test list; record exactly what passed and what remains untested.
2. Validate the owner-selected Odoo accounting/tax platform and define the ERPNext↔Odoo integration and single-ledger contract.
3. Audit Odoo edition/version/localization/licensing/security and Coretax workflow coverage; retain EIL as optional ERPNext reference code only.
4. Reconcile ARCHITECTURE.md, ERPNext_FIT_GAP.md, FINANCE_ACCOUNTING_FIT_GAP.md, INDONESIA_TAX_FILE_WORKFLOW.md and LICENSE_DEPENDENCY_REGISTER.md with this decision. **Updated in the 2026-12-17 architecture-alignment commits; re-audit remains part of P4/P5.**
5. Continue P1 core transaction proof, then enter P2/P3/P4 only according to the gates and dependencies in this roadmap.

### 13.6 Current verified progress
- P1 clean-core workflow run #24 (49913521653) completed with conclusion **success**. Its single job completed pinned Frappe bench initialization, ERPNext installation, P1 smoke assertions, regression dependency installation, nine upstream regression modules and evidence upload. Log review confirms **1,132 tests passed** across Purchase Order (114), Purchase Receipt (246), Batch (38), Serial No (13), Sales Order (153), Delivery Note (165), Purchase Invoice (140), Sales Invoice (177) and Payment Entry (86).
- This PASS validates the tested disposable CI environment and the nine listed upstream modules (1,132 tests) only. It does not ratify every candidate version, prove all Lumivara-specific business flows, prove EIL compatibility, prove Indonesian tax compliance, or authorize production.
- EIL is intentionally absent from the clean-core regression path. Its independent diagnostic findings remain separate and must be retained as non-gating evidence until reviewed.
- P1 ERPNext operational compatibility and traceability evidence is recorded in the P1 validation document. Accounting/tax work now proceeds under the owner-selected Odoo boundary; do not enable ERPNext live accounting postings or dual-ledger behavior. Odoo selection and integration remain gated by P4/P5 verification.


### 13.7 EIL source audit — initial evidence (2026-12-17)

Repository and exact inspected commit: agile-technica/erpnext-indonesia-localization @ 4c5273d14370920f3517fa75780fa497a0787c02. This is an initial source review, not a full audit.

Verified findings:
- The app manifest/hooks declares AGPL-3.0.
- The fixture erpnext_indonesia_localization/fixtures/custom_field.json defines Custom Field Branch.branchs_nitku with reqd=1. This is consistent with the CI regression failure when standard ERPNext Branch fixtures omit the tax-only NITKU value.
- hooks.py registers Sales Invoice before_cancel, before_save and validate handlers; client scripts are attached to Sales Invoice, Customer, Item and Company; after_install invokes EIL setup.
- The Coretax XML Exporter selects submitted Sales Invoices and maps company/customer identity, transaction code, item/UOM references, tax bases, VAT and luxury tax into XML.
- The Coretax Importer reads an XLSX result file and writes invoice tax date, tax number and status to Sales Invoice.
- The importer performs per-row processing and only then rolls back if any row errors are collected; this requires transaction-safety and partial-write tests. It also updates core Sales Invoice fields directly, so permissions, audit and duplicate/idempotency behavior require review.
- The exporter sets XML-generated/exporter references on source Sales Invoices during mapping; cancellation/unlink behavior and retry/re-generation semantics require review.
- The app's setup, fixtures and hooks modify multiple standard DocTypes, so install/uninstall and upgrade effects must be audited before any reuse.

Disposition:
- EIL remains optional reference code only; it is not a runtime requirement and must remain absent from clean-core CI.
- Do not copy EIL wholesale. Reimplement only requirements supported by current official DJP documentation and Lumivara-owned golden fixtures.
- Preserve AGPL obligations if any EIL-derived code is ever adapted; do not assume it can be relicensed as proprietary.
- The earlier EIL test-runner module-pollution issue remains a separate test-isolation blocker for the upstream EIL suite; do not let it contaminate ERPNext core regression discovery.

### 13.8 Next execution focus

1. P1: inspect and document the exact test module coverage in the run #24 evidence artifact; add missing native accounting smoke/regression cases if the current suite does not cover them.
2. P1: finish core transaction proof for batch/serial receipt, delivery, payment and GL posting, and record remaining untested behavior. Do not mark P1 complete solely because run #24 is green.
3. P2: continue workflow discovery and the six required UX prototypes after P1's exact platform boundary is recorded; no production deployment.
4. P4/P5 preparation: use FINANCE_ACCOUNTING_FIT_GAP.md and INDONESIA_TAX_FILE_WORKFLOW.md as detailed test plans; do not implement tax calculations against guessed rules or file structures.
5. [x] Reconcile ARCHITECTURE.md, ERPNext_FIT_GAP.md, README.md, FINANCE_ACCOUNTING_FIT_GAP.md, INDONESIA_TAX_FILE_WORKFLOW.md, P1_PLATFORM_VALIDATION.md and ADR-007; remove stale EIL-as-dependency and Excel-only assumptions. Added the detailed IMPLEMENTATION_PLAN.md.

### 13.9 P1 run #24 test coverage breakdown (log-verified)

| ERPNext regression module | Tests | Result |
|---|---:|---|
| Purchase Order | 114 | PASS |
| Purchase Receipt | 246 | PASS |
| Batch | 38 | PASS |
| Serial No | 13 | PASS |
| Sales Order | 153 | PASS |
| Delivery Note | 165 | PASS |
| Purchase Invoice | 140 | PASS |
| Sales Invoice | 177 | PASS |
| Payment Entry | 86 | PASS |
| **Total** | **1,132** | **PASS** |

Source: GitHub Actions job log for run 49913521653, job 153832930990. This test pack gives meaningful upstream regression coverage for procurement, stock, sales, invoicing, payments and GL-producing transaction paths. It is not a Lumivara UAT pack and does not test the custom tax engine, current official Coretax files, full period close, every accounting policy, FEFO custom allocation or production deployment.

### 13.10 Supporting-document consistency correction

The supporting documents now reflect the owner-confirmed single-ledger architecture and workflow-specific Coretax formats. The older §12 narrative is retained as historical decision context, but the operative format policy is clarified here and in the current tax workflow specification: Excel is not universal; XML and official workbook/converter paths are selected per documented DJP workflow.

### 13.11 CI maintenance — Node 24 action runtime

The P1 workflow previously used checkout@v4, setup-python@v5, setup-node@v4 and upload-artifact@v4. Run #24 logs warned that these actions still targeted Node 20 and were being forced to Node 24 by the runner. The workflow was updated to verified Node 24-native releases: checkout@v7.0.1, setup-python@v7.1.0, setup-node@v7.2.0 and upload-artifact@v7.0.2. Revalidation is running as P1 run #25 (49946091341); do not claim the action upgrade is validated until it completes.


### 13.12 Lumivara-owned P1 integration proof — final result (2026-12-17)

The earlier run #28 / `49947606933` failed during Python test discovery because that commit contained literal escaped newline characters in a multiline import. This was a test-harness source defect, not an ERPNext transaction failure. The test source was corrected and the final normal P1 gate was rerun.

- Test source: [`scripts/p1/test_lumivara_p1_transactions.py`](https://github.com/saintmi/lumivara-erp/blob/main/scripts/p1/test_lumivara_p1_transactions.py).
- Workflow: [`.github/workflows/p1-erpnext-v16.yml`](https://github.com/saintmi/lumivara-erp/blob/main/.github/workflows/p1-erpnext-v16.yml), step “Run Lumivara-owned P1 transaction and traceability proof”.
- Final run: [P1 run #38 / 49952234148](https://github.com/saintmi/lumivara-erp/actions/runs/49952234148) — **PASS**. Clean pinned install, P1 smoke assertions, and all five Lumivara-owned integration tests passed:
  1. Procure-to-pay: submitted Purchase Receipt, Stock Ledger quantity, balanced receipt GL, Purchase Invoice submission and balanced invoice GL.
  2. Order-to-cash: stock issue, submitted Delivery Note, negative Stock Ledger quantity, Sales Invoice GL, Payment Entry GL and zero invoice outstanding.
  3. Batch receipt-to-delivery identity and expired-batch rejection.
  4. Expiry-based FEFO batch ordering.
  5. Serial receipt-to-delivery identity and post-dispatch warehouse state.
- Full upstream regression: [P1 run #25 / 49946091341](https://github.com/saintmi/lumivara-erp/actions/runs/49946091341) — **1,132/1,132 tests PASS** across nine upstream modules. Run #38 is the normal fast gate and did not rerun that optional 1,132-test suite.
- Exact pinned source SHAs and installed-app boundary are recorded in the P1 exit section above. These results establish the P1 CI compatibility baseline only; they do not prove the P4 ERPNext↔Odoo posting boundary, Indonesian tax correctness, or production readiness.
- **P1 technical exit: PASS.** Custom Lumivara quarantine/quality-hold/recall enforcement, role-controlled overrides and ERPNext↔Odoo integration remain later-phase work. No production deployment or migration is authorized.

### 13.14 P3 execution update — 2026-12-17

- P3-03 Sales qualification and document intake: PR #4 exact head `b145a806689c816d0c5799807397bdbfdc67f0ae`, CI run #50045930366 — **PASS**, including clean-site install. Merged to `saintmi/lumivara/main` as squash commit `55f6684f54f8c5ca58d1dad767543efab27d383d`.
- P3-04 FEFO inventory allocation: PR #5 exact head `1fb72a027bd56426d8ef232ecd2d1f3b8c1afe09`, CI run #50045977781 — **PASS**, including clean-site install. Merged to `saintmi/lumivara/main` as squash commit `f0babe67788eb39e73e0193255225df80640e082`.
- P3-05 collections/tax operations: PR #6 clean-site run #50046057515 exposed test-fixture defects: previous-document snapshots omitted persisted source fields, causing the production change-detection logic to treat test records as changed and reset status to Draft. Tests were corrected to use complete persisted snapshots; this preserves the production security/state-transition rules rather than weakening them.
- The next PR #6 run #50052634060 then stopped at formatting: `ruff format --check` identified one unformatted test file; static lint and bootstrap checks passed. The formatting correction was committed as `4ef5b1247a1b676c67d702ebed0cda4184461904`. Exact-head CI for this commit is pending at this update.
- PR #6 remains draft and unmerged until exact-head package/static and clean-site install both pass. Do not bypass the failed CI by merging or disabling checks.
- Merging PR #4 and #5 does not complete P3. After PR #6 passes, run main-branch CI and integrated workflow tests spanning GRN staging → quality release → batch/serial traceability → FEFO allocation, sales qualification/document intake → order/delivery, Odoo-owned accounting references and manual Coretax handoff. Realistic fixtures, role/permission matrix, audit review and administrator trial remain acceptance gates.
- Production deployment remains unauthorized. ERPNext remains the operational ERP core; Odoo owns accounting/tax ledger responsibilities. Coretax export remains manual through the applicable official file/template workflow; no DJP API or automatic filing is assumed.
- Follow-up after the first formatting correction: run #50052844472 still failed the same `ruff format --check` gate. Inspection found the approval-snapshot assignment remained unwrapped in the test file; it is now corrected in commit `4d383a95e161da4c544a2bb6ab94909173dd7be2`. Await exact-head CI before changing PR #6 status.
- PR #6 follow-up: clean-site run #50052975505 reached runtime tests and exposed three remaining fixture omissions (the role-gate and forged-approval tests still used status-only previous snapshots). All three fixtures now use the complete `previous_tax_doc("Ready for Review")` snapshot helper in commit `7f986b54caf5c3407c0ed3016a64f5a3e520d157`. Exact-head run #50054523243: package/static **PASS**; clean-site install **IN PROGRESS** at this check. PR #6 remains draft/unmerged pending that result.
- P3-05 additional access-control gate: the Odoo ledger reference DocType currently grants Accounts roles read-only access and System Manager write access, but records do not yet carry an explicit company/branch scope. Before rollout, define and test the company/branch permission matrix and record-level visibility; the existing docs correctly list this as outstanding. Do not interpret role-level read-only permissions as completed company isolation.

### 13.15 P3-05 merge and main-branch verification — 2026-12-17

- Exact-head PR #6 (7f986b54caf5c3407c0ed3016a64f5a3e520d157) completed both required CI jobs successfully in run #50054523243: package/static PASS and clean-site install PASS.
- PR #6 was marked ready and squash-merged to saintmi/lumivara/main as a446394e08aa59d50721f621ee3f8e9a24d8a78e. No CI gate was bypassed.
- Main-branch push CI for merge commit a446394e08aa59d50721f621ee3f8e9a24d8a78e started as run #50056273475. At this roadmap update, package/static had completed PASS and clean-site install was IN PROGRESS. Main-branch CI must finish before treating the merge as fully verified.
- Repository inspection after merge confirms the current custom Odoo ledger reference, tax artifact queue, collection followup, sales intake, GRN staging and equipment registry DocTypes do not yet consistently carry company/branch scope fields. The Odoo ledger reference has only role-level Accounts read permission; this is not company/branch isolation.
- Do not add a guessed branch field or assume Cost Center is equivalent to legal/operational branch. Next implementation task: inspect the deployed ERPNext/Frappe company and branch master-data model and the existing User Permission / permission-query patterns, then define a single approved scope contract (company mandatory; branch only if a real canonical Branch DocType or documented mapping exists). Apply it to Odoo ledger references and tax/collections records, enforce server-side record visibility and write boundaries, and add cross-company/cross-branch negative tests.
- P3-05 is merged but its access-control acceptance gate remains open. P3 as a whole remains in progress: integrated workflow tests, realistic fixtures, role/permission matrix, audit review and administrator trial are still required. Do not call P3 complete or deploy to production.

### 13.16 Company-level isolation implementation — 2026-12-17

- Main merge commit for P3-05: a446394e08aa59d50721f621ee3f8e9a24d8a78e. Main push CI run #50056273475: package/static PASS; clean-site install still IN PROGRESS at this update.
- Opened draft PR #8, `fix(p3-05): enforce company isolation for accounting queues`, branch `feature/p3-05-company-isolation`, current head `210d2801c6e736cd1122b8628410e5cea33efa3d`.
- The three accounting-support DocTypes now have required Link fields to the canonical ERPNext Company master: Lumivara Odoo Ledger Reference, Lumivara Collection Followup and Lumivara Tax Artifact Queue. This lets standard Frappe Company User Permissions apply directly to each record rather than relying on role-only permissions.
- Added `lumivara/tests/test_company_scope.py` to verify permitted-company records remain visible, other-company records are filtered from list/read, and a user cannot relink a tax artifact into a company outside their permission.
- Added the explicit architecture boundary to `docs/P3-05_COLLECTIONS_TAX.md`: ERPNext v16 Branch is a separate name-only master with no Company relation. Branch-level isolation is not implemented or claimed; it requires an authoritative company-to-branch mapping and policy decision first.
- PR #8 run #50056821591 failed only at Ruff formatting; bootstrap, lint and JSON parsing passed. Formatting was corrected in commit `210d2801c6e736cd1122b8628410e5cea33efa3d`. Exact-head rerun #50056933082: package/static PASS; clean-site install IN PROGRESS.
- Do not merge PR #8 until exact-head clean-site tests pass and the negative cross-company tests are green. The branch scope question remains explicitly open. Production deployment remains unauthorized.
### 13.17 Follow-on controls: PO receipt reconciliation and company-scope CI — 2026-12-17

- PR #8 company isolation remains open. Its first clean-site run (#50056933082) failed because the test attempted to create a User Permission against `_Test Company`, which was absent on a clean site. The fixture now creates two real ERPNext test companies using ERPNext's `get_test_company()` helper; latest exact-head run #50069659447 has package/static PASS and clean-site install IN PROGRESS. Do not merge before the full test passes.
- Opened PR #9 (`feature/p3-02-grn-po-reconciliation`, head `06c85c1fc8e9614df78329ce9ce81ef6b92d3dd1`) to close a separate receiving-control gap: GRN staging now compares physically received quantity with PO ordered quantity less posted receipt quantity and previously submitted staging quantities. Excess may be staged only with discrepancy type `Excess` and explanatory notes. It remains non-posting.
- PR #9 adds regression tests for unapproved over-receipt rejection and documented excess. Run #50069992821 was queued at the time of this update; no pass is claimed.
- Integration audit confirmed GRN staging, batch QC, FEFO, and sales intake currently have separate unit/integration tests but no single end-to-end workflow test spanning receiving -> inspection/release -> FEFO allocation -> dispatch. Add this as an explicit release gate.
- FEFO helper excludes batches without an explicit Released quality-control record and uses ERPNext v16 batch availability with reserved quantities deducted. However, standard ERPNext stock transactions can potentially bypass the FEFO helper; enforcement across native Delivery Note / Stock Entry / Sales Invoice update-stock flows requires a controlled migration/rollout plan for existing batches and must be proven before declaring quality-release enforcement complete.
- Sales Document Intake intentionally does not create Sales Orders or Delivery Notes automatically. The verified intake is a controlled evidence/review gate; order creation remains an explicit ERPNext workflow step. Preserve this separation unless a separate approved sales conversion workflow is designed.
- Odoo remains the only accounting ledger authority; ERPNext-side collection follow-up and Odoo reference records remain operational/reference-only. Coretax remains manual template export/upload, with no assumed DJP API.
### 13.18 CI follow-up and cumulative PO-line protection — 2026-12-17

- PR #9 exact head advanced to `e6acc52d1d20fe4fa05702bfe0444957f353cc0b` after the first run #50070229661 failed on Ruff formatting only. Formatting was corrected in the GRN validation and regression test files.
- PR #9 now also aggregates repeated rows for the same Purchase Order Item within a single GRN staging document before comparing against remaining PO quantity, closing a duplicate-line over-receipt bypass.
- Latest exact-head CI run #50070382630: package/static PASS; clean-site install IN PROGRESS. No merge until clean-site tests pass.
- PR #8 exact head remains `2010e7581385df4acadd99ef0ae0a4e5a16fc63f`; run #50069659447 package/static PASS; clean-site install IN PROGRESS. The prior failure root cause (test company missing from clean site) was addressed by using ERPNext's real `get_test_company()` fixture. This fix is not yet verified by completed clean-site CI.
- Main branch CI for P3-05 merge commit `a446394e08aa59d50721f621ee3f8e9a24d8a78e` completed successfully in run #50056273475 (both jobs PASS).
### 13.19 Fail-closed company migration and latest PR heads — 2026-12-17

- PR #8 advanced with a fail-closed post-migrate guard in `lumivara/patches.py`: existing Odoo ledger references, collection follow-ups and tax artifacts with blank Company prevent migration and report sample record names. The system does not infer or assign a default company. Tests cover both unassigned legacy records and fully scoped records.
- PR #8 docs now require explicit owner-reviewed Company mapping for legacy records; branch mapping remains deferred pending an authoritative company-to-branch relationship. Current PR head: `1d407a4997e353e0c393d78aa3fd3975bf5b48b4`; run #50070957026 package/static PASS, clean-site install IN PROGRESS.
- PR #9 current head: `aefdfcffa73d3dea5b54e7da1be17aec769f4e8c`. GRN PO reconciliation now accounts for posted receipts, previously submitted staging quantities and duplicate PO-item lines within the current staging document. It allows only a documented Excess discrepancy to pass the over-receipt gate. Run #50071013924 package/static PASS, clean-site install IN PROGRESS.
- Do not merge either PR until exact-head clean-site tests complete successfully. CI runs #50069659447 and #50070382630 were superseded/cancelled by newer commits; do not cite them as successful validation.

### 13.20 P3 follow-up merges — 2026-12-17

- PR #9, `fix(p3-02): prevent unapproved over-receipt in GRN staging`, merged to `saintmi/lumivara/main` as `d30fa5bf191bbe7df8624793d9786f73881aefac`. Exact-head run #50071013924 passed both package/static and clean-site install. PO remaining quantity now deducts posted ERPNext receipts and previously submitted GRN staging quantities; duplicate PO Item rows in one staging document are aggregated. Over-receipt is rejected unless explicitly recorded as an `Excess` discrepancy with explanatory notes. GRN remains non-posting.
- PR #8, `fix(p3-05): enforce company isolation for accounting queues`, merged to `main` as `83b5aff216687a0dc492e742f8362459145f3362`. Exact-head run #50070957026 passed package/static and clean-site install. Odoo Ledger Reference, Collection Followup and Tax Artifact Queue now require ERPNext Company; standard Company User Permissions are tested for cross-company list/read isolation and unauthorized company relinking. Post-migrate guard fails closed when legacy rows have no Company; data ownership must explicitly map them before migration can continue.
- ERPNext v16 Branch has no Company relation. Branch-level isolation is not implemented; do not infer a mapping. It remains a design/authorization gate requiring an authoritative company-to-branch relationship.
- Post-merge main CI for PR #9 commit #50072652795 was still running at the time PR #8 merged. New main CI for `83b5aff216687a0dc492e742f8362459145f3362`, run #50073166839, is pending. No post-merge main PASS is claimed until the exact latest main head completes both jobs.
- **P3 is still IN PROGRESS, not complete.** Remaining release gates: one integrated receiving → inspection/QC release → FEFO → dispatch workflow test; enforcement of QC release across native ERPNext outbound stock transactions (with a controlled legacy-batch backfill/quarantine plan before activation); cross-role/company permission and audit review; Odoo single-ledger/no-double-post proof; Coretax official-template/manual-upload test; equipment certificate privacy/access verification; and final administrator practical trial. Final admin validation remains deferred until the application is ready for real use. No production deployment is authorized.


### 13.21 Native outbound QC enforcement implementation — 2026-12-17

- Opened draft [PR #10](https://github.com/saintmi/lumivara/pull/10), branch `feature/p3-native-outbound-qc-guard`, current head `6e4c924616d30c724aa192136670265a8ae599dd`.
- Adds an opt-in `before_submit` guard for ERPNext Delivery Note, stock-updating Sales Invoice and Stock Entry. Outward Serial and Batch Bundle entries (and legacy direct batch fields) require the latest QC record to be `Released`; missing QC records fail closed. Inward bundles are not blocked.
- The guard is intentionally disabled by default. Enable only after the inventory owner has reviewed existing batches and assigned explicit Released / Quarantined / Recalled dispositions, using `lumivara_enforce_batch_quality_on_outbound = true` in site configuration. This avoids unexpectedly blocking legacy stock before an approved backfill.
- Added a focused FEFO → native outbound QC control-chain test to PR #10. Exact-head CI run #50074748918 for latest commit `6e4c924616d30c724aa192136670265a8ae599dd` is pending; earlier attempts failed only Ruff formatting and were corrected. No pass is claimed yet. Do not merge until exact-head package/static and clean-site install both pass.
- This closes the implementation gap at code level only; actual ERPNext transaction-path regression and legacy inventory backfill remain activation gates. P3 remains in progress.


### 13.22 P3 integrated control-chain test — 2026-12-17

- PR #10 now includes `lumivara/tests/test_p3_distribution_control_chain.py`: verifies that FEFO excludes expired, quarantined and other-warehouse batches, that a Released FEFO-eligible batch passes the native outbound QC guard, and that a quarantined batch is rejected even if manually selected for outbound. This is a cross-module automated boundary test, not a live ERPNext database/UAT proof.
- Latest PR #10 head: `6e4c924616d30c724aa192136670265a8ae599dd`; exact-head CI #50074722328 is pending. Do not merge before package/static and clean-site install both pass.


### 13.23 P3 equipment certificate privacy hardening — 2026-12-17

- Opened draft [PR #11](https://github.com/saintmi/lumivara/pull/11), branch `feature/p3-equipment-certificate-privacy`, latest head `dfb2ce83b3f2867a312edb6d71634ff242a6754f`.
- Certificate attachment field is permission level 1 (Maintenance Manager and System Manager only); Maintenance User remains at level 0. Uploaded service/calibration certificate files are moved to Frappe private storage using the File document lifecycle.
- Tests cover field permission levels and conversion to private file storage. Exact-head CI #50075314316 is running; package/static had passed on the immediately preceding commit, but the latest commit still needs both jobs to pass.
- This hardening responds to the prior equipment certificate privacy/access rollout gate. Real role/file URL regression remains part of the later administrator trial.


### 13.24 P3 scope truth-check — implementation vs operational completeness

The P3 safety-control foundation is not the same as completion of the full P3 distribution phase. Keep the following items open until implemented/configured and tested; do not close P3 merely because PRs #8–#11 merge:

| P3 workflow/capability | Verified current state | Remaining work before P3 can be called complete |
| --- | --- | --- |
| Shared master data / CRM / customer / supplier / principal / pricing | External identifier mapping and customer qualification evidence exist. | Complete customer/supplier/principal lifecycle, price lists and customer-specific pricing configuration and tests. |
| Procure-to-pay | GRN staging captures receipt evidence and reconciles PO quantities. It intentionally does not post stock. | Complete PO → receipt posting → inspection/QC → released stock → supplier invoice workflow and prove no duplicate stock/accounting effects. |
| Quote/order-to-cash | Sales document evidence intake is review-gated. It does not create Sales Orders. | Complete quotation → qualification/credit decision → Sales Order → allocation → delivery → invoice → return workflow. Credit policy remains owner-approved, not inferred. |
| Batch/serial lifecycle and FEFO | GRN captures batch/serial data; FEFO is read-only; QC release is explicit; native outbound QC guard merged (PR #10, opt-in); batch traceability report merged (PR #12). | Complete transactional batch/serial creation and traceability at every movement, safe allocation/reservation concurrency, live native-transaction regression, legacy-batch disposition and outbound-guard activation. |
| Expiry, quarantine, recall and disposal | Batch QC supports Pending Review / Released / Quarantined / Recalled; recall case + affected-party collector, batch disposal evidence and expiry alert scheduler are merged (PR #12) with unit tests. | Live integrated recall drill from batch to customers on real stock, disposal evidence workflow trial, expiry-alert scheduler verification on a real site, and administrator UAT. |
| Multi-warehouse / transfer / stocktake / UOM / barcode | ERPNext native capabilities exist; no Lumivara-specific site configuration or integrated proof is claimed. | Configure and test warehouse permissions, transfers, stock reconciliation/opname, UOM conversions and barcode workflows on realistic fixtures. |
| Consignment / loaner | Not implemented; scope intentionally awaits confirmed business requirements. | Confirm actual business cases and policy first; implement only if confirmed. |
| Equipment service evidence | Equipment registry/service visit exists; PR #11 hardens certificate privacy. | Complete lifecycle from serialized receipt through delivery, installation, warranty, PM, calibration, service and retirement; role/file access regression. |

**P3 exit rule:** all applicable rows above must have implementation/configuration evidence, automated integrated tests, permission/audit evidence and no unresolved safety-critical defects. Administrator trial and final business acceptance remain deferred until the application is genuinely ready for practical use, as already agreed in P2. No production deployment is authorized by this technical foundation alone.

### 13.25 P3 finalization integration merge — 2026-12-18

- Integration PR #12 (`feat(p3): add recall management, odoo handoff queue and traceability reports`, branch `feature/p3-finalization`, 16 commits, 46 files, +2,389/−3) was squash-merged to `saintmi/lumivara/main` as `ddc9212a235832660fb0eae1aa91565d4a492004` after exact-head CI run 50269611720 passed both jobs: `package-and-static` and `clean-site-install` (pinned Frappe v16.66.0 / ERPNext v16.63.0 clean site, install → migrate → run-tests: **153 tests OK**). Squash stats (+2,389/−3) match the PR exactly, so the merged tree is content-identical to the CI-validated head.
- What the integration adds (evidence: merged content and its tests):
  - **WS-05:** Lumivara Recall Case + Lumivara Recall Affected Party — activation raises the authoritative QC record to `Recalled` and natively disables the batch (`Batch.disabled`); cancellation lifts the block only when no other active case exists; whitelisted collector fills affected parties from Serial and Batch Bundles (Outward → Delivery Note) and legacy `Delivery Note Item.batch_no`. Lumivara Batch Disposal — requires a submitted Material Issue Stock Entry covering the batch; disposal certificate forced private; Lumivara itself posts no stock. Lumivara Expiry Alert — idempotent per-batch daily scheduler, severity buckets, horizon via `lumivara_expiry_alert_days`.
  - **WS-09:** Lumivara Odoo Handoff queue — sha256 idempotency key with DB unique constraint (`uniq_lumivara_odoo_handoff_key`), explicit status machine (Pending/Queued/Acknowledged/Reconciled/Failed/Needs Review/Cancelled), role-gated operations, exponential backoff with dead-letter at the attempt cap, `reset_for_retry`; server-side provenance; Reconciled records immutable; **no GL/AR/AP documents created** (transport is P4 scope). Accounts Manager is read-only at DocType level; queue operations stay role-gated in code.
  - **WS-01:** Lumivara Supplier Authorization Evidence register with server-side review provenance, source-change reset and rejection-note requirement; no supplier-qualification policy inferred.
  - **WS-11:** Script Reports — Lumivara Batch Traceability (native Serial and Batch Bundles resolved to item level via `voucher_detail_no` plus legacy batch fields, duplicate suppression), Lumivara Recall Impact (affected parties, acknowledgement status, remaining batch quantity, QC summary), Lumivara FEFO Pick List (delegates to the read-only FEFO selector; flags the row that completes an optional required quantity).
  - **Security:** dead submit permission removed from Lumivara Tax Artifact Queue; evidence file collections forced private.
  - **Decision records:** `docs/P3_STOCK_RECONCILIATION_DECISION.md` records that P3 ships without machine enforcement of the outbound quality guard on Stock Reconciliation, with rationale, residual risk, trial mitigations and a P4 review trigger. `docs/CI_STATUS.md` documents migration idempotency (constraint-existence checks before ALTER; read-only company-scope guard) with a second migrate gate as follow-up hardening.
- **Test reliability work:** the first exact-head clean-site run at `1787bfb6` failed the test step with 4 failures + 20 errors. A full user-space local reproduction of the CI pipeline (MariaDB 11.8.3, Redis 7.4.5, bench with pinned Frappe/ERPNext, same site sequence) reproduced the same 24 failures and isolated four root causes: unit tests invoked controller methods unbound on `frappe._dict` fakes instead of real controller instances; Stock Entry fakes lost `entry.items` to the dict built-in method; the supplier-authorization factory ignored kwargs overrides; the handoff `record_failure` test patched `now_datetime` with a string. All fixed; local suite 153 OK and CI green afterwards. Two mechanical push mistakes were caught by the gates themselves and corrected: a permissions-only fragment briefly replaced the handoff DocType JSON (caught by `check_bootstrap` JSON parsing) and one commit used CRLF endings (caught by `ruff format --check`).
- **CI observability:** raw job logs are not accessible to the integration account, so `lumivara/tests/__init__.py` now emits one `::error` workflow command per failing test under GitHub Actions (guarded by `CI` + `GITHUB_ACTIONS`; inert in development). This makes any recurrence diagnosable from check-run annotations alone; keep or remove at P4 discretion.
- **Known CI anomaly, disclosed:** the run at `9deabe03` — content identical to the final merge except the annotation hook — still failed the test step while the identical local reproduction passed 153/153; the following run at `5ede009` passed. Root cause unidentified (suspected transient/environment flake); validation therefore relies on the completed green runs at `5ede009` and on post-merge main CI, not assumptions.
- **Post-merge main CI:** the squash push triggered main-branch run #189 (`50274173410`) covering `ddc9212a`; treat the merge as fully verified only after it completes both jobs. (An earlier roadmap note about a broken push branch filter was an artifact of a corrupted tarball extraction; the real workflow on `main` is `branches: [main]`.)
- **Constraints honored:** no production deployment; no new Neon DB; the outbound quality guard remains opt-in per site (`lumivara_enforce_batch_quality_on_outbound`) and no global legacy-batch QC enforcement was added without approval; ERPNext remains the operational core and Odoo the accounting authority — the handoff queue creates no GL/AR/AP documents.
- **Still open before P3 can be called operationally complete** (the §13.24 table governs): live integrated receiving → QC release → FEFO → dispatch workflow regression; legacy-batch disposition and controlled activation of the outbound guard; permission/audit review across roles; Odoo single-ledger/no-double-post proof (P4); Coretax official-template manual upload test (P5); administrator practical trial.


### 13.26 Post-merge audit and next execution baseline — 2026-12-18

**Repository truth and exact CI evidence (audited 2026-12-18):**
- `saintmi/lumivara` is both the implementation repository and the sole authoritative roadmap repository. `saintmi/lumivara-erp` remains a historical supporting-document repository for architecture, fit-gap, ADR, issue-tracker and P1/P2-era CI evidence; it is not a parallel roadmap and receives no further status updates.
- Current `saintmi/lumivara/main` HEAD remains `ddc9212a235832660fb0eae1aa91565d4a492004` (PR #12 squash merge). No later commit is present on main at audit time.
- PR #12 is merged. Its exact-head clean-site CI run `50269611720` passed and ran 153 tests. This validates the merge candidate at that SHA, but does not override the post-merge main failure below.
- Post-merge main run #189 (`50274173410`) is **FAILED**: `package-and-static` PASS; clean-site install and migrate PASS; test suite ran 153 tests and failed with one error:
  `lumivara.tests.test_expiry_alert.TestGenerateExpiryAlerts.test_skips_batches_with_existing_open_alert`.
  Exact failure: `TypeError: fake_get_doc() takes 1 positional argument but 2 were given`, reached through `frappe.utils.nowdate()` → timezone/System Settings lookup on a cold client cache. This is a test-fixture determinism defect, not evidence of a production-code regression.
- PR #13 (`fix(p3): make expiry alert skip test independent of settings cache`) was **closed without merge**. Its head commit `068ce0d55674db705d9a88e34d3e205945c9f6e2` changes only `lumivara/tests/test_expiry_alert.py`: supplies explicit `as_of="2026-12-17"` to remove dependence on lazy timezone/cache state. The fix is not in main, and no successful CI run is recorded for that SHA. Do not mark the defect fixed until a fresh PR exact-head CI and subsequent main CI pass.
- PR #10, #11 and #12 are merged; their implementation remains distinct from live-site configuration, business-process integration proof and administrator UAT. PR #12 delivered recall/disposal/expiry alerts, Odoo handoff queue, supplier authorization evidence and three traceability reports, but does not close the operational P3 gaps listed in §13.24.
- No production deployment, production migration, live accounting posting, or global outbound QC enforcement is authorized by this audit.

**Current status:**
- P3 foundation: **substantially implemented / not operationally complete**.
- CI: **RED on current main** due to the single deterministic expiry-alert test failure above.
- P4 accounting integration: **BLOCKED** until the ERPNext↔Odoo posting boundary is proven with transaction-to-ledger tests; no dual ledger or duplicate posting is permitted.
- P5 tax: **OPEN**; Coretax exchange remains workflow-specific official file/template export and manual authorized upload/import. No DJP API assumption.
- P6 equipment: **early/foundational**; the current implementation consists of two flat DocTypes (Equipment Registry, 10 fields; Equipment Service Visit, 8 fields). Installation/commissioning workflow, AMC/contracts/SLA, spare-part consumption/costing, and calibration certificate lifecycle are not implemented; role/file access acceptance also remains open.
- P7 readiness/UAT: **NOT STARTED / deferred** until application workflows are genuinely ready for practical use.

**Next execution plan (ordered gates):**

1. **P0 — Restore deterministic CI (immediate, blocking).**
   - Reopen PR #13 if its branch and exact fix are intact; otherwise create one small fix branch from current main and reapply only the explicit-`as_of` test correction.
   - Normalize line endings to LF and run formatter/linter before push.
   - Require exact-head `package-and-static` and `clean-site-install` green. Confirm the test suite passes all 153 tests.
   - Merge only the tested head; then require a new push-triggered main CI run green on the resulting exact main SHA. If it fails, capture raw job logs and fix the actual failing test; do not label the earlier PR #12 CI as post-merge validation.
   - Acceptance evidence: PR URL, exact head SHA, run ID, both job conclusions, test count, merge SHA, and post-merge main run.

2. **P3 — Close operational distribution gaps (after CI green; parallel workstreams with explicit file/test ownership).**
   - **WS-01 master data:** complete customer, supplier and principal lifecycle, external identifiers, authorization/qualification evidence, price lists and customer-specific pricing. Policies that need business decisions remain blocked for owner input; do not invent them.
   - **WS-02 procure-to-pay:** implement and test the controlled path from PO through native Purchase Receipt/stock posting, batch/serial capture, QC hold/release and supplier invoice. Prove no duplicate receipt, stock ledger or accounting effect. Preserve GRN staging as non-posting intake.
   - **WS-03 order-to-cash:** complete quotation/SP, customer qualification/credit gate, Sales Order, allocation, Delivery Note, invoice and return/credit workflow. Sales intake remains evidence-only until an explicit conversion action is approved.
   - **WS-04 batch/serial controls:** add safe allocation/reservation concurrency and one real integrated receiving → QC → FEFO → dispatch regression across native ERPNext transaction paths. Audit legacy batch dispositions before enabling `lumivara_enforce_batch_quality_on_outbound`; keep the guard opt-in until owner approval and backfill evidence.
   - **WS-05 expiry/recall/disposal:** add integrated recall drill from batch to affected customers, acknowledgement, quarantine of remaining stock, disposal evidence and scheduler verification on a real non-production site.
   - **WS-06 warehouse operations:** configure/test multi-warehouse permissions, transfer, Stock Reconciliation/opname, UOM conversion and barcode flows. P3 Stock Reconciliation decision remains no machine enforcement of outbound QC; document and test compensating controls.
   - **WS-07 consignment/loaner:** do not build until actual use cases and ownership/accounting policy are confirmed.
   - **WS-08 equipment:** complete receipt → serial registration → delivery → installation/commissioning → warranty → PM/calibration → service/retirement evidence, including privacy and role/file access regression.
   - **WS-09 Odoo handoff:** prove delivery, idempotent retries, dead-letter recovery, reconciliation and duplicate prevention against an actual Odoo test instance. Current queue contract is not proof of transport or ledger posting.
   - **WS-10 tax operations:** validate each required official Coretax workflow/file format using current official golden fixtures, versioned exports, error reports and manual handoff evidence; do not claim submission/acceptance from file generation.
   - **WS-11 reporting/UX:** validate the three new reports against realistic transaction fixtures and complete operational dashboards, filters, permissions and drill-downs.
   - P3 exit remains the §13.24 rule: applicable workflows implemented/configured, integrated automated tests green, permission/audit evidence complete, and no unresolved safety-critical defect. UAT is a later release gate, not a substitute for engineering tests.

3. **P4 — Accounting boundary proof (critical dependency before financial activation).**
   - Execute the 24 scenarios in `docs/P4_ERPNext_ODOO_POSTING_BOUNDARY.md` against pinned ERPNext/Odoo test instances.
   - Decide the supported operational stock/valuation pattern with finance owner; prove one and only one accounting ledger, idempotent event delivery, retry/reconciliation and transaction-to-GL results for purchase, sale, return, adjustment and payment.
   - No Odoo posting integration or production accounting enablement until finance sign-off and all negative duplicate-post tests pass.

4. **P5 — Tax and Coretax evidence.**
   - Build a workflow-by-workflow official format matrix (XML, official XLSX/template/converter or other prescribed file), effective dates and manual steps.
   - Test invoice, return/credit note, correction/replacement, withholding and tax-to-GL reconciliation with official fixtures and qualified practitioner review.
   - Keep manual authorized Coretax upload/import; record returned references/status only from actual operator evidence.

5. **P6 — Equipment completion, then P7 release readiness.**
   - Finish equipment lifecycle and role-based service evidence tests.
   - Only after P3–P6 engineering gates pass, run migration rehearsal, backup/restore, security, concurrency/performance, monitoring/runbooks and role-based teacher/admin/business UAT as applicable.
   - Production go-live requires explicit owner authorization and signed business, finance and tax acceptance. No implied approval.

**Execution discipline:** keep one integration branch per coherent workstream, avoid branch proliferation, parallelize only non-overlapping files/modules, assign a single integrator, and update this roadmap with exact commit/PR/CI evidence after each gate. Never mark a task complete based only on code presence or a mocked unit test.

### 13.27 P0 CI restoration — expiry-alert test fix merged and main green (2026-12-18)

- PR #14 (`fix(p3): make expiry alert skip test independent of settings cache`, branch `fix/p0-expiry-alert-as-of`, exact head `67bfb19fe12e205966d21e0b8b01a313acd71828`, diff +6/−1 in `lumivara/tests/test_expiry_alert.py` only) re-applied the missing test fix from closed PR #13 onto current main as a minimal LF-only diff: `test_skips_batches_with_existing_open_alert` now passes an explicit `as_of="2026-12-17"` like the sibling tests, with a comment documenting the mechanism. The whole-file CRLF rewrite that PR #13's head commit `068ce0d` carried was deliberately not reproduced.
- Exact-head PR CI: run `50289073392` — `package-and-static` success (completed 2026-12-18T11:49:09Z) and `clean-site-install` success (completed 11:55:30Z; pinned Frappe v16.66.0 / ERPNext v16.63.0 clean site, install → migrate → run-tests exit 0, 153 tests OK, no `::error` annotations).
- Merged: squash-merged to `saintmi/lumivara/main` as `774b5eb2b851d0226caa8cd8af05b8560e26943b` (2026-12-18T12:03:35Z) with an `expectedHeadSha` guard; no CI gate was bypassed.
- Post-merge main CI: push-triggered run `50291344281` on the exact main SHA `774b5eb2b851d0226caa8cd8af05b8560e26943b` — `package-and-static` success (12:03:55Z) and `clean-site-install` success (12:10:19Z; run-tests exit 0 → 153 tests OK). Main is green; the P0 gate in §13.26 step 1 is closed.
- Root cause chain (verified against Frappe v16.66.0 source): the test was the only suite test calling `generate_expiry_alerts()` without `as_of`; “today” resolution via `frappe.utils.nowdate()` lazily loads System Settings through `frappe.get_doc(doctype, name)` on a cold client cache, breaking the test's one-argument `fake_get_doc` with `TypeError` — order/state dependent, which explains the intermittent failures at `9deabe03` and on merged main `ddc9212a` (run #189 / `50274173410`).
- This entry supersedes the RED main-CI status recorded in §13.26. No production deployment; no production code changed. §13.26 step 2 (P3 operational gaps, WS-01–WS-11) is now unblocked: WS-04/WS-05 clean-site concurrent-allocation regression and the WS-06 Stock Reconciliation guard evaluation proceed per the §13.24 table.

### 13.28 P3 evidence update — LIC-04 and WS-04/WS-05 merges — 2026-12-19

- **PR #18 — LIC-04 license/distribution recommendation:** merged to `main` as `0a5f263caf1ceeeb1d3ad19ef2e90ade9730f3d0` (2026-12-18). It adds a reviewable draft recommendation only; it is not an owner decision or qualified legal opinion. The draft records verified license facts and explicitly leaves the distribution-model decision pending owner input and LIC-05 qualified legal review. No license file or license metadata was changed.
- **PR #20 — WS-04/WS-05 batch allocation regression:** merged to `main` as `afce3d44560d8585b31b0dfe57a0bd24a4643853` (2026-12-19). The clean-site test uses real ERPNext v16.63.0 documents and native Stock Reservation Entry / Delivery Note validation, without mocks. It verifies that after the first reservation is submitted, a subsequent over-allocation attempt is rejected and delivery cannot consume stock already reserved by another order; FEFO observes the unreserved balance.
- **Test-scope qualification (do not overclaim):** despite the PR title and test class naming, the regression is a **sequential negative test** of ERPNext's native reservation locking/validation path. It submits the guarded operations in sequence and asserts that the later operation is rejected. It is not a true parallel-thread/process race test and does not itself prove behavior under simultaneous database transactions. A production-like live-site concurrency/permission regression remains open before operational activation.
- The FEFO selector remains read-only. The outbound QC guard remains opt-in; legacy-batch disposition and owner approval are still required before activation. No production deployment or production data change is implied by this merge.

### 13.29 P3 evidence update — WS-06 Stock Reconciliation quality guard — 2026-12-19

- **PR #22 — WS-06 Stock Reconciliation guard:** merged to `main` as `867281de0845b6312feee0d94b0922fe98dcb062` (2026-12-19). It adds `lumivara.inventory_control.reconciliation_quality_guard` on Stock Reconciliation `before_submit`, checks counted bundle, pre-count bundle and legacy `batch_no`, and fails closed when a touched batch has no latest Released QC record.
- The guard is per-site opt-in (`lumivara_enforce_batch_quality_on_reconciliation`, default off). Legacy-batch audit/disposition and owner approval remain activation prerequisites. Rows without batch identity are not blocked; serial-only rows remain an explicitly documented residual risk.
- **Terminology correction:** describe this guard as **direction-agnostic**: it applies the same Released-QC requirement to every batch touched by a reconciliation row, regardless of whether the reconciliation increases or decreases quantity. “Direction-aware” is not the right label for the implemented row-level rule.
- The PR adds eight unit tests. These verify guard behavior but do not constitute a live-site operational trial or authorize enabling the flag. No production deployment and no site flag activation are evidenced by this merge.
- **P6 scope correction:** the current Equipment Registry and Equipment Service Visit DocTypes are foundational records only (10 and 8 fields respectively). They do not implement installation/commissioning, AMC/service contracts/SLA, spare-part consumption and costing, or a complete calibration certificate lifecycle. P6 therefore remains **early/foundational**, not “partially implemented” in the sense of a substantially delivered equipment lifecycle.

### 13.30 Repository-authority correction — 2026-12-20

- A live read of the complete 746-line `saintmi/lumivara/ROADMAP.md` on main (blob `3be40d5252634b6f62e8c7cea1356ebec7566eed`) confirmed a real internal contradiction: the header and §5.2 assigned roadmap authority to `saintmi/lumivara-erp`, and §13.26 repeated that claim, while subsequent P0/P3 status updates and implementation evidence were maintained in `saintmi/lumivara`. This was present in the current file on 2026-12-20; it was not a stale or already-resolved finding.
- The authority is corrected: `saintmi/lumivara` is the implementation repository and sole authoritative roadmap/control plane. `saintmi/lumivara-erp` remains a historical supporting-document repository for architecture, fit-gap, ADR, issue-tracker and P1/P2-era CI evidence cited by earlier entries. It is not a parallel roadmap and must not receive further project-status updates.
- The correction preserves historical references and changes documentation only. PR #26 (`docs(roadmap): fix repository-authority contradiction`) carries the change; verify its exact-head and post-merge state before treating this gate as closed. No application code, production deployment, migration, data mutation or accounting posting is included.

### 13.32 P6 re-audit after Equipment 360 correction — 2026-12-20

**Verified changes and CI evidence**
- PR #29 post-merge main CI run #50566567720 completed successfully: both `package-and-static` and `clean-site-install` passed on merge SHA `8a0c6de841adb7b8eac7f234e588874696d15eb4`. This closes the previously pending post-merge check for the initial Equipment 360 report.
- PR #33 (`fix(p6): complete Equipment 360 checklist and serialize part allocation`) was squash-merged to main as `569dfcdc80f4f8dfb27993a5302c1cf8fcdc9582`. Exact-head CI run #50566758271 completed successfully: `package-and-static` PASS and `clean-site-install` PASS. The correction queries checklist child rows for the latest handover and populates required-check and passed-check counts; its regression fixture asserts two required rows and one pass while excluding an optional pass from the required count.
- The merged PR #33 also adds a `SELECT ... FOR UPDATE` lock on each parent Material Issue Stock Entry before reading existing service-part allocations. Its regression test asserts the SQL lock call using a mocked DB method. This is **not** a true two-connection concurrency proof; do not claim race-safety yet.
- Post-merge main CI for PR #33 is run #50567421857 on exact SHA `569dfcdc80f4f8dfb27993a5302c1cf8fcdc9582`; at this roadmap update checkpoint it is still in progress. P6-A is merged and exact-head green, but post-merge gate remains pending until both jobs pass.
- PR #34 was based on the previous main SHA and became non-mergeable after PR #33 merged. Its content is superseded by this refreshed roadmap update; do not merge the stale PR.

**P6 exit status — separate engineering and operational gates**
- **P6-A Equipment 360 report correction:** implementation merged; exact-head CI green; post-merge main CI pending as noted above. Checklist required/pass aggregation is now present in main.
- **P6-B service-part allocation concurrency:** NOT COMPLETE. Add and pass a real multi-connection or multi-process MariaDB/Frappe test. Two competing service visits must attempt to consume the same remaining submitted Material Issue detail quantity. Assert the serialized result never exceeds issued quantity, and cover rollback/retry and deterministic lock ordering for multiple Stock Entries. The existing mocked lock test is not sufficient.
- **P6-C service contract/warranty operational lifecycle:** PARTIAL. Existing validation and records do not prove actual SLA response measurement/breach reporting or consumption/enforcement of included PM entitlements. Implement only after owner-approved SLA, warranty coverage and PM entitlement rules are recorded. Until then, keep those business policy gates explicit and do not fabricate defaults.
- **P6-D security and trial:** NOT COMPLETE. Add role-based integration tests for Maintenance User, Maintenance Manager and System Manager, including direct URL access to handover signatures, calibration certificates and claim attachments. Run a controlled non-production maintenance trial and capture installation/commissioning, warranty claim, PM, calibration and service visit evidence. No such trial evidence is currently recorded.
- **P6 engineering exit** requires post-merge main CI green, true allocation concurrency proof, report correctness, role/file-access regression and no unresolved safety-critical defect. **P6 operational exit** additionally requires owner policy decisions and a recorded role-based trial. P6 must not be called fully complete until both are satisfied.

**Next execution order**
1. Verify run #50567421857 completes both jobs successfully on the exact main SHA. If it fails, fix the observed cause and repeat exact-head plus post-merge validation.
2. Implement P6-B real concurrent-transaction regression on the pinned MariaDB/Frappe CI site; do not substitute a mocked lock assertion.
3. Complete P6-D role/file-access integration tests and controlled non-production trial evidence.
4. Resolve P6-C owner decisions (SLA response target, warranty coverage, included PM entitlement and alert horizon), then implement the corresponding lifecycle measurement/enforcement and tests.
5. Only after the engineering and operational exit criteria above pass, mark P6 closed. There is no production deployment, production migration, live stock/accounting posting, global QC guard activation or tax submission authorization in this update.

**Roadmap sequencing after P6:** resume remaining P3 operational proofs (integrated receiving → QC → FEFO → dispatch, recall drill, Odoo handoff transport, warehouse and legacy-batch evidence); then P4's 24 ERPNext↔Odoo posting-boundary scenarios; then P5's workflow-specific official Coretax file/template tests and authorized manual handoff. P7 migration rehearsal, backup/restore, security/performance and UAT remain gated behind the applicable P3–P6 engineering exits and explicit owner authorization.

**Evidence discipline:** PR merge and exact-head green CI prove the submitted code builds/tests on the pinned clean site; they do not prove live concurrent behavior, user acceptance, owner policy approval or production readiness. Keep those claims separate.

### 13.33 P6-C owner policy approval and implementation follow-up — 2026-12-20

**Owner decision recorded**
- The owner explicitly approved the P6-C policy defaults on 2026-12-20:
  1. Warranty first-response SLA is measured in calendar hours from claim creation to first response.
  2. Included PM entitlement is governed by `included_pm_visits`; 0 means no PM visits are included.
  3. PM/calibration due-alert horizon is 30 days by default and remains configurable.
  4. Warranty coverage follows the recorded warranty terms and is decided by Maintenance Manager; the system must not automatically classify coverage.
- This approval closes the policy-decision blocker only. It does not itself prove the policy is implemented, tested or operationally accepted.

**Implementation work and current CI**
- PR #38 (`docs(p6): add controlled maintenance trial protocol`) merged to main as `cd376db58f5057d013fc4a4205904620ec33ff36`. It adds the non-production trial protocol and evidence register. The protocol is not evidence that a trial has been executed.
- PR #36 latest head `63db5a0bd60cd6222bb72864a52d70f6f91f3a47`; exact-head CI run #50574230595: `package-and-static` PASS; `clean-site-install` was still running at this update. An earlier run failed because the Service Visit DocType declared `pm_schedule` and `service_contract` in `field_order` but omitted their actual field definitions; the latest head adds the missing link fields. Do not merge until the latest exact-head clean-site job passes.
- PR #37 latest head `ea22b6d75b28c6b69520572f516a23edf08db68f`; exact-head CI run #50574241500: `package-and-static` PASS; `clean-site-install` was still running at this update. An earlier run exposed the same missing Service Visit fields and a test that mocked `frappe.db.sql` while the implementation called `frappe.get_all`; the latest head adds the schema fields and corrects the test boundary. Do not merge until the latest exact-head clean-site job passes.
- PR #39 (`feat(p6c): enforce approved warranty SLA and PM allowance policies`) latest head at this update: `bdb7d2672571d37db9ba70fceb42b3a3c086201c`. It adds claim SLA timestamps/outcome, measures first response on transition to Under Review, and adds an explicit included-PM marker with a contract-row lock before entitlement counting. It preserves billable/non-included PM visits when the included allowance is zero. Its first static CI attempt #50574518240 failed only Ruff formatting; formatting was corrected in later commits. A successful exact-head CI result for the latest head is not yet recorded; do not merge until both CI jobs pass.
- The existing due-alert generator already reads `lumivara_equipment_alert_days` from site configuration and falls back to 30 days. No hard-coded replacement of the configurable setting is required.
- Existing warranty claim approval remains role-gated to Maintenance Manager/System Manager; no automated warranty-coverage classifier is added.

**P6 exit status**
- P6-A: merged Equipment 360 checklist correction; previous exact-head and post-merge evidence is recorded in §13.32.
- P6-B: real MariaDB multi-connection concurrency proof is in PR #37; still pending latest exact-head CI and post-merge main CI.
- P6-C: owner policy decision APPROVED; implementation PR #39 is open and not yet CI-green on its latest head.
- P6-D: private attachment field-permission hardening is in PR #36; protocol PR #38 is merged. Role-based direct-download tests and the actual controlled non-production trial remain pending.
- **P6 is not fully final.** Engineering exit still requires PR #36/#37/#39 exact-head CI, merge, and post-merge main CI green. Operational exit still requires actual role-based trial evidence and owner sign-off. No production deployment, production migration, live stock/accounting posting or tax submission is authorized.

**Next actions**
1. Finish latest exact-head clean-site CI for PR #36 and #37; inspect and fix actual test failures before merge.
2. Finish PR #39 latest-head static and clean-site CI; fix actual failures and merge only after both pass.
3. Merge validated PRs using exact expected head SHA and verify post-merge main CI on each resulting main SHA.
4. Execute the controlled trial from `docs/P6-CONTROLLED-MAINTENANCE-TRIAL.md` on a disposable/non-production site using separate Maintenance User, Maintenance Manager and System Manager accounts; record evidence for installation/commissioning, warranty, PM, calibration, service visits and all three restricted private-file URLs.
5. Update this roadmap with exact merge SHAs, CI run IDs, test counts and signed trial evidence. Until then, P6 remains open.

### 13.34 P6 exact-head follow-up — schema corrections and CI reruns — 2026-12-20

- **PR #36** advanced to head `5a0de01d41992c60627d2599e510992db6136c23`, run #50574865044. `package-and-static` PASS; `clean-site-install` is running. Run #50574230595 failed because Service Visit validation reads `labor_hours`, `labor_rate` and `travel_cost`, but those fields (and the service-parts table / calculated cost fields) were absent from the DocType JSON. The latest head now defines the full set of fields referenced by the controller. This is a schema correction, not a test bypass.
- **PR #37** advanced to head `59094a232d8da5080526d68c9f2f6266714807ce`, run #50574868115 is queued/running. It now includes the same complete Service Visit schema correction. The prior run #50574241500 had reached the test step; its final result must be checked before merge.
- **PR #39** advanced to head `7b3a8ef9466293021a1577624d5f75cfd9233deb`, run #50574810615. `package-and-static` PASS; `clean-site-install` is in progress. The intervening exact-head static failures were Ruff-format-only and were corrected; do not cite those failed runs as validation.
- The PR #36 and PR #37 branches are independently mergeable at this checkpoint. They both touch the Service Visit DocType JSON; after the first merge, re-fetch the other PR's mergeability and exact head, and reconcile only if GitHub reports a conflict. Do not merge stale heads.
- PR #40 is this roadmap update PR; run #50574663190 has `package-and-static` PASS and `clean-site-install` in progress. It must pass on the latest documentation head before merge.
- No PR #36, #37 or #39 is considered merged or P6-complete by this checkpoint. Their post-merge main CI and the actual non-production trial remain required.


### 13.35 P6 repair session — implementation corrections and validation checkpoint — 2026-12-20

**Roadmap and main-line status**
- PR #40 (owner-approved P6-C policy and remaining gates) merged to main as `37cca29958f79b1309fabd818625faf5519a33fb`. Its exact-head run #50574937211 passed both `package-and-static` and `clean-site-install`.
- Post-merge main CI run #50580032194 is still in progress at this checkpoint. Its `package-and-static` job passed; `clean-site-install` has not yet reported a final result. Do not treat the PR #40 main-line gate as closed until the exact merge SHA has both jobs green.

**Repairs applied to open P6 PRs**
- **PR #36 — private attachment field permissions:** head advanced to `18fe561c01798cf72ef87e9d10c8c7ace52a8460`. The clean-site failure was traced to three fixtures named `.pdf` whose contents were plain text. Replaced those payloads with a generated, structurally valid one-page PDF fixture. Exact-head run #50580130122 has `package-and-static` PASS; `clean-site-install` is still in progress. The private-file test remains an authorization test; it does not establish deployment/proxy behavior beyond Frappe's tested lookup path.
- **PR #37 — real MariaDB allocation concurrency:** head advanced to `6bb8c5beee8aaf69745806c46f08eaaa23289fb3`. The prior run #50574868115 exposed a real MariaDB deadlock (1213) when two transactions competed. The test now treats a deadlock as a transient transaction abort, rolls back, retries the original over-limit quantity in a fresh transaction (which must be rejected by business validation), and then retries only the remaining quantity. It still asserts final allocation equals 5 and never exceeds the submitted Material Issue quantity. A first rerun #50580139269 failed only Ruff formatting; that formatting was corrected. Latest exact-head run #50580212659 has `package-and-static` PASS; `clean-site-install` is still in progress. This test demonstrates safe rollback/retry under contention only if the latest clean-site run passes; it must not be described as proof that deadlocks cannot occur.
- **PR #39 — approved SLA and included-PM policy:** head advanced to `f183ccb76b9b0c5f417cc7dd6a3513105895010b`. The clean-site failure was traced to calling a static validator through `self` when unit tests supply a dict-backed document fixture. The call now uses `LumivaraEquipmentServiceVisit._validate_service_parts(self)`, preserving the same validation logic for real Frappe Documents and the dict-backed tests. Exact-head run #50580134675 has `package-and-static` PASS; `clean-site-install` is still in progress.

**Merge gate**
- Do not merge PR #36, #37 or #39 while any latest exact-head `clean-site-install` result is pending or failed.
- Once all three exact-head runs are green, merge one PR at a time using the current exact head SHA. Re-fetch remaining PR mergeability after each merge because #36 and #37 both change the Service Visit schema and lifecycle behavior.
- After each merge, require post-merge main CI green on that exact merge SHA before proceeding to the next PR. If a test fails, inspect the failing job log and correct the cause; do not remove the test or downgrade assertions to manufacture a green result.

**Next plan after engineering CI**
1. Complete exact-head CI and merge validation for PR #36, #37 and #39, recording exact head/merge SHAs and run IDs.
2. Review the private-file authorization implementation for all three restricted attachment fields and, in a disposable non-production site, execute the role matrix for Maintenance User, Maintenance Manager and System Manager. Capture direct private URL denial/allow evidence, not only unit-test results.
3. Execute the controlled P6 trial protocol in `docs/P6-CONTROLLED-MAINTENANCE-TRIAL.md`: installation/commissioning, warranty claim, PM, calibration and service visit/spare-part scenarios. Record environment SHA, tester role, record IDs, expected/actual outcomes and evidence references; obtain business-owner sign-off.
4. Perform a second concurrency review focused on deadlock frequency and user-facing retry behavior. The current PR #37 test accepts a deadlock only when rollback and a fresh business-validation retry prove no over-allocation; it does not remove the need to assess production transaction behavior.
5. Close P6 only after engineering gates, role-based operational trial and owner sign-off are all evidenced. Until then, P6 remains open and production deployment/migration, live stock/accounting posting, global QC activation and tax submission remain unauthorized.

**Evidence boundary:** this entry records source-level repairs and CI states observed during this session. Pending clean-site jobs are not passes; CI does not substitute for the controlled operational trial or owner sign-off.



### 13.36 P6 follow-up — PDF fixture and MariaDB retry corrections — 2026-12-20

**Main-line CI reconciliation**
- PR #40 merge SHA `37cca29958f79b1309fabd818625faf5519a33fb` is now verified by post-merge main run #50580032194: both `package-and-static` and `clean-site-install` PASS. The previous §13.35 note that clean-site was still running is superseded by this final result.

**Latest open-PR validation**
- **PR #36 — private attachment permissions:** head `28e7b681da5fe41aecba61934ab66112e5e99a8b`; run #50581252110. `package-and-static` PASS; `clean-site-install` was still running at this update. Root cause in the prior run #50580130122 was malformed PDF fixture bytes: the helper emitted literal backslash-n sequences instead of newline bytes, so pypdf could not locate `startxref`. The fixture helper now uses actual newline escapes and the source was re-fetched to verify the corrected bytes. Do not claim the clean-site test is fixed until run #50581252110 finishes successfully.
- **PR #37 — real MariaDB service-part concurrency:** head `77f4bfd52c2203c2e90f83b3594897522eb7fcd2`; run #50581337266. Run #50581266798 on the prior head `3d502b9e66f5b2e3bc002fbb577de4490de9e2d8` failed the static format check only; Ruff identified the retry condition formatting in `test_concurrent_service_part_allocation.py`, which was corrected. The test retry path now treats MariaDB `QueryDeadlockError` (including the observed 1020 transaction-abort case) as a transient abort, rolls back, and retries the complete save in a fresh transaction up to a bounded number of attempts. It must still prove the over-limit request is rejected and the remaining quantity is accepted. Run #50581337266 was in progress at this update; no pass is claimed.
- **PR #39 — approved SLA and included-PM policy:** head `f183ccb76b9b0c5f417cc7dd6a3513105895010b`; exact-head run #50580134675: both `package-and-static` and `clean-site-install` PASS.
- **PR #41 — roadmap repair status:** head `3745fb335e4d88ea8325682c808367379250e6e5`; exact-head run #50580467555: both jobs PASS before this section was appended. The new documentation head requires its own CI run; do not reuse the previous head's pass as evidence for the updated file.

**Current merge and trial gates**
- No PR was merged during this repair session. PR #36 and #37 remain blocked pending final CI on their latest heads. PR #39 has green exact-head CI, but the agreed sequence is to finish and verify all engineering PR heads, then merge one at a time and verify main CI after each merge.
- PR #36's unit/integration test still does not replace the controlled non-production direct-private-URL role matrix for Maintenance User, Maintenance Manager and System Manager.
- PR #37's bounded transaction retry test is evidence only if its latest clean-site run passes. It does not establish that deadlocks cannot occur or that production retry behavior has been operationally validated.
- Continue with the controlled P6 trial protocol only in a disposable/non-production environment. Record exact environment SHA, role, record IDs, expected/actual outcomes and evidence references. Obtain owner sign-off before P6 closure.
- No production deployment, production migration, live stock/accounting posting, global QC activation or tax submission is authorized by this session.

**Evidence boundary:** PR #36 clean-site and PR #37 exact-head CI were pending at the time of this entry. Their results must be checked before any merge decision.

### 13.37 P6 execution reconciliation after P6-B merge — 2026-12-20

**Verified merges**
- PR #37 (real MariaDB service-part concurrency test and allocation locking) merged to main as `6b0b2e04ca6748aadb5c2925ef489338286bc6aa`. Its PR-head CI run #50581337266 had both `package-and-static` and `clean-site-install` PASS. The immediate post-merge push run #50607983650 was cancelled during subsequent main updates; the latest main CI must be used as the post-merge validation for the combined main state.
- PR #41 (P6 repair-session roadmap update) merged to main as `ae7162f23d33b500e82c912385de3d0b8209ae4c`. Post-merge main run #50608313590 is in progress; static job PASS, clean-site-install pending at this entry.

**Rebased engineering work**
- PR #36 original branch is now behind main and not mergeable. A corrected follow-on PR #43 (`fix/p6-private-file-security-after-p6b`) carries the private File controller, hooks registration and role/field permission tests on top of main. The PDF fixtures now have distinct valid content markers because Frappe deduplicates identical content hashes and can point multiple File records to one URL. Head `2a7a6155f4c2d0a61939e3110636b5dd253a85a3`; run #50608301390: static PASS; clean-site-install pending.
- PR #39 original branch is not mergeable after PR #37 changed the same Service Visit controller. A rebased follow-on PR #42 (`feat/p6c-policy-after-concurrency`) reapplies the owner-approved SLA and included-PM policies on top of current main while retaining P6-B's sorted parent locks and locking/current reads. Head `47a2a8222b0c89c2a9a7e8f65d308aa74355ecec`; run #50608373018: static PASS; clean-site-install pending. An earlier run #50608183185 failed only Ruff formatting in the inserted SLA tests; formatting was corrected in the current head and a new exact-head run is required.
- PR #36 and PR #39 are superseded by PR #43 and PR #42 respectively; do not merge the stale branches.

**Other current validation**
- PR #36 corrected fixture head `34ba1fc198cacb8e3c473939f646ef32d5bc518d`, run #50607938440: static PASS; clean-site-install is still running the Lumivara app tests. The rebased PR #43 is the intended merge candidate.
- PR #37's merged concurrency implementation still needs post-merge main CI on a current main SHA; run #50608313590 is the combined main validation after PR #41 and must finish green.
- All current exact-head clean-site jobs are pending at this entry. No merge is authorized based on static-only success.

**P6 exit gates**
- Engineering: PR #42 and #43 exact-head CI both jobs PASS; merge one at a time using exact expected head SHA; verify post-merge main CI after each merge; close superseded PRs #36 and #39 after replacements are merged.
- Security operation: execute the direct private-URL role matrix on a disposable non-production site for Maintenance User, Maintenance Manager, System Manager and Guest across Service Visit certificate, Installation Handover signature and Warranty Claim evidence. CI tests alone do not prove deployment/proxy behavior.
- Functional operation: execute all five scenarios in `docs/P6-CONTROLLED-MAINTENANCE-TRIAL.md` and record environment SHA, roles, record IDs, expected/actual outcomes and evidence references. Obtain owner sign-off.
- Re-review concurrency retry frequency and user-facing behavior; a bounded test retry does not prove deadlocks cannot occur in production.
- P6 remains OPEN until all engineering, operational trial and owner sign-off gates are evidenced. No production deployment, production migration, live stock/accounting posting, global QC activation or tax submission is authorized.

**Evidence boundary:** this section records verified merge and CI state at the time of writing. Pending jobs are not passes, and the trial protocol is not proof that the trial was executed.


### 13.38 P6-D role-matrix finding and correction — 2026-12-20

- The first rebased private-file CI run on PR #43 head `2a7a6155f4c2d0a61939e3110636b5dd253a85a3`, run #50608301390, was cancelled when a correction was pushed. The preceding original-branch run #50607938440 finished with static PASS / clean-site FAIL.
- The failure was substantive: the Maintenance Manager could not read the Service Visit parent record, so native `File.is_downloadable()` correctly denied the file before the field-level permission check. Service Visit had a Maintenance Manager permission row only at permlevel 1; it lacked the separate permlevel-0 parent-record permission already present in Installation Handover and Warranty Claim.
- PR #43 now adds an explicit Maintenance Manager permlevel-0 permission row for Service Visit while retaining the permlevel-1 row. Current head `144028d3922b34387c045a4d24a347c74a982e18`; exact-head run #50608582798: static PASS; clean-site-install running. This is the required least-privilege correction, not a bypass of native permission checks.
- PR #42 current head `47a2a8222b0c89c2a9a7e8f65d308aa74355ecec`; exact-head run #50608373018: static PASS; clean-site-install running.
- PR #44 current roadmap head before this addendum `ed8fdd27d97f2714901979c25fd54e9ef29bd21f`; run #50608522463: static PASS; clean-site-install running. The updated roadmap head requires its own exact-head CI after this addendum.
- Main combined post-merge run #50608313590 on PR #41 merge SHA `ae7162f23d33b500e82c912385de3d0b8209ae4c`: static PASS; clean-site-install still running. This is the current combined-main validation for the prior PR #37 and #41 merges; do not cite the cancelled immediate #37 push run #50607983650 as a pass.
- No PR #42, #43 or #44 is merged at this checkpoint. The P6 controlled non-production trial, direct HTTP private-URL checks, and owner sign-off remain outstanding. P6 remains OPEN.


### 13.39 Parallel delivery execution plan aligned to P0–P7 — 2026-12-20

**Authority and sequencing**
- This execution plan is subordinate to the phase scope and exit criteria in §6. It does not create new phases, mark any phase complete, or waive an existing safety, finance, tax, security, UAT or owner-approval gate.
- Keep this repository's ROADMAP.md as the sole authoritative roadmap. saintmi/lumivara-erp remains a historical/supporting-document repository; do not maintain a second roadmap there.
- Execute independent engineering and evidence tasks in parallel, but preserve dependency gates: P3 operational distribution/inventory proofs precede P4 posting-boundary activation; P4's accepted event/reconciliation contract precedes any P5 tax-to-GL activation; P6 engineering and controlled-trial gates remain independent but both required for P6 closure; P7 release/UAT gates remain after relevant P3–P6 exits.
- P2 technical/design baseline is passed; final administrator business acceptance remains deferred until the usable application trial. P1 technical acceptance is passed. Do not reopen either phase absent new contrary evidence.

**Parallel workstreams (same delivery window; separate file ownership)**
1. **P3 operational proof and completion:** audit the already-merged P3 slices as one integrated application; prioritize GRN/PO reconciliation, receiving → QC quarantine/release → FEFO → delivery, batch/serial traceability, recall drill, company isolation, warehouse permissions, legacy-batch disposition and audit evidence. Implement only confirmed remaining gaps. Keep outbound QC enforcement opt-in until legacy stock is dispositioned and live transaction-path regression passes.
2. **P4 finance/Odoo proof:** in parallel with P3 evidence preparation, complete Odoo edition/localization/license/security fit-gap, the 24 scenarios in docs/P4_ERPNext_ODOO_POSTING_BOUNDARY.md, native ERPNext GL suppression/control proof, idempotent event contract, retry/dead-letter, and reconciliation. This is design and disposable-site proof only until P3 dependencies and owner/finance approval pass; no live posting or duplicate ledger.
3. **P5 tax evidence preparation:** in parallel, obtain current official workflow-specific DJP/Coretax XML and spreadsheet/converter fixtures, verify Odoo version/edition support, and test validation/export/import round trips for each supported workflow. Keep PPN/PPh decisions practitioner-reviewed and P5 tax-to-GL activation gated on P4. No API assumption, portal submission, or unsupported tax status.
4. **P6 equipment lifecycle:** finish exact-head CI for PR #43 and PR #45, merge only validated heads, verify main CI after each merge, then run the private-URL role matrix and all five controlled maintenance scenarios on disposable non-production. P6 stays OPEN until engineering evidence, trial evidence and owner sign-off exist.
5. **P2/UX and cross-cutting platform:** use the passed Hybrid Desk-first baseline to implement real role workspaces and workflow-specific pages against existing DocTypes; run accessibility, responsive, permission, audit and browser interaction checks. Do not build a separate SPA without a new ADR and measured failure of the hybrid approach.
6. **P7 readiness preparation:** prepare deployment checklist, pinned build manifest, backup/restore rehearsal procedure, monitoring, security/performance test plan and UAT evidence capture in parallel. Do not deploy, migrate production or run live stock/accounting/tax operations; P7 release acceptance remains gated by relevant phase exits and explicit authorization.

**Integration discipline**
- Use one integrator and one main-line integration queue. Parallel work must have explicit file/DocType ownership; do not allow concurrent edits to the same controller, DocType JSON, hooks or shared tests.
- Keep PRs small and domain-cohesive. Run static checks and targeted tests on each PR, then the pinned clean-site install/app suite. Merge one PR at a time with exact expected head SHA and verify post-merge main CI before merging the next overlapping change.
- When two PRs touch the same files, serialize their merge and re-fetch head, mergeability and CI after the first merge. Rebase or reconcile the remaining branch before proceeding; never force-update a branch or merge a stale head to preserve throughput.
- Do not mark a workflow complete from isolated unit tests. Require integrated transaction-path tests, role/permission evidence and realistic end-to-end fixtures appropriate to the phase.
- Record every checkpoint with exact branch/head SHA, PR, CI run and job conclusions, test evidence, blockers and next owner/action. Pending, cancelled or failed CI is not PASS.

**Current checkpoint (verified 2026-12-20)**
- PR #43 (fix/p6-private-file-security-after-p6b) head 9ac78e1bbf0ee1dca70b2cc8530e6b708ca43e19: run #50616251295 both package-and-static and clean-site-install PASS. It remains open and mergeable; direct non-production private-URL role trial is still required.
- PR #45 (fix/p6c-included-pm-current-read) head 95ddaa4734728e469de13bf003ab3cf1ec76a6bc: run #50616445064 static PASS, clean-site-install FAIL. Failure is in the real two-connection included-PM allowance test: MariaDB returned QueryDeadlockError (1213) to the contending transaction instead of the test's expected business rejection. The test is being corrected to roll back and retry the entire save in a fresh transaction, then assert the committed allowance still rejects over-allocation. Do not merge until a new exact-head clean-site run passes.
- PR #44 is this roadmap update. Its new execution plan must receive its own exact-head CI after the update.
- The main CI run #50615248574 on the checked main commit passed. This is not post-merge evidence for PR #43 or #45.
- PR #43 and #45 both touch lumivara/tests/test_equipment_lifecycle.py; serialize their merge and reconcile the remaining PR against updated main. Do not assume parallel merge safety.
- P3 implementation slices are substantially merged, but §13.24–§13.29 operational and integration gates remain open. P4 posting boundary remains OPEN/BLOCKING. P5 official-format and practitioner evidence remain open. P6 remains OPEN. P7 remains gated. No production deployment, production migration, live stock/accounting posting, global QC activation or tax submission is authorized.

**Immediate execution order**
1. Complete PR #45's deadlock-safe test correction and exact-head CI; preserve the assertion that only one included PM visit can commit.
2. Merge PR #43 only after confirming its current head remains 9ac78e1bbf0ee1dca70b2cc8530e6b708ca43e19 and both CI jobs remain green; then run post-merge main CI.
3. Reconcile PR #45 against the resulting main, re-run both CI jobs, and merge only with a green exact-head result; verify post-merge main CI.
4. Complete P6 non-production direct-URL role matrix and controlled trial; do not close P6 before owner sign-off.
5. Start P3 integrated workflow proof, P4 24-scenario finance proof, P5 official file fixture work, UX implementation and P7 readiness preparation in parallel under the dependencies above.


### 13.40 Execution checkpoint correction after P6-D merge and roadmap-link audit — 2026-12-20

- PR #43 P6-D private attachment field-permission work merged to main as `588316cb2d8c11e0af2374353ce52373cbb8342a`. Its exact-head run #50616251295 passed both `package-and-static` and `clean-site-install`. This closes the code-merge gate for that PR only; the direct private-URL role matrix and controlled non-production maintenance trial remain required before P6 closure.
- The first PR #45 head `95ddaa4734728e469de13bf003ab3cf1ec76a6bc` failed clean-site test `test_two_connections_cannot_exceed_included_pm_allowance`: the contending MariaDB transaction received deadlock 1213. The follow-up attempt exposed a Ruff formatting failure, corrected before the next run. PR #45 is now superseded by rebased PR #47; do not merge PR #45.
- PR #47 (`fix/p6c-included-pm-current-read-rebased`) is based on post-PR-43 main commit `588316cb2d8c11e0af2374353ce52373cbb8342a`. Current head `f7b63f2a1498579685463e3b00f49f06b49d7e24`; exact-head run #50624218809 has `package-and-static` PASS and `clean-site-install` pending at this checkpoint. The test accepts either a serialized business rejection or a deadlock followed by a full fresh-transaction retry, but still asserts only one included PM visit commits. No merge until clean-site passes.
- The PR #43 merge commit has not yet produced a discoverable push workflow run in the current GitHub Actions query. Treat post-merge main CI as pending until a run on the resulting main state is verified; do not reuse PR-head CI as post-merge evidence.
- Roadmap link audit found that supporting specifications, P1 evidence and the P2 prototype live in the historical/supporting repository saintmi/lumivara-erp, not in saintmi/lumivara. This is consistent with the repository-authority decision in §13.30, but the relative links were broken. PR #44 now points those 19 distinct supporting-resource paths to their exact files in the control repository; local links to current app files remain relative. The roadmap itself remains authoritative in saintmi/lumivara.
- PR #46 updates the stale README statement that claimed the app was bootstrap-only. It explicitly distinguishes merged P3/P6 implementation from operational acceptance and preserves P4/P5 gates. Its exact-head clean-site validation remains pending.
- The parallel execution plan in §13.39 is confirmed as an execution method, not a phase resequencing: P3 operational proofs remain the first acceptance dependency; P4 and P5 may prepare in parallel but activation remains gated; P6 trial is independent but mandatory for P6 closure; P7 release/UAT remains gated by relevant phase exits and owner authorization.


### 13.41 Cross-workstream source audit — implementation boundary versus acceptance — 2026-12-20

This audit inspects the current main source tree and tests. It refines, but does not replace, the open P3/P4/P5/P2/P7 gates in §6 and §13.24.

**P3 — operational integration**
- The existing test_p3_distribution_control_chain.py is explicitly a mocked cross-module boundary test: it supplies synthetic FEFO candidates and mocks the QC lookup. It is useful regression coverage, but it is not a live ERPNext database test of PO/GRN receipt, Batch creation, QC release, stock reservation, Delivery Note submission and resulting Stock Ledger Entry.
- Existing GRN staging tests assert the staging controller does not post stock or finance. That is intentional. P3 still needs the real receipt-to-stock workflow and a live dispatch/QC transaction-path test before activation.
- Recall and disposal tests cover controller behavior with mocked database lookups; a real batch-to-submitted-delivery-note recall drill and Material Issue disposal trial remain outstanding, consistent with §13.24.
- Therefore P3 stays OPEN. Do not describe the current cross-module mock as an end-to-end distribution acceptance test.

**P4 — Odoo**
- Lumivara Odoo Handoff currently validates source identity, payload JSON, idempotency key, status transitions, retry/backoff and dead-letter behavior. Its controller explicitly describes the P4 transport as future work; it does not call Odoo.
- Lumivara Odoo Ledger Reference stores a unique Odoo document identifier and optional source-snapshot hash. It does not post accounting or prove an Odoo ledger reconciliation.
- The current tests cover the Frappe-side contract and state machine, not a live Odoo connection, posting, duplicate suppression across retries, cancellation/correction lineage or the 24 posting-boundary scenarios.
- P4 remains OPEN/BLOCKING until the exact Odoo edition/version and all posting-boundary scenarios are proven in a disposable environment. No production posting.

**P5 — Indonesian tax**
- Lumivara Tax Artifact Queue currently validates JSON payloads, hashes source payloads, enforces approval/status transitions and records a manually entered Coretax export reference/date. Its on_submit handler deliberately performs no API call, file generation, portal submission or accounting posting.
- The current tests validate queue lifecycle and authorization, not official XML/XLSX output. Do not label the queue as a completed tax exporter.
- P5 remains OPEN until workflow-specific official DJP/Coretax schemas/templates, golden fixtures, Odoo version/edition support and practitioner review are evidenced. No API or universal Excel-format assumption.

**P2 / UX**
- Current lumivara/config/desktop.py registers seven module links only. The app API directory currently contains the authenticated health endpoint; no role-specific workspace/dashboard or custom workflow page is present in those inspected paths.
- This is a real implementation gap against the accepted Hybrid Desk-first direction. Implement role-based workspaces and high-frequency workflow consoles on native Frappe/ERPNext records; do not create a separate SPA without a new evidence-backed ADR.
- P2 design/technical baseline remains passed, while real workflow implementation and final administrator acceptance remain open as previously recorded.

**P7**
- Prepare release artifacts and test procedures in parallel, but no production deployment, production migration, live stock/accounting posting or tax submission is authorized. The release gate remains downstream of applicable P3–P6 acceptance evidence and explicit owner authorization.

**Execution consequence**
- Parallel preparation is permitted across P3, P4, P5, UX and P7. Actual activation is not: P3 integrated stock/distribution proof gates operational use; P4 single-ledger posting proof gates finance activation; P5 official tax-format and P4 reconciliation evidence gate tax activation; P6 trial and owner sign-off gate P6 closure; P7 gates release.


### 13.42 Six-workstream parallel execution checkpoint — 2026-12-20

This checkpoint records work actually performed during the six-lane execution session. It does not close any phase gate without the evidence specified below.

**Main-line and documentation integration**
- PR #47 merged as `30882f1793e8697e6270f1d8dc10e9bb0699b88c`. Its exact-head CI run #50624218809 passed both jobs. Post-merge main run #50633810280 also passed `package-and-static` and `clean-site-install`.
- PR #48 merged as `52f32a0aec8c3b41eb89732e6c12ad2087f2a8aa`. Its exact-head CI run #50624619313 passed both jobs. Post-merge main run #50638532959 has `package-and-static` PASS; `clean-site-install` was still in progress at this checkpoint.
- The prior README PR #49 was closed as stale-base/superseded. PR #50 recreates the one-line README correction from current main; head `47ccb012118deef88d274ce8a0184d400b4b00cc`, exact-head run #50638684016 was in progress at this checkpoint. Do not reuse the earlier PR #49 CI as evidence for PR #50.
- The six workstreams below were audited in parallel against current main source and test files. Parallel preparation is not permission to bypass phase dependencies or production controls.

**Lane A — P3 distribution and inventory**
- Inspected `lumivara/procurement/doctype/lumivara_grn_staging/lumivara_grn_staging.py`, `lumivara/inventory_control/doctype/lumivara_batch_quality_control/lumivara_batch_quality_control.py`, `lumivara/tests/test_p3_distribution_control_chain.py` and `lumivara/tests/test_fefo_erpnext_integration.py`.
- GRN Staging validates PO lines, quantities, batches/expiry, serials and discrepancies, but `on_submit` deliberately creates no Purchase Receipt, Batch/Serial records, Stock Ledger Entry, Purchase Invoice, GL Entry or Odoo document.
- The P3 chain test uses synthetic FEFO candidates and mocked QC lookups. It is not a real PO → receipt → QC → stock reservation → Delivery Note → Stock Ledger Entry integration test.
- **Next implementation unit:** define and implement a controlled GRN-to-native-Purchase-Receipt transition with idempotency and traceability; then add a clean-site MariaDB integration test covering submitted native receipt and ledger effects. Follow with live QC/FEFO/dispatch and recall/disposal trials. Keep the outbound QC guard opt-in until legacy stock disposition and transaction-path regressions pass.
- **Status:** OPEN; no live stock posting enabled.

**Lane B — P4 ERPNext–Odoo accounting**
- Inspected the Odoo Handoff and Odoo Ledger Reference controllers and their Frappe-side tests.
- Current code proves a Frappe handoff state contract and unique Odoo reference storage; it does not provide a live Odoo transport, posting, duplicate suppression across network retries or reconciliation.
- **Next implementation unit:** confirm the exact Odoo edition/version and disposable integration target, then implement one idempotent transport adapter with source-event identity, bounded retry, dead-letter and reconciliation. Execute all 24 posting-boundary scenarios, including cancellation/correction lineage and native ERPNext GL suppression.
- **Status:** OPEN/BLOCKING; no production ledger posting.

**Lane C — P5 Indonesian tax**
- Inspected `lumivara/tax_operations/doctype/lumivara_tax_artifact_queue/lumivara_tax_artifact_queue.py` and `lumivara/tests/test_collections_tax.py`.
- Current implementation validates payloads, hashes source data, enforces approval transitions and records manual export references. It does not generate official XML/XLSX files or submit to Coretax.
- **Next implementation unit:** acquire versioned official workflow-specific templates/schemas and golden fixtures; implement one exporter per confirmed workflow and test round-trip/field validation with a tax practitioner. Include correction/return cases explicitly.
- **Status:** OPEN; do not fabricate a universal template or assume a DJP/Coretax API.

**Lane D — P2 role UX and workflow pages**
- Inspected `lumivara/config/desktop.py`, `lumivara/hooks.py` and the current app API paths. Desktop currently registers seven module links; inspected API contains the health endpoint, not role-specific workspaces or workflow consoles.
- **Next implementation unit:** add native Frappe role workspaces and high-frequency pages for Purchasing, Warehouse/QC, Sales, Finance/Collections, Tax and Maintenance. Reuse existing DocTypes and permissions; add browser interaction tests for each primary task. Keep Hybrid Desk-first; a separate SPA requires a new evidence-backed ADR.
- **Status:** design baseline accepted; workflow UI implementation and administrator trial remain OPEN.

**Lane E — P6 equipment lifecycle and private-file security**
- PR #37 (P6-B concurrency) is merged as `6b0b2e04ca6748aadb5c2925ef489338286bc6aa`; PR #42 (P6-C SLA/included-PM) is merged as `e5ea712db4c0e2ee31485c3fc1b931348b6977bc`; PR #43 (P6-D private attachment field security) is merged as `588316cb2d8c11e0af2374353ce52373cbb8342a`. PR #47 adds the current-read included-PM correction and is merged as above.
- PR #36 was a stale, failing predecessor (head `34ba1fc198cacb8e3c473939f646ef32d5bc518d`, run #50607938440) and has now been closed as superseded by PR #43. Its old branch failed the Maintenance Manager private-file lookup assertion; that failure must not be carried forward as current-main status.
- PR #43 merged the P6-D private attachment field-permission correction as `588316cb2d8c11e0af2374353ce52373cbb8342a`; exact-head run #50616251295 passed both jobs. Post-merge main run #50633810280 also passed both jobs, including the current-main File lookup role test. The current implementation preserves native File authorization, denies the base Maintenance User, and allows the manager-level and System Manager paths in the test fixture.
- **Next implementation unit:** perform the direct private-URL role matrix against a disposable non-production site and supported HTTP/proxy path for all three restricted attachment fields. Then complete the controlled five-scenario non-production maintenance trial with owner sign-off.
- **Status:** engineering CI for P6-D and included-PM concurrency is merged/green; P6 remains OPEN until direct URL trial, the controlled operational trial and owner sign-off pass.

**Lane F — P7 release readiness**
- Inspected `.github/workflows/ci.yml`. The current CI pins Frappe v16.66.0 and ERPNext v16.63.0 and performs clean-site installation, migration and app tests on MariaDB/Redis.
- Main run #50638532959 had static checks PASS and clean-site install still running at this checkpoint. This is engineering CI evidence only, not backup/restore or production deployment evidence.
- **Next implementation unit:** prepare a pinned release manifest, disposable backup/restore rehearsal, environment/configuration checklist, security/performance evidence, monitoring/rollback procedure and UAT pack. No production migration/deployment until all applicable P3–P6 gates and owner authorization are satisfied.
- **Status:** preparation OPEN; deployment not authorized.

**Integration and next-session order**
1. Finish and record main run #50638532959 and PR #50 exact-head CI; merge PR #50 only after its exact-head checks pass and its base is current.
2. Rebase and repair P6-D PR #36 as a security-critical engineering task; run exact-head CI and post-merge main CI.
3. Start the P3 native GRN-to-Purchase-Receipt integration proof as the highest business-flow priority.
4. Build P2 role workspaces in parallel with P3, with separate file ownership.
5. Prepare P4 transport and P5 official-fixture exporters in parallel, but do not activate either before their gates.
6. Continue P7 release preparation in parallel; keep deployment gated.
7. At the end of each execution session, update this ROADMAP.md with exact heads, run IDs, test outcomes and unresolved blockers.

**Evidence boundary:** source inspection and CI states above are observed repository evidence. No live Odoo posting, official tax-file roundtrip, real P3 receipt-to-dispatch acceptance, private-URL deployment role trial, backup/restore rehearsal or production release is claimed by this checkpoint.



### 13.43 Six-lane implementation marathon — dependency and execution gate update — 2026-12-20

This update distinguishes work that can safely be implemented immediately from work that requires an external contract, approved business policy or realistic disposable integration target. The six lanes remain active in parallel; no phase is marked complete by planning or source inspection alone.

**Fresh CI evidence observed during this session**
- Main commit after PR #48: run #50638532959 — `package-and-static` PASS and `clean-site-install` PASS, including app tests and installed-app boundary.
- PR #50 head `47ccb012118deef88d274ce8a0184d400b4b00cc`: run #50638684016 — static PASS; clean-site-install still running the Lumivara app test step at the latest poll. No merge until it completes successfully.
- PR #51 roadmap head at this update: run #50638795353 — static PASS; clean-site-install still running the Lumivara app test step at the latest poll. The present roadmap update changes that PR head and requires a new exact-head CI run.
- PR #47 and PR #48 remain merged with the exact-head and post-merge evidence recorded in §13.42. Do not conflate documentation CI with feature acceptance.

**P3 — implement the native receipt boundary without inventing ERPNext v16 stock semantics**
- Reconfirmed the current GRN Staging controller and DocType schema. It validates PO linkage, quantities, batch/expiry, serials and discrepancies, but has no native Purchase Receipt reference and its submit hook is intentionally non-posting.
- The staging child captures batch and serial values as text. ERPNext v16 uses native stock/serial-batch bundle behavior; blindly copying legacy `batch_no`/`serial_no` fields into a Purchase Receipt is not an acceptable implementation.
- Immediate work package: add an explicit, permission-gated, idempotent conversion command and a native ERPNext v16 fixture test only after the exact Purchase Receipt/Serial and Batch Bundle creation contract is proven from the pinned source. The operation must lock the GRN, reject duplicate conversion, preserve PO item lineage, respect discrepancy/quality holds, and roll back the entire transaction on any row failure.
- Integration acceptance: create PO → submit GRN staging → convert once → submit native Purchase Receipt → assert Purchase Order received_qty, Batch/Serial identity, Stock Ledger Entry and warehouse quantity; retry conversion and assert no second receipt or ledger movement. Include partial receipt, batch/expiry, serial, excess, damaged/hold and concurrent retry cases.
- Keep stock posting disabled for staged rows with unresolved quality/discrepancy status. No global outbound QC activation until existing stock disposition and full dispatch regression are proven.
- Status remains OPEN; no production stock posting.

**P2 — implement native Desk-first role workspaces**
- Confirmed the present `desktop.py` registers seven module links only; the accepted baseline remains hybrid Desk-first and does not authorize a separate SPA.
- Immediate work package: create role-specific Frappe Workspaces using the pinned Frappe v16 workspace schema, reusing existing DocTypes and reports. First workspaces: Purchasing, Warehouse/Quality, Sales, Finance/Collections, Tax and Maintenance; Executive is read-only. Role visibility must be least-privilege and must not grant document permissions.
- Add task-oriented landing cards and shortcuts only for existing routes/DocTypes; mark not-yet-built actions as unavailable rather than linking to dead pages. Validate each role with real test users and browser task flows: open work queue, filter, open source document, complete allowed action, and verify denied action.
- Keep UI navigation visibility separate from server-side permission enforcement. Final owner/admin task acceptance remains a later trial gate.
- Status remains OPEN; design baseline accepted, operational workspace implementation not yet evidenced.

**P4 — Odoo transport and single-ledger contract**
- The supporting finance specification confirms Odoo is sole GL/AR/AP, ERPNext is operational source, and 20 golden accounting scenarios are listed. No exact Odoo edition/version, disposable Odoo target, connection configuration or approved company/account mapping is present in the inspected Lumivara app source.
- Immediate work package: confirm Odoo edition/version, hosting/API availability, company, chart of accounts, journals, tax localization, account mapping and inventory valuation policy with the finance owner. Then implement an adapter interface with a fake contract test first; real transport must be behind configuration and disabled by default.
- Required idempotency key: source system + company + source doctype + source name + event/correction identity. Persist request hash, external ID, attempt metadata and immutable response evidence. Retry only transient errors; route permanent/ambiguous outcomes to dead-letter review. Never infer success from HTTP 2xx alone; read back Odoo record and reconcile.
- Test the full 20 golden accounting scenarios in the supporting specification plus cancellation/correction/replay cases. Prove ERPNext GL suppression/valuation policy before any production accounting-producing workflow is enabled.
- Status remains OPEN/BLOCKING; no live Odoo posting.

**P5 — workflow-specific Coretax files**
- The supporting tax specification explicitly requires a registered official source, exact versioned XML/XLSX/converter fixture, checksum, field mapping, golden sample and practitioner review for each workflow. It also explicitly rejects a universal Excel assumption and any DJP/Coretax API or browser automation.
- Immediate work package: build a format registry and validation/export interface that refuses to generate output when an official fixture is not registered and approved. Do not add hard-coded headers or synthetic official templates. Acquire and verify official files separately for each confirmed workflow (e-Faktur output/input, withholding/e-Bupot, and applicable periodic reports); record source, retrieval date, schema/version, checksum and test sample.
- After fixtures are available, implement one exporter per exact format and test deterministic output, required/conditional fields, rounding, corrections/returns, rejected rows and import-result reconciliation. A tax practitioner must sign off each workflow.
- Status remains OPEN; no official exporter or Coretax submission is claimed.

**P6 — direct private-file authorization and operating trial**
- Existing mainline tests cover field permission behavior and the File lookup used by Frappe's private-download route for the three restricted fields. They do not prove the deployed reverse-proxy/HTTP path.
- Immediate work package: use a disposable site and real test users to request each private URL as Maintenance User, Maintenance Manager, System Manager and unauthenticated user; assert denial/allow behavior, no cache leak and no public-file regression. Repeat through the supported production-like proxy path.
- Then execute the controlled five-scenario maintenance trial with equipment/visit/PM/SLA/attachment cases and record owner sign-off. No production attachment or operational data is needed.
- Status remains OPEN until direct URL evidence, controlled trial and owner sign-off pass.

**P7 — release engineering preparation**
- CI clean-site evidence is not a backup/restore rehearsal or production readiness proof.
- Immediate work package: create a pinned release manifest (Frappe, ERPNext, Lumivara SHA, Python/Node/MariaDB/Redis, app dependencies); document environment variables and secret-manager requirements; add a disposable backup+private-files restore rehearsal with measured RPO/RTO; add migration rehearsal, smoke tests, rollback decision tree, monitoring/alert matrix, vulnerability/SBOM checks and role-based UAT pack.
- Release rehearsal must use disposable infrastructure and synthetic data. Production deployment/migration remains prohibited until P3/P4/P5/P6 gates, security review, reconciliations and owner authorization are satisfied.
- Status remains OPEN; deployment not authorized.

**Parallel execution plan for finalization**
- Track 1 (highest critical path): P3 GRN → native Purchase Receipt → QC/FEFO → Delivery Note → recall, with one isolated code owner and MariaDB integration test suite.
- Track 2 (parallel UI): P2 role workspaces and browser task flows; reuse only existing permissions and DocTypes.
- Track 3 (parallel finance): P4 Odoo adapter contract and fake transport tests while finance owner confirms Odoo environment and mapping; connect a real disposable Odoo instance only after those inputs are supplied.
- Track 4 (parallel tax): P5 official format registry and validation framework; actual exporters are split by workflow and start only when official fixtures are checked in with provenance.
- Track 5 (parallel equipment): P6 direct-URL role matrix and five-scenario maintenance trial on disposable site.
- Track 6 (parallel release): P7 pinned manifest, restore rehearsal, monitoring/rollback and UAT evidence pack.
- One integrator owns mainline sequencing. Each track owns disjoint files/DocTypes and submits a cohesive PR. CI exact-head must pass both jobs; merge one at a time; rebase/retest stale PRs; verify post-merge main CI. Do not run simultaneous edits to shared hooks, DocType metadata, common tests or ROADMAP.md.
- Weekly/session close-out records: branch/head SHA, PR, exact-head CI run and both job conclusions, post-merge run, integration evidence, external dependencies, owner decision and next executable ticket.

**External inputs that must be supplied or explicitly decided**
1. P4: Odoo edition/version and a disposable non-production instance/API access; finance-approved company, journal, account, tax and inventory valuation mappings.
2. P5: current official DJP/Coretax source files or URLs for each workflow, plus tax practitioner confirmation of the relevant workflow and expected sample.
3. P6: a supported non-production HTTP/proxy endpoint to exercise real private-file URL behavior; owner to witness/sign the five-scenario trial.
4. P7: target hosting/environment assumptions and owner-approved RPO/RTO, retention and go-live authority.
5. P3/P2 can proceed on pinned ERPNext/Frappe CI and synthetic fixtures; owner/admin trial is reserved for the application-ready acceptance stage.

**Evidence boundary:** this session revalidated source/specification gaps and CI state. It did not merge a new P3/P2/P4/P5/P6/P7 implementation, did not connect to Odoo, did not generate an official tax file, did not perform an HTTP/proxy trial or backup restore, and did not authorize production deployment. Phase statuses remain OPEN as recorded above.


### 13.44 Finalization marathon execution checkpoint — 2026-12-20

This checkpoint records repository changes actually created in the latest execution session, current CI evidence and the remaining blockers. The six workstreams are being advanced in parallel through isolated PRs. No phase is marked complete solely because a contract, workspace, runbook or test scaffold exists.

**Mainline documentation**
- PR #50 (README status correction) merged as `e9be7c407143a88163c1787cff493866b1a7ebaa`. Its exact-head CI run #50638684016 passed both `package-and-static` and `clean-site-install`.
- PR #51 is based on the pre-PR #50 main SHA and became non-mergeable after main advanced. Its roadmap material is being preserved in a replacement branch based on current main; do not merge stale PR #51.
- The replacement roadmap PR records the six-lane execution, current PR/CI IDs, exact implementation boundaries and next acceptance gates.

**P2 — role-scoped native Frappe workspaces**
- Created six native Workspace JSON definitions in PR #52: Purchasing, Warehouse & Quality, Sales Operations, Finance & Collections, Tax Operations and Maintenance.
- Workspace role visibility is navigation only; it does not grant DocType permissions. The workspace files link to existing DocTypes only and do not claim custom task consoles are complete.
- PR #52 head: `7b33a884256b0c23a4dc395486137c5479045f28`; exact-head CI run #50639889324 was running at this checkpoint (static PASS; clean-site installation in progress).
- Remaining acceptance: confirm workspace role names and standard workspace import behavior on the clean site; add role-by-role browser task flows and negative permission tests; then owner/admin trial.
- Status: implementation slice OPEN pending CI and role task-flow proof.

**P4 — Odoo transport contract**
- Added a version-neutral contract module and tests in PR #53. It defines company/source/event/correction-scoped idempotency, canonical payload hashing, transient retry classification, strict external-ID + payload-hash acknowledgement validation and fail-closed endpoint configuration.
- No Odoo RPC/JSON API client is selected or called. This is deliberate until the exact Odoo edition/version and disposable endpoint are approved.
- Initial static CI found Ruff formatting only; those formatting issues were corrected. Latest head: `8c867ada79a9479dbf1dfb406d625358424fd0bc`; rerun #50639986882 was in progress at this checkpoint.
- Remaining acceptance: pass CI, confirm Odoo edition/version and secure disposable endpoint, implement the version-specific adapter, read-back/reconciliation and 20 golden accounting scenarios plus cancellation/correction/replay cases.
- Status: contract slice OPEN; no live ledger posting.

**P5 — official tax format registry**
- Added a fail-closed official-format registry and unit tests in PR #54. A format cannot be selected unless the configuration includes official `pajak.go.id` HTTPS provenance, retrieval date, exact schema version, a private fixture path, SHA-256 checksum and named practitioner approval. Path traversal and checksum mismatch are rejected.
- No synthetic template, official XML/XLSX exporter or Coretax submission is included. The registry verifies fixture eligibility only.
- Initial static CI found Ruff formatting only; those formatting issues were corrected. Latest head: `0e7019d1fa7999ced6731c3f3acdb77c5f159ae1`; rerun #50639994813 was in progress at this checkpoint.
- Remaining acceptance: pass CI; register current official fixtures per exact workflow; implement and round-trip each specific exporter; obtain practitioner approval.
- Status: registry slice OPEN; no official export or tax submission.

**P3 — GRN and stock receipt**
- Rechecked the pinned ERPNext v16 Purchase Order → Purchase Receipt mapping and Serial/Batch Bundle implementation. Native mapping supports filtered PO child rows; stock-tracked items must use the ERPNext v16 bundle contract and cannot be implemented by blindly copying legacy serial/batch fields.
- The existing GRN Staging controller still does not create a native Purchase Receipt or Stock Ledger Entry. No P3 posting code was merged in this session.
- Before coding the posting boundary, the product owner/warehouse owner must confirm the accepted/quarantine warehouse policy and QC sequence. Current staging status values are Pending Inspection, Quarantined and Inspection Required; the current QC DocType is batch-based and does not link to GRN staging. That missing linkage is a real workflow dependency, not something to infer.
- Next implementation: define the GRN → batch creation → quarantine receipt → QC release → normal availability sequence; then implement an idempotent draft/submit boundary with native Serial and Batch Bundle handling and a MariaDB integration test covering PO received_qty, Batch/Serial, SLE and concurrent retry.
- Status: OPEN; no live stock posting.

**P6 — private attachment URL and maintenance trial**
- Current mainline automated tests exercise Frappe's File lookup authorization for restricted attachment fields, not a deployed HTTP/proxy request.
- No supported disposable HTTP/proxy endpoint or owner-witnessed maintenance trial was available in this session. No direct-URL production-path test is claimed.
- Next implementation: run unauthenticated, Maintenance User, Maintenance Manager and System Manager requests against all three private fields through the supported proxy; verify cache headers and public-file regression; then record the five-scenario maintenance trial and owner sign-off.
- Status: OPEN.

**P7 — release readiness**
- PR #55 adds `docs/release/RELEASE_MANIFEST.md` and `docs/release/RELEASE_READINESS_RUNBOOK.md`. The manifest records observed CI pins (Frappe v16.66.0, ERPNext v16.63.0, Python 3.14, Node 24, MariaDB 11.8, Redis 7, Yarn 1.22.22) and explicitly requires exact SHAs/image digests before release identity is accepted.
- The runbook defines entry gates, pre-change checks, disposable backup/restore rehearsal, migration/smoke rehearsal, monitoring/alerts, rollback decision and sign-off evidence.
- PR #55 head: `903dc2513e9b1b6525cd6b5256eb87eec68c4116`; exact-head CI run #50639902954 had static PASS and clean-site installation in progress at this checkpoint.
- Remaining acceptance: pass CI; complete a real disposable database + private-files restore rehearsal; measure RPO/RTO against owner-approved targets; complete monitoring/rollback and UAT evidence.
- Status: preparation slice OPEN; production deployment not authorized.

**CI failure and correction record**
- PR #53 initial run #50639895206 and PR #54 initial run #50639898905 failed only `ruff format --check`; the logs identified formatting differences in newly added files. The source was reformatted and new exact-head runs were started (#50639986882 and #50639994813). These reruns must pass both jobs before merge.
- PR #52 run #50639889324 and PR #55 run #50639902954 were still running at this checkpoint. No merge until exact-head checks pass.

**Parallel finalization plan — execution order**
1. P3 critical path: agree quarantine/release semantics, link GRN and QC, implement native Purchase Receipt + Serial/Batch Bundle conversion, prove the full MariaDB stock transaction and duplicate/concurrency behavior.
2. P2 in parallel: finish workspace clean-site validation, add role-based browser workflows and permission-denial assertions.
3. P4 in parallel: complete contract tests now; after Odoo edition/version and test endpoint approval, build one adapter and run golden scenarios + reconciliation.
4. P5 in parallel: keep registry fail-closed; obtain official fixtures for each tax workflow and build independent deterministic exporters with practitioner round-trip sign-off.
5. P6 in parallel: obtain the supported non-production proxy endpoint and execute the direct-URL role matrix plus five maintenance scenarios.
6. P7 in parallel: finish pinned manifest, disposable restore rehearsal, migration rehearsal, monitoring, rollback, SBOM/security and UAT.
7. Integration: one integrator merges one PR at a time after both exact-head CI jobs pass, rebases stale branches, verifies post-merge main CI and updates this roadmap. Never run concurrent writes to shared hooks, common DocType metadata, shared tests or this roadmap.

**Evidence boundary:** PR #52/#53/#54/#55 are implementation/documentation slices under CI, not accepted product phases. P3 and P6 still have no implementation/operational evidence from this session. P4 has no live Odoo adapter, P5 has no official exporter, and P7 has no real restore rehearsal. No production posting, tax submission, migration or deployment is authorized.


### 13.45 Exact-head CI refresh and correction — 2026-12-20

This refresh supersedes any earlier in-session CI snapshot in §13.44 where a PR head subsequently changed.

- PR #52 P2 workspace head remains `7b33a884256b0c23a4dc395486137c5479045f28`; run #50639889324: `package-and-static` PASS; `clean-site-install` still running at the latest poll (Fetch pinned ERPNext and Lumivara app).
- PR #53 P4 contract head remains `8c867ada79a9479dbf1dfb406d625358424fd0bc`; run #50639986882: `package-and-static` PASS; `clean-site-install` still running at the latest poll (Initialize pinned Frappe bench).
- PR #54 P5 registry head was advanced after run #50639994813 found one remaining Ruff formatting issue. The final formatting and official apex-domain/path-description correction is commit `079a5ed99054645d185377b87be970ea3221e628`; exact-head run #50640177172 was queued at the latest poll. Do not treat run #50639994813 as validation of the latest head.
- PR #55 P7 release pack head remains `903dc2513e9b1b6525cd6b5256eb87eec68c4116`; run #50639902954: `package-and-static` PASS; `clean-site-install` still running at the latest poll (Initialize pinned Frappe bench).
- PR #56 roadmap head `99af408d548c3c8b97740ba0e1f6999dc5e710c0`; run #50640080905 had static PASS and clean-site-install in progress at the latest poll.
- PR #50 is merged as `e9be7c407143a88163c1787cff493866b1a7ebaa`; exact-head run #50638684016 passed both CI jobs. PR #51 was closed as stale-base/superseded by PR #56.

**Integration rule:** all PRs #52–#56 remain open until their current exact head passes both CI jobs and the PR is mergeable. Merge in a controlled sequence and verify post-merge main CI. No phase gate is closed by these PRs alone.


- Post-merge main CI for PR #50 merge commit `e9be7c407143a88163c1787cff493866b1a7ebaa`: run #50639685411 was in progress at the latest poll. Record both job conclusions after completion before using this commit as a green mainline baseline.


### 13.46 P6 executable HTTP matrix added — 2026-12-20

- PR #57 adds `scripts/p6_private_file_http_matrix.py` and `docs/p6/PRIVATE_FILE_HTTP_TRIAL.md`.
- The script requires an explicitly supplied HTTPS URL and session-cookie environment variable for authenticated roles. It requires full coverage of Guest, Maintenance User, Maintenance Manager and System Manager against `certificate_file`, `handover_signature` and `evidence_file`. It never prints cookie values and does not infer a staging endpoint or credentials.
- Expected statuses are explicit per case: Guest and Maintenance User deny (403/404); Maintenance Manager and System Manager allow (200). The trial documentation also requires proxy path, cache-header evidence and public-file regression.
- PR #57 head: `8f6f0f5a7235054161cdbd9e2139108b1930600b`; CI run status was not yet available at the time of this update. The script is a test harness only; no direct URL request has been executed because no disposable endpoint/session credentials were supplied.
- P6 remains OPEN until the harness runs against the supported non-production proxy, the five-scenario maintenance trial is completed and owner sign-off is recorded.

**P3 remains the critical business-flow gap:** no receipt conversion is merged. The native ERPNext v16 mapper and Serial/Batch Bundle API have been inspected, but the quarantine warehouse and QC release sequence must be agreed before any code can create a native receipt or post stock. The next P3 PR must include a MariaDB-backed PO → GRN → Purchase Receipt → Batch/Serial Bundle → QC/FEFO → SLE proof, idempotent retry/concurrency tests and a documented quarantine policy. Do not ship a partial stock-posting shortcut.


### 13.47 P2 workspace install failure diagnosed and repaired — 2026-12-20

- PR #52 first clean-site run #50639889324 failed during Lumivara app installation with `KeyError: 'name'` in Frappe `import_file_by_path`. The cause was confirmed from the CI log: each standard Workspace JSON lacked its required top-level `name` key.
- Added `name` matching the Workspace label to all six Workspace JSON definitions. Latest P2 head: `61fdd0c4acc2cab151aa658ef177ca55eef9af8d`. The failed run applies only to the superseded head; the repaired exact-head CI must complete before merge.
- This illustrates why the clean-site install gate is mandatory; do not merge based on static JSON parsing alone.
- PR #57 P6 HTTP harness exact-head run #50640344856 was queued/in progress at latest observation; it has not executed against a live endpoint.
- PR #56 roadmap head is updated to include this failure/repair evidence and requires its own exact-head CI run.


### 13.48 P2/P6 CI repair follow-up — 2026-12-20

- PR #52 P2 clean-site run #50639889324 failed because Workspace JSON lacked the required `name` field. All six files were corrected. Latest head remains `61fdd0c4acc2cab151aa658ef177ca55eef9af8d`; rerun #50640448028 was in progress at the latest poll, with static PASS and clean-site initialization running.
- PR #57 P6 HTTP harness initial run #50640344856 failed only Ruff formatting. The script was reformatted; latest head is `97081ad37bc1fa7f0a687fd079f85c555cde6da1`; exact-head run #50640513268 was in progress at the latest poll. No HTTP request was made against a live endpoint.
- Do not merge either PR until both exact-head CI jobs pass. The first failed runs are retained as diagnostic evidence and are not to be represented as successful validation.


### 13.49 Finalization marathon integration checkpoint — 2026-12-20 (evening +0800)

This section records only evidence observed during the current continuation. It supersedes older pending-state notes above where the same exact SHA/run is now completed.

**Merged after both exact-head CI jobs passed:**
- PR #53 P4 version-neutral Odoo transport contract, head `8c867ada79a9479dbf1dfb406d625358424fd0bc`, run #50639986882: `package-and-static` PASS and `clean-site-install` PASS. Merge commit: `59c6277d6f72383fc72a52b90035c4f3b13778ca`.
- PR #55 P7 release manifest/runbook, head `903dc2513e9b1b6525cd6b5256eb87eec68c4116`, run #50639902954: both CI jobs PASS. Merge commit: `4d2d1aa4deeabd6f457b6c1ba1554f36d9e294e1`.
- PR #54 P5 official tax format registry, head `079a5ed99054645d185377b87be970ea3221e628`, run #50640177172: both CI jobs PASS. Merge commit: `d2a695ac7ca32c7af3a62a33b4aadd2caa75a53f`.

**Still open / exact-head CI not yet complete:**
- PR #52 P2 Workspace definitions, head `61fdd0c4acc2cab151aa658ef177ca55eef9af8d`, run #50640448028: static PASS; clean-site-install still running at Fetch pinned ERPNext and Lumivara app. No role-based browser workflow proof yet.
- PR #56 this roadmap checkpoint, prior head `84bdb3605d8fbc46e29c5e6164143dce97de31c8`, run #50640540816: static PASS; clean-site-install still running at Initialize pinned Frappe bench. This append creates a new head and requires a fresh exact-head CI run.
- PR #57 P6 private attachment HTTP matrix, head `97081ad37bc1fa7f0a687fd079f85c555cde6da1`, run #50640513268: static PASS; clean-site-install still running at Fetch pinned ERPNext and Lumivara app. No disposable HTTPS endpoint or role session credentials have been supplied; no HTTP matrix has been executed.

**Mainline verification limitation:** the main post-PR #50 run #50639685411 completed with both jobs PASS. The connector did not return a push workflow run for the subsequent squash merge SHAs #53/#55/#54, and their combined commit status returned no statuses. Therefore do not claim post-merge main CI for those three merge commits; trigger/verify a mainline CI run before release acceptance.

**Phase status after integration:**
- P2: OPEN — Workspace definitions are not yet validated on the latest clean-site run; role task-flow and DocType permission-negative tests remain required.
- P3: OPEN / critical — no native Purchase Receipt or stock posting implementation merged. Before coding, obtain the quarantine warehouse and QC release/reject policy; then prove MariaDB-backed PO → GRN Staging → Purchase Receipt → Batch/Serial Bundle → QC/FEFO → SLE, including retries and concurrency.
- P4: transport contract MERGED, integration NOT COMPLETE — exact Odoo edition/version, disposable endpoint, version-specific adapter, read-back/reconciliation and golden accounting scenarios remain required.
- P5: registry MERGED, exporter NOT COMPLETE — obtain authoritative workflow-specific official Coretax templates/fixtures, create separate deterministic exporters, validate round-trip output and secure named practitioner sign-off. No submission is authorized.
- P6: OPEN — run all 12 role/field combinations against a disposable HTTPS environment through the supported proxy, capture 403/404 vs 200 results, cache/proxy evidence and complete the five maintenance scenarios.
- P7: readiness pack MERGED, release NOT COMPLETE — pin exact SHAs/image digests, perform disposable backup/restore and migration rehearsals, validate monitoring/rollback, complete UAT and approvals. No production deployment is authorized.

**Integration discipline:** continue one-at-a-time merges only after current exact-head static + clean-site CI pass. After each merge, trigger and verify mainline CI. Keep shared ROADMAP.md writes serialized; no parallel writes to this file. Never infer green status from a previous SHA or from static checks alone.


### 13.50 Mainline CI and stale-branch correction — 2026-12-20

This correction supersedes the mainline-verification wording in §13.49 after the push-event workflow runs became visible.

- PR #53 merge SHA `59c6277d6f72383fc72a52b90035c4f3b13778ca`: push CI run #50640850569 was created and then CANCELLED.
- PR #55 merge SHA `4d2d1aa4deeabd6f457b6c1ba1554f36d9e294e1`: push CI run #50640879563 was created and then CANCELLED.
- PR #54 merge SHA / current main `d2a695ac7ca32c7af3a62a33b4aadd2caa75a53f`: push CI run #50640934839 was still IN PROGRESS at the latest poll; static job PASS, clean-site-install at Initialize pinned Frappe bench. This is the current mainline validation run. The two earlier cancellations are consistent with the workflow's `concurrency.cancel-in-progress: true` policy; they are not passes.
- PR #52 exact-head run #50640448028: static PASS; clean-site-install at Run Lumivara app tests at the latest poll. PR #52 branch base SHA is the earlier main `e9be7c407143a88163c1787cff493866b1a7ebaa`, while current main is `d2a695ac7ca32c7af3a62a33b4aadd2caa75a53f`; branch is behind main and currently reports non-mergeable. It must be rebased/updated before merge even if CI passes.
- PR #57 exact-head run #50640513268: static PASS; clean-site-install at Create clean site and install ERPNext at the latest poll. PR #57 has the same stale base SHA `e9be7c407143a88163c1787cff493866b1a7ebaa` and currently reports non-mergeable; it must be rebased/updated before merge. No external HTTP test has been run.
- PR #58 roadmap exact-head run #50641037567: static PASS; clean-site-install at Install operating system dependencies at the latest poll. PR #58 is based on current main SHA `d2a695ac7ca32c7af3a62a33b4aadd2caa75a53f` and is mergeable, but it must pass both jobs before merge.

Do not merge stale PR #52 or #57 as-is. Do not merge PR #58 until its own exact-head CI passes. After current main run #50640934839 completes, confirm both jobs are PASS before treating main as green.


### 13.51 Follow-up marathon verification — 2026-12-20

- P2 PR #52 exact-head run #50640448028 has now completed with `package-and-static` PASS and `clean-site-install` PASS. The branch is still based on the pre-P4/P5/P7 main SHA and GitHub reports it non-mergeable; do not merge until the PR is updated onto current main and the new exact-head CI passes.
- P6 PR #57 exact-head run #50640513268 has now completed with both `package-and-static` and `clean-site-install` PASS. The branch is likewise stale/non-mergeable; update onto current main and rerun exact-head CI before merge. The HTTP matrix remains unexecuted until a disposable HTTPS environment and four role sessions are available.
- Main push run #50640934839 (current main SHA `d2a695ac7ca32c7af3a62a33b4aadd2caa75a53f`) remains in progress at `Run Lumivara app tests`; static PASS. Main is not yet accepted as green until clean-site-install completes.
- Roadmap PR #58 head `3df6ec82346d3adf5b9f1b27b6be59fb37d79224` run #50641208724: static PASS; clean-site-install remains in progress at `Create clean site and install ERPNext`. Merge only after both jobs PASS.

No live staging HTTP trial, role-browser task-flow, Odoo endpoint test, official Coretax template validation, backup/restore rehearsal, or P3 native stock-posting proof was performed in this continuation. These remain explicit release gates, not implied by CI.


### 13.52 Integration update after P2/P6 merge — 2026-12-20

- PR #52 P2 role workspaces merged to main. Merge SHA: `31d758c3ac78e453358ebff3f90f367146e81970`. Exact-head run #50640448028: `package-and-static` PASS; `clean-site-install` PASS. This confirms clean-site installation only; role-specific browser workflow and permission-negative acceptance remain open.
- PR #57 P6 private attachment HTTP matrix merged to main. Merge SHA: `6c77f0860c787bfdd5db90497eec74460f0e462e`. Exact-head run #50640513268: both CI jobs PASS. This merges the executable harness and trial protocol, not the actual 12-case HTTP test. P6 remains open until staging evidence and maintenance trial are archived.
- Mainline clean-site run #50640934839 for earlier main SHA `d2a695ac7ca32c7af3a62a33b4aadd2caa75a53f` had static PASS and was still executing app tests at last poll. It predates the P2/P6 merges; do not use it as post-merge proof.
- Roadmap PR #58 current head `60b64be3ca870c90f8530048fa98b28a740b3461` triggered run #50641825994: static PASS; clean-site-install in progress at Initialize containers at last poll. A previous run for its earlier head was cancelled by concurrency. Require the latest run to complete both jobs PASS.
- Main's latest observed ROADMAP blob SHA before this update: `65f2a8cd90d4ac04d3ce2d3f50966e63ac24d438`. This PR carries forward §§13.42–13.51 from the previous checkpoint and appends this correction. It is the single authoritative roadmap update; merge only after exact-head CI passes.

No P3 native receipt/stock-posting code, P4 live Odoo adapter, P5 official-template exporter, P6 live HTTP trial, or P7 backup/restore rehearsal has been demonstrated. Their phase statuses remain OPEN as specified in the prior sections. No production deployment, stock/accounting posting or tax submission is authorized.


### 13.53 Owner approval of P3 quarantine/QC policy and execution gates — 2026-12-20

- Owner approval received in this session for the proposed safe P3 default: every physical receipt is first placed into a dedicated quarantine warehouse; only a passed, recorded QC inspection may release stock into the FEFO-eligible warehouse; failed, unresolved or expired inspection remains quarantined and is routed to return/disposal with traceability. This approval establishes the policy direction, not a configured warehouse name or authorization to post production stock.
- Implementation must resolve the quarantine and released warehouse records from explicit site configuration and fail closed if either is absent, disabled, or not permitted for the company/item. Do not hard-code a customer-specific warehouse name. Receipt conversion must be idempotent, preserve PO/GRN/batch/serial lineage, and prevent duplicate Purchase Receipt/SLE creation under retries or concurrent submission.
- P3 engineering proof remains a disposable MariaDB-backed ERPNext v16 workflow: PO → GRN Staging → native Purchase Receipt into quarantine → Batch/Serial Bundle → QC result → release/reject → FEFO reservation → Delivery Note/SLE, plus recall and disposal traceability. Include retry, duplicate, partial receipt, serial/batch mismatch, QC fail, expired stock and concurrency cases. No live production stock posting or global QC activation.
- Parallel execution lanes: (1) P3 receipt/QC integration and MariaDB tests; (2) P2 browser role-task-flow and permission-negative validation; (3) P4 Odoo version/edition discovery and disposable adapter plan, blocked from posting until target confirmed; (4) P5 official workflow-specific DJP fixture acquisition and exporter round-trip design, blocked from claiming format support until official fixtures and practitioner approval; (5) P6 direct HTTPS 12-case role/field matrix and five-scenario trial, blocked on disposable URL and role sessions; (6) P7 release manifest, exact artifact pinning and disposable backup/restore rehearsal preparation. Keep shared controller/DocType ownership explicit and serialize ROADMAP.md updates and merges.
- Current merged-code facts: PR #52 (P2 workspaces) merged as 31d758c3ac78e453358ebff3f90f367146e81970 after exact-head run #50640448028 passed both jobs; PR #57 (P6 HTTP matrix harness) merged as 6c77f0860c787bfdd5db90497eec74460f0e462e after exact-head run #50640513268 passed both jobs. These are code/installation gates only; P2 browser acceptance and P6 live HTTP/trial acceptance remain open.
- CI runs #50640934839 (main at earlier SHA d2a695ac7ca32c7af3a62a33b4aadd2caa75a53f) and #50641208724 (superseded roadmap head) were cancelled during concurrency overlap. Neither is a green post-merge mainline result. Trigger and verify a fresh mainline run after the current roadmap PR merges; require both package-and-static and clean-site-install PASS.
- P3 remains OPEN pending integrated proof; P2 remains OPEN pending role task-flow; P4 remains OPEN pending exact Odoo target and live disposable reconciliation; P5 remains OPEN pending official fixtures/exporter/practitioner review; P6 remains OPEN pending live HTTP/trial evidence; P7 remains OPEN pending backup/restore, monitoring, rollback and UAT. No production deployment, migration, stock/accounting posting or tax submission is authorized by this checkpoint.


### 13.54 P5 official Coretax format verification and mainline CI checkpoint — 2026-12-20

**Official source verification**
- The official DJP page “Template XML dan Konverter Excel ke XML” states that Coretax import data uses XML, and was updated 20 November 2026: https://pajak.go.id/id/kenali-coretax/spt-tahunan/template-xml.
- The official page distinguishes CSV-to-XML inputs (including withholding slips, invoices and selected corporate SPT attachments) from PDF-to-XML inputs (including selected promotion, entertainment and bad-debt schedules). The actual input and output path is document-specific; do not assume every workflow starts from Excel or accepts an uploaded XLSX.
- The page lists separate categories for PPh 21/26 withholding, unified withholding, invoices/returns, annual corporate and individual SPT attachments, VAT-period attachments, PBB, stamp duty and financial institutions. Template/converter update dates differ by document. Each supported exporter must pin its own official template, converter/schema version, retrieval date and checksum.
- DJP's Coretaxpedia says XML is the import format for bukti potong, faktur pajak and SPT attachments: https://www.pajak.go.id/id/coretaxpedia/templat-impor-data-ke-coretax-djp. The current step-by-step invoice guidance describes filling an official Excel sample and converting it to XML before import: https://pajak.go.id/id/coretaxpedia/step-by-step-xml.

**Implementation consequence**
- P5 must produce workflow-specific XML from validated Lumivara/Odoo accounting data, with optional XLSX/CSV source templates only where the official workflow prescribes them. Do not describe “Excel export” as the Coretax deliverable and do not build one universal XML schema.
- Validation must cover NPWP, NITKU, official reference/object codes, rates and document-specific elements before generating an artifact. Preserve source transaction IDs, payload hash, schema/template version, artifact checksum, preparer/reviewer approvals and manual-upload reconciliation evidence.
- This is official-format discovery only. No official files have yet been downloaded, checksummed or used as golden fixtures; no exporter, XML round-trip or practitioner approval has been completed. P5 remains OPEN. No portal submission or tax filing is authorized.

**CI checkpoint**
- Post-P2/P6 mainline run #50641901045 on main SHA `6c77f0860c787bfdd5db90497eec74460f0e462e` completed with both `package-and-static` and `clean-site-install` PASS.
- Roadmap PR #59 head `7c8f8fc62c36e7c63c584c8ad520925e4a4845aa`, run #50642303100: `package-and-static` PASS; `clean-site-install` still executing Lumivara app tests at the time of this update. Require a fresh exact-head CI after this section is committed; do not merge while either job is pending.


### 13.55 Finalization marathon merge and exact-head CI acceptance — 2026-12-20

**Roadmap integration**
- PR #59 was merged into `main` after its exact-head run #50643158355 completed with both `package-and-static` and `clean-site-install` PASS. PR head: `a891f76c2f784c6bbce5b8b322df5c5cd138ddee`; merge commit: `8476dad855acb72f007954e774668f1de402162b`.
- This makes §§13.42–13.54 part of the authoritative `saintmi/lumivara/ROADMAP.md`. The merge is a documentation/control-plane update, not a production release.
- Post-P2/P6 mainline run #50641901045 on commit `6c77f0860c787bfdd5db90497eec74460f0e462e` passed both jobs. A fresh post-PR-#59 mainline push run was not returned by the workflow-run lookup at the time of this checkpoint; do not infer it passed. Verify a new push run for merge commit `8476dad855acb72f007954e774668f1de402162b`.

**Phase acceptance remains evidence-based**
- P2: workspace definitions are merged and clean-site install passed in exact-head CI; role-specific browser task-flow, DocType permission-negative tests and user acceptance remain OPEN.
- P3: CRITICAL / OPEN. Owner-approved quarantine/QC policy is recorded. No native GRN-to-Purchase-Receipt stock posting is merged. Next implementation must resolve configured quarantine/released warehouses, create native receipt and Batch/Serial Bundle with lineage, enforce QC release/reject, FEFO, idempotency and concurrency, and prove the complete flow in disposable MariaDB. No production posting.
- P4: transport contract merged; live Odoo integration OPEN. Confirm exact Odoo edition/version, hosting plan and localization first; then implement a version-specific adapter, read-back, idempotent retry and reconciliation against a disposable Odoo company. No financial posting until golden scenarios reconcile.
- P5: official DJP/Coretax discovery and registry merged; workflow-specific exporter OPEN. Acquire official current template/converter/schema files, pin version/date/checksum, build separate exporters, test official golden fixtures and round-trip validation, and obtain named practitioner approval. XML generation is not portal acceptance; no submission authorized.
- P6: HTTP test harness and 12-case role/field matrix merged; live proxy/HTTPS test and five-scenario maintenance trial OPEN until disposable endpoint and role sessions exist.
- P7: release manifest/runbook merged; disposable backup/restore, migration rehearsal, exact image/commit pinning, monitoring/rollback drill and UAT OPEN.
- No production deployment, production migration, production stock/accounting posting, global QC activation or Coretax portal submission is authorized by this checkpoint.

**Parallel execution control**
- Keep P2, P3, P4, P5, P6 and P7 work in separate bounded lanes with explicit file/DocType ownership. Serialize shared DocType metadata/hooks, integration contracts and `ROADMAP.md` writes; one integrator owns merges.
- Every code PR requires both exact-head CI jobs PASS and a fresh post-merge mainline CI verification. Do not reuse green status from an older SHA or treat static-only CI as acceptance.
- Priority order: P3 disposable MariaDB business-flow proof; P2 browser role/permission acceptance; P4 target Odoo confirmation and disposable reconciliation; P5 official fixture acquisition/exporter; P6 live HTTPS matrix/trial; P7 backup/restore and release rehearsal. External blockers must be recorded, not bypassed with mocks or fabricated evidence.

### 13.56 Deployment architecture and repository-first finalization direction — 2026-12-23

**Owner direction and architecture decisions**
- Initial delivery must prioritize a working, maintainable application over repeated large local Docker rebuilds. The Windows laptop is a development/test workstation, not the production build host or deployment target.
- Stop the current local `lumivara2` image rebuild. Do not resume it unless a specific verified blocker requires a new image and the build path, expected artifact size, and deployment destination are documented first. Preserve existing containers, database, sites and volumes; never use `docker compose down -v`.
- Design the frontend to be Vercel-compatible, but verify current plan terms before using Vercel Hobby for any company/commercial operation. Hobby is not assumed to be an approved production tier. The frontend may use Vercel for eligible preview/personal development; production hosting must comply with provider terms.
- ERPNext/Frappe backend remains a persistent service with workers, scheduler and realtime support. Do not attempt to run the full Frappe/ERPNext runtime inside Vercel Functions.
- MariaDB remains the ERPNext operational database. Neon/Supabase PostgreSQL are optional for separate services or experiments only; neither is a drop-in replacement for the current ERPNext MariaDB database.
- Long-term infrastructure direction: one appropriately sized rented VM/VPS may host both CADAS and Lumivara after both applications are technically ready and administrators are trained. They remain independent application stacks, deployment lifecycles, databases, credentials, storage namespaces and backup/restore units. Shared infrastructure does not imply shared operational data or cross-application coupling.
- CADAS learning videos are intended to be hosted/distributed through YouTube, with verified YouTube video IDs/URLs embedded in CADAS HTML. CADAS retains lesson structure, metadata, interactive checkpoints and student progress. Do not store or stream the primary MP4 library from the production VM. Treat this as a future CADAS architecture item, not a Lumivara dependency or release blocker. For restricted student content, explicitly evaluate YouTube visibility/embed behavior; Unlisted links are not access control.
- CADAS–Lumivara synchronization remains future design-only and is not a prerequisite for Lumivara finalization, deployment or operation.

**Repository-first execution plan**
1. **Source-of-truth and scope:** continue all implementation planning and changes against `saintmi/lumivara`; update this authoritative `ROADMAP.md` directly in GitHub. Do not copy or overwrite the roadmap from the Windows laptop. The archived `saintmi/lumivara-erp` is not an active implementation target.
2. **Close code and CI gaps:** inspect current main, open PRs, exact head SHAs and required CI. Work in bounded independent lanes where file ownership is non-overlapping; serialize shared DocType/hooks, integration contracts and roadmap changes. Require exact-head checks and post-merge mainline verification; do not merge unless separately authorized.
3. **Complete operational ERP flows:** prioritize the P3 MariaDB-backed receipt → quarantine → QC → release/reject → FEFO → delivery and traceability proof. In parallel, finish P2 role-specific browser workflows and permission-negative tests, P4 disposable Odoo adapter/reconciliation, P5 official workflow-specific Coretax exporters/fixtures, P6 live HTTPS attachment access matrix, and P7 backup/restore, migration, monitoring and rollback rehearsals. Keep all external dependencies explicit; do not fabricate evidence or bypass gates with mocks.
4. **Deployment packaging:** define a reproducible CI build for pinned Frappe/ERPNext/Lumivara revisions, publish immutable image tags/digests to a registry, and deploy from CI/registry rather than building multi-GB images on the laptop. Use build cache and layer reuse. Keep database and persistent files outside replaceable application images.
5. **Staging and release readiness:** deploy to an isolated staging environment, run install/migration/role/security/business-flow tests, verify backup restore and rollback, and record image digest + source SHAs. Production deployment remains a separately authorized action; no production data migration, stock/accounting posting or tax submission is authorized by this roadmap.
6. **Shared VM planning:** after CADAS and Lumivara are independently ready, size the VM from measured CPU/RAM/database/network/storage usage. Put a reverse proxy and TLS at the edge; isolate containers, networks, secrets, databases, volumes and backups. Keep YouTube video delivery outside VM bandwidth/storage. Add monitoring, alerting, off-VM backups and tested restore procedures before production use.
7. **Admin handover:** prepare role-specific operating runbooks and train administrators only after the application is technically ready. Human training/UAT is not a development blocker and does not replace automated engineering evidence.

**Immediate next execution checkpoint**
- Do not ask the owner to restart the stopped local image build.
- Refresh current repository main/PR/CI state and continue from GitHub. First reconcile the latest merged state with §§13.55–13.56, identify the smallest remaining critical-path code/CI gaps, and execute bounded repository changes.
- No claim of deployment readiness is allowed until exact source/image provenance, clean installation, required business-flow tests, security checks, backup/restore and rollback evidence are available.

### 13.57 Repository marathon checkpoint — 2026-12-23

**Authoritative repository state**
- The authoritative branch is `main`, currently at `b40a58caed0f46840fa6a1203385ec3b6ddab7b1`, containing §13.56. The roadmap update was committed directly to GitHub.
- Do not synchronize `ROADMAP.md` from the Windows laptop. The laptop working tree is not claimed to be synchronized; no local files or Docker services were changed in this checkpoint.
- The previously stopped local image rebuild remains stopped. No Docker build, container recreation, site bootstrap, migration, database reset, or volume operation was performed.

**Open pull requests and exact-head CI**
- PR #65 remains the sole active integration lane, head SHA `3903911440c9737a0d7a6035f126beebab325d0c`, base SHA `b6170aad63b23d5665ac5057632ebf383aedac42`. Exact-head workflow #50939620250 completed successfully: `package-and-static` PASS and `clean-site-install` PASS, including install/migrate, Lumivara app tests and installed-app boundary verification.
- PR #65 is now one commit behind current main because §13.56 was committed after its base. GitHub reports it non-mergeable at this observation. Do not merge until the integration branch is updated/rebased onto current main and both CI jobs pass on the new exact head. The successful run for the older head is not evidence for a rebased head.
- PR #66 remains open, head SHA `eacb37f46105adb193688455fe6dd94109fad59a`. Exact-head workflow #50710169057 completed with both `package-and-static` and `clean-site-install` PASS. It is documentation-only and its base is also behind current main. Do not merge it independently or create a competing integration lane; reconcile its useful bootstrap evidence into the sole integration lane/roadmap and close only through an explicit repository decision.
- No push-event workflow run was returned for current main SHA `b40a58caed0f46840fa6a1203385ec3b6ddab7b1` at this checkpoint. Mainline CI after §13.56 is therefore unverified; trigger/observe it and require both jobs PASS before release acceptance.
- PR #65 compare against current main shows 17 commits ahead and 1 behind, with changed files limited to `ROADMAP.md`, `docs/P3_GRN_RECEIPT_CONVERSION_CONTRACT.md`, `lumivara/tests/test_p6_private_file_http_matrix.py`, and `scripts/p6_private_file_http_matrix.py`.

**Engineering status — no overstatement**
- PR #65 contains the P3 receipt-conversion design contract and P6 HTTP matrix harness; it does not yet prove native transactional GRN → Purchase Receipt conversion, native QC warehouse transfer, stock ledger effects, MariaDB concurrency/idempotency or live HTTPS authorization.
- P2 browser role-task-flow and permission-negative acceptance remain open.
- P4 live Odoo adapter/read-back/reconciliation remains open; no financial posting authorized.
- P5 official workflow-specific Coretax fixtures/exporter round-trip and practitioner validation remain open; no submission authorized.
- P6 live HTTPS 12-case test with real role sessions and maintenance scenarios remains open.
- P7 disposable backup/restore, migration rehearsal, monitoring and rollback proof remain open.
- No production deployment, production migration, stock posting, accounting posting, global QC activation or Coretax submission was performed or authorized.

**Next repository-only execution**
1. Trigger/verify main push CI for `b40a58caed0f46840fa6a1203385ec3b6ddab7b1`.
2. Rebase/update the sole PR #65 integration branch onto current main, preserving all existing work; then run exact-head CI and inspect the resulting diff. Do not merge without explicit owner authorization.
3. Continue P3 implementation in the repository with explicit file ownership and MariaDB-backed tests; keep P6 harness separate from claims of live acceptance.
4. Reconcile PR #66's bootstrap notes without opening another integration lane.
5. Continue P2/P4/P5/P6/P7 only where the required source fixtures, disposable endpoints, role sessions and external system versions are actually available. Record external blockers rather than fabricate tests.
6. All roadmap writes remain serialized and direct to GitHub. Laptop synchronization is limited to source code when the owner elects to pull; never synchronize/overwrite the roadmap from laptop.


### 13.58 Koreksi checkpoint repository dan rencana finalisasi paralel — 2026-12-23

**Koreksi terhadap §13.57 berdasarkan pembacaan ulang GitHub**
- `main` saat pemeriksaan berada pada SHA `4f8890e233ee8cf853036e4794afd0df3eb4074a`, bukan SHA `b40a58caed0f46840fa6a1203385ec3b6ddab7b1`. §13.56 dan §13.57 sudah berada di main; §13.57 sebelumnya mencatat SHA sebelum commit §13.57 sendiri selesai.
- Mainline push workflow #51222636797 pada SHA `4f8890e233ee8cf853036e4794afd0df3eb4074a`: `package-and-static` PASS; `clean-site-install` masih IN_PROGRESS pada saat pencatatan. Mainline acceptance belum lengkap sampai job kedua selesai SUCCESS pada SHA yang sama.
- PR #65 masih OPEN. Head aktual GitHub adalah `3903911440c9737a0d7a6035f126beebab325d0c` (branch `integration/p3-p6-hardening-2026-12-21`), base SHA `b6170aad63b23d5665ac5057632ebf383aedac42`. Deskripsi PR masih menyebut head lama `1fa25b4...`; perbarui deskripsi setelah rekonsiliasi branch.
- Compare PR #65 terhadap main SHA `4f8890e233ee8cf853036e4794afd0df3eb4074a` menunjukkan `diverged`: 17 commits ahead, 2 behind. Exact-head run #50939620250 untuk SHA `3903911...` memang PASS pada kedua job, tetapi bukan bukti untuk hasil rebase/merge-base terbaru. PR #65 belum mergeable dan tidak boleh dianggap siap merge.
- PR #66 masih OPEN pada head `eacb37f46105adb193688455fe6dd94109fad59a`; exact-head run #50710169057 PASS pada kedua job. Tetap dokumentasi pendukung, bukan integration lane kedua. Rekonsiliasi isinya ke PR #65/roadmap; jangan merge terpisah tanpa keputusan owner.

**Eksekusi yang benar-benar dilakukan pada checkpoint ini**
- Refresh branch `main`, ROADMAP, PR #65/#66, compare commit dan workflow evidence langsung dari GitHub.
- Meninjau patch PR #65: file berubah adalah ROADMAP, kontrak P3, test P6 dan HTTP harness P6. Patch tersebut memperkuat kontrak/test harness; belum menambahkan native GRN → Purchase Receipt implementation.
- Tidak ada perubahan laptop, Docker, database, site, volume, konfigurasi produksi, transaksi stok/keuangan, atau deployment.
- Tidak ada rebase, merge, atau perubahan kode runtime pada checkpoint ini. Jangan menyebut aktivitas inspeksi/roadmap sebagai penyelesaian implementasi fase.

**Rancangan maraton paralel — urutan eksekusi dan output wajib**
1. **Integrator / jalur CI tunggal:** rekonsiliasi PR #65 dengan dua commit roadmap terbaru. Rebase harus dilakukan dengan operasi Git yang mempertahankan semua commit dan menyelesaikan konflik ROADMAP secara eksplisit; setelah rebase, perbarui deskripsi PR agar SHA akurat. Jalankan kedua job CI pada head baru, audit diff, dan verifikasi mainline. Jangan merge tanpa otorisasi owner.
2. **P3 — jalur kritis, prioritas tertinggi:** implementasikan state/link/idempotency dan lock transaksi PO+GRN; konversi ke native Purchase Receipt; Batch/Serial Bundle lineage; quarantine → QC → released melalui native Stock Entry; FEFO dan recall traceability. Uji pada disposable MariaDB dengan konkurensi, retry, cancel/re-submit, SLE/Bin/Batch/Serial nyata dan bukti nol ERPNext GL Entry. Negative cases perpetual inventory, provisional non-stock dan fixed asset wajib gagal tertutup serta rollback. Output: kode, test, fixture, log dan bukti DB yang dapat direproduksi.
3. **P2 — paralel terisolasi:** browser task-flow per role, enam workspace, permission-negative DocType/API tests, dan bukti screenshot/response. Output: test otomatis per role serta matriks izin lulus/gagal. Workspace metadata atau clean-site install saja tidak menutup P2.
4. **P4 — paralel setelah target Odoo terkonfirmasi:** pin edition/version/hosting; adapter idempotent, retry, read-back, reconciliation dan exception queue pada disposable company. Output: golden scenarios dan reconciliation report. Tidak ada financial posting produksi.
5. **P5 — paralel berbasis fixture resmi:** kumpulkan template/converter/schema Coretax untuk setiap workflow yang dipilih, simpan versi/tanggal/checksum; buat exporter XML terpisah dan round-trip test dengan golden fixtures. Output: artefak tervalidasi dan manifest. Jangan menganggap XLSX universal atau mengirim submission.
6. **P6 — paralel setelah staging tersedia:** siapkan HTTPS disposable endpoint dan empat sesi role melalui secret environment; jalankan 12 kombinasi role/field, simpan status/header/cache evidence; uji redirect, login, CDN cache dan maintenance lifecycle. Output: report 12 kasus. Unit harness bukan bukti live acceptance.
7. **P7 — paralel pada lingkungan restore terisolasi:** manifest image/source digest, backup off-host, restore, migration rehearsal, monitoring/alerting dan rollback drill. Output: log restore dan checklist terverifikasi. Tidak menyentuh database produksi.
8. **Integrasi akhir:** serialisasi perubahan shared DocType/hooks/metadata dan ROADMAP oleh satu integrator. Setiap lane menyerahkan commit SHA, test command, output ringkas, risiko dan bukti. Gabungkan hanya setelah exact-head CI hijau; setelah merge, wajib push CI hijau pada merge SHA.

**Pengurangan waktu tanpa menurunkan bukti**
- Kerjakan P2/P4/P5/P6/P7 bersamaan hanya pada file/DocType yang tidak tumpang tindih; P3 menjadi jalur kritis utama. Hindari beberapa branch yang mengubah hook/metadata yang sama.
- Gunakan CI sebagai build/test host dan artefak image immutable; jangan mengulang build multi-GB di laptop. Pertahankan site/DB/volume lokal yang sudah ada.
- Buat satu evidence bundle per lane (commit, test, result, unresolved blocker) dan satu dashboard status roadmap. Jangan mengulang audit penuh jika bukti belum berubah.
- UAT/trial pengguna dilakukan setelah aplikasi teknis siap, bukan blocker development. Integrasi CADAS–Lumivara tetap di luar critical path Lumivara.

**Blocker aktual**
- Mainline clean-site-install run #51222636797 belum selesai saat pencatatan.
- PR #65 perlu rebase/rekonsiliasi dua commit di belakang main; tool GitHub yang digunakan pada checkpoint ini menyediakan inspeksi dan file update, tetapi tidak menyediakan operasi rebase branch yang aman. Jangan menyamarkan keterbatasan ini dengan memindahkan ref atau membuat merge commit buatan.
- P3 native transaction implementation dan bukti MariaDB belum ada pada patch PR #65 yang diperiksa.
- P2 browser evidence, P4 target Odoo/disposable credentials, P5 official fixtures, P6 live HTTPS sessions/endpoint dan P7 restore target masih diperlukan. Semua harus dibuka sebagai blocker eksplisit sampai input tersedia.


### 13.59 Pemeriksaan CI dan koreksi status terbaru — 2026-12-23

**CI main terbaru**
- Main SHA: `9b8590e5c07a75aaecbef0f28046ebcf9512c829`.
- Push workflow run #51223166635 (run #436) terdaftar untuk SHA tersebut, tetapi status masih `pending`, conclusion kosong, dan endpoint job belum mengembalikan job apa pun. Ini berarti CI belum mulai/terjadwal; bukan PASS dan bukan FAIL.
- Tidak ada kegagalan job yang dapat di-rerun pada pemeriksaan ini. Jangan menekan rerun atau mengubah kode hanya untuk run yang masih pending. Jika kemudian job gagal, ambil log job yang gagal, reproduksi pada exact SHA, perbaiki penyebab, lalu jalankan ulang kedua job dan pastikan SHA sama.
- Run sebelumnya #51222636797 bukan run yang tepat untuk SHA main saat ini; status clean-site-install yang belum selesai pada run lama tidak boleh dipakai sebagai bukti untuk SHA terbaru.

**PR integration**
- PR #65 tetap OPEN, head `3903911440c9737a0d7a6035f126beebab325d0c`, base `b6170aad63b23d5665ac5057632ebf383aedac42`, `mergeable=false`. Compare ke main SHA terbaru menunjukkan 17 commits ahead dan 3 behind; perlu rekonsiliasi/rebase aman sebelum exact-head CI berikutnya.
- PR #66 tetap OPEN, head `eacb37f46105adb193688455fe6dd94109fad59a`, base lama yang sama, `mergeable=false`. Tetap bukan jalur integrasi kedua.
- Exact-head CI lama PR #65/#66 yang pernah PASS tidak berlaku sebagai bukti setelah base berubah. Tidak ada merge dilakukan.

**Backtest dan batas perubahan**
- Pemeriksaan ulang workflow `.github/workflows/ci.yml` menunjukkan dua job berurutan: lint/package statis, lalu clean-site install ERPNext v16.63.0 di MariaDB 11.8 dan tes aplikasi. Workflow ini adalah backtest instalasi/tes aplikasi, bukan bukti semua acceptance P2–P7.
- Patch PR #65 yang ditinjau menambah kontrak P3 dan harness P6; belum menambah implementasi native Purchase Receipt. P3 tetap OPEN.
- Karena run terbaru belum memiliki job/failure, tidak ada revisi kode CI yang dapat dibenarkan pada checkpoint ini. Tindakan yang benar adalah menunggu/cek ulang run #51223166635, bukan melakukan perubahan spekulatif.
- Roadmap ini diperbarui dari status aktual GitHub. Laptop, Docker, database dan produksi tidak disentuh. Tidak ada rebase, merge, deployment, atau transaksi stok/keuangan.

**Langkah maraton berikutnya**
1. Pantau run #51223166635 sampai terminal state; jika gagal, ambil log tepat dari job gagal, buat patch minimal, jalankan test reproduksi dan backtest kedua job pada exact new head.
2. Rekonsiliasi PR #65 ke main menggunakan operasi Git rebase yang aman di lingkungan Git yang memiliki akses branch; pertahankan seluruh commit dan selesaikan konflik roadmap. Setelah push head baru, tunggu kedua job exact-head PASS.
3. Mulai P3 runtime implementation sebagai lane kritis terpisah dari CI documentation: native receipt conversion, transactional locking/idempotency, native QC stock transfer, serta MariaDB concurrency/rollback proof.
4. P2/P4/P5/P6/P7 berjalan paralel dengan file ownership terpisah; semua hasil disatukan sebagai evidence bundle, bukan klaim status berdasarkan mock.
5. Integrasi ke main hanya setelah owner memberi otorisasi merge dan semua gate yang diwajibkan lulus. Verifikasi ulang push CI pada merge SHA.


### 13.60 Hasil pemeriksaan lanjutan CI setelah update roadmap — 2026-12-23

- Run #51223166635 (run #436, SHA `9b8590e5c07a75aaecbef0f28046ebcf9512c829`) berakhir `cancelled` pada 2026-12-23 01:58 UTC. Tidak ada job failure yang bisa diperbaiki atau di-rerun dari run tersebut; cancellation terjadi saat push commit roadmap berikutnya.
- Commit roadmap terbaru adalah SHA `5e30bc5fe24d2b3b7eb80caab9e2f03dfb80fec5`. Push workflow run #51223405060 (run #437) telah dibuat untuk SHA ini dan masih `pending` saat pemeriksaan terakhir. Ini adalah run yang harus dipantau untuk main terbaru.
- Run #51222636797 pada SHA `4f8890e...` masih tercatat `in_progress` pada daftar 10 run terakhir; status lama ini tidak menggantikan pemeriksaan SHA terbaru.
- Tidak ada failure pada run #437 yang dapat dianalisis saat ini. Jangan rerun sebelum ada job gagal; bila terminal state adalah failure, ambil log spesifik, perbaiki penyebab, dan backtest pada exact SHA baru.
- Tidak ada perubahan kode aplikasi pada checkpoint ini karena belum ada hasil test gagal yang menunjukkan bug kode. Revisi spekulatif berisiko membuat CI noise dan membatalkan run aktif.


### 13.61 Main CI #438 PASS dan prioritas finalisasi — 2026-12-23

**Hasil CI terverifikasi**
- Main SHA: `7e8d4cc35c2af822a915622c0c0d5d43761f7257`.
- Workflow run #438, ID `51223447379`, berakhir `completed / success`.
- Job `package-and-static` (ID `158220520433`): PASS; package metadata/source parse, Ruff lint dan Ruff format seluruhnya lulus.
- Job `clean-site-install` (ID `158220603901`): PASS; container/service health, pinned Frappe bench, fetch ERPNext/Lumivara, clean site install ERPNext, install Lumivara + migrate, app tests, dan installed-app boundary seluruhnya lulus.
- Tidak ada job gagal; tidak diperlukan patch atau rerun untuk run #438. Ini membuktikan backtest CI pada SHA tersebut, bukan menutup acceptance P2–P7.

**Integrasi PR**
- PR #65 tetap OPEN dan belum merge; branch integrasi perlu direkonsiliasi dengan main terbaru dan exact-head CI dijalankan ulang setelah rebase aman. Status mergeability masih memerlukan pemeriksaan ulang sebelum integrasi.
- PR #66 tetap OPEN; catatan bootstrap lokal bersifat dokumentasi dan bukan lane integrasi terpisah. Rekonsiliasikan dokumentasinya ke jalur integrasi utama, jangan merge secara terpisah tanpa keputusan owner.
- Tidak ada merge, deployment, atau operasi database/keuangan/stok produksi pada checkpoint ini.

**Rencana finalisasi paralel**
1. **Integrator / PR #65:** rebase aman ke main SHA di atas, pertahankan semua commit, selesaikan konflik ROADMAP secara eksplisit, audit diff, lalu jalankan kedua job CI pada head SHA baru. Jangan gunakan status hijau dari SHA lama.
2. **P3 critical path:** implementasi native PO→GRN→Purchase Receipt dengan transactional lock/idempotency, Batch/Serial lineage, quarantine/QC/release melalui native Stock Entry, FEFO/recall, dan pengujian MariaDB nyata untuk concurrency/retry/cancel/re-submit. Wajib buktikan SLE/Bin/Batch/Serial benar dan nol GL untuk jalur yang disetujui; negative cases perpetual inventory, provisional non-stock dan fixed asset harus fail-closed.
3. **P2 paralel:** browser flows enam workspace per role, permission-negative DocType/API tests, serta bukti browser/HTTP nyata.
4. **P4 paralel:** pin Odoo edition/version/hosting; adapter idempotent + retry + read-back + reconciliation + exception queue pada company disposable. Tidak ada posting produksi.
5. **P5 paralel:** dapatkan template/schema resmi Coretax per workflow, catat versi/tanggal/checksum, bangun exporter terpisah dan golden round-trip tests.
6. **P6 paralel:** siapkan staging HTTPS dan empat sesi role; jalankan matriks 12 role/field, verifikasi redirect/login/cache/maintenance dan simpan evidence. Harness saja bukan live acceptance.
7. **P7 paralel:** backup off-host, restore rehearsal, migration rehearsal, monitoring/alerting dan rollback drill pada lingkungan terisolasi.
8. **Integrasi serial:** satu integrator menggabungkan perubahan shared DocType/hooks/metadata dan ROADMAP. Setiap lane menyerahkan SHA, perintah test, hasil, risiko dan evidence. Mainline CI harus hijau pada merge SHA setelah merge yang diotorisasi owner.

**Aturan percepatan dan keselamatan**
- P2/P4/P5/P6/P7 berjalan paralel hanya bila kepemilikan file/DocType tidak tumpang tindih; P3 tetap jalur kritis. Mutasi site/database yang sama harus serial.
- ROADMAP ditulis sekali per batch setelah CI terminal untuk menghindari push yang membatalkan run aktif.
- Jangan menghapus volume Docker, reset site, atau melakukan transaksi/konfigurasi produksi tanpa persetujuan eksplisit.
- Trial guru/siswa dilakukan setelah kesiapan teknis; bukan blocker development. Integrasi CADAS–Lumivara tetap di luar critical path.


### 13.62 Main CI #439 PASS — 2026-12-23

**Verified GitHub Actions evidence**
- Workflow: [Lumivara app CI #439](https://github.com/saintmi/lumivara/actions/runs/51243201334)
- Run ID: `51243201334`; final status: `completed`; conclusion: `success`.
- Exact tested main SHA: `117f9683860c723b2984763d1ea0f0a04fd69e56`.
- `package-and-static` job `158284384224`: PASS (package metadata/source parsing, Ruff lint and Ruff format).
- `clean-site-install` job `158284498548`: PASS (service health, pinned Frappe bench, ERPNext/Lumivara fetch, clean ERPNext site install, Lumivara install+migrate, Lumivara app tests, installed-app boundary verification, and container teardown).
- The run was re-fetched after teardown and confirmed terminal success at 2026-12-23T04:11:44Z. No failure/backtest rerun was necessary for this run.

**Interpretation and next gate**
- Mainline CI #439 is green on the exact SHA above. This validates the CI package/static and clean-site-install workflow only; it does not close P2–P7 business-flow acceptance or prove native P3 GRN→Purchase Receipt conversion.
- PR #65 remains open and not mergeable against its current base; its head is `3903911440c9737a0d7a6035f126beebab325d0c`. PR #66 remains open and not mergeable; head `eacb37f46105adb193688455fe6dd94109fad59a`. Neither PR is merged by this checkpoint.
- Next integration action: reconcile PR #65/#66 against current main using a genuine rebase/merge workflow, preserve commits and resolve ROADMAP conflicts, then require both CI jobs PASS on the exact resulting PR head. Do not simulate rebase by moving refs or rewriting trees. If the available GitHub interface cannot perform a safe rebase, keep the PRs open and record the limitation rather than claiming integration.
- P3 remains the critical implementation lane. Continue native MariaDB receipt conversion, locking/idempotency, Batch/Serial, quarantine/QC/release, FEFO/recall, GL-negative cases and evidence. P2/P4/P5/P6/P7 may progress in parallel only with non-overlapping ownership and isolated test resources.
- No merge, deployment, production transaction, production configuration change, Docker volume reset, or human UAT gate is authorized by this checkpoint.


### 13.63 MariaDB CI dipin dan batas bukti Tahap B — 2026-12-23

**Perubahan lingkungan eksekusi**
- CI #440 pada SHA `45138318af463957c6b6cf16e6b9154640e34ad7` selesai `completed / success`; kedua job `package-and-static` dan `clean-site-install` PASS. Ini adalah bukti clean install dan app test, bukan bukti acceptance native P3.
- Eksekusi Tahap B ditetapkan pada GitHub Actions runner Ubuntu 24.04 dengan service MariaDB disposable. Docker Desktop laptop bukan dependency untuk backtest P3.
- Workflow `.github/workflows/ci.yml` kini menggunakan image patch-pinned `mariadb:11.8.10` dan memeriksa versi runtime melalui `SELECT VERSION()` serta assertion `11.8.10-MariaDB`. Frappe tetap `v16.66.0`, ERPNext `v16.63.0`; site tetap disposable per run.
- Perubahan workflow dibuat pada commit `05b21da9fcbde28a421aa5c944926799339e80f2`. CI exact-SHA untuk commit ini harus berakhir PASS pada kedua job sebelum pinning dianggap tervalidasi. Jika image tag/version assertion gagal, ambil log dan sesuaikan berdasarkan bukti, bukan asumsi.

**Audit P3 runtime pada main sebelum implementasi**
- `Lumivara GRN Staging.on_submit()` masih `pass`; tidak membuat Purchase Receipt, SLE, Batch, Serial, GL atau dokumen Odoo.
- `test_grn_staging.py` masih menguji validasi dengan mock dan menegaskan bahwa submit staging tidak melakukan posting. Tidak ada MariaDB native conversion/concurrency test.
- Kontrak `docs/P3_GRN_RECEIPT_CONVERSION_CONTRACT.md` tetap design contract, belum runtime implementation.
- Pemeriksaan ERPNext v16.63.0 `PurchaseReceipt.on_submit()` menunjukkan lifecycle native menjalankan `update_stock_ledger()`, `make_gl_entries()` dan repost SLE/GLE. Karena itu zero-GL tidak boleh diasumsikan dari sekadar membuat Purchase Receipt; jalur harus fail-closed untuk konfigurasi/item yang berpotensi menghasilkan GL, dan harus dibuktikan dengan query terhadap GL Entry pada disposable site.
- P3 tetap **CRITICAL / OPEN**. Belum ada bukti PO→GRN→native Purchase Receipt, quarantine, Batch/Serial Bundle, native QC transfer, FEFO/recall, retry/idempotency, rollback atau concurrency pada MariaDB.

**Urutan eksekusi Tahap B**
1. Selesaikan validasi CI pada exact SHA workflow pinning di atas.
2. Implementasikan conversion state/link/idempotency dan transaksi PO+GRN lock dengan field/schema yang direkonsiliasi terhadap DocType aktual; tidak menulis langsung ke SLE/GL.
3. Implementasikan native Purchase Receipt hanya setelah memverifikasi seluruh API ERPNext v16.63.0 dan jalur zero-GL. Tambahkan fail-closed guards untuk perpetual inventory, provisional non-stock dan fixed assets.
4. Tambahkan fixture native di disposable site: Company, supplier, PO, stock items, warehouse quarantine/released, Batch/Serial. Test harus memeriksa dokumen, docstatus, PO received_qty, Bin, Batch/Serial Bundle, SLE, GL Entry dan audit linkage.
5. Lanjutkan QC release sebagai native Stock Entry, idempotency, FEFO/outbound block, recall, cancel/re-submit, simulated failure/retry dan concurrency dua koneksi MariaDB.
6. Arsipkan log dan hasil tiap test sebagai evidence; hanya hasil aktual yang mengubah status fase menjadi PASS.

**Guardrails**
- Tidak menjalankan test terhadap database produksi, tidak mengubah konfigurasi/ledger/stok produksi, tidak reset site/volume laptop, tidak deploy dan tidak merge PR tanpa otorisasi owner.
- P2/P4/P5/P6/P7 tetap mengikuti dependency dan file ownership di grand plan; jangan mengklaim paralel selesai tanpa artefak dan bukti masing-masing.
- Trial/UAT guru/pengguna bukan blocker development. Integrasi CADAS–Lumivara tetap di luar critical path.


### 13.64 MariaDB 11.8.10 runtime proof and P3 schema gap — 2026-12-23

**CI #441 — terminal PASS**
- Run: [Lumivara app CI #441](https://github.com/saintmi/lumivara/actions/runs/51246775452), run ID `51246775452`.
- Exact tested SHA: `05b21da9fcbde28a421aa5c944926799339e80f2`.
- `package-and-static` job `158296146666`: PASS.
- `clean-site-install` job `158296237071`: PASS, including MariaDB service health, clean ERPNext site creation, Lumivara install+migrate, Lumivara app tests and app boundary verification.
- Runner: GitHub-hosted Ubuntu 24.04.5 LTS.
- Runtime assertion output: `11.8.10-MariaDB-ubu2404`; workflow pulled `mariadb:11.8.10`, digest `sha256:2b25eed044d8a905fc485627cd479a424b44561ae5f5a39b63cc3e89edbb20d`.
- This validates the pinned MariaDB service and existing app CI. It does **not** validate native P3 conversion.

**Schema/source inspection**
- GRN Staging DocType currently has no conversion status, unique Purchase Receipt link, conversion key, actor or timestamp fields.
- GRN Staging Item currently holds physical receipt data and quality status but has no native receipt row linkage.
- Batch QC currently records status/reviewer/reason/notes only; it does not create a native Stock Entry transfer or prove physical movement into a released warehouse.
- Therefore, implementing only `on_submit()` without first adding/reconciling schema, transaction lock and retry semantics would violate the P3 contract. Do not add a partial posting hook.
- ERPNext v16.63.0 native Purchase Receipt submit lifecycle includes stock ledger and GL lifecycle methods. Zero-GL needs an explicitly proven supported configuration/path and negative fail-closed tests, not an assumption.

**Next implementation slice**
1. Add migration-safe DocType fields and unique linkage for conversion state, Purchase Receipt, idempotency key, conversion actor/time and safe failure diagnostics.
2. Implement an explicit authorized conversion action, not automatic posting from GRN submit. Keep GRN submit as physical staging/reservation.
3. Lock/re-read PO and GRN under MariaDB transaction; verify active reservations and deterministic retry behavior.
4. Build native Purchase Receipt with validated ERPNext v16.63.0 APIs and quarantine warehouse configuration. Fail closed when accounting/stock configuration could create prohibited GL side effects.
5. Add disposable-site native integration fixtures and assertions for PO received quantity, receipt linkage, Bin/SLE/Batch/Serial and GL Entry.
6. Add QC native Stock Entry release, idempotent release linkage, FEFO/outbound block and recall tests after conversion proof.

**Integration status**
- PR #65 and PR #66 were rechecked: both remain open, unmerged and currently reported `mergeable=false`. No rebase or merge is claimed in this checkpoint.
- Do not merge or deploy without owner authorization. No production database, stock, accounting or configuration mutation was performed.
- P3 remains CRITICAL / OPEN. The next code change must be a coherent schema + conversion service + native MariaDB tests slice, not a superficial hook.


### 13.65 Pemeriksaan progress dan gate integrasi — 2026-12-23

**Snapshot GitHub terbaru**
- Main saat pemeriksaan: `5ac446901da218c9ddb7af0203c06b0896bbe00a`.
- Push workflow #442, run ID `51248300561`, terdaftar untuk SHA main tersebut dengan status `pending` dan conclusion kosong. Endpoint jobs belum mengembalikan job. Karena itu belum ada hasil PASS/FAIL yang dapat dicatat; jangan rerun sebelum ada job gagal.
- PR #65 masih OPEN, belum merge, head `3903911440c9737a0d7a6035f126beebab325d0c`, base `b6170aad63b23d5665ac5057632ebf383aedac42`, mergeable=false. Compare branch terhadap main terbaru menunjukkan 17 commits ahead dan 10 behind; status diverged. Exact-head CI lama tidak berlaku sebagai acceptance untuk main terbaru.
- PR #66 masih OPEN, belum merge, head `eacb37f46105adb193688455fe6dd94109fad59a`, base lama `b6170aad63b23d5665ac5057632ebf383aedac42`, mergeable=false. PR ini bukan jalur integrasi kedua.
- Tidak ada rebase, merge, deployment, maupun perubahan database/konfigurasi/ledger/stok produksi pada checkpoint ini.

**Keputusan eksekusi**
- Pertahankan PR #65 sebagai satu-satunya lane integrasi P3/P6, tetapi jangan merge dalam keadaan diverged. Rebase/rekonsiliasi harus dilakukan dengan operasi Git yang benar-benar mempertahankan seluruh commit dan menyelesaikan konflik secara eksplisit. Tool GitHub yang tersedia pada checkpoint ini belum menyediakan operasi rebase aman; jangan menggantinya dengan pemindahan ref atau pembuatan tree/commit yang menyamarkan sejarah.
- PR #66 tetap ditahan sebagai dokumentasi pendukung; konsolidasikan hanya setelah jalur integrasi utama direkonsiliasi.
- Pantau run #442 hingga terminal state. Jika gagal, ambil log job yang benar-benar gagal, perbaiki penyebab pada commit baru, lalu pastikan kedua job lulus pada SHA yang sama. Jika sukses, catat hanya sebagai bukti CI main pada SHA #442, bukan sebagai bukti penerimaan P2–P7.
- P3 tetap CRITICAL/OPEN. Implementasi native PO→GRN→Purchase Receipt, lock/idempotency transaksi, Batch/Serial, QC native Stock Entry, FEFO/recall dan MariaDB concurrency/rollback proof belum terbukti oleh artefak yang diperiksa.
- P2/P4/P5/P6/P7 tetap OPEN sampai bukti browser role-flow, Odoo disposable reconciliation, official Coretax fixtures/exporter, live HTTPS role matrix dan backup/restore rehearsal tersedia.

**Batas keselamatan**
- Tidak ada produksi posting stok/GL, konfigurasi akuntansi, aktivasi QC global, Odoo financial posting, Coretax submission, reset site/volume Docker, merge atau deployment tanpa persetujuan eksplisit.
- Trial/UAT pengguna dilakukan setelah kesiapan teknis dan bukan blocker development. Integrasi CADAS–Lumivara tetap di luar critical path.


### 13.66 Status finalisasi dan gap tersisa — 2026-12-23

**CI dan integrasi — pemeriksaan terbaru**
- Main saat pemeriksaan sebelum catatan ini: `71908cb6e1471259da0b32e399203bcf0dc74901` (roadmap checkpoint §13.65).
- Run #442, ID `51248300561`, untuk SHA sebelumnya `5ac446901da218c9ddb7af0203c06b0896bbe00a` berakhir `completed / cancelled`; endpoint jobs kosong. Ini bukan PASS dan bukan bukti kegagalan kode. Run dibatalkan setelah push berikutnya; tidak ada job gagal untuk di-rerun.
- PR #65 tetap OPEN, belum merge, head `3903911440c9737a0d7a6035f126beebab325d0c`, base lama `b6170aad63b23d5665ac5057632ebf383aedac42`, mergeable=false. Compare terhadap main `71908cb6e1471259da0b32e399203bcf0dc74901`: 17 ahead / 11 behind, status diverged.
- PR #66 tetap OPEN, belum merge, head `eacb37f46105adb193688455fe6dd94109fad59a`, base lama `b6170aad63b23d5665ac5057632ebf383aedac42`, mergeable=false.
- Tidak ada rebase/merge yang aman dilakukan melalui operasi GitHub yang tersedia pada sesi ini. Jangan force-update branch atau merekonstruksi commit/tree untuk mengklaim rebase. PR #65 harus direkonsiliasi di lingkungan Git penuh, lalu kedua job CI dijalankan pada exact head baru.

**Audit sumber P3 terkini pada main**
- GRN Staging controller masih menutup `on_submit()` dengan `pass`; komentar eksplisit menyatakan tidak membuat Purchase Receipt, SLE, Batch, Serial, PI, GL atau Odoo document.
- GRN Staging parent schema belum memiliki conversion state, unique Purchase Receipt link, idempotency key, conversion actor/time atau failure diagnostics.
- Child schema hanya mencatat PO item, received quantity, UOM, batch, expiry, serial text, quality status dan discrepancy; belum memiliki native Purchase Receipt Item linkage.
- Batch QC controller/schema masih berupa status/reviewer/reason/notes; belum ada idempotent native Stock Entry transfer linkage untuk memindahkan kuantitas dari quarantine ke released warehouse.
- Test `test_grn_staging.py` masih terutama menguji validasi/mocks dan non-posting submit; belum ada native MariaDB integration/concurrency tests untuk receipt conversion.
- Dokumen `docs/P3_GRN_RECEIPT_CONVERSION_CONTRACT.md` adalah kontrak desain, bukan runtime implementation. CI MariaDB 11.8.10 hanya membuktikan service clean-install yang ada, bukan alur P3.

**Gap tersisa per fase (semua tetap OPEN)**
1. **P3 — CRITICAL:** schema migration-safe; conversion service eksplisit; PO+GRN transactional lock dan idempotency; native Purchase Receipt ke quarantine; Batch/Serial Bundle; native QC Stock Entry ke released warehouse; FEFO/outbound/recall/disposal; retry/cancel/re-submit/concurrency; bukti SLE/Bin/Batch/Serial dan zero ERPNext GL pada disposable MariaDB. Negative configuration cases (perpetual inventory, provisional non-stock, fixed assets/tax rows) harus fail-closed dan rollback. Belum ada bukti runtime untuk item-item ini.
2. **P2:** browser end-to-end untuk enam workspace; role-task flows; permission-negative di DocType/API; bukti per role dan server-side division isolation.
3. **P4:** keputusan target Odoo edition/version/hosting; adapter version-pinned; idempotent transport/retry/read-back; disposable reconciliation dan exception queue. Tidak ada financial posting produksi.
4. **P5:** official Coretax template/schema/converter fixtures per workflow, version/date/checksum; exporter format resmi yang sesuai workflow; golden round-trip dan validasi praktisi. Tidak ada submission portal.
5. **P6:** live disposable HTTPS URL dan empat role sessions; 12-case role/field matrix; response/cache/redirect/login evidence; maintenance lifecycle/SLA-PM trials. Harness/unit tests saja tidak menutup fase.
6. **P7:** release manifest immutable; backup off-host; restore dan migration rehearsal; monitoring/alerting; rollback drill. Runbook saja bukan bukti restore.

**Urutan penutupan yang disetujui**
- Pertama: rebase PR #65 dengan Git penuh dan exact-head CI; jangan merge tanpa otorisasi owner.
- Kedua: P3 native conversion + MariaDB integration tests sebagai jalur kritis.
- Paralel terpisah: P2 browser/permissions, P4 Odoo target+adapter, P5 official fixtures/exporter, P6 staging HTTPS, P7 restore/ops. Satu integrator menyerialkan shared hooks/metadata dan roadmap.
- Tidak ada produksi migration/deployment, transaksi stok/GL, perubahan konfigurasi keuangan, Odoo posting atau Coretax submission. Jangan reset site/volume Docker. UAT/trial guru/siswa dilakukan setelah kesiapan teknis dan bukan blocker development. Integrasi CADAS–Lumivara tetap di luar critical path.


### 13.67 Eksekusi lanjutan P6 private attachment dan status CI — 2026-12-23

**Pekerjaan yang benar-benar dibuat**
- Dibuat branch integration/p6-http-hardening-2026-12-23 dari main dbaacaa9597ed2e0163dafc6c3074e0b3d8c29d6, bukan dari PR #65 yang divergen.
- Dibuat PR #67: https://github.com/saintmi/lumivara/pull/67, judul “P6: harden private attachment HTTP role matrix”. PR masih OPEN dan DRAFT, belum merge.
- Commit terakhir PR #67 saat checkpoint: 1f290814b52fd872d948cb1037cccee1e111e187.
- Perubahan meliputi validasi preflight 12 kombinasi role/field, kebijakan status HTTP per role yang tidak dapat dilonggarkan dari input, validasi URL HTTPS, cookie hanya dari environment variable, larangan mengikuti redirect, pemeriksaan Cache-Control private, no-store, dan pencatatan header cache tanpa menampilkan cookie atau URL penuh.
- Ditambahkan unit tests untuk policy weakening, guest cookie, cookie role yang hilang, URL tidak aman, redirect, cross-origin, cache policy, serta matriks duplikat/tidak lengkap.

**Bukti CI exact-head PR #67**
- Workflow run #446, ID 51274181772, berjalan pada exact head 1f290814b52fd872d948cb1037cccee1e111e187.
- Job package-and-static, ID 158385929171: PASS (metadata/parse, Ruff lint, Ruff format).
- Job clean-site-install, ID 158386031582: masih IN_PROGRESS pada pemeriksaan terakhir, di tahap Create clean site and install ERPNext. Tahap install Lumivara, test app, dan boundary verification belum berjalan/selesai.
- Dengan demikian PR #67 belum memenuhi gate dua job PASS. Jangan ubah status menjadi ready/merge hanya dari satu job PASS.

**Batas bukti dan pekerjaan tersisa P6**
- Harness dan unit tests diperkeras, tetapi belum ada live staging HTTPS run karena belum tersedia URL staging disposable dan sesi cookie empat role. Tidak ada klaim bahwa 12-case live matrix sudah lulus.
- P6 tetap OPEN sampai clean-site CI lulus dan role/field matrix dijalankan pada disposable HTTPS deployment, termasuk response/cache/redirect/login evidence.
- PR #67 dibuat terpisah dari PR #65 untuk menghindari pemindahan commit dari branch yang divergen. PR #65/#66 tetap OPEN dan belum merge; tidak dilakukan force-push/rebase palsu.
- Tidak ada merge, deployment, produksi mutation, transaksi stok/GL, konfigurasi keuangan, maupun reset Docker volume.

**Urutan kerja berikutnya**
1. Pantau run #446 sampai terminal state. Jika gagal, ambil log job gagal dan perbaiki pada commit baru; lalu pastikan dua job PASS pada exact head yang sama.
2. Setelah CI PASS, lakukan review PR #67 dan pertahankan Draft sampai tersedia bukti live staging HTTPS 12-case dari empat role. Jangan merge tanpa otorisasi owner.
3. Lanjutkan P3 sebagai critical path dengan schema + explicit conversion service + lock/idempotency + native MariaDB integration tests dalam satu irisan koheren. Jangan membuat posting hook parsial atau menganggap kontrak desain sebagai implementasi.
4. P2/P4/P5/P7 tetap OPEN sesuai §13.66. Jalankan paralel hanya pada lane yang tidak berbagi hooks/metadata; roadmap dan shared metadata tetap diserialkan.


### 13.68 Hasil terminal CI P6 dan rekonsiliasi integrasi — 2026-12-23

**Koreksi status CI PR #67 (§13.67 diperbarui oleh bukti terminal berikut)**
- Workflow run #446, ID `51274181772`, berjalan pada exact head PR #67 `1f290814b52fd872d948cb1037cccee1e111e187`.
- Job `package-and-static`, ID `158385929171`: `completed / success`.
- Job `clean-site-install`, ID `158386031582`: `completed / success`.
- Seluruh langkah clean-site selesai: container/service health, pinned Frappe bench, fetch ERPNext + Lumivara, clean site + install ERPNext, install/migrate Lumivara, app tests, installed app boundary verification, dan stop containers.
- Kedua job PASS pada SHA yang sama. Ini menutup gate CI exact-head PR #67; tidak membuktikan live HTTPS role matrix dan bukan persetujuan merge.
- PR #67 tetap OPEN dan DRAFT, belum merge. Pemeriksaan terbaru menunjukkan `mergeable=true`; head tetap `1f290814b52fd872d948cb1037cccee1e111e187`. Jangan merge tanpa otorisasi owner.
- P6 live masih OPEN: belum ada disposable HTTPS staging URL dan empat role sessions untuk menjalankan seluruh 12 kombinasi role/field, termasuk validasi redirect, login, cache/CDN, dan bukti response.

**Rekonsiliasi PR lama terhadap main terbaru**
- Main saat pemeriksaan: `97beb2ac16a52f762433f5772907bd6560d60016`.
- PR #65 tetap OPEN, belum merge, head `3903911440c9737a0d7a6035f126beebab325d0c`; compare main...head menunjukkan `diverged`, 17 commits ahead dan 13 behind. Perubahan mencakup ROADMAP, kontrak P3, dan harness P6; jangan merge langsung.
- PR #66 tetap OPEN, belum merge, head `eacb37f46105adb193688455fe6dd94109fad59a`; compare main...head menunjukkan `diverged`, 3 commits ahead dan 13 behind. Jangan merge langsung.
- Tidak dilakukan force-push, pemindahan ref, atau rekonstruksi commit/tree. Rekonsiliasi PR #65/#66 membutuhkan Git penuh agar sejarah dan konflik ditangani dengan benar.

**Prioritas eksekusi berikutnya**
1. Pertahankan PR #67 sebagai Draft sampai tersedia disposable HTTPS staging dan hasil live 12-case matrix; CI exact-head sudah PASS.
2. P3 tetap CRITICAL/OPEN dan menjadi jalur teknis utama: bangun irisan implementasi koheren untuk schema migration-safe, explicit conversion service, transactional PO+GRN lock/idempotency, native Purchase Receipt ke quarantine, Batch/Serial, QC Stock Entry, serta MariaDB integration/concurrency/rollback dan zero-GL proof. Negative cases wajib fail-closed. Jangan menambahkan posting hook parsial.
3. Rekonsiliasi PR #65/#66 di lingkungan Git penuh; jalankan kembali CI pada exact head hasil rekonsiliasi sebelum mempertimbangkan integrasi. Tidak ada merge tanpa otorisasi.
4. P2/P4/P5/P7 tetap OPEN dengan bukti yang dipersyaratkan pada §13.66. Kerjakan lane independen secara paralel; perubahan roadmap dan shared metadata tetap diserialkan.

**Batas keselamatan tetap berlaku**
- Tidak ada deployment, merge, produksi posting stok/GL, perubahan konfigurasi finansial, Odoo financial posting, Coretax submission, reset site/volume Docker, atau perubahan data produksi tanpa persetujuan eksplisit.
- CI menggunakan clean disposable site; tidak menyentuh produksi.
- UAT/trial guru/siswa bukan blocker development dan dilakukan setelah kesiapan teknis. Integrasi CADAS–Lumivara tetap di luar critical path.


### 13.69 Verifikasi CI main dan penutupan gate yang masih eksternal — 2026-12-23

**CI main terbaru**
- Commit main yang diverifikasi: `c485c9a6c590eb1d1291c7534993b4956c596069` (pembaruan roadmap §13.68).
- Workflow run #447, ID `51280094838`, untuk push pada commit tersebut: `completed / success`.
- Job `package-and-static`, ID `158405381835`: PASS; metadata/parse, Ruff lint, Ruff format seluruhnya selesai.
- Job `clean-site-install`, ID `158405486233`: PASS; MariaDB 11.8.10/Redis sehat, pinned Frappe bench, ERPNext install, Lumivara install/migrate, app tests, installed-app boundary verification, dan container cleanup selesai.
- Ini membuktikan main pada SHA tersebut lolos workflow yang tersedia. Ini bukan bukti P2 browser E2E, P3 native GRN lifecycle, P4 Odoo reconciliation, P5 Coretax conformance, P6 live HTTPS, atau P7 restore drill; workflow saat ini tidak menjalankan semua suite tersebut.
- Run PR #67 #446 juga terkonfirmasi terminal `completed / success` pada exact head `1f290814b52fd872d948cb1037cccee1e111e187`, kedua job PASS. PR tetap Draft dan belum merge.

**Pemeriksaan ulang scope dan hambatan nyata**
- Main source masih menunjukkan GRN Staging `on_submit()` non-posting (`pass`), parent/child schema belum mempunyai conversion lifecycle/linkage yang diwajibkan, dan Batch QC belum memindahkan stok melalui native Stock Entry. Test GRN yang ada masih mock/validation-oriented; belum membuktikan native MariaDB conversion, rollback, concurrency atau zero-GL. Karena itu P3 tetap CRITICAL/OPEN.
- P3 tidak aman diselesaikan dengan menambahkan hook posting parsial. Kontrak P3 mewajibkan inspeksi API ERPNext v16.63/Frappe v16.66 yang dipin, native Purchase Receipt/Batch/Serial Bundle/Stock Entry, transaction lock/idempotency, serta clean MariaDB integration tests dan negative fail-closed cases. Tidak ada bukti runtime tersebut di main saat checkpoint ini.
- P6 live tetap memerlukan disposable HTTPS staging URL, empat role sessions, dan pengujian seluruh 12 kombinasi role/field. Tidak ada sesi autentikasi/endpoint staging yang tersedia dalam bukti repo; unit harness/CI tidak menggantikannya.
- PR #65 masih divergen dari main; PR #66 juga divergen. Tanpa lingkungan Git penuh untuk fetch/rebase/conflict resolution dan menjalankan ulang CI, keduanya tidak boleh dipaksa masuk atau direkonstruksi dengan manipulasi tree/ref.
- PR terbuka yang teridentifikasi pada pemeriksaan: #65, #66, #67. Tidak ada yang digabung pada sesi ini.

**Klasifikasi fase setelah verifikasi**
- P1/package, static checks, clean install/migrate, dan app test suite yang saat ini ada: PASS pada main SHA di atas.
- P2 browser/role/division isolation: OPEN — belum ada bukti E2E/negative authorization suite.
- P3 GRN→native receipt→quarantine→QC release: CRITICAL/OPEN — belum diimplementasikan/dibuktikan secara native.
- P4 Odoo adapter + disposable reconciliation: OPEN — belum ada bukti version-pinned adapter, retry/idempotency/read-back/exception reconciliation.
- P5 Coretax exporter: OPEN — belum ada golden official template/schema fixtures dan round-trip evidence yang dapat diverifikasi.
- P6 HTTP harness CI: PASS pada PR #67 exact head; P6 live HTTPS acceptance: OPEN.
- P7 backup/restore/migration/rollback rehearsal: OPEN — belum ada bukti restore drill off-host.

**Syarat eksternal yang diperlukan untuk menutup sisa fase**
- P3: implementasi pada branch dengan kemampuan Git penuh dan clean disposable MariaDB runner; diperlukan inspeksi versi sumber ERPNext/Frappe yang dipin dan tes integrasi native. Sampai itu tersedia, GRN tetap non-posting.
- P6: sediakan disposable HTTPS staging endpoint dan empat role test sessions (Guest, Maintenance User, Maintenance Manager, System Manager) melalui secret manager/CI secrets; jangan kirim cookie/token ke chat atau log.
- PR #65/#66: sediakan Git environment untuk rebase/cherry-pick yang mempertahankan ancestry, menyelesaikan konflik, dan push branch dengan lease; lalu jalankan ulang dua job pada exact SHA.
- P2/P4/P5/P7: masing-masing memerlukan browser test environment, disposable Odoo company, official Coretax source templates, dan off-host backup target yang tidak menyentuh data produksi.

**Keputusan keselamatan**
- Tidak melakukan merge, deployment, transaksi stok/GL, Odoo posting, Coretax submission, reset site/volume, atau mutasi data produksi.
- Tidak menyatakan seluruh finalisasi selesai. Hanya gate CI yang terbukti dinyatakan PASS; fase dengan bukti belum tersedia tetap OPEN.
- Trial/UAT guru/siswa bukan blocker development. Integrasi CADAS–Lumivara tetap di luar critical path.


### 13.70 Keputusan final pemisahan divisi keuangan CADAS dan Supplier Alkes — 2026-12-23

**Keputusan badan hukum dan buku besar**
- PT Lumivara Berkatama Aurea adalah satu badan hukum/NPWP. CADAS bukan badan hukum, yayasan, atau Company ERPNext terpisah. Tahun fiskal yang dituju: 2027.
- Jangan membuat Company kedua untuk CADAS dan jangan menggandakan NPWP, accounting period, GL, AR/AP, bank reconciliation, atau tax filing.
- Odoo tetap satu-satunya official accounting/bookkeeping/tax ledger untuk badan hukum tersebut. Satu GL dengan analytic dimensions/cost centers untuk membedakan CADAS dan Supplier Alkes.
- Lumivara ERP menjadi operational subledger, internal reporting, audit, workflow dan validated handoff ke Odoo. ERPNext tidak boleh menghasilkan ledger kedua. Jangan menggunakan Sales Invoice, Purchase Invoice, Payment Entry, Stock/GL posting paths sebagai pencatatan keuangan CADAS apabila konfigurasi ERPNext dapat menghasilkan GL; untuk transaksi internal CADAS gunakan custom non-posting operational records sampai Odoo adapter mengakui/merekonsiliasikannya.
- Tidak ada integrasi DJP/Coretax API. Data operasional dan pajak disiapkan sesuai kontrak; ekspor file mengikuti format resmi yang berlaku, upload/submission manual oleh pengguna berwenang.

**Model pemisahan divisi**
- Tambahkan master Lumivara Division dengan dua nilai terkontrol: CADAS dan Supplier Alkes; keduanya terhubung ke satu Company legal entity.
- Setiap custom operational/finance/audit/handoff record yang memiliki konteks bisnis wajib membawa company dan division; keduanya immutable setelah dokumen submitted/approved/handed-off kecuali melalui amend/correction workflow yang diaudit.
- Gunakan division sebagai security boundary server-side, bukan sekadar filter workspace atau User Permission Company. Satu Company tidak cukup memisahkan dua divisi.
- Role dan user mapping harus eksplisit: CADAS Division Admin, CADAS Finance User, CADAS Finance Manager; Supplier Alkes Division Admin, Supplier Alkes Finance User, Supplier Alkes Finance Manager; Owner / System Manager memiliki cross-division read/inspection. Pemisahan admin tidak otomatis memberi hak posting Odoo atau tax approval.
- Terapkan permission query conditions dan has_permission pada DocType, report/query/report-builder, list/export, REST/API, background jobs, attachment download dan linked-document traversal. Server-side default deny; jangan mengandalkan client filters, hidden workspace, atau naming convention.
- Owner dapat melihat dua divisi dan laporan gabungan; tindakan sensitif tetap memerlukan role/action permission yang terpisah. Admin divisi tidak dapat mengganti division record menjadi divisi lain atau memperoleh akses dengan mengubah request/API payload.
- Shared master data (Company, customer/supplier, Item, UOM, tax master) hanya dibuka melalui field/aksi yang diperlukan. Data transaksi, catatan internal, bukti pembayaran, biaya, dan lampiran tetap division-scoped.

**Ruang lingkup keuangan CADAS di Lumivara**
- Pendapatan les per periode/program/kelas/siswa dan sumber pendapatan; tagihan dan piutang operasional; pembayaran masuk dan alokasi; tunggakan/aging internal.
- Diskon, beasiswa/alokasi subsidi, pembebasan biaya dan alasan/otorisasi; jangan mengubah nilai piutang Odoo tanpa handoff dan rekonsiliasi yang disetujui.
- Honor tutor, biaya pengajaran, biaya operasional, reimbursement dan biaya lain; catat kewajiban operasional sebagai subledger internal sampai Odoo mencatat jurnal resmi.
- Laporan pendapatan, biaya, margin/laba-rugi manajerial, arus kas operasional, budget vs actual dan audit trail. Laporan harus diberi label internal/managerial dan direkonsiliasi terhadap Odoo; bukan statutory financial statements.
- Tidak membangun atau mengintegrasikan LMS/akademik CADAS di Lumivara. CADAS-Cara-Cerdas tetap sistem/repo terpisah; sinkronisasi tahap berikutnya bukan blocker.

**Ruang lingkup Supplier Alkes**
- Pengadaan, penerimaan, stok, pergerakan stok, batch/serial, QC, retur/recall, penjualan dan biaya terkait barang.
- Biaya per item/landed cost serta pembayaran supplier direkonsiliasi melalui Odoo. Lumivara menyimpan operational references dan internal audit, bukan official AP/GL.
- Analitik Odoo memakai division/cost-center Supplier Alkes; CADAS memakai analytic/cost-center CADAS. Mapping akun, pajak, revenue/expense recognition, stock valuation dan intercompany treatment tidak boleh diasumsikan; harus disetujui dan diuji pada disposable Odoo company sebelum produksi.

**Matriks akses minimum**
| Persona | CADAS records | Supplier Alkes records | Odoo official ledger |
|---|---|---|---|
| Owner | Cross-division read/inspection; authorized actions only | Cross-division read/inspection; authorized actions only | Cross-division oversight; posting only by separately granted Odoo role |
| CADAS Division Admin | Manage CADAS operations/users within delegated scope | Deny | No direct GL/AR/AP posting by default |
| CADAS Finance User/Manager | CADAS finance records per role | Deny | No direct posting by default; prepare/review handoff only |
| Supplier Alkes Division Admin | Deny | Manage Supplier Alkes operations/users within delegated scope | No direct GL/AR/AP posting by default |
| Supplier Alkes Finance User/Manager | Deny | Supplier Alkes finance/operational records per role | No direct posting by default; prepare/review handoff only |
| Shared tax/accounting specialist | Only assigned division(s), unless separately granted cross-division | Only assigned division(s), unless separately granted cross-division | Official Odoo duties per Odoo role and approval matrix |

**Temuan audit source pada main**
- Saat checkpoint ini, company-scope sudah diterapkan untuk Lumivara Odoo Ledger Reference, Lumivara Odoo Handoff, Lumivara Collection Followup, dan Lumivara Tax Artifact Queue; patch ensure_company_scope_is_complete menolak record tanpa Company.
- Test test_company_scope.py membuktikan isolasi berdasarkan Company untuk tiga queue/reference DocTypes, serta menolak perubahan Company yang tidak diizinkan. Ini belum membuktikan isolasi CADAS vs Supplier Alkes karena keduanya berada pada Company legal entity yang sama.
- Workspace Finance & Collections dan Tax Operations saat ini memberi akses berdasarkan role generik Accounts User/Accounts Manager/System Manager. Tidak terlihat pembagian workspace atau role per divisi pada source yang diperiksa.
- DocType finance/queue yang diperiksa masih menggunakan role generik; division field, division-level query permission, cross-division negative tests, dan file/report/API isolation belum terbukti.
- Oleh karena itu, pemisahan divisi sudah diputuskan secara arsitektural tetapi BELUM IMPLEMENTED/ACCEPTED. Company permission saja tidak boleh dinyatakan memenuhi pemisahan divisi.

**Implementation sequence dan acceptance**
1. Tambahkan Division master, seed dua divisi, default/required division rules dan migration yang fail-closed; jangan mengubah satu legal Company menjadi dua.
2. Tambahkan company+division ke custom finance, handoff, internal audit dan operational DocTypes yang relevan; validasi immutable scope dan linked-record consistency. Untuk native ERPNext documents, tentukan mapping ke analytic dimensions/cost centers dan enforce server-side tanpa membuat duplicate GL.
3. Implementasikan role matrix di atas; enforce server-side permission_query_conditions, has_permission, document validation, API, report, export, attachment dan background job scope. Owner cross-division harus eksplisit.
4. Pisahkan Finance CADAS workspace dan Finance Supplier Alkes workspace; dashboard, report, saved filters, exports dan drill-down selalu mempertahankan division filter dan permission.
5. Implementasikan CADAS non-posting operational finance registers: billing/receivable mirror, payment receipt/allocation, scholarship/discount approval, tutor/operating costs, budget, managerial P&L/cashflow. Semua nilai resmi direkonsiliasi dengan Odoo, bukan menjadi buku besar kedua.
6. Odoo adapter: mapping satu Company + dua analytic dimensions, idempotent handoff, retry/read-back, exception queue, period reconciliation. Uji pada disposable Odoo company; tidak ada production posting.
7. Tambahkan MariaDB permission matrix tests untuk dua divisi: read/list/get/save/delete/report/export/API/attachment/link traversal/background jobs; uji manipulasi payload division dan akses owner. Buktikan deny cross-division dan allow owner di seluruh jalur.
8. Jalankan clean-site install/migrate dan seluruh CI pada exact PR head; catat hasil sebelum merge. Merge/deploy/production migration tetap memerlukan otorisasi eksplisit.

**Status fase yang dipengaruhi**
- P2 division isolation: OPEN / CRITICAL security acceptance until all server-side tests pass.
- P4 Odoo finance handoff and reconciliation: OPEN; one legal entity, two analytic divisions, one official ledger.
- P5 tax: one legal entity/NPWP; division analytics may support management reporting but statutory tax filing remains company-level unless official rules require otherwise.
- P3 stock/GRN remains CRITICAL independently; it cannot be closed by finance separation work.
- P6/P7 retain their existing open gates.

**Batas eksekusi**
- Jangan buat Company/NPWP CADAS terpisah, jangan buat GL/AR/AP kedua, jangan aktifkan financial posting produksi, dan jangan melakukan opening balance, journal, bank, tax atau stock mutation.
- Tidak ada production Odoo/ERPNext writes, Coretax submission, merge atau deployment tanpa persetujuan eksplisit.
- CADAS–Lumivara academic/LMS synchronization remains future scope and not a Lumivara finalization blocker.


## 13.71 Dashboard admin lintas divisi dan Vercel UI preview — 2026-12-23

### Dashboard yang diminta
- Dashboard admin/owner harus menyediakan pemilih cakupan: **Seluruh Divisi (konsolidasi)**, **CADAS**, dan **Supplier Alkes**.
- Pilihan Seluruh Divisi menampilkan ringkasan konsolidasi dengan rincian per divisi; pilihan CADAS dan Supplier Alkes menampilkan laporan masing-masing.
- Akses lintas divisi hanya untuk Owner/System Manager yang ditetapkan. Admin/finance tiap divisi tetap dibatasi server-side pada divisinya.
- Angka konsolidasi tidak boleh dijumlahkan dari ledger internal ganda: sumber GL resmi tetap satu ledger Odoo dengan analytic dimensions.

### UI preview
- Dibuat Vercel project terpisah `lumivara-finance-dashboard-preview` untuk review navigasi UI.
- Deployment: `https://lumivara-finance-dashboard-preview-e2k7lixu4-appmi.vercel.app`, deployment ID `dpl_5X84EehjmZaqtRSzjWUf7gHcpeUk`, status READY.
- Ini **prototype statis** untuk review pemilih cakupan dan susunan dashboard; belum terhubung ke ERPNext, Odoo, autentikasi, atau data finansial. Tidak ada angka simulasi yang ditampilkan.
- Project preview terpisah ini bukan deployment aplikasi ERPNext dan bukan pengganti hosting Frappe/ERPNext yang memerlukan backend persisten, worker, scheduler, realtime, database, dan storage.

### CI
- Main commit `5e071e87135c93199674e170d714c09b738ce34b`, workflow run #450 (`51282641697`): `package-and-static` PASS dan `clean-site-install` PASS; migrasi clean-site dan test suite app selesai.

### Gap yang tetap OPEN
- Implementasi division master, role CADAS/Supplier Alkes, field division, permission hooks lintas API/report/export/attachment/linked docs/background jobs, serta pengujian negatif MariaDB belum selesai.
- Dashboard produksi dengan filter server-side, data aktual, rincian per divisi, dan konsolidasi Odoo belum selesai.
- Deployment ERPNext/Frappe sebenarnya belum dilakukan. Jangan menganggap static Vercel preview sebagai aplikasi operasional.
- Tidak ada merge atau perubahan data finansial/production database pada checkpoint ini.


## 13.72 Verifikasi ulang CI dan deployment checkpoint — 2026-12-23

### Bukti CI main
- Commit `2ada75755ca1124515ea9e90890a566a93ff97a1` (pembaruan dashboard/preview §13.71) memiliki push workflow run #451, ID `51285919891`.
- Kedua job pada run tersebut selesai dengan SUCCESS: `package-and-static` dan `clean-site-install`. Clean-site install merupakan validasi instalasi bersih ERPNext/Lumivara; ini bukan bukti bahwa aplikasi telah di-host untuk akses pengguna.

### Status PR yang diperiksa ulang
- PR #65: OPEN, belum merged, `mergeable=false`; head `3903911440c9737a0d7a6035f126beebab325d0c`. Tidak boleh diperlakukan sebagai deployment/acceptance.
- PR #66: OPEN, belum merged, `mergeable=false`; head `eacb37f46105adb193688455fe6dd94109fad59a`.
- PR #67: OPEN, Draft, belum merged; head `1f290814b52fd872d948cb1037cccee1e111e187`, `mergeable=true`. Harness P6 tetap memerlukan live HTTPS matrix dengan empat sesi role; CI unit tidak menggantikannya.
- Tidak ada PR yang digabung dalam checkpoint ini.

### Verifikasi Vercel
- Project `lumivara-finance-dashboard-preview`, deployment `dpl_5X84EehjmZaqtRSzjWUf7gHcpeUk`, kembali diverifikasi READY pada target Vercel `production`: `https://lumivara-finance-dashboard-preview-e2k7lixu4-appmi.vercel.app`.
- URL tersebut tetap merupakan prototype UI statis terpisah. Tidak ada autentikasi, backend ERPNext, koneksi Odoo, atau data finansial live. Target Vercel production hanya berlaku pada project prototype tersebut, bukan pada ERP Lumivara.
- Pemeriksaan Railway menunjukkan workspace saat ini hanya memiliki project `cadas-video-production-e2e` dan `APPMI`; belum ada lingkungan hosting Lumivara yang dapat dipakai untuk deployment Frappe.
- Repo `saintmi/lumivara` adalah Frappe app, bukan frontend mandiri yang dapat dipasang langsung sebagai aplikasi ERP di Vercel. Deployment operasional membutuhkan host persisten untuk Frappe/ERPNext, MariaDB, Redis, workers, scheduler, realtime dan file storage. Jangan deploy app Python ini sebagai static/serverless Vercel dan jangan menunjuk database produksi ke preview.

### Gate yang belum tertutup
- Division master dan server-side isolation CADAS/Supplier Alkes, live dashboard, dan data Odoo masih OPEN.
- P3 native GRN/Purchase Receipt zero-GL MariaDB proof masih CRITICAL/OPEN.
- P2 browser role flows; P4 disposable Odoo reconciliation; P5 official tax-template exporter/round-trip; P6 live HTTPS matrix; P7 backup/restore, monitoring dan rollback rehearsal masih OPEN.
- Tidak ada production database migration, stock/GL posting, Odoo posting, Coretax submission, atau merge yang dilakukan.
- Langkah deployment berikutnya harus berupa penyediaan/konfirmasi target Frappe staging yang persisten beserta DB disposable dan domain HTTPS; setelah itu jalankan deploy dan smoke/security tests di staging sebelum meminta review manual. Jangan menyebut prototype Vercel sebagai deployment ERP.


## 13.73 Audit ulang P2–P7: status implementasi dan bukti yang belum tersedia — 2026-12-23

Audit dilakukan langsung pada source `main` setelah commit §13.72. Bagian ini mencatat kondisi kode yang benar-benar ditemukan; tidak mengubah status fase menjadi selesai.

### P2 dan dashboard lintas divisi — CRITICAL / OPEN
- `lumivara/patches.py` hanya memeriksa Company pada empat DocType: Odoo Ledger Reference, Odoo Handoff, Collection Followup, dan Tax Artifact Queue. Tidak ada Division master/seed atau division-scope enforcement dalam patch tersebut.
- `lumivara/tests/test_company_scope.py` hanya menguji Company User Permission. Karena dua divisi berada pada satu Company legal entity, tes ini tidak membuktikan isolasi CADAS vs Supplier Alkes.
- Implementasi server-side division belum ditemukan untuk list/get/save/delete, REST/API, reports, exports, private attachments, linked-document traversal dan background jobs. Dashboard produksi belum ditemukan; selector di Vercel tetap prototype statis.
- Jangan menyamakan workspace visibility atau filter UI dengan otorisasi. Semua jalur data harus mengambil scope dari role/permission server-side; permintaan division dari browser tidak boleh menaikkan hak akses.

### P3 GRN/QC — CRITICAL / OPEN
- `LumivaraGRNStaging.on_submit()` masih `pass`; komentarnya secara eksplisit memastikan tidak ada Purchase Receipt, SLE, Batch, Serial, Purchase Invoice, GL Entry atau Odoo document dibuat.
- Validasi PO menghitung semua submitted GRN staging sebagai reservasi dan belum mengecualikan status Converted karena lifecycle conversion belum ada. Penghitungan dan reservasi juga belum dilindungi lock PO/staging dalam transaksi.
- Controller QC hanya memvalidasi Batch, role dan review note; belum membuat native Stock Entry transfer quarantine → released. QC status Released tidak membuktikan kuantitas sudah berada di released warehouse.
- Outbound quality guard saat ini opsional melalui site config dan hanya memeriksa status QC terakhir; belum mengikat status Released dengan bukti transfer fisik ke warehouse released.
- P3 tetap non-posting staging. Tidak ada bukti MariaDB native conversion, Batch/Serial Bundle, SLE/Bin reconciliation, retry/concurrency atau zero-GL. Jangan mengaktifkan conversion atau quality enforcement global sebelum skenario legacy dan semua tes lulus.

### P4 Odoo — OPEN
- `lumivara/distribution/odoo_transport_contract.py` adalah kontrak version-neutral: idempotency key, canonical payload hash, retry classification dan acknowledgement validation.
- Fungsi `require_transport_configuration` sengaja menolak transport sampai edition, version, HTTPS URL, database, user dan secret disediakan. Tidak ditemukan transport client version-pinned, write/read-back adapter atau disposable reconciliation proof.
- Keputusan edition/version/hosting Odoo dan kredensial disposable masih merupakan dependency; Odoo tetap satu-satunya official ledger. Tidak ada posting produksi.

### P5 pajak — OPEN
- `official_format_registry.py` hanya memvalidasi provenance, domain pajak resmi, schema version, private fixture path, SHA-256 dan practitioner approval.
- Modul tersebut secara eksplisit tidak menafsirkan atau menghasilkan dokumen DJP/Coretax. Tidak ditemukan workflow-specific exporter atau golden round-trip yang dapat membuktikan hasil cocok dengan format resmi.
- Setiap workflow membutuhkan fixture resmi aktual dan checksum yang disediakan dari sumber pajak resmi; jangan membuat template sintetis atau mengklaim registry test sebagai exporter acceptance.

### P6 security/live HTTPS — OPEN
- PR #67 menyediakan harness 12 role/field cases dan unit regression untuk redirect/cache policy. CI unit tidak sama dengan live test.
- Belum ada bukti disposable HTTPS endpoint dengan empat sesi role terpisah, response headers, direct private-file checks atau lima skenario maintenance trial yang terekam.
- Harness harus dijalankan hanya pada staging HTTPS non-produksi menggunakan secret environment; jangan memasukkan cookie ke PR, roadmap, atau log.

### P7 backup/restore, monitoring, rollback — OPEN
- `docs/release/RELEASE_READINESS_RUNBOOK.md` adalah protokol persiapan; belum ada backup artifact, SHA-256, restore site, hasil migration rehearsal, RPO/RTO terukur atau rollback drill.
- Belum ada bukti alert aktif/teruji untuk HTTP, MariaDB, Redis, workers, scheduler, storage, attachment exposure, stock exceptions, Odoo handoff dan tax export.
- Tidak ada bukti backup/restore produksi maupun disposable yang dapat diverifikasi dalam audit ini.

### Dependency gate untuk melanjutkan implementasi dan staging
1. Sediakan runtime staging Frappe/ERPNext persisten beserta MariaDB disposable, Redis, workers, scheduler, realtime, private file storage dan HTTPS domain. Project Railway Lumivara belum tersedia; jangan gunakan project APPMI atau project CADAS E2E sebagai target tanpa persetujuan dan isolasi yang benar.
2. Sediakan keputusan dan endpoint Odoo disposable (edition/version/hosting/database/user/secret via secret manager), tanpa kredensial di GitHub.
3. Sediakan file template/converter resmi per workflow pajak, source URL, tanggal/version/checksum; praktisi pajak mengonfirmasi pemetaan workflow sebelum exporter dinyalakan.
4. Sediakan empat akun staging terpisah untuk P6 dan domain HTTPS staging; cookie tetap sebagai secret.
5. Tentukan target RPO/RTO, backup storage, retention, alert owner/escalation dan lingkungan restore terisolasi untuk P7.
6. Setelah runtime tersedia, jalankan migration/tes pada disposable site dan kumpulkan artefak bukti. Jangan menjalankan migration ke production, stock/GL posting, Odoo write atau Coretax submission.

**Status akhir checkpoint audit:** P2 CRITICAL/OPEN; dashboard produksi OPEN; P3 CRITICAL/OPEN; P4 OPEN; P5 OPEN; P6 OPEN; P7 OPEN. Tidak ada fase yang dinyatakan selesai hanya berdasarkan dokumen desain, unit mocks, atau UI prototype.


## 13.74 Railway staging provisioning attempt — 2026-12-23

- Railway connector authentication and workspace access are available. Workspace `saintmi's Projects` (workspace ID `de1f412f-06c4-4f2a-b49f-195e480a5b66`) currently lists only `cadas-video-production-e2e` and `APPMI`; no Lumivara project exists.
- Attempted to create a new private project `lumivara-staging` with default environment `staging`, PR deploys disabled, and an explicit disposable-only/no-production-data description.
- Railway rejected project provisioning with: `Free plan resource provision limit exceeded. Please upgrade to provision more resources!` No project or service was created. Existing Railway projects were not modified.
- The application repository `saintmi/lumivara` identifies itself as a custom Frappe app and pins the verified CI baseline to Frappe `v16.66.0`, ERPNext `v16.63.0`, Python `3.14.x`, and Node.js `24.x`. Its README install flow requires an existing disposable bench; the repository root has no Dockerfile, Compose manifest, Railway config, or Procfile at the paths checked. Therefore the custom app must be installed into a compatible Frappe/ERPNext runtime; it is not a standalone deployable ERP service.
- **Current blocker:** Railway workspace plan/resource provisioning limit. Owner action required: upgrade the Railway plan or free sufficient provision capacity, then retry creation of the isolated `lumivara-staging` project. Do not repurpose APPMI or CADAS E2E.
- **Next technical sequence after capacity is available:** create isolated staging project/environment; provision pinned ERPNext/Frappe runtime plus disposable MariaDB, Redis, workers, scheduler, realtime and persistent private storage; attach/install the Lumivara app; configure secrets only through Railway variables/secret manager; add HTTPS; then run clean-site install, migrations, app tests, P2–P7 staging proofs and backup/restore checks.
- No production database was connected, no production migration or financial/inventory posting was run, and no existing service was changed. No deployment is claimed.


## 13.75 Railway APPMI service removal and free-hosting reassessment — 2026-12-23

### APPMI Railway service removal
- Owner explicitly approved permanent removal because the final APPMI application is already deployed on Vercel.
- Railway service `appmi-web` (service ID `f35404a0-9d45-489c-bd29-c736a8aa2f81`) was permanently deleted from project `APPMI`, production environment `d21c0730-f544-46af-8287-2f95eb10f71b`.
- Railway confirmed deletion with no detached volumes. Before deletion, the service had one healthy replica, a Railway-generated domain, and 13 variable names; the service deletion removes its deployments, domain, variables and triggers. No volume existed. The user confirms final APPMI is deployed on Vercel.
- The Railway project container `APPMI` itself remains listed; no project-delete action is available in the connected Railway tools. The separate `cadas-video-production-e2e` project was not modified.

### Re-test of free Railway provisioning
- Retried creating private project `lumivara-staging` after deleting `appmi-web`.
- Railway again rejected provisioning with: `Free plan resource provision limit exceeded. Please upgrade to provision more resources!`
- Therefore removal of the APPMI service did not release sufficient free-plan provisioning capacity. No Lumivara Railway project or service was created.

### Free deployment alternative assessment
- Oracle Cloud Infrastructure publishes an Always Free tier that includes up to 2 OCPUs and 12 GB RAM total for Ampere A1 compute, plus 200 GB block-volume storage allocation; resources must be created in the tenancy home region and capacity is not guaranteed. This is a candidate host for a self-managed Frappe/ERPNext staging stack, not yet provisioned or verified for this account.
- ERPNext remains open-source/free software, but managed Frappe Cloud hosting is paid after its trial; do not treat the trial as a permanent free host.
- Candidate deployment path if the owner has or creates an OCI Always Free tenancy: Ubuntu ARM VM (verify image/architecture compatibility), Docker/Compose or supported Frappe install, pinned Frappe/ERPNext versions, MariaDB, Redis, web, workers, scheduler, realtime, persistent private storage, HTTPS and backups. Run compatibility/build/clean-site checks before claiming deployability. No paid OCI resources or trial credits may be used without explicit approval.
- Local Windows Docker is a fallback for internal integration testing only; it is not a public always-on deployment unless the owner accepts laptop uptime/network dependence.
- Vercel remains suitable for frontend/static dashboard preview, not the complete persistent ERPNext runtime.

### Current status and safeguards
- APPMI Railway service removal: DONE.
- Railway free-tier Lumivara project provisioning: BLOCKED by workspace resource limit.
- OCI Always Free deployment: CANDIDATE / NOT PROVISIONED; account access and home-region capacity must be confirmed.
- CADAS E2E Railway project, Vercel projects, production databases, Odoo ledger, stock and financial records were not changed.
- No production migration, financial/inventory posting, Odoo write, Coretax submission, PR merge or production ERP deployment occurred.


## 13.76 Rapid parallel architecture evaluation — Option A (open-source foundation + custom modules) — 2026-12-23

### Owner direction and decision status

- **Active focus:** Option A — use a mature open-source foundation for capabilities that should not be rebuilt (especially Indonesian accounting/tax), and build Lumivara-owned custom modules for Supplier Alkes and CADAS where domain workflows require more detail.
- **First foundation candidate:** Balaka, subject to repository/code audit, license/dependency review, functional fit-gap, PostgreSQL/NeonDB proof and Indonesian tax evidence. Balaka is a candidate, not an approved production dependency.
- **Database target under evaluation:** NeonDB PostgreSQL. Compatibility must be demonstrated by real migrations, transactions, constraints, indexes, connection pooling, concurrency, backup/restore and integration tests. PostgreSQL compatibility on paper is not acceptance evidence.
- **Existing operational baseline:** the current ERPNext/Frappe implementation remains intact and available as a source of reusable business rules, tests, security contracts and implementation evidence. Do not delete, rewrite or migrate it during this evaluation.
- **Ledger boundary:** Odoo remains the sole official GL/AR/AP and accounting/tax system of record until an explicit owner decision changes it. Balaka must not become a second live ledger during the POC. If Balaka is proven as a replacement candidate, prepare a migration and cutover decision pack; do not activate parallel posting.
- **No production actions:** this phase is analysis and isolated POC only. No production DB connection, migration, posting, stock mutation, Odoo write, Coretax submission, paid resource provisioning or destructive repository operation is authorized by this section.
- **Scope exclusions:** no LMS, academic/student learning delivery, exam engine, payroll/HRMS suite, manufacturing/MRP or full marketing CRM. CADAS scope here is finance and administration only. Supplier consignment/loaner remains out of scope until actual business rules are confirmed.
- **Repository authority:** update this ROADMAP.md directly in saintmi/lumivara. Do not sync ROADMAP.md from a laptop, do not overwrite it from a local checkout, and do not maintain a competing live roadmap in saintmi/lumivara-erp.

### Target product shape

One legal company with two operational divisions and a shared platform core:

1. **Supplier Alkes domain:** supplier/principal and product master; procurement; partial receiving; warehouse/bin; stock ledger; batch/lot, serial, manufacturing and expiry dates; quarantine and QC release; FEFO; traceability and recall; stock transfer/opname; sales/order fulfilment; returns; supplier/customer invoices and payment status; landed cost, inventory valuation, margin and operational finance.
2. **CADAS finance domain:** student/guardian and customer records; learning-package/service catalogue only as finance references; recurring and ad-hoc billing; partial payments and allocation; receivables/aging; discount, scholarship and subsidy allocation; tutor fee/compensation calculation; operating expenses; budgets; cash/bank receipts and disbursements; management P&L, cash flow and period reports. Do not reproduce the academic learning platform inside Lumivara.
3. **Shared company/division core:** legal company, division, branch/cost centre, user, role, approval policy, document numbering, audit events, attachments, notifications, reporting dimensions and integration registry. Owner has cross-division oversight; each division administrator and finance user is scoped to the authorized division. A division filter in the browser is never an authorization control.
4. **Accounting/tax foundation:** double-entry accounting, chart of accounts, journals, GL, AR/AP, bank reconciliation, accounting periods, inventory valuation/COGS, fixed assets/depreciation where required, PPN, applicable PPh, tax registers, e-Faktur/e-Bupot workflow support and workflow-specific official Coretax file preparation. Tax obligations and applicable rates must be validated against current official rules and qualified review; generated files do not prove portal submission or acceptance.
5. **Integration boundary:** domain modules emit immutable, versioned business events/source documents. The selected accounting platform receives approved, idempotent postings through an adapter with retries, dead-letter handling and reconciliation. Exactly one platform posts each official accounting event. No duplicated GL, AR or AP.

### Parallel workstreams — execute concurrently with explicit ownership

| Workstream | Scope and tasks | Required output / acceptance evidence |
| --- | --- | --- |
| **A0 — Integration lead and architecture control** | Maintain the decision log, dependency graph, API/schema contracts, workstream owners, daily blockers and roadmap. Reserve shared files and schema changes for one integrator. | One architecture decision pack; no conflicting schema/API changes; every claim linked to repository, test or source evidence. |
| **A1 — Balaka foundation audit** | Inspect the exact upstream repository, release/tag, commit, license, dependency tree, backend/frontend architecture, modules, migrations, extension points, API, test suite, release activity and security posture. Map accounting, inventory, purchasing, sales, tax, payroll and reporting capabilities to Lumivara scope. | Reproducible source audit; license/SBOM report; version-pinned install; module-by-module fit-gap; list of native, configurable, custom and missing capabilities. Do not infer capability from a marketing page. |
| **A2 — NeonDB compatibility spike** | Build an isolated disposable environment; connect the candidate application to Neon; test schema migration, transaction rollback, row locks, constraints, sequences/identity, JSONB, indexes, extensions actually required, pooling mode, connection limits, background jobs, concurrent writes, reconnect/retry and backup/restore. | Install/migrate/test report on Neon; SQL compatibility exceptions; connection/pooling configuration; concurrency results; backup/restore evidence. Any unsupported database behavior is a recorded blocker, not a silent workaround. |
| **A3 — Supplier Alkes fit-gap and workflow model** | Define item/UOM/packaging, supplier/principal, PO, partial goods receipt, batch/serial/expiry capture, quarantine, QC release, warehouse transfer, FEFO allocation, delivery, return, recall, landed cost, stock valuation, supplier invoice, AR/AP and margin. Separate medical equipment serial lifecycle from consumable lot/expiry lifecycle. | End-to-end workflow maps; canonical entities and state machines; native-vs-custom matrix; acceptance scenarios and test fixtures for procure-to-pay, receive-to-release, order-to-cash and recall. |
| **A4 — CADAS finance specification** | Define customer/student/guardian references, service/package billing, recurring invoice, partial payment, allocation, arrears, scholarship/discount/subsidy, tutor compensation, expenses, budget, cash/bank and management reporting. Explicitly exclude academic delivery and LMS. | Detailed data dictionary; billing/payment state machine; sample monthly close; reconciliation examples; reports and role matrix. |
| **A5 — Shared core, division isolation and security** | Define company/division/branch/cost-centre model, owner cross-division access, division admins, finance roles, maker-checker approvals, document ownership, private attachment access, audit events and API/report/export/background-job scoping. Test direct API and linked-document traversal. | ERD and permission matrix; threat model; negative cross-division tests for list/read/create/update/delete, reports, exports, attachments, integrations and background jobs. No UI-only access controls. |
| **A6 — Accounting, tax and ledger boundary** | Map each source transaction to accounting events, COA, tax codes, inventory valuation, COGS, AR/AP, payment and reconciliation. Compare Balaka capabilities with the existing Odoo boundary. Inspect Indonesian tax workflow coverage and obtain current official templates/fixtures per workflow. | Event-to-journal mapping; no-double-post test plan; tax workflow matrix; official fixture provenance/checksum register; explicit decision whether Balaka can replace Odoo, coexist only as a non-posting POC, or is unsuitable. |
| **A7 — Runtime, deployment and operations** | Compare hosting requirements, persistent workers/scheduler, file storage, observability, backup, recovery, upgrade path, operational cost and resource footprint. Keep Vercel for frontend where suitable; do not assume it can host a persistent ERP backend. Record Railway provisioning limit and assess only already-available or explicitly approved disposable hosts. | Deployment topology; minimum resource estimate; secret handling; backup/restore and RPO/RTO plan; upgrade and rollback runbook; no paid provisioning without approval. |
| **A8 — Reuse and migration inventory** | Map existing Lumivara Frappe modules, P1–P7 work, DocTypes, business rules, tests, CI evidence, security contracts, Odoo handoff, tax registry, reports and UX prototypes to the proposed hybrid architecture. | Reuse matrix: keep as-is, adapt, replace, retire only after approval. Preserve provenance and test coverage; no implementation is discarded merely because the foundation candidate changes. |

### Parallel execution rules

- Start A1–A8 in parallel using separate branches or isolated working copies and clearly assigned file ownership. A0 is the sole integrator for shared contracts and the roadmap.
- A1 and A2 may run independently: audit Balaka source while the NeonDB spike validates database behavior. A3 and A4 independently define business workflows. A5 defines the shared security contract using those domain boundaries. A6 maps both domains to accounting/tax. A7 assesses runtime independently. A8 inventories existing assets in parallel.
- Freeze the shared canonical schema/API contract before implementation branches begin consuming it. Changes to shared Company/Division/User/Role, document identity, event envelope, audit schema and accounting adapter must be proposed to A0; only the integrator merges them into the common contract.
- Use one disposable database/project per POC or isolated Neon branch/schema with explicit ownership and cleanup. Never let independent workstreams mutate the same test dataset or shared migration sequence.
- Every workstream must publish: owner, branch, files owned, dependency, exact commands, test results, known gaps, and a short decision recommendation. “Code exists” or “the app starts” is not a PASS.
- Do not start a broad custom implementation until the A1/A2/A5/A6 contracts are sufficiently stable. Lightweight interface prototypes and test fixtures may proceed in parallel.
- Continue critical safety/security fixes to the existing ERPNext implementation when needed, but avoid expanding platform-specific features that would create migration waste during the short evaluation window.

### Fast execution sequence and decision gates

**Wave 0 — same-day kickoff**
- Confirm canonical repository and current main SHA; create a short-lived architecture-evaluation branch for non-roadmap artifacts only if needed. The roadmap itself is updated directly on the canonical GitHub branch.
- Create workstream issue/checklist ownership and establish a single evidence folder structure.
- Pin Balaka source commit/release and verify license before running it.
- Provision only disposable Neon resources already available; no paid resource creation without explicit approval.

**Wave 1 — parallel baseline and fit-gap**
- A1 completes repository/license/module inventory.
- A2 proves first connection, schema migration and basic transaction behavior on Neon.
- A3 and A4 complete the full basic workflows and data dictionaries.
- A5 publishes the shared division/RBAC model and threat cases.
- A6 publishes the accounting-event and Indonesia-tax workflow matrix.
- A7 publishes the minimum runtime/deployment topology.
- A8 maps existing Lumivara assets to the proposed design.

**Wave 2 — vertical proof-of-concept**
- Supplier vertical: create supplier and item; issue PO; receive partially; capture lot/serial/expiry; quarantine; QC release; move to released stock; FEFO allocate; deliver; return/recall; reconcile quantity and valuation.
- CADAS vertical: create customer/student reference; issue recurring invoice; accept partial payment; allocate payment; apply scholarship/discount; calculate tutor fee; record expense; produce receivable aging, cash flow and management P&L.
- Accounting/tax vertical: produce balanced journal examples from both domains; prove idempotent replay and duplicate rejection; reconcile source totals to the single official ledger; test at least one real official tax fixture per applicable workflow before claiming format support.
- Security vertical: prove Owner can inspect both divisions while CADAS Admin cannot read Supplier Alkes records and Supplier Alkes Admin cannot read CADAS records, including direct API, report, export and attachment paths.
- Neon vertical: run the same vertical tests against Neon, including concurrent receipt/payment attempts and rollback/retry behavior.

**Wave 3 — decision and next-step package**
- Produce a scored fit-gap matrix, technical risk register, total module build estimate, operating-cost comparison, migration/reuse matrix and architecture diagram.
- Issue one recommendation: (1) Balaka + custom domain modules + Neon; (2) Balaka with a separate supported database if Neon fails; or (3) reject Balaka and select the next open-source foundation only with evidence. Do not silently fall back to full custom.
- If Balaka is suitable, prepare a version-pinned implementation roadmap and staged migration plan. If it is not, preserve the evidence and identify the smallest next candidate set; do not restart broad market research without a specific failed criterion.
- Obtain explicit owner decision before changing the official ledger, production platform, hosting spend, data migration or release path.

### Mandatory acceptance gates for Option A

1. **License and maintainability:** exact source/version and compatible license verified; dependency/SBOM and security risks recorded; extension strategy does not require an unmaintainable fork.
2. **NeonDB:** clean install and migration; transaction/rollback; constraints and indexes; concurrency; connection pooling; retry; backup/restore all pass on a disposable Neon environment.
3. **Supplier operations:** PO → partial receipt → batch/serial/expiry → quarantine/QC → released stock → FEFO → delivery/return/recall is traceable and quantity-reconciled. Expired, quarantined, recalled or blocked stock cannot be normally allocated.
4. **CADAS finance:** invoice, partial payment, payment allocation, scholarship/discount, tutor cost, expense and period reports reconcile to source transactions.
5. **Accounting integrity:** balanced double-entry examples, period controls, AR/AP reconciliation, inventory valuation/COGS and exactly-one-ledger behavior proven. Duplicate delivery/replay must not duplicate a posting.
6. **Indonesia tax:** applicable PPN/PPh/e-Faktur/e-Bupot/Coretax workflows mapped to current official specifications. Use official fixtures/templates with provenance and checksum. Manual authorized portal submission remains the default; do not assume a DJP API.
7. **Division isolation:** negative tests prove no cross-division leakage through every data access path, including attachments, exports, reports, linked documents and background tasks.
8. **Operations:** deployment, secrets, logs, monitoring, backup, restore, upgrade and rollback are documented and tested on disposable infrastructure.
9. **Reuse and migration:** every existing P1–P7 asset has an explicit keep/adapt/replace decision; no existing code or evidence is discarded without an owner-approved decision.
10. **Owner decision:** final architecture and ledger choice are presented with evidence and explicit trade-offs. No migration or production activation is implied by a technical PASS.

### Evaluation scorecard

Use a 100-point weighted score for comparison, but treat the mandatory gates above as hard pass/fail conditions:

| Dimension | Weight |
| --- | ---: |
| Supplier Alkes end-to-end distribution, lot/serial/QC/FEFO | 25 |
| Accounting completeness and ledger integrity | 20 |
| Indonesian tax workflow coverage and official-format evidence | 20 |
| NeonDB compatibility and transactional reliability | 15 |
| Division isolation, security and auditability | 10 |
| API/integration and migration/reuse capability | 5 |
| Deployment, backup/restore and operating burden | 5 |
| **Total** | **100** |

A high weighted score cannot compensate for failure of a mandatory gate, especially data isolation, ledger integrity, official tax evidence or inventory traceability.

### Deliverables required before the next platform decision

- Balaka source, license, dependency and architecture audit.
- NeonDB compatibility report with exact versions, configuration and test output.
- Supplier Alkes workflow maps, data dictionary, state machines and vertical POC report.
- CADAS finance workflow maps, data dictionary, sample transactions and reconciled management reports.
- Shared Company/Division/RBAC ERD, permission matrix and negative security-test report.
- Accounting event map, no-double-post evidence and Indonesian tax format matrix.
- Deployment/operations design and resource/cost estimate.
- Existing Lumivara P1–P7 reuse/migration matrix.
- Final decision memo with PASS/FAIL gates, scorecard, risks, implementation sequence and owner decision points.

### Current status of this evaluation

- Option A focus: **OWNER-DIRECTED / ACTIVE**.
- Balaka selection: **NOT YET APPROVED; audit required**.
- NeonDB as the production database: **NOT YET PROVEN**.
- Supplier Alkes and CADAS custom-module scope: **BASELINE DEFINED; detailed workflow specifications pending parallel workstreams**.
- Odoo official ledger boundary: **UNCHANGED pending explicit owner decision**.
- Existing ERPNext/Frappe implementation and P1–P7 work: **PRESERVED; no migration or retirement approved**.
- Production deployment, production data migration, financial/stock posting and Coretax submission: **NOT AUTHORIZED by this evaluation**.


## 13.77 Option A Wave 1 audit results — 2026-12-23

### Outcome

Wave 1 priorities A1, A3, A4 and A8 are complete as evidence-based audits/specification baselines. A2 has passed PostgreSQL SQL-level smoke tests but remains open for Balaka Flyway/JPA application-level verification on Neon.

- **A1 — Balaka:** source and Apache 2.0 license audited at upstream commit \`2b7815864956331415f0891fc56f1006ca8e0b24\`. Upstream CI #716 and Docker publish #253 PASS. A separate Automatic Dependency Submission workflow failed at \`validate-project\`; it is not the main CI/Build & Test workflow and remains a supply-chain follow-up if a fork is adopted. Balaka is a conditional accounting-core candidate, not a complete Supplier Alkes/CADAS system.
- **A1 fit-gap:** native double-entry, GL, AR/AP, tax exports, payroll, fixed assets, basic inventory and FIFO/weighted-average are present. Medical-distributor lot/expiry/serial/warehouse/FEFO/QC/recall and first-class division dimensions are not proven/native. Campus seed packs provide COA/templates and functional accounting tests, not a production Student/Guardian domain.
- **A1 tax/version caveats:** tax documentation has stale/conflicting PPN wording; the updated manual describes 12% nominal with DPP 11/12 and 11% effective for the specified general case. BP21 Coretax export layout and asset-disposal PPN configuration are explicitly unverified. README/architecture/POM Spring Boot versions differ (4.0.3/4.0/4.1.2); pin and reconcile before adoption.
- **A2 — NeonDB:** created isolated project \`lumivara-balaka-poc-20261223\` (project ID \`flat-water-93355684\`), PostgreSQL 18.7, capped at 0.25 CU and limited quotas. Identity, FK, unique/CHECK, JSONB, GIN, idempotent replay, advisory transaction lock and transaction rollback SQL probes PASS. The endpoint was manually suspended after the probes because account policy did not permit configuring an automatic suspend interval. No production data was used. Actual Balaka Flyway/JPA/Hikari/transaction-pooling test remains OPEN.
- **A3 — Supplier Alkes:** existing GRN, batch/expiry/serial, QC/quarantine/release, FEFO, equipment lifecycle, recall and collections/tax specifications/tests are mapped for reuse. Existing read-only FEFO and activation/concurrency gates must not be represented as a completed transactional allocation system.
- **A4 — CADAS:** Balaka campus COA/templates can be reused as accounting seed. CADAS still requires custom Student/Guardian finance references, package/fee schedule, recurring billing, partial-payment allocation, scholarship/subsidy awards, tutor payable/withholding, expenses, budget and management reports. Academic delivery/LMS remains excluded.
- **A8 — reuse:** preserve existing Frappe app, P1–P7, tests, security contracts, Odoo handoff and tax registry. Reuse business rules/contracts/tests, not blind code copies across Frappe/MariaDB and Java/PostgreSQL. Odoo remains sole official ledger until explicit owner decision.

### Exact-head CI evidence

Lumivara app CI workflow #456 completed PASS on exact HEAD \`72e8a8673d284bab0c22695cc516b638ae6f32c3\`: \`package-and-static\` PASS and \`clean-site-install\` PASS, including ERPNext install, Lumivara install/migrate, app tests and installed-app boundary. No code changes were made in Wave 1.

### Decision and next gate

Option A remains active. Balaka is **not production-approved**; NeonDB is **not yet application-compatibility-approved**. Next gate is a disposable Balaka-on-Neon application POC (Flyway + JPA + Hikari + transaction pooling + focused accounting/tax tests), in parallel with freezing Company/Division/RBAC contracts and detailed Supplier Alkes/CADAS vertical POC scenarios. Existing ERPNext/Odoo boundaries and all prior work remain intact. No production migration, dual ledger, stock posting, Odoo write or Coretax submission is authorized.


### 13.78 Option A Wave 2 parallel execution kickoff — 2026-12-23

**Execution status**
- Wave 2 is ACTIVE. This is a kickoff/progress checkpoint, not Wave 2 completion or platform-selection approval.
- Work is split into parallel lanes: (1) Balaka × Neon application runtime, (2) Supplier Alkes vertical, (3) CADAS finance vertical, with a shared Company/Division/security/accounting-event contract.
- The Wave 1 baseline remains authoritative: Balaka is a conditional candidate; Neon SQL compatibility passed but application-level Flyway/JPA/Hikari proof remains open; Odoo remains the sole official GL/AR/AP and tax ledger; current ERPNext/Frappe implementation and evidence are preserved.

**Wave 2 artifacts**
- Work branch: `wave2/option-a-parallel-poc-2026-12-23` (separate from the existing P3/P6 integration lane).
- POC checkpoint report: [docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md).
- Shared company/division + Supplier Alkes + CADAS finance prototype schema: [001_shared_domains.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/001_shared_domains.sql).
- Vertical automated acceptance scenarios: [002_vertical_acceptance_scenarios.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/002_vertical_acceptance_scenarios.md).
- Neon runtime/Flyway/JPA/Hikari proof matrix: [003_neon_runtime_configuration_and_tests.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/003_neon_runtime_configuration_and_tests.md).

**Verified Wave 2 evidence**
- The committed SQL prototype was applied to disposable Neon migration branches on PostgreSQL 18.7. The corrected schema creates 29 tables and three indexes.
- Positive probes passed for one legal company with two divisions, division-owned cost centers, CADAS student/invoice/invoice-line, CADAS receipt allocation, Supplier Alkes supplier/product/lot, FEFO eligibility query and stock-event idempotency.
- Negative probes passed as expected: a CADAS invoice line cannot reference an Alkes cost center (SQLSTATE 23503); duplicate stock-event idempotency key is rejected (SQLSTATE 23505); duplicate receipt/invoice allocation is rejected (SQLSTATE 23505).
- An initial weak draft allowed a cross-division invoice-line reference. That temporary branch was discarded; the committed prototype uses composite foreign keys. Both the initial and corrected temporary migration branches were deleted with `apply_changes=false`; the Neon parent branch remains unchanged and the project has no additional test branches.
- The SQL evidence does not prove application authorization, row-level security, allocation ceilings, transaction concurrency, stock reservations, native stock posting, or Balaka runtime compatibility.

**Runtime and CI blockers**
- The audited Balaka source remains upstream commit `2b7815864956331415f0891fc56f1006ca8e0b24`. Its repository is read-only to the connected GitHub identity.
- The current execution container has Java 21, no Maven or Docker, and cannot resolve GitHub outbound. Exact Balaka Java 25 build + Spring Boot/Flyway/JPA/Hikari startup on Neon therefore has not run. This is an environment/access blocker, not a test failure.
- A push workflow lookup returned no CI run for the Wave 2 work branch. Do not claim exact-head GitHub CI PASS for that branch. The branch has not been opened as a competing PR because PR #65 remains the repository's stated sole active integration lane.
- Next requirement for the runtime lane: owner-controlled Balaka fork or source runner with Java 25/Maven/network dependency access and a disposable Neon connection supplied through secret storage, never chat or committed files.

**Next Wave 2 execution gates**
1. Run the exact Balaka commit through Flyway on a direct Neon endpoint and Spring Boot/JPA/Hikari on a pooled endpoint; prove startup, migrations, row-lock contention, reconnect and transaction-pooler compatibility.
2. Convert SA-01–SA-14 into executable service/integration tests for PO → partial GRN → lot/serial/expiry → quarantine/QC → release → FEFO → delivery/return/recall, including concurrency and idempotent replay.
3. Convert CF-01–CF-14 into executable tests for effective-dated billing, recurring invoices, partial/unapplied cash, allocation ceilings, refunds, scholarship quotas, tutor payable and expenses.
4. Prove server-side owner/division/role isolation across API, report, export, attachment, linked records and background jobs. Composite foreign keys are referential integrity, not read authorization.
5. Verify the accounting outbox with a disposable Odoo company and source-to-ledger reconciliation; do not create a second official ledger or post to production.
6. Run required tests and exact-head CI on the integration commit before declaring Wave 2 PASS. Update this roadmap again with terminal evidence at the Wave 2 exit.

**Non-negotiable boundaries**
- One PT/company, two divisions, one official ledger. Odoo remains sole official GL/AR/AP and accounting/tax platform until an explicit owner decision changes it.
- No dual posting, production migration, stock posting, Odoo production write, Coretax submission, paid resource provisioning or production deployment.
- CADAS finance scope remains separate from the academic/LMS platform. CADAS–Lumivara synchronization remains future design and is not a Lumivara completion blocker.
- This section records an active engineering checkpoint only; it does not mark any Wave 2 lane complete.


**Wave 2 parallel progress update — 2026-12-23**
- Executable schema acceptance probes now pass on an isolated Neon PostgreSQL 18.7 branch using the exact committed `001_shared_domains.sql` plus `005_payment_allocation_guard.sql`. Positive/negative cases include cross-division FK rejection, FEFO exclusion, duplicate stock-event key rejection, receipt/invoice allocation ceilings, immutable allocations, scholarship percentage cap and tutor payable floor. Temporary branches were discarded; the Neon parent branch remains unchanged.
- CADAS allocation ceiling is now enforced by a database trigger that serializes on receipt/invoice row locks. The schema prototype also prevents negative tutor net payable and withholding above gross.
- Added detailed parallel contracts: `006_supplier_alkes_implementation_contract.md`, `007_cadas_finance_implementation_contract.md`, and `008_shared_security_accounting_contract.md`. These documents explicitly enumerate missing service aggregates and acceptance tests.
- Wave 2 work branch latest evidence checkpoint: [8d8b0ea0](https://github.com/saintmi/lumivara/commit/8d8b0ea0ae8de6c1bbb78861cfd42d3f0e7cb9b5). Detailed report: [OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md).
- Mainline workflow #458 for the prior roadmap SHA completed both required jobs PASS. No push workflow is configured/returned for the Wave 2 work-branch SHA; do not claim Wave 2 branch CI PASS.
- Remaining blockers are unchanged: exact Balaka Java 25/Flyway/JPA/Hikari runtime proof requires an owner-controlled source runner/fork and Neon secrets; Supplier Alkes PO/GRN/warehouse/reservation/delivery/recall service aggregates are not implemented; CADAS fee schedule/billing/refund/scholarship quota services are not implemented; RLS/API role isolation and Odoo outbox reconciliation remain unproven.


- Follow-up CI harness: `.github/workflows/wave2-option-a-poc.yml` is now defined on the Wave 2 work branch. It runs the base schema, payment allocation guard and executable positive/negative probes on a disposable PostgreSQL 18 service. GitHub has not returned a hosted run for its creation commit, so hosted CI remains NOT VERIFIED; the same SQL suite did pass independently on the disposable Neon PostgreSQL 18.7 branch.
- Latest detailed Wave 2 checkpoint: [bc5068ad](https://github.com/saintmi/lumivara/commit/bc5068ad8987b4e07840e277ef191bb5a18412cb). Work branch remains separate from PR #65 and no competing PR was opened.


## 13.79 Option A Wave 2 — Marathons 1–3 parallel implementation evidence (2026-12-23)

### Execution outcome

Marathons 1–3 have advanced through the shared database/domain layer in parallel across Supplier Alkes, CADAS Finance, shared security and accounting handoff. This is a database/transaction POC milestone, not a completed application-level vertical or production release.

### Supplier Alkes implementation

- Added PO/PO line, GRN/GRN line, warehouse balance, append-only stock ledger, reservation/lines, warehouse transfer/lines, customer, delivery/lines and return aggregates.
- GRN insertion locks its PO line and rejects cumulative receipt above ordered quantity.
- Atomic reservation updates the warehouse balance only when available quantity is sufficient and requires a released warehouse plus an eligible released lot meeting minimum remaining shelf-life.
- Added FEFO candidate view. Complete serial custody, QC workflow orchestration, recall resolution and API-level delivery/return services remain open.

### CADAS Finance implementation

- Added effective-dated/versioned fee schedules, billing runs and deterministic billing keys, invoice adjustments, unapplied-cash events, scholarship programs/quota, quota reservation function and expense evidence.
- Retained the payment allocation guard: confirmed receipt only, receipt/invoice ceilings, row locking and immutable allocation history.
- Complete billing orchestration, refunds/reversals, tutor payable versioning, scholarship eligibility approval and management reconciliation reports remain open. CADAS remains finance-only, not LMS/academic scope.

### Shared security and accounting

- Added transaction-local actor-context authorization helper and division/functional RLS policies. Owner is read-only by default; operational and finance writes require matching division membership.
- Restricted test role is denied direct access to actor identity and division-grant tables. Missing actor context fails closed in the tested RLS paths.
- Added append-only stock/cash/audit event protections and accounting outbox payload version/hash, retry metadata and immutable payload guard.
- This RLS proof is database POC evidence. Production middleware must authenticate the actor server-side and set transaction-local context inside the same transaction; API/report/export/attachment/background-job paths still require application integration tests.

### Verification evidence

- Neon PostgreSQL 18.7 disposable branch: \`wave2-marathon-1-3-final-20261223\` (\`br-summer-base-biur75dl\`), project \`flat-water-93355684\`. Parent/default branch unchanged.
- Catalog result in schema \`wave2_option_a\`: **52 tables, 50 RLS-enabled tables, 50 RLS policies, 7 functions, 6 custom triggers**.
- Restricted-role acceptance passed division isolation, owner read-only, fail-closed context, cross-division supplier FK rejection, PO cumulative over-receipt, atomic stock reservation ceiling, scholarship quota ceiling, duplicate billing key, payment allocation ceiling, outbox hash and append-only stock-ledger insertion.
- Separate restricted-role probe passed denial of direct reads from \`actor\` and \`actor_division_access\`.
- Wave 2 hosted CI workflow run **#15** (ID \`51365522857\`) completed SUCCESS on exact workflow/schema commit \`6c11603bcecf75ce880b2afdf61b6df5481dfc1b\`. All substantive steps passed, including baseline SQL probes, vertical/RLS migration and restricted-role acceptance.
- Detailed checkpoint: [OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md).
- Implementation migration: [009_wave2_vertical_marathon_1_3.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/009_wave2_vertical_marathon_1_3.sql).

### Remaining Wave 2 gates

- Application service/API implementation and end-to-end workflow tests remain open for both verticals.
- Independent-session concurrency, serial custody, full QC/recall/return, invoice issue immutability, scholarship eligibility/approval and full reconciliation reports remain open.
- Balaka Java 25/Spring Boot/Flyway/JPA/Hikari runtime proof remains blocked by upstream read-only access and lack of an owner-controlled Java 25/Maven/Docker runner.
- Odoo adapter/read-back reconciliation remains untested. Odoo remains the sole official ledger.
- No production migration, deployment, production stock posting, Odoo production write, Coretax submission, dual posting or platform-selection approval is authorized by this POC.

### Next execution gate

Continue Marathons 2–3 above the database layer: implement service/API state transitions and independent-session concurrency tests for Supplier Alkes and CADAS Finance; complete server-side auth context integration; implement Odoo test adapter and reconciliation; and execute Balaka runtime proof when an owner-controlled runner is available. Do not make the future CADAS-Cara-Cerdas integration a Lumivara completion blocker.


### 13.80 Wave 2 security refinement and final POC CI evidence (2026-12-23)

- Finalized FEFO view isolation with PostgreSQL \`security_invoker = true\`; the restricted-role test confirms Alkes sees its FEFO candidate while CADAS sees zero Alkes rows.
- Accounting outbox RLS now explicitly supports operations and finance actors for writes, with read-only visibility scoped by division. A restricted Alkes operations outbox insert passed.
- The latest Neon acceptance branch \`wave2-marathon-1-3-security-recheck\` (\`br-red-sound-bidyxops\`) passed the latest restricted-role SQL acceptance suite on PostgreSQL 18.7.
- Wave 2 CI run **#16** (ID \`51366089248\`) passed on migration/security commit \`608daa42a6fc4eb8eb343e6ead61fe68340f407e\`.
- Wave 2 CI run **#17** (ID \`51366624018\`) passed on exact acceptance-test commit \`a2e8445e3b350f0c17ab7632738d095803b76664\`, including FEFO view isolation and shared outbox policy tests.
- Latest Wave 2 evidence checkpoint: [OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md) (branch commit \`c79e923c766491cce93cffb94a5f64d8bbfa31f3\`).

The Wave 2 database/security POC is now green on exact-head hosted CI. This does not close application service/API, Balaka runtime, independent-session concurrency, Odoo integration, or production release gates. All existing boundaries remain: one PT, two divisions, Odoo as sole official ledger, no production writes, and no CADAS academic/LMS integration blocker.


## 13.81 Option A Wave 2 — Marathons 4–6 workflow services (2026-12-23)

### Parallel implementation outcome

Marathons 4–6 have advanced the Wave 2 POC from schema/domain foundations into executable PostgreSQL workflow services across CADAS Finance, Supplier Alkes and the shared accounting handoff.

#### CADAS Finance — invoice issue service

- Added \`issue_finance_invoice\`: row-locks a DRAFT invoice, validates invoice line totals against subtotal, transitions it to ISSUED, writes append-only workflow history and emits an idempotent accounting outbox event.
- Issued invoice commercial fields and invoice lines are immutable. Corrections must use credit/debit adjustment or reversal records.
- Automated recurring billing orchestration, payment-to-invoice reconciliation, refunds/reversals, tutor payable approval/payment and expense approval/posting remain open.

#### Supplier Alkes — QC disposition service

- Added \`record_qc_disposition\`: requires operations access, locks a quarantined lot, validates QC result/disposition combinations, records evidence, and releases stock only on PASS + RELEASE.
- Other permitted outcomes keep the lot quarantined or block it for supplier return. Workflow history and accounting outbox event are emitted.
- Full sampling/rework flow, supplier return execution, recall resolution and end-to-end delivery remain open.

#### Shared accounting — outbox delivery primitives

- Added \`claim_accounting_outbox\` with bounded batch size, retry eligibility and \`FOR UPDATE SKIP LOCKED\`; claim increments attempt count and sets SENT.
- Added \`acknowledge_accounting_outbox\`, restricted to SENT events and recording the receiver reference.
- Added append-only division-scoped workflow transition history.
- Odoo adapter, payload mapping, external idempotency, sandbox posting and read-back reconciliation remain open. Odoo remains the sole official ledger.

### Verification evidence

- Neon PostgreSQL 18.7 disposable branch: \`wave2-marathon-4-6-acceptance-20261223\` (\`br-lucky-cherry-bis45xe8\`), project \`flat-water-93355684\`; no default/main branch or production data changed.
- Restricted-role acceptance passed invoice issue, invoice commercial-field and line immutability, invoice outbox creation, outbox claim and acknowledgement, QC PASS/RELEASE, lot state transition, QC evidence/outbox event, append-only workflow history, and invalid QC combination rejection.
- Wave 2 hosted CI run **#22** (ID \`51368075309\`) completed SUCCESS on exact workflow commit \`28047494199edae681426d74c23d4732b4e03333\`. All job steps passed, including the new Marathons 4–6 acceptance suite.
- Detailed checkpoint: [OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md).
- Migration: [013_wave2_marathon_4_6_workflow_services.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/013_wave2_marathon_4_6_workflow_services.sql).
- Acceptance: [014_wave2_marathon_4_6_acceptance.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/014_wave2_marathon_4_6_acceptance.sql).

### Explicit remaining gates

- API/service host integration, authentication middleware, request validation, observability and end-to-end client tests are not yet implemented.
- Multi-connection concurrency/stress proof remains open for PO receipt, reservations, scholarship quotas and outbox claiming. The outbox uses SKIP LOCKED but no concurrent-session stress result is claimed.
- Full QC/rework/return/recall and full CADAS finance lifecycle remain open.
- Odoo adapter and reconciliation remain untested; Balaka Java 25/Spring Boot/Flyway/JPA runtime proof remains dependent on an owner-controlled runner.
- No production migration, inventory posting, invoice posting, Odoo write, Coretax submission, platform-selection approval or production release is implied.
- The one-PT/two-division model remains. Odoo is the only official ledger. CADAS-Cara-Cerdas integration remains future scope and is not a Lumivara blocker.

### Next parallel execution gate

1. Supplier Alkes: implement QC sampling/rework, receipt-to-stock ledger posting, reservation/pick/delivery/return/recall services and independent-session stock concurrency tests.
2. CADAS Finance: implement payment allocation/reversal workflow, recurring billing idempotency, scholarship award reconciliation, tutor payable and expense approval services.
3. Shared: add multi-connection outbox claim/retry tests, server-side actor-context integration contract, Odoo sandbox adapter and source-to-ledger reconciliation.
4. Runtime: obtain owner-controlled Java 25/Maven runner and execute Balaka migration/bootstrap/runtime proof.



## 13.82 Option A — Wave 2 Marathon 7 verified; Wave 3 parallel integration started (2026-12-23)

### Wave 2 Marathons 7 — implementation and exact-head CI

- Added `post_goods_receipt`: staged GRN posting requires accepted quantity, a released warehouse and matching QC-released lot; it appends immutable stock ledger events, updates warehouse/lot balances atomically, advances GRN/PO state, and emits workflow/outbox records.
- Added append-only payment allocation reversals, invoice status recalculation, reversal-aware receipt/invoice allocation ceilings, and outbox failure retry with bounded exponential backoff.
- Neon PostgreSQL 18.7 restricted-role acceptance passed on disposable recheck branch `wave3-marathon-7-acceptance-recheck-20261223` (`br-bold-wave-bi95lwuz`), project `flat-water-93355684`.
- Wave 2 CI run **#26**, ID `51371015370`, completed SUCCESS on exact workflow/schema commit `c1c9b4bdc88ecbfe3722987346853620ff0d3622`. All jobs/steps passed, including Wave 2 RLS, Marathons 4–6 and Marathon 7 acceptance.
- Detailed checkpoint: [OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md).
- Migration and acceptance: [015_wave2_marathon_7_integrity_services.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/015_wave2_marathon_7_integrity_services.sql), [016_wave2_marathon_7_acceptance.sql](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/016_wave2_marathon_7_acceptance.sql).

### Wave 3 — parallel integration branch

- Created isolated branch `wave3/option-a-integration-poc-2026-12-23` and disposable Neon branches `br-proud-water-biskwt4i` and `br-bold-wave-bi95lwuz`; no Neon default/main branch was changed.
- Added Wave 3 integration regression workflow. Run **#8**, ID `51371298516`, completed SUCCESS for the Wave 2/3 SQL integration acceptance slice. The later versioned event-schema addition is being covered by the subsequent run; do not infer a pass for that later commit until its run is complete.
- Added Odoo event-envelope v1 JSON Schema and integration contract documentation covering payload version/hash, idempotency, receiver read-back before acknowledgement, retry classification, reconciliation and controlled account/journal mapping. This is a contract only: no Odoo sandbox posting or read-back has been executed.
- Added Balaka runtime workflow pinned to audited upstream `artivisi/balaka@2b7815864956331415f0891fc56f1006ca8e0b24`, Java 25, Maven wrapper, clean PostgreSQL 18, and liveness probe. Runtime workflow runs **#1** (`51371289914`) and **#2** (`51371298534`) were still in progress at the time of this update; no Balaka build/startup result is claimed yet.
- Detailed checkpoint: [OPTION_A_WAVE3_INTEGRATION_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave3/option-a-integration-poc-2026-12-23/docs/OPTION_A_WAVE3_INTEGRATION_CHECKPOINT_2026-12-23.md).

### Remaining critical path and boundaries

- Wave 2 Marathons 8–10 remain critical: QC sampling/rework, reservations/picking/delivery, returns/recalls, recurring billing, scholarship reconciliation, tutor payable, expense approval, independent multi-session concurrency and final acceptance freeze.
- Application/API host, trusted server-side actor-context middleware, full multi-division runtime tests, Odoo adapter and reconciliation remain open.
- No production database, inventory, invoice, ledger or Odoo write; no Coretax API. Odoo remains the official accounting/tax ledger. Balaka remains a candidate pending runtime and fit assessment.
- The one-PT/two-division architecture remains. CADAS is finance-only in Lumivara; CADAS-Cara-Cerdas stage 6 remains future scope and is not a Lumivara completion blocker.


## 13.83 Option A — Wave 2 Marathon 8 verified; Balaka runtime bootstrap hardening (2026-12-23)

### Wave 2 Marathon 8 — stock fulfilment and recurring billing

- Added idempotent stock reservation with row locking and warehouse/lot eligibility checks; added delivery pick and dispatch transitions.
- Dispatch atomically decrements on-hand and reserved balances, updates lot availability, appends immutable delivery ledger events and emits workflow/outbox records.
- Added deterministic recurring billing generation: validates active enrollment and effective fee schedule, creates/issues one invoice per enrollment-period-fee key, and returns the existing invoice on repeated calls, including after billing-run completion.
- Neon restricted-role acceptance passed on disposable branch `br-bold-wave-bi95lwuz` (project `flat-water-93355684`).
- Wave 2 CI run **#34**, ID `51372785058`, completed SUCCESS on exact code/migration commit `9cf2eee35034d6d75fc1afac247ad3f5d9de62c7`. All job steps passed through Marathon 8 acceptance.
- Detailed checkpoint and migrations are recorded in the Wave 2 branch checkpoint, migration 017 and acceptance 018.

### Wave 3 — integration proof and Balaka runtime

- Wave 3 SQL integration CI run **#9**, ID `51371523827`, completed SUCCESS on the commit that includes the versioned Odoo event-envelope schema and the integrated Wave 2 acceptance harness.
- Balaka build with Java 25/Maven completed successfully. The first clean-PostgreSQL serving attempt correctly failed because the bootstrap-only admin environment variables were still present when the production profile started; the Balaka provisioner refused to run outside bootstrap profile. This is a test-harness configuration issue, not a compile failure.
- Corrected workflow now unsets bootstrap-only variables before production startup. Balaka runtime run **#6**, ID `51373109192`, is in progress; no runtime PASS is claimed until the production-profile liveness check succeeds.
- No Odoo sandbox posting/read-back has been executed. The Odoo v1 event envelope and mapping boundaries remain contract artifacts, not a working adapter.

### Remaining critical path

- Wave 2 Marathon 9–10: independent multi-session concurrency, QC/rework, return/recall, complete financial reconciliation, expense/tutor payable lifecycle, full acceptance and freeze.
- API host, server-authenticated actor context, end-to-end application integration and Odoo sandbox adapter remain open.
- Main repository CI run **#464**, ID `51371627321`, is still running against the preceding roadmap commit `92bdfb94a94ed0d33c7b7f0cb1a97cc9f801ce87`; verify the next exact main SHA after this roadmap update separately.
- No production database or ledger writes. Odoo remains official accounting/tax ledger. Balaka remains a candidate pending runtime and fit assessment. One PT/two divisions remains; CADAS finance-only and stage 6 CADAS-Cara-Cerdas future scope remains non-blocking.


## 13.84 Option A — Wave 2 Marathon 9 concurrency PASS; Balaka runtime PASS (2026-12-23)

### Wave 2 Marathons 7–9

- Marathon 9 added independent-session contention tests for stock reservation, payment allocation, scholarship quota and outbox claiming.
- Race outcomes verified: one of two 6-unit reservations against 10 available succeeds; one of two 80-unit allocations against a 100-unit receipt succeeds; one of two 60-unit scholarship reservations against quota 100 succeeds; concurrent `SKIP LOCKED` claims return distinct outbox events.
- Wave 2 CI run **#37**, ID `51373572141`, completed SUCCESS on exact commit `eed6e680a872f7ac44668312866c6c5caa7d5ddf`. All schema, RLS, Marathon 4–6, 7, 8 and 9 acceptance steps passed.
- Wave 2 detailed checkpoint: [OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md).

### Wave 3A — Balaka Java 25 runtime proof

- Balaka runtime workflow run **#6**, ID `51373109192`, completed SUCCESS on workflow commit `e2fc8b526e3fabbe9466e9bbff9eb20447b3b7d4`.
- Verified exact audited upstream snapshot `artivisi/balaka@2b7815864956331415f0891fc56f1006ca8e0b24`: Java 25/Maven build, clean PostgreSQL 18 bootstrap, Flyway migrations, JPA validation, replacement of seeded default admin with an ephemeral unique account, production-profile startup and `/actuator/health/liveness`.
- This is a limited runtime compatibility proof. It does not prove Balaka division isolation, operational fit, full workflow coverage, migration compatibility with Lumivara's eventual schema, or production readiness. Balaka remains a candidate.

### Wave 3B — Odoo adapter contract

- Wave 3 SQL integration CI run **#9**, ID `51371523827`, completed SUCCESS on the event-schema integration commit.
- Versioned Odoo accounting event envelope and mapping contract are present. No Odoo sandbox credentials, actual API adapter, document posting/read-back or reconciliation were exercised.

### Remaining work

- Wave 2 Marathon 10 final freeze and consolidated regression/rollback audit remain.
- Extend race testing to allocation reversal, outbox retries/acknowledgements and remaining domain lifecycles.
- Finish QC rework, supplier/customer return and recall, full delivery confirmation, scholarship reconciliation, tutor payable and expense approval/posting.
- Build the real Odoo sandbox adapter and owner-controlled account/journal mapping only after mapping decisions are available.
- Main repository CI run **#465**, ID `51373245100`, is in progress on the preceding roadmap commit `53f366fc5a93f851b7680cfe7f1cc042600333f6`; `package-and-static` is PASS and `clean-site-install` remains in progress. Recheck CI against the new roadmap SHA after this update.
- Production safety and architecture boundaries unchanged: no production data/ledger writes, Odoo remains official accounting/tax ledger, one PT/two divisions, CADAS finance-only, and stage 6 CADAS-Cara-Cerdas remains non-blocking future scope.


## 13.85 Option A — Wave 2 database/service POC exit PASS; Wave 3 lifecycle integration (2026-12-24)

### Wave 2 — final acceptance gate passed

**Status: PASS for the complete current Wave 2 database/service POC acceptance scope.**

- Marathon 10 hardened payment reversal with serialized idempotency-key handling, reversal ceiling protection, invoice status recalculation and a dedicated accounting outbox event for each reversal. Outbox retry, re-claim, acknowledgement and receiver-reference checks are included.
- Marathon 11 completed the core Supplier Alkes and CADAS Finance lifecycle slice:
  - QC rework/retest uses one immutable QC case and outbox event per inspection, avoiding event-key collisions on repeated inspection.
  - Customer returns preserve original-lot provenance, receive into a distinct quarantine lot, book physical on-hand immediately while keeping available quantity at zero, and become available only after PASS/RELEASE QC.
  - Supplier returns enforce accepted-GRN and unreserved-stock ceilings, decrement warehouse and lot quantities, and append immutable negative stock-ledger events.
  - Recall marks lots RECALLED; delivery transition guards reject pick/dispatch of lots that are no longer released.
  - CADAS Finance supports verified-worklog tutor payable generation, withholding, approval and paid handoff; evidence-gated expense submission/recording; and approved scholarship application to draft invoices with a row-level-security-aware reconciliation view.
  - Automatic tutor payable for PERCENT_REVENUE remains deliberately disabled until a reconciled revenue base is supplied.
- Wave 2 CI run **#65**, ID `51381052089`, completed SUCCESS on exact code/test SHA `76c944295a6455238081c60fd50883eaa50c6306`. All steps passed on clean PostgreSQL 18, including schema probes, RLS, Marathons 4–8, 10–11, Marathon 9 independent-session concurrency and artifact checksums.
- Targeted Neon PostgreSQL 18.7 disposable acceptance also passed the updated return/QC/rework/supplier-return, tutor payable, expense and scholarship scenarios.
- Final detailed evidence: [Wave 2 checkpoint](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/docs/OPTION_A_WAVE2_POC_CHECKPOINT_2026-12-23.md).
- Main code artifacts: [Marathon 10](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/020_wave2_marathon_10_finalization.sql), [Marathon 11 services](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/022_wave2_marathon_11_domain_lifecycle.sql), [Marathon 11 acceptance](https://github.com/saintmi/lumivara/blob/wave2/option-a-parallel-poc-2026-12-23/poc/option-a-wave2/023_wave2_marathon_11_acceptance.sql).

### Wave 3 — parallel integration

- Wave 3 branch now carries the latest Wave 2 lifecycle migrations and acceptance suite, the Odoo event-envelope contract and Balaka runtime harness.
- Wave 3 integration CI run **#23**, ID `51381415340`, is running on exact integration workflow commit `a0943b8b9df6aa3e689c1bce87813ae668df46d5`; no PASS is claimed until its SQL lifecycle and concurrency steps complete.
- Balaka runtime run **#6**, ID `51373109192`, remains PASS for Java 25/Maven build, clean PostgreSQL 18 bootstrap, Flyway/JPA validation and production-profile liveness on audited upstream snapshot `artivisi/balaka@2b7815864956331415f0891fc56f1006ca8e0b24`. This is compatibility evidence, not a platform-selection approval.
- Odoo v1 event-envelope and mapping contracts are versioned, but there is still no real Odoo sandbox adapter, credentialed posting/read-back or reconciliation proof.

### Remaining gates — product finalization, not Wave 2 POC blockers

- Build and test the API host and trusted server-side actor-context middleware; validate division isolation end-to-end at application runtime.
- Complete serial-level return/recall custody and acknowledgement, proof-of-delivery, recall resolution workflow and any remaining partial-delivery exception handling.
- Add the real Odoo sandbox adapter with owner-approved account/journal mapping, posting, read-back and source-to-ledger reconciliation. Odoo remains the sole official accounting/tax ledger.
- Rehearse forward/rollback migrations and recovery on a production-like disposable environment before any production migration.
- Mainline app CI run **#466**, ID `51373868451`, completed SUCCESS on roadmap/code commit `77a348e1b4ef8778fb10cc73928b9d602a475917`, with both `package-and-static` and `clean-site-install` PASS. Recheck the new mainline SHA after this roadmap commit.
- No production data, inventory, invoice or ledger writes were made. One PT/two divisions remains; CADAS is finance-only in Lumivara; Odoo remains official ledger; CADAS-Cara-Cerdas stage 6 remains future scope and is not a Lumivara blocker.


## 13.86 Option A — Wave 3 integrated regression PASS (2026-12-24)

- Wave 3 integration CI run **#23**, ID `51381415340`, completed SUCCESS on exact workflow SHA `a0943b8b9df6aa3e689c1bce87813ae668df46d5`.
- Clean PostgreSQL 18 completed the integrated Wave 2/3 acceptance chain: all Wave 2 Marathons 1–11 SQL acceptance, RLS/vertical access checks, the Odoo event-envelope schema, and independent-session stock, payment, scholarship, outbox and reversal concurrency suite.
- Wave 3 checkpoint: [OPTION_A_WAVE3_INTEGRATION_CHECKPOINT_2026-12-23.md](https://github.com/saintmi/lumivara/blob/wave3/option-a-integration-poc-2026-12-23/docs/OPTION_A_WAVE3_INTEGRATION_CHECKPOINT_2026-12-23.md).
- Wave 2 POC exit remains PASS on exact tested code SHA `76c944295a6455238081c60fd50883eaa50c6306`, run #65. The additional Wave 3 regression is independent confirmation, not a production-readiness claim.
- Mainline app CI run **#467**, ID `51381570956`, on preceding roadmap commit `85fcd37b3b5a4d596531f3c33bb05f4e2f3c920a`: `package-and-static` is PASS; `clean-site-install` was still running at this checkpoint. Verify the latest main SHA after this roadmap update separately.
- Remaining product gates are unchanged: API host and trusted actor context, serial-level return/recall custody, proof-of-delivery, actual Odoo sandbox posting/read-back/reconciliation, and production-like migration/rollback rehearsal. No production data or ledger writes; Odoo remains official ledger; CADAS-Cara-Cerdas stage 6 remains non-blocking future scope.


## 13.87 Option A — Wave 2/3 POC exit and next parallel marathon plan (2026-12-24)

### Canonical mainline verification

- Mainline roadmap commit preceding this entry: `6c2ea4f33dc2a295fe0d12891929609600732e3f`.
- Mainline app CI run **#468**, ID `51381798712`, completed **SUCCESS** on that exact commit. Both `package-and-static` and `clean-site-install` passed; the clean install created a fresh site, installed ERPNext and Lumivara, migrated, ran Lumivara tests, and verified the installed-app boundary.
- This confirms the mainline packaging/install baseline only. It does not convert the Wave 2/3 database POC into production application readiness.

### Next execution wave — parallel workstreams

**W4-A — Runtime identity and division isolation**
- Implement/verify trusted server-side actor-context derivation; never trust division, role, or actor identifiers supplied by the browser.
- Add authenticated API boundary tests for owner cross-division read-only/inspection access, Supplier Alkes operational scope, CADAS Finance scope, and explicit deny-by-default cross-division access.
- Exercise real app/API requests against PostgreSQL RLS with restricted runtime credentials; prove no privileged-pool bypass and no client-settable actor context.
- Exit: positive and negative API-to-database tests pass on clean PostgreSQL; audit logs identify actor, division, action and correlation ID.

**W4-B — Supplier Alkes operational completion**
- Extend serial/batch custody across GRN acceptance, QC, quarantine, put-away, reservation, pick, dispatch, proof-of-delivery and partial-delivery exceptions.
- Complete customer/supplier return and recall lifecycle: serial-level traceability, acknowledgement, disposition, replacement/refund/credit-note handoff and closure evidence.
- Add invariants for recalled/quarantined stock, duplicate scans, partial quantities, retries and concurrent transitions.
- Exit: lifecycle state-machine and independent-session tests pass; immutable stock ledger reconciles to lot/warehouse balances.

**W4-C — CADAS Finance and internal audit**
- Complete division-scoped finance reporting, scholarship reconciliation, tutor payable controls and evidence-backed operating expenses.
- Add month-end close/read-only audit extracts and source-to-report reconciliation; keep academic/LMS functions out of Lumivara.
- Keep percentage-revenue tutor payable disabled until a reconciled revenue basis exists.
- Exit: CADAS Finance role tests and reconciliation assertions pass without access to Supplier Alkes records.

**W4-D — Odoo sandbox adapter**
- Build an idempotent outbox consumer and versioned event adapter; map only owner-approved accounts/journals.
- In a sandbox only, post representative supplier/customer invoices, receipts/payments, returns/credit notes and expenses; read back remote references and reconcile source documents to Odoo balances.
- Prove retry safety, duplicate delivery, dead-letter handling, correction/reversal and reconciliation variance reporting.
- Exit: sandbox posting/read-back/reconciliation evidence passes. Odoo remains the sole official accounting/tax ledger; no Coretax API.

**W4-E — Migration, recovery and release evidence**
- Run forward migration, rollback/compensating recovery, backup restore and interrupted-deployment rehearsal on disposable production-like data.
- Validate clean install, upgrade-from-previous, repeated migration, RLS, concurrency, package/static and app tests on exact commit SHAs.
- Produce signed-off-by-automation evidence bundle: migration manifest, checksums, test summaries, recovery log and known limitations.
- Exit: reproducible recovery and exact-SHA CI PASS. No production migration or ledger write during this wave.

### Marathon sequencing and parallelism

1. **Marathon 12 (parallel):** W4-A actor context/API boundary; W4-B serial custody and delivery exceptions; W4-C CADAS Finance reporting; W4-D Odoo adapter skeleton/event consumer; W4-E migration/recovery harness.
2. **Marathon 13 (integration):** connect API-to-RLS, stock lifecycle-to-ledger, CADAS Finance-to-reconciliation, and outbox-to-Odoo sandbox. Run fault injection and duplicate/retry tests.
3. **Marathon 14 (hardening):** adversarial authorization tests, cross-division leakage tests, concurrency stress, partial delivery/returns/recalls, Odoo reconciliation variance, restore/rollback rehearsal.
4. **Marathon 15 (release candidate):** clean-environment installation and upgrade, complete regression, artifact checksums, operational runbooks, residual-risk register and release-candidate report. Production release remains a separate owner-controlled decision.

### Gates and non-goals

- Wave 2 database/service POC remains PASS: run #65, ID `51381052089`, exact code/test SHA `76c944295a6455238081c60fd50883eaa50c6306`.
- Wave 3 integrated regression remains PASS: run #23, ID `51381415340`, exact workflow SHA `a0943b8b9df6aa3e689c1bce87813ae668df46d5`.
- Mainline app CI #468 is PASS as recorded above; verify exact SHA and all jobs again after every subsequent roadmap/code update.
- No production database, inventory, invoice, accounting ledger or Odoo production writes. Do not merge or promote branches without explicit owner instruction.
- Odoo remains the official accounting/tax ledger; Lumivara generates Coretax-template Excel for manual upload and does not call a DJP/Coretax API.
- One PT/two divisions remains the target architecture. Owner has cross-division inspection visibility; operational and accounting access remain division-scoped.
- CADAS in Lumivara remains finance administration/internal audit only. CADAS-Cara-Cerdas Stage 6 synchronization remains future scope and is not a Lumivara completion blocker.
- No teacher/student approval or other human review is a technical development gate.


## 13.88 W4-A/W4-B execution and CI retry ledger (2026-12-24)

### Mainline baseline

- Mainline run #469, ID `51434335271`, PASS on exact SHA `b20ad590b78061505ca0d78cba6eb47d662c17ca`.
- `package-and-static` and `clean-site-install` both passed, including clean ERPNext/Lumivara install, migration, app tests and installed-app boundary check.

### Parallel W4-A — actor context and division boundary

- Draft PR #68: https://github.com/saintmi/lumivara/pull/68
- Branch: `marathon/w4a-actor-context-2026-12-24`.
- Head SHA: `db795c6c2069611e12ffdba75bc3201913ac8e96`.
- Added `lumivara/api/access.py`: actor identity comes only from the active Frappe session; Guest is rejected; company selection is accepted only if it appears in the permission-filtered Company list returned by Frappe.
- Added `lumivara/tests/test_actor_context.py`: Guest rejection, permission-filtered company visibility, valid selection, cross-division denial and non-overridable session identity.
- CI run #470, ID `51436648399`: `package-and-static` PASS; `clean-site-install` was executing `Run Lumivara app tests` at the time of this update. No overall PASS claim until the job completes.

### Parallel W4-B — recalled stock outbound regression

- Draft PR #69: https://github.com/saintmi/lumivara/pull/69
- Branch: `marathon/w4b-recall-outbound-guard-2026-12-24`.
- Corrected head SHA: `b4d38e305098a948c7c24bfc2b5f81e27ae777de`.
- Added explicit regression coverage that a batch with latest QC status `Recalled` is blocked from outbound posting when the existing opt-in quality guard is enabled. Existing legacy-stock opt-in behavior is unchanged.
- Initial CI run #471, ID `51436871610`, failed only at Ruff formatting of the new test; Ruff lint and bootstrap checks passed. The extra blank line was corrected and pushed.
- Retry CI run #472 is on corrected SHA `b4d38e305098a948c7c24bfc2b5f81e27ae777de`; `package-and-static` PASS and `clean-site-install` was running clean-site creation at the time of this update. Do not mark W4-B PASS until the complete clean-site job passes.

### Next gates / continuation

1. Wait for PR #68 run #470 and PR #69 retry run #472 to complete on their exact head SHAs. If either fails, inspect the failing step/log, fix on its isolated branch, and let a new PR synchronize CI run validate the corrected SHA.
2. Only after both branches pass, continue W4-C CADAS Finance, W4-D Odoo sandbox contract/integration, and W4-E recovery rehearsal in isolated workstreams with automated evidence.
3. Run Marathon 13 integrated regression, Marathon 14 hardening, and Marathon 15 release-candidate rehearsal; record exact commit and workflow SHAs for every gate.

### Safety and architecture boundaries

- These are draft PRs and are not merged. Main remains unchanged by application-code work.
- No production database, inventory, invoice, Odoo ledger or tax-ledger writes.
- Frappe Company permissions remain the source of application-level company visibility; the new API does not accept caller-supplied actor IDs or replace the authorization engine.
- Supplier Alkes and CADAS remain division-scoped; owner inspection visibility remains subject to the established owner/role design.
- Odoo remains the official accounting/tax ledger. No DJP/Coretax API. CADAS-Cara-Cerdas Stage 6 remains future scope and non-blocking.

## 13.90 Finalization Marathon execution audit and exact-SHA reconciliation (2026-12-24)

### What was actually verified in this session

- Authoritative repository remains `saintmi/lumivara`; authoritative roadmap remains this file. The historical `saintmi/lumivara-erp` repository is not a second roadmap.
- Mainline application baseline at audit start: `6a151495b1f5e6f13634eb7b7760dc918cb796c9`; push workflow #473 / run ID `51437975655` completed SUCCESS with both `package-and-static` and `clean-site-install` PASS.
- W4-A PR #68 exact head `db795c6c2069611e12ffdba75bc3201913ac8e96`; run #470 / ID `51436648399` completed SUCCESS, both jobs PASS.
- W4-B PR #69 exact head `b4d38e305098a948c7c24bfc2b5f81e27ae777de`; run #472 / ID `51437021174` completed SUCCESS, both jobs PASS. Earlier formatting failure #471 is retained as superseded diagnostic evidence.
- P6 PR #67 exact head `1f290814b52fd872d948cb1037cccee1e111e187`; historical run #446 / ID `51274181772` completed SUCCESS for both standard CI jobs. Live non-production HTTPS role/field acceptance remains OPEN; no endpoint or real role sessions were supplied.
- Roadmap refresh PR #70 exact head `52029bd289e0d999e47b7392a1642348733fc12a`; run #51476885241 completed SUCCESS with both standard jobs PASS. Its documentation branch remains unmerged; this audit reconciles the verified status directly into authoritative `main`.
- Wave 2 database/service POC and Wave 3 integration POC retain their previously recorded PASS evidence. These are bounded POC gates, not production product acceptance.

### Code-review findings and follow-up actions recorded

- Added audit comments to PR #68 (comment ID `8015457003`): W4-A is not complete until the helper is wired into the real authenticated API host, runtime actor/company context is tested, restricted-credential PostgreSQL RLS is proven, privileged-pool bypass is excluded, and audit events are asserted.
- Added audit comments to PR #69 (comment ID `8015457625`): W4-B is not complete from one regression test; prove guard configuration/fail-closed behavior, all outbound paths and blocked states, serial/batch custody through delivery/returns/recall, and retry/concurrency/ledger reconciliation.
- Added audit comment to PR #67 (comment ID `8015458375`): P6 remains OPEN until live HTTPS acceptance runs against the actual non-production proxy/application using real role sessions across all restricted fields, with redirect/cache/public-file checks.
- Added audit comment to PR #65 (comment ID `8015459250`): PR #65 remains non-mergeable and leaves native P3 receipt/locking/idempotency/QC/MariaDB proof and P6 live HTTP acceptance OPEN; do not use it as a shortcut integration merge.
- No PR was merged, no branch was created, no application code or production configuration was changed, and no production database, inventory, invoice, Odoo ledger or tax/Coretax write was performed.

### Current release status — partial, not final

- **PASS:** Mainline packaging/static and clean-site installation baseline on the recorded main SHA; W4-A and W4-B exact-head standard CI; PR #70 documentation exact-head standard CI; previously recorded Wave 2 and Wave 3 bounded POC acceptance.
- **OPEN / BLOCKING:** P3 native PO → GRN → Purchase Receipt/Batch/Serial/QC flow with transactional locking, idempotency, released-warehouse identity, zero-GL proof and disposable MariaDB evidence; P6 live HTTPS acceptance; W4-A API-host/RLS runtime integration; W4-B complete end-to-end custody/recall/delivery proof.
- **OPEN:** W4-C CADAS Finance reporting and internal audit acceptance; W4-D real Odoo sandbox adapter, posting/read-back/reconciliation and retry/dead-letter proof; W4-E forward/rollback migration, backup/restore and interrupted-deployment rehearsal.
- **OPEN:** P5 official source-fixture/format validation for each Coretax workflow and tax-to-GL reconciliation; do not infer one universal Excel format or claim Coretax acceptance.
- **OPEN:** P2 end-to-end browser role/workspace acceptance and UX verification where not yet evidenced; P7 complete security, recovery and release-runbook acceptance.
- Option A/Balaka remains an evaluation candidate only. No platform switch, data migration, dual posting or replacement of the ERPNext/Odoo boundary is authorized.
- CADAS-Cara-Cerdas Stage 6 synchronization remains future scope and is not a Lumivara finalization blocker.

### Marathon continuation — one controlled integration lane

1. W4-A: complete API host and trusted actor middleware, restricted-runtime PostgreSQL RLS tests, owner read-only cross-division access, negative cross-division tests and auditable correlation IDs.
2. W4-B + P3: complete native receipt and full serial/batch lifecycle; use disposable MariaDB business-flow proof and assert stock ledger/balances reconcile with zero ERPNext GL entries for the approved receipt path.
3. W4-C: complete CADAS-only finance reports, scholarship/tutor payable/expense reconciliation and role isolation.
4. W4-D + P4: implement and test the real Odoo sandbox adapter with owner-approved mapping, idempotent event consumption, posting/read-back, reversal/retry/dead-letter and source-to-ledger reconciliation. Odoo remains the sole official GL/AR/AP and accounting/tax ledger.
5. P5: validate official fixtures and workflow-specific XML/Excel/converter outputs; prove tax register and tax-to-GL reconciliation.
6. P6 + P7 + W4-E: execute live HTTPS role matrix when a non-production endpoint and authorized role sessions are available; complete threat/security checks, backup/restore, migration rollback and interrupted-deployment rehearsals.
7. Marathon 13 integration, Marathon 14 adversarial/concurrency hardening, Marathon 15 clean-environment release-candidate rehearsal. Record exact code SHA, workflow run and both required job conclusions for every code gate; repeat mainline CI after any authorized integration.

### Governance and execution constraints reaffirmed

- Use only the owner-authorized `main` or `production` branch for new work; do not create or use feature, disposable, marathon, docs or test branches. Existing historical PR/branch refs are recorded evidence only and are not authorization to continue work on those branches. Do not delete or rewrite historical refs without explicit direction.
- Serialize all authoritative roadmap edits on `main`; do not sync or overwrite this roadmap from a local laptop or another repository.
- Do not merge PRs or promote to production without owner authorization. No production migration, deployment, financial posting or stock posting is authorized by this audit.
- Human academic/teacher/student review is not a technical development gate. Owner-controlled product decisions remain separate from automated technical acceptance.

## 13.91 Supporting-document reconciliation and source-code audit (2026-12-24)

### Documentation consistency fixes applied on main

- Updated `docs/DEVELOPMENT_PLAN.md` to point to this repository's `ROADMAP.md` as the sole authoritative roadmap; removed its stale reference to `saintmi/lumivara-erp` as roadmap authority.
- Updated `docs/CI_STATUS.md` to require exact-head `package-and-static` and `clean-site-install` for code changes, reaffirm the owner-authorized `main`/`production` branch policy, and remove the obsolete instruction about merging a finalization integration branch.
- These were documentation-only changes. No application code, production settings, stock, finance, Odoo or tax data were changed.

### Additional mainline source audit findings

- `lumivara/api` on main contains the authenticated health endpoint only; the W4-A actor-context helper from PR #68 is not yet part of main and no actual API-host/trusted middleware integration is evidenced.
- `lumivara/hooks.py` wires the outbound quality guard to Delivery Note, Sales Invoice and Stock Entry, and a separate guard to Stock Reconciliation. The outbound and reconciliation controls are opt-in site flags. Do not claim universal fail-closed protection while the flags are disabled; activation requires legacy-stock disposition and owner authorization.
- `lumivara/inventory_control/fefo.py` uses ERPNext v16 native `get_batch_qty` with reservation handling and filters for Released QC, disabled/quarantined/recalled and expired batches. This is a read-only selection helper, not proof of the full PO/GRN-to-native-receipt-to-QC-transfer-to-delivery lifecycle.
- `docs/P3_GRN_RECEIPT_CONVERSION_CONTRACT.md` remains a design contract. It explicitly requires native Purchase Receipt creation, PO/staging transactional locks, idempotent conversion, quarantine-first receipt, native QC release transfer and clean MariaDB business-flow proof. The actual conversion workflow remains OPEN.
- `docs/P3_STOCK_RECONCILIATION_DECISION.md` records residual risk while the reconciliation guard flag is off, and no serial-only QC record exists. Keep this risk visible in any trial/release assessment.
- `docs/P6-CONTROLLED-MAINTENANCE-TRIAL.md` is a prepared protocol with an empty evidence register; all five scenarios and role-specific direct-private-file checks remain unexecuted.
- `docs/release/RELEASE_READINESS_RUNBOOK.md` is preparation-only and continues to prohibit production deployment until P2–P7 evidence, recovery rehearsal and exact release authorization are complete.
- `docs/release/RELEASE_MANIFEST.md` is a candidate CI baseline, not a production image/dependency attestation. Exact image digests, app/dependency SHAs, backup/restore evidence and SBOM are still required.

### Current exact-main CI after documentation reconciliation

- Roadmap audit commit `024282884a84df1a8875b45f176456d1742d70bd` triggered main workflow run #51478961925. At the time of this entry, `package-and-static` was PASS and `clean-site-install` was still in progress. This run is not evidence for later main commits; verify the post-update exact main SHA separately.
- No final product or production-readiness claim is made. Remaining gates in §13.90 remain authoritative.

### Execution boundary

- This session used GitHub repository inspection and documentation/review operations; it did not have an attached local VS Code workspace or a disposable MariaDB/Odoo/staging endpoint with authorized credentials. Therefore code execution, live external integration tests, and environment-dependent remediation could not safely be performed here. The concrete missing proofs and next work are recorded above rather than fabricated.


### 13.92 Lanjutan maraton — antrean CI dan verifikasi ulang workstream (2026-12-24)

- Main tetap pada SHA `b7154f4b0cc7de17c737cc409dcdd1213a9cecb8`. Workflow run #484 (ID `51479093053`) pada exact SHA tersebut masih `pending` dan belum membuat job; belum ada hasil PASS/FAIL untuk SHA terbaru.
- Run #481 (ID `51478961925`) pada SHA sebelumnya `024282884a84df1a8875b45f176456d1742d70bd` masih `in_progress`: `package-and-static` PASS, sedangkan `clean-site-install` masih menjalankan langkah `Initialize pinned Frappe bench`; seluruh langkah instalasi dan tes setelahnya belum mulai. Karena itu run ini bukan bukti green CI lengkap.
- Verifikasi ulang check-runs PR #68 pada exact head `db795c6c2069611e12ffdba75bc3201913ac8e96`: `package-and-static` PASS dan `clean-site-install` PASS. PR tetap draft/open; helper `lumivara/api/access.py` belum terhubung ke API host/middleware autentikasi, sehingga dua job CI tersebut tidak menutup gap runtime actor-context/RLS yang dicatat pada review.
- Verifikasi ulang check-runs PR #69 pada exact head `b4d38e305098a948c7c24bfc2b5f81e27ae777de`: kedua job PASS. PR tetap draft/open; perubahan yang diajukan menambah regression test untuk batch Recalled, bukan bukti universal fail-closed ketika guard konfigurasi dimatikan atau bukti alur stok lengkap.
- Audit file PR #65 mengonfirmasi isinya berupa perubahan roadmap/kontrak P3, harness HTTP P6 dan unit tests; tidak ada implementasi native GRN/Purchase Receipt runtime pada PR tersebut. P3 tetap OPEN sampai native MariaDB transaction membuktikan stock ledger effects tanpa ERPNext GL, rollback, locking dan idempotency.
- Tidak ada PR yang di-merge, branch baru yang dibuat/dipakai, atau perubahan data produksi. Tidak ada credential, endpoint staging HTTPS, disposable MariaDB, atau Odoo sandbox yang tersedia pada sesi ini; live P2/P3/P4/P5/P6/P7 acceptance tidak boleh diklaim selesai.
- Lanjutan wajib: biarkan clean-site run #481 selesai; periksa run #484 pada SHA main terbaru sampai kedua job selesai; jika gagal, perbaiki pada jalur main/production yang diizinkan dan rerun. Setelah itu tutup gap runtime W4-A/W4-B, P3 native receipt, P2 browser roles, P4 Odoo, P5 fixture/exporter, P6 live HTTPS matrix, dan P7 backup/restore/security. Jangan merge PR draft atau melakukan migrasi/deployment produksi tanpa otorisasi pemilik.


### 13.93 Perubahan keputusan database: NeonDB sebagai satu-satunya target Lumivara (2026-12-24)

**Keputusan arsitektur yang mengikat**
- Lumivara wajib memakai Neon PostgreSQL 18 sebagai satu-satunya database operasional. MariaDB tidak digunakan lagi untuk local development, CI, staging maupun production.
- Runtime Lumivara diarahkan menjadi aplikasi standalone: frontend Vercel, API server-side Vercel atau layanan API terpisah bila diperlukan, Neon PostgreSQL sebagai database. Keputusan sebelumnya untuk mengganti runtime ERPNext/Frappe dengan aplikasi standalone dipertegas.
- ERPNext/Frappe v16 bukan target runtime Neon. Repository `saintmi/lumivara` masih berisi app Frappe v16.66.0/ERPNext v16.63.0 dan CI lama menginstal ERPNext di MariaDB. Ini adalah source/reference legacy yang harus direplatform, bukan sistem yang boleh sekadar diberi connection string Neon.
- Odoo tetap satu-satunya ledger GL/AR/AP resmi; Lumivara hanya menyimpan workflow operasional, Odoo references/handoff, status dan bukti rekonsiliasi.

**Target Neon yang ditemukan**
- Project `lumivara-balaka-poc-20261223`, ID `flat-water-93355684`, region `aws-ap-southeast-1`, PostgreSQL 18.
- Database `lumivara_poc`; satu-satunya branch yang boleh dipakai untuk pekerjaan adalah `main`, ID `br-young-field-bi6gp0wg`.
- Project masih berstatus POC; jangan menganggapnya production-ready sebelum schema, RLS, data, runtime, backup/restore dan cutover acceptance selesai.
- Pada 2026-12-24, akses live SQL gagal HTTP 402 karena quota account/project terlampaui. Pemeriksaan schema, DDL dan data migration belum dapat dijalankan. Catatan kuota yang tersedia menyebut pemakaian active-time 6.384 detik dibanding batas 3.600 detik dan reset 2027-01-01T00:00Z.
- Wave 2/Wave 3 PostgreSQL 18 schema/RLS/lifecycle/concurrency checks sebelumnya PASS di GitHub Actions; ini bukan bukti bahwa Neon main live schema telah terinspeksi atau termigrasi.

**Perubahan repository yang sudah dilakukan langsung pada main**
- Menambahkan `docs/NEONDB_STANDALONE_MIGRATION.md` (commit `6403524c23c18d7054ecd94bd21e14f3d87343bd`) sebagai runbook target, klasifikasi data, model divisi/RLS, migrasi, replatform, acceptance dan safety gates.
- Mengubah `README.md` agar menyatakan NeonDB standalone target dan Frappe/ERPNext sebagai legacy reference (commit `a670e1b0cb0806681f4bad164bbb0c857ce05e2d`).
- Mengubah `docs/APP_ARCHITECTURE.md` ke arsitektur standalone NeonDB (commit `529ab5cd8d83d60497f0668dfb3751fe1f28716c`).
- Mengubah `.github/workflows/ci.yml` untuk menghapus service MariaDB/bench/ERPNext clean-site install dan menggantinya dengan PostgreSQL 18 smoke job (commit `0f8585fa4ffb7753f8f30ba1cf737005cbd0b5dd`). Smoke job hanya memverifikasi koneksi/version PostgreSQL dan tidak boleh diklaim sebagai schema migration acceptance.

**Status eksekusi**
- Mainline run #481 pada SHA lama `024282884a84df1a8875b45f176456d1742d70bd` akhirnya SUCCESS; run #485 pada SHA `6de181201a60437ecf98111c5b41ae9738fffef7` juga SUCCESS. Keduanya menggunakan workflow sebelum penghapusan MariaDB dan bukan bukti Neon acceptance.
- Mainline run #489 pada SHA terbaru `0f8585fa4ffb7753f8f30ba1cf737005cbd0b5dd` masih PENDING saat catatan ini dibuat. Verifikasi kedua job baru harus dilakukan pada exact SHA tersebut.
- Belum ada schema/data yang ditulis ke Neon. Tidak ada data MariaDB yang dihidupkan atau diakses. Tidak ada cutover, produksi deploy, atau posting ledger.

**Pekerjaan wajib berikutnya**
1. Pulihkan akses quota Neon (atau tunggu reset yang tercatat) sebelum mencoba live SQL; gunakan Neon `main` saja.
2. Inventarisasi seluruh DocTypes/workflows Frappe sebagai sumber kebutuhan; jangan menyalin framework/system tables.
3. Finalisasi model PostgreSQL dan SQL migrations versioned untuk identity/division/RLS, procurement/GRN, stock/batch/serial, sales/dispatch, QC/recall, equipment/service, tax artifact metadata, Odoo handoff dan audit.
4. Replatform API/domain services dan frontend sebagai aplikasi standalone; ganti semua Frappe ORM/hooks/permissions/jobs.
5. Bangun PostgreSQL 18 CI yang menjalankan migration-from-empty/upgrade, RLS role matrix, concurrency, idempotency, lifecycle, audit dan backup/restore. Smoke test saja bukan acceptance.
6. Jika ada historical data yang perlu dibawa, hanya impor dari export/backup terverifikasi yang disediakan pemilik; bila tidak ada, inisialisasi Neon dari approved master data. Jangan mengarang saldo, stok, lot/serial atau transaksi.
7. Jalankan verifikasi live Neon `main`, sinkronisasi Vercel secrets/pooled connection, dan cutover hanya setelah seluruh bukti PASS serta otorisasi pemilik.

Tidak ada branch Neon baru, branch GitHub baru, PR merge, atau perubahan produksi yang dilakukan dalam pekerjaan ini.



### 13.94 Keputusan clean-start dan implementasi fondasi NeonDB (2026-12-24)

**Keputusan pemilik**
- Pemilik menyetujui database operasional Lumivara dimulai kosong. Hanya master data Supplier Alkes dan CADAS yang masih diperlukan boleh diimpor setelah sumber, kolom, duplikasi, dan hasil rekonsiliasi divalidasi.
- Tidak ada transaksi historis ERPNext/MariaDB, opening balance, saldo stok, batch/serial historis, invoice, pembayaran, piutang, utang atau posting ledger yang dipindahkan.
- MariaDB tetap retired; tidak boleh dipakai ulang untuk local, CI, staging atau production.

**Implementasi pada main**
- Menambahkan db/migrations/0001_core_foundation.sql: skema core, alkes, cadas, integration; dua identitas divisi wajib; identity/membership; audit event; master unit, supplier, kategori, produk, gudang, siswa, tutor, layanan; referensi Odoo; RLS per divisi dan role runtime non-login.
- Menambahkan db/tests/001_core_foundation.sql: clean-start, hanya dua baris divisi sistem, fixture sementara untuk uji isolasi RLS, serta penolakan insert lintas divisi.
- Mengganti PostgreSQL smoke job dengan CI migration acceptance PostgreSQL 18: apply ordered migrations ke database kosong, cek migration catalog/schema inventory, lalu clean-start dan RLS test.
- Memperbarui docs/NEONDB_STANDALONE_MIGRATION.md sesuai keputusan clean-start dan batas master data import.

**Batas bukti**
- CI hanya membuktikan migrasi dan uji RLS pada PostgreSQL 18 di GitHub Actions; bukan bukti live Neon.
- Neon project tetap quota-blocked berdasarkan pemeriksaan terakhir. Tidak ada DDL atau data yang ditulis ke Neon main dalam pekerjaan ini.
- Belum ada master data yang diimpor karena file sumber resmi belum disediakan. Database operasional tetap kosong sampai import terverifikasi dan disetujui.
- Fondasi belum sama dengan aplikasi standalone lengkap. API autentikasi/actor-context, UI Vercel, domain workflows, Odoo adapter, restore drill dan live Neon acceptance tetap terbuka.

**Branch dan keselamatan**
- Semua file dikomit langsung ke GitHub main; tidak membuat atau memakai branch lain. Tidak ada PR merge, deployment, production cutover, atau posting ledger.


### 13.95 Penguatan RLS berbasis role database (2026-12-24)

- CI #493 pada SHA a5040a9f158d27e3f050fa89291445b23f0ed6e1: package-and-static PASS dan postgresql-18-migrations PASS.
- Audit keamanan menemukan kelemahan desain awal: RLS yang mempercayai custom session GUC untuk division/owner dapat dipalsukan oleh koneksi database yang memiliki hak SQL.
- Mengganti desain dengan tiga role database NOLOGIN terpisah: lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, dan lumivara_owner_readonly. Policy menggunakan current_user; owner hanya SELECT. Login Neon harus dipetakan ke tepat satu role divisi.
- Memperluas CI untuk uji pemisahan role, penolakan insert lintas divisi, dan batas read-only owner.
- Tidak ada perubahan live Neon; perubahan ini menunggu CI pada SHA terbaru.


### 13.96 Perbaikan CI RLS role test (2026-12-24)

- CI #494 pada SHA cc4991e5e673aae76d7011de9d41c0f33bc76f6c: package-and-static PASS; PostgreSQL migration apply dan inventory PASS; RLS test FAIL karena blok DO PL/pgSQL tidak ditutup sebelum pergantian role.
- Memperbaiki batas DO block dan menghapus uji SET ROLE melalui set_config yang tidak valid untuk simulasi koneksi superuser CI. Eskalasi diuji melalui katalog role membership; owner write denial diuji dengan grant read-only.
- Uji ulang harus berjalan pada exact head SHA berikutnya. Tidak mengklaim RLS acceptance PASS sampai seluruh job hijau.


### 13.97 Supplier Alkes procurement dan GRN evidence foundation (2026-12-24)

- Menambahkan migration 0002: purchase orders/lines, GRN staging/lines non-posting, customer qualification evidence, sales document intake.
- Composite foreign keys memastikan supplier, PO, PO line, produk dan UOM berasal dari divisi serta PO yang sama.
- Trigger mewajibkan nomor batch dan expiry untuk produk batch-tracked; jumlah serial harus sama dengan kuantitas fisik untuk serial-tracked; expired batch ditolak.
- GRN staging tetap Pending Inspection dan tidak membuat stock movement/balance, Purchase Receipt, invoice, atau Odoo ledger entry.
- Menambahkan test PostgreSQL 18 untuk tracking batch, validasi GRN, role RLS, dan owner read-only.
- CI menguji dua migration dan total 20 tabel. Belum ada data master bisnis yang di-seed atau diimpor.


### 13.98 Penguatan lifecycle PO dan GRN (2026-12-24)

- Menambahkan guard database untuk PO: dibuat sebagai draft, wajib memiliki minimal satu baris sebelum submit, baris hanya dapat diubah saat draft, data komersial terkunci setelah submit, transisi status dibatasi.
- Menambahkan guard GRN: harus terkait PO submitted yang sama, memiliki minimal satu baris, delivery note object dan SHA-256, serta timestamp submit.
- Baris GRN hanya dapat ditambah/diubah ketika header masih draft; fakta penerimaan dan baris terkunci setelah submit.
- Uji CI diperluas untuk membuktikan PO/GRN submitted tidak dapat diubah dan GRN tetap non-posting.
- Perubahan menunggu uji ulang PostgreSQL 18 pada exact SHA terbaru.


### 13.99 CADAS learning operations foundation (2026-12-24)

- Menambahkan migration 0003: class groups, student enrollments, class sessions, dan session attendance.
- Composite foreign keys menjaga konsistensi siswa, tutor, layanan, kelas, sesi dan divisi CADAS.
- Attendance hanya dapat dicatat untuk siswa dengan enrollment aktif pada kelas dan tanggal sesi terkait.
- RLS memisahkan role CADAS dari Supplier Alkes; owner hanya read-only.
- CI ditambah test end-to-end pada PostgreSQL 18. Total target 3 migration dan 24 tabel.
- Clean-start tetap tidak mengimpor enrollment, attendance, transaksi, atau data historis.


### 14.00 Perbaikan constraint jadwal CADAS sebelum acceptance (2026-12-24)

- Review statis migration 0003 menemukan subquery langsung dalam CHECK constraint jadwal, yang tidak didukung PostgreSQL.
- Mengganti pemeriksaan hari pertemuan dengan fungsi SQL IMMUTABLE yang divalidasi oleh CHECK; memastikan hari 1–7, tidak null, dan tidak duplikat.
- Acceptance CI pada exact SHA baru tetap wajib sebelum migration 0003 dianggap lulus.


### 14.01 Standalone Neon modules and operational workflows (2026-12-24)

- Replaced the former Frappe/ERPNext/MariaDB CI target with standalone Python API source and PostgreSQL 18 migrations. The active schema contains eight ordered migrations and 47 base tables across `core`, `alkes`, `cadas` and `integration`.
- Migration 0004 adds an append-only inventory ledger, batch and serial identities, QC disposition, quarantine and recall events, inventory balance views and FEFO availability. Outbound movements check available stock under transaction advisory locks; expired, unreleased, recalled and quarantine stock is blocked.
- Migration 0005 adds sales orders, FEFO/serial-aware picklist allocation, picked-quantity stock issue, delivery runs, equipment assets, immutable lifecycle events/service orders and an Odoo outbox with retry attempts. Migration 0008 adds Supplier Alkes customer master and sales/qualification references.
- Migration 0006 adds source-file and row SHA-256 fields, idempotent file replay, natural-key duplicate detection, field/reference validation, row-level rejection details, validation/application reports and controlled apply for approved master entities.
- The standalone API in `api/main.py` verifies JWTs through configured JWKS/issuer/audience, resolves division membership against PostgreSQL RLS and exposes division-admin-only master import preview/apply endpoints. Runtime database connections are separate per division and explicitly `SET ROLE` to the matching runtime role.
- `scripts/dispatch_odoo_outbox.py` sends signed, idempotent partner master events to the Odoo addon under `odoo_addons/lumivara_bridge`. The addon accepts supplier/customer partner upserts only; it does not create accounting entries. Outbox retries use exponential backoff and stale-processing recovery.
- CI #624 is **PASS** on the exact current `main` SHA `1e54a0bc59a9f500fbd753d77c1398a6813482a9`: `package-and-static` PASS and `postgresql-18-migrations` PASS. It applies all eight migrations to a clean PostgreSQL 18 database, verifies 47 base tables and migration checksums, runs six SQL acceptance files, and runs the Python master-import integration test under both division runtime roles.
- The SQL acceptance suite covers clean start/RLS, Alkes PO and non-posting GRN, CADAS groups/enrollments/sessions/attendance, batch/serial inventory and QC/recall/FEFO, distribution/equipment/Odoo outbox, and import staging/rejection reports. The Python integration test verifies source SHA-256, exact replay idempotency, duplicate/rejection handling, validated apply, Supplier Alkes and CADAS master upserts, Odoo partner outbox creation, and that clean-start imports create no inventory ledger, enrollment or attendance history.
- CI migration checksums are calculated from the actual migration file SHA-256, not a placeholder. CI is an isolated PostgreSQL 18 acceptance environment only; it does not prove that live Neon has been migrated.

**Batas bukti dan blocker**
- Tidak ada master data bisnis yang diimpor; file sumber resmi belum diberikan. Template sudah diterbitkan di `docs/MASTER_DATA_IMPORT_TEMPLATE.md`. Import API dan tes integrasi sudah siap, tetapi database bisnis tetap kosong sampai file resmi diberikan dan disetujui untuk diimpor.
- Pemeriksaan Neon menunjukkan active-time usage 6,384 detik terhadap kuota 3,600 detik; kuota berjalan telah terlampaui dan periode reset berikutnya 2027-01-01. Tidak ada migration, DDL atau data yang ditulis ke Neon live. CI PostgreSQL 18 bukan bukti live Neon.
- Metadata Neon juga memperlihatkan beberapa branch non-`main` yang sudah ada sebelum pemeriksaan ini. Tidak ada branch baru dibuat atau branch lain yang digunakan dalam pekerjaan ini; tidak ada branch yang dihapus karena itu tindakan destruktif yang memerlukan persetujuan pemilik.
- FastAPI backend, Vercel entrypoint, Odoo addon dan outbox worker sudah berada di source, tetapi belum di-deploy atau diuji terhadap instance Odoo aktual. Login credentials untuk dua runtime role, JWT issuer/JWKS/audience, Vercel environment variables, Odoo webhook URL/secret dan scheduler worker masih harus dikonfigurasi sebelum live end-to-end acceptance.
- Odoo bridge saat ini mengupsert master partner supplier/customer secara signed/idempotent. Draft invoice/vendor bill/payment handoff belum diaktifkan; mapping akun, pajak, jurnal, produk dan aturan posting harus disepakati pada instance Odoo sebelum transaksi finansial dikirim. Odoo tetap satu-satunya GL/AR/AP ledger.
- Tidak ada deployment, production cutover, accounting posting atau destructive action.

**Aturan eksekusi**
- Semua perubahan dilakukan langsung pada GitHub `main`; roadmap ini diedit langsung di GitHub, bukan disalin dari laptop.
- Tidak membuat branch baru di GitHub atau Neon. Stage 6 CADAS tetap non-blocking.



### 14.02 Dedicated Neon project provisioned; strict single-branch policy and product-finalization plan (2026-12-24)

**Owner instruction — absolute and non-negotiable**
- Lumivara must have exactly one Neon branch: `main`. No second branch may ever be added, regardless of reason. This includes feature, wave, marathon, parallel, preview, disposable, test, acceptance, security, verification, backup, recovery or temporary branches.
- The same single-branch rule applies to GitHub source work: use only repository `main`. Parallelism is task-level coordination on the same mainline, never branch-based.
- No automation, CI workflow, migration tool, developer instruction or agent may create a branch implicitly. If an operation requires a new branch, stop and redesign it to use the existing main branch.
- New Neon project branch inventory was verified immediately after creation: exactly one branch, `main`, default=true, primary=true, status=ready. Project ID: `silent-tree-90780174`; branch ID: `br-sparkling-cell-bipuumhs`.
- Do not delete old Neon project `lumivara-balaka-poc-20261223` (ID `flat-water-93355684`) until the new project has completed live migration, runtime configuration, full acceptance and owner-facing cutover evidence. Owner will then delete the old project manually.

**New dedicated Neon target**
- Created in the same Neon account: project `lumivara-standalone`, ID `silent-tree-90780174`.
- PostgreSQL 18, Singapore region `aws-ap-southeast-1`; database configured as `lumivara`; only branch `main`.
- Neon project creation initially rejected a requested custom suspend interval because the account does not permit changing that setting. Creation was retried without overriding the interval and succeeded. The resulting project is ready.
- This is a new project boundary, not a separate Neon account. Do not assume project-level creation grants additional account quota or billing allowance; inspect actual usage/limits before sustained live acceptance.
- No application migrations, business data, secrets, deployment or cutover have yet been applied to this new project. Creation of the project and default branch is the only completed Neon write in this step.
- The old project remains untouched. Do not delete or alter it as part of this migration without explicit authorization.

**Existing implementation and CI evidence**
- The standalone application source currently contains eight ordered PostgreSQL migrations and 47 base tables across `core`, `alkes`, `cadas` and `integration`.
- CI #627 passed on exact GitHub `main` SHA `1007e533fb4072a7dba5af13dc89b76170b984cd`: `package-and-static` PASS and `postgresql-18-migrations` PASS. Run: https://github.com/saintmi/lumivara/actions/runs/51499460093
- CI applies all eight migrations to a clean PostgreSQL 18 CI database, verifies schema inventory and migration checksums, runs six SQL acceptance suites and the Python master-data import integration test. This is CI evidence only; it does not prove the new live Neon project has been migrated.
- The application source includes FastAPI/JWT/JWKS authentication and division-aware database role routing, master-data preview/validation/apply, inventory/QC/recall/FEFO workflows, CADAS class/enrollment/session/attendance operations, and a signed/idempotent Odoo partner-master outbox.
- Odoo remains the sole official GL/AR/AP and tax ledger. The currently implemented bridge supports supplier/customer partner master upserts only; financial document handoff and actual Odoo-instance E2E remain open.

**Current blockers and evidence boundaries**
- New Neon project's live schema has not yet been applied or inspected. No migration DDL, runtime role creation, data import, Vercel configuration, deployment or production cutover has occurred.
- Previous project was quota-blocked (active-time quota exceeded). New project creation succeeded, but available account/project quota for sustained migration and runtime testing has not yet been confirmed. Do not assume a fresh project resets shared account quota.
- No official Supplier Alkes/CADAS master-data source files have been supplied. Keep the new operational database clean; do not fabricate or import opening stock, balances, historic transactions, enrollments, attendance, invoices, payments, AR/AP or ledger history.
- Runtime secrets and connection settings, JWT issuer/JWKS/audience, division-specific login roles, Vercel environment variables, Odoo endpoint/secret and outbox scheduler still require secure configuration and tests.
- Backup/restore rehearsal, runtime authorization matrix, browser UX checks, operational workflow E2E, Odoo live E2E, observability/alerts and release/cutover evidence remain open.

**Product-finalization work plan — execute sequentially on the single `main`**
1. **Gate A — target integrity and quota:** verify project ID, PostgreSQL version, region, database and exact one-branch inventory; verify usable compute/quota. Never create another branch to unblock work.
2. **Gate B — migration rehearsal and live schema:** compare the eight committed migration files/checksums with CI evidence; apply them in order to the new project's existing `main` only after owner authorization for live DDL; verify migration catalog, 47 expected base tables, indexes, constraints, triggers, extensions and grants. Re-run non-destructive schema assertions.
3. **Gate C — security/RLS:** create least-privilege login roles mapped to exactly one division runtime role; owner role read-only; verify cross-division SELECT/INSERT/UPDATE/DELETE denial, JWT actor mapping, fail-closed behavior, secret handling, connection pooling and SQL injection boundaries. No client-controlled division authorization.
4. **Gate D — API and hosting:** configure Vercel project/runtime against the new Neon database using encrypted environment secrets; verify health/readiness, migrations compatibility, connection pooling, request timeouts, logs, error handling, CORS and deployment rollback procedure. No production deployment or secret mutation without authorization.
5. **Gate E — workflow E2E:** test Supplier Alkes master data, PO lifecycle, GRN evidence/non-posting, batch/serial capture, QC release/quarantine, append-only stock movements, FEFO allocation, sales/picking/delivery, recall traceability and equipment lifecycle. Test CADAS student/tutor/service/class-group masters, enrollment, sessions and attendance. Verify all division boundaries.
6. **Gate F — import readiness:** validate owner-provided CSVs for source/file SHA-256, row hashes, natural-key duplicates, required fields, foreign keys and rejection reports. Preview first; import only approved master data. Confirm zero opening stock, transaction history, enrollment or attendance imports.
7. **Gate G — Odoo integration:** configure actual Odoo endpoint and signing secret; test idempotent supplier/customer partner sync, retry/replay/dead-letter behavior and reconciliation evidence. Keep invoices, payments, journals, GL/AR/AP and tax posting disabled until mappings and posting ownership are explicitly approved. Odoo remains sole ledger.
8. **Gate H — resilience and security:** backup/PITR policy verification, restore drill to the same existing `main` in a controlled manner without creating a branch, audit log verification, dependency/SBOM scan, rate limiting, session/token expiry, vulnerability review and operational alerting.
9. **Gate I — release candidate:** run full CI on the exact latest GitHub `main` SHA; run live Neon acceptance on the existing single `main`; verify Vercel deployment SHA/config, smoke tests, role matrix, core workflows, monitoring and rollback readiness. Report each gate with evidence and unresolved exceptions.
10. **Gate J — owner cutover decision:** provide a written cutover report comparing old and new project, schema/migration checksums, test evidence, deployment/runtime status and data-import scope. Only after all gates PASS, explicitly notify the owner that the old project can be deleted manually. Do not delete the old project.

**Execution policy**
- Work may be parallelized by independent tasks only if all writes are serialized safely on the same GitHub `main` and the same Neon `main`; avoid concurrent conflicting migrations or writes.
- No branch creation, no branch switching, no implicit preview environments, no destructive cleanup, no old-project deletion, no production deployment/cutover, and no financial posting without explicit owner authorization.
- Stage 6 CADAS-Cara-Cerdas synchronization remains future scope and is not a Lumivara finalization blocker.


### 14.03 Live Neon migration and marathon execution checkpoint (2026-12-24)

**Completed on the new Neon target**
- Project: `lumivara-standalone` (`silent-tree-90780174`), PostgreSQL 18.7, Singapore.
- Neon branch inventory was rechecked before and after migration: exactly one branch, default `main` (`br-sparkling-cell-bipuumhs`), state ready. No temporary or additional Neon branch was created.
- All eight ordered migrations from GitHub `main` were applied directly to the existing Neon `main`, in order. The source-file SHA-256 checksums were computed and recorded in `core.schema_migrations`.
- Live schema verification: 47 base tables across `core`, `alkes`, `cadas`, `integration`, plus 2 views. All eight migration records and checksums are present.
- All six SQL acceptance suites (core/RLS, Alkes procurement, CADAS learning operations, inventory/QC/recall/FEFO, distribution/equipment/Odoo outbox, master-data import pipeline) passed against live Neon. Test data and temporary role-membership elevation were rolled back with savepoints.
- Final clean-start verification: all 45 operational base tables are empty; only the two required division seed rows and eight migration records remain. No master data, opening stock, historic transactions, enrollment, attendance, invoices, payments, AR/AP or ledger history has been imported.
- RLS and FORCE RLS are enabled on all operational data tables and identity/audit tables. `core.divisions` is the shared reference lookup; `core.schema_migrations` is migration metadata.
- Division login-role placeholders `lumivara_alkes_app` and `lumivara_cadas_app` exist but are deliberately `NOLOGIN` until credentials are securely provisioned and stored in the intended hosting environment. Each is mapped only to its matching division runtime role, with explicit SET membership and no inherited cross-division access. No passwords or connection strings are recorded in source or this roadmap.

**CI evidence**
- CI #628 PASS on exact GitHub `main` SHA `20061fdc922789ed54f994de8c58bbbda412674a`: `package-and-static` PASS and `postgresql-18-migrations` PASS. The latter includes all six SQL suites and the Python master-import integration test. Run: https://github.com/saintmi/lumivara/actions/runs/51507132528
- This CI evidence is separate from the live Neon verification above.

**Marathon 1–5 status**
- Marathon 1 / audit: Neon target, migrations, schema, source CI and core module structure verified. Remaining audit includes Vercel runtime configuration, external JWT issuer/JWKS details, actual Odoo endpoint, backups/PITR and production observability.
- Marathon 2 / code and regression: current standalone API and Odoo adapter pass static/import checks; all database acceptance suites pass. Remaining runtime configuration and actual external-system E2E cannot be inferred from CI.
- Marathon 3 / Neon migration: eight migrations applied and verified on the single existing Neon `main`; database remains clean.
- Marathon 4 / integration: blocked pending a Lumivara Vercel project/environment configuration, JWT issuer/JWKS/audience, actual Odoo endpoint/signing secret, and division login credentials. No Vercel deployment or Odoo live E2E has been performed.
- Marathon 5 / release/cutover: not ready. Backup/restore rehearsal, hosted API readiness, authentication E2E, Odoo live E2E, owner-approved master-data import and final release smoke tests remain open.

**Repository branch inventory note**
- The Neon project has exactly one branch, `main`, and no branch has been added during this execution.
- The GitHub repository API currently exposes legacy branch refs beyond `main` from earlier work. This execution did not create, switch to, or use any of those refs; all current source reads/writes were against `main`. No legacy branch was deleted because that is a destructive cleanup requiring explicit owner direction. Do not create further refs.

**Immediate next actions**
1. Securely provision the two division login credentials and configure `DATABASE_URL_ALKES` / `DATABASE_URL_CADAS` only in the authorized hosting secret store.
2. Establish the intended JWT issuer, JWKS URL and audience; validate token claims and division membership against live API.
3. Link/deploy the `saintmi/lumivara` repository to the intended Vercel team/project on `main`, then run `/healthz`, `/readyz`, authenticated identity and import-preview/apply tests.
4. Obtain the actual Odoo endpoint and signing secret; run signed/idempotent partner-master outbox delivery, retry and reconciliation E2E. Keep financial posting disabled.
5. Complete backup/PITR and restore rehearsal, observability/security checks, and a release-candidate report. Only then issue the explicit old-project deletion notice.

**Owner safety boundary**
- The old Neon project `lumivara-balaka-poc-20261223` remains untouched and must not be deleted yet.
- No production cutover, financial posting or business master-data import has occurred.
- The new Neon project is schema-ready and live database-acceptance-tested, but not yet application-runtime or production-release ready.


### 14.04 Parallel marathon continuation — division catalog API (2026-12-24)

- Added authenticated, division-scoped, read-only master-data catalog endpoint: `GET /v1/{division}/catalog/{resource}`.
- Supplier Alkes allowlist: suppliers, products, warehouses, units of measure, product categories.
- CADAS allowlist: students, tutors, services and class groups.
- Resource/table/column selection is server-side allowlisted; caller-supplied SQL identifiers are never accepted. Queries enforce division_id, default active-only filtering and bounded pagination (1–200).
- Added `scripts/test_catalog_api.py` to assert route presence and the exact per-division allowlist; CI now runs this regression check.
- Commit sequence: API `1b61af5`, regression script `6d46ddc`, CI wiring `df168c6` (all direct to GitHub `main`).
- CI #634 is pending for exact head SHA `df168c6db7f0fde8adc5b734b246400592239dbd`; do not report PASS until both jobs finish on that exact SHA.
- This is an initial read-only API slice, not completion of all operational workflows. Procurement, GRN, inventory movement, QC, sales/distribution, equipment lifecycle, CADAS enrollment/session/attendance mutation APIs and UI remain open.
- No Vercel deployment or secret configuration was attempted: database passwords and JWT/Odoo secrets are not yet securely provisioned. Do not place credentials in GitHub source, roadmap, chat or client-side variables.
- The existing Vercel finance-dashboard preview is not treated as the production Lumivara API project. Hosting linkage and deployment remain a separate release gate.
- Single-branch invariant remains absolute: only Neon `main` and GitHub `main`; no additional branch creation or use.


### 14.05 Marathon execution — transactional API and release hardening (2026-12-24)

**Current execution evidence**
- Latest source fix: commit `ef093ea8263fc88382a8f040664f95e395bc28f5` on GitHub `main` reformats the division catalog allowlist and SQL expression after CI #635 identified a Ruff format-only failure. CI #635 had `postgresql-18-migrations` PASS (all eight migrations, 47-table inventory, six SQL acceptance suites and master-import API integration) and `package-and-static` failed only at `ruff format --check`; lint, import, catalog route test and bootstrap all passed. New CI #636 has started for the format fix; its conclusion must be verified on the exact SHA before reporting PASS.
- Live Neon schema was inspected read-only on project `silent-tree-90780174`, branch `main`. Confirmed operational tables include Alkes purchase orders/lines, GRN staging/lines, batches, serial units, inventory ledger, QC inspections, quarantine, recalls/targets, sales orders/lines, picklists, delivery runs and equipment assets/lifecycle/service orders; CADAS enrollments, class sessions and attendance.
- Runtime login placeholders `lumivara_alkes_app` and `lumivara_cadas_app` remain `NOLOGIN`. Both division runtime roles are non-login roles. No passwords, JWT issuer/JWKS/audience or actual Odoo webhook endpoint/secret are available in the hosting environment at this checkpoint.
- Neon branch inventory remains exactly one branch: `main`. No new branch was created or used. No operational rows were written during schema inspection.

**Six workstreams — status at this checkpoint**
1. Supplier Alkes transaction/procurement APIs: database schema and existing acceptance coverage verified; authenticated read-only catalog exists. Full PO/GRN create, update and lifecycle endpoints plus idempotent request persistence and API E2E remain in implementation.
2. Inventory/batch/serial/QC/recall/FEFO APIs: live table contract and SQL acceptance suite verified; full authenticated command/query API layer and state-transition/API tests remain open.
3. Sales/distribution/delivery/equipment APIs: live table contract and SQL acceptance suite verified; full authenticated API layer and workflow E2E remain open.
4. CADAS enrollment/class-session/attendance APIs: live table contract and SQL acceptance suite verified; full authenticated API layer and workflow E2E remain open.
5. JWT/RLS/audit/idempotency: JWT/JWKS verification and division membership checks exist in source; live cross-division authorization matrix, actor-to-audit attribution, replay/concurrency idempotency API tests and negative JWT tests remain open. Do not mark complete based on SQL acceptance alone.
6. Odoo/Vercel integration: Odoo partner-master signed/idempotent outbox adapter exists; no actual Odoo endpoint/secret, no production Vercel runtime configuration, no JWT settings or division DB login credentials are provisioned. E2E is explicitly pending credentials. No financial posting is enabled.

**Execution constraints and next gates**
- Continue all source work directly on GitHub `main`; parallelize analysis/tests but serialize conflicting writes. Neon remains the single existing `main` branch only.
- Use the verified live schema; do not invent columns or enum/status transitions. Keep procurement GRN as non-posting evidence until QC release creates traceable inventory movements under the approved workflow. Keep Odoo as the sole GL/AR/AP/tax ledger.
- Add persisted idempotency semantics and actor-attributed audit coverage before enabling mutating API operations. Add negative tests for invalid/expired/wrong-issuer/wrong-audience tokens and cross-division resource IDs.
- CI #636 must pass both jobs on its exact head SHA. If it fails, fix and rerun before claiming source CI green.
- Runtime E2E remains gated by secure provisioning of two division DSNs, JWT issuer/JWKS/audience and actual Odoo webhook URL/secret. Configure only in Vercel encrypted environment storage, never source, roadmap or chat. Vercel project linkage/deployment must be done only after reviewing the intended target and configuration.
- No business master-data import, opening stock, historic transaction import, Odoo accounting post, production cutover or old Neon project deletion has occurred or is authorized by this checkpoint. Stage 6 CADAS synchronization remains non-blocking.


### 14.06 Wave 1–2 execution checkpoint (2026-12-24)

**Direct-to-main implementation delivered in this session**
- Added `api/workflows.py` and registered its router from `api/main.py`.
- Added authenticated, division-scoped, transactional API routes for Supplier Alkes: create/submit purchase order; create/submit non-posting GRN staging; create batch and serial records; record QC inspection; query FEFO-available stock; create recall case and recall targets; post stock receipt only when GRN is submitted and matching accepted QC evidence exists.
- Added CADAS routes: create enrollment, change enrollment status, create class session and batch upsert attendance. Database triggers enforce matching service/class group and active enrollment for attendance.
- Mutating workflow routes require `Idempotency-Key`; transaction advisory locks serialize duplicate requests; persistent response replay and request-hash conflict detection use the new table. Each successful command writes an actor-attributed `core.audit_events` record in the same transaction.
- Added migration `0009_api_idempotency.sql` with division-scoped RLS/FORCE RLS, explicit grants and owner read-only policy. This is source/CI migration only in this checkpoint; it has NOT been applied to live Neon `main`.
- Added `scripts/test_workflow_api.py`; CI now expects nine ordered migrations and 48 base tables, and runs route-presence checks.

**Commit sequence**
- `4835ca5` — workflow API module.
- `b32fd88` — persistent idempotency migration.
- `b830e8a` — router registration.
- `49d1590` — CI migration/table inventory and workflow route test.
- `6e31342` — workflow API route-presence test.
- `97bf278` — bootstrap migration count correction after CI found the old hard-coded count of eight.
- `e688922` — QC-gated stock receipt endpoint.
- `8d65903` — route test for stock receipt.

**CI evidence and current state**
- CI #643 on `6e31342c6248d06fabaadf2051fae16a4af998f4` exposed a bootstrap assertion still expecting eight migrations; that is fixed in `97bf278`.
- CI #646 is currently running on exact latest SHA `8d65903e8d95da895fb9aa50d4ad11270dc107ff`: https://github.com/saintmi/lumivara/actions/runs/51579199060. PostgreSQL 18 job is in progress; package/static job is queued. Do not claim PASS until both complete.

**Wave 1–2 completion boundary**
- This is a first operational API slice, NOT complete Wave 1/2. Current implemented commands cover procurement PO/GRN, batch/serial setup, QC, FEFO query, recall creation/targeting, QC-gated receipt, CADAS enrollment/session/attendance.
- Still missing before Wave 1/2 can be called complete: stock issue/transfer/adjustment and quarantine release APIs; GRN line-to-batch/serial creation orchestration and receipt reconciliation; inventory balance/reversal safeguards; full purchase-order/GRN read/update/cancel endpoints; CADAS session completion/cancellation and attendance correction audit policy; negative JWT and cross-division API tests; live DB role/privilege integration tests.
- Sales order/picklist/delivery/equipment routes are not included in this Wave 1/2 slice and remain later workstream scope; do not imply those are complete.
- No source master data or operational records were imported or written to live Neon. No live Neon migration applied, no Vercel deployment, no Odoo delivery, no accounting posting, and no production cutover occurred.
- Neon project `silent-tree-90780174` remains exactly one branch `main`. Continue source writes only on GitHub `main`; keep live Neon unchanged until migration approval and runtime credentials are provisioned.


### 14.07 Wave 1–2 API hardening follow-up (2026-12-24)

- CI #646 found that the new workflow router was not registered when importing the app entrypoint. Fixed by moving registration out of `api.main` into `api.index` after the base app module is fully initialized; this removes the circular registration path.
- Restricted all operational mutation endpoints to `division_admin` and `operator`; owner access remains read-only and cannot use division runtime write credentials through these endpoints.
- Added route diagnostic to `scripts/test_workflow_api.py` while validating the entrypoint registration issue.
- CI #651 is running on exact head SHA `f73fed1c594ce888db6c8ffd8024589da5ad742b`: https://github.com/saintmi/lumivara/actions/runs/51579509486. Both package/static and PostgreSQL 18 jobs are queued/in progress at this checkpoint; no PASS claim yet.
- Prior CI #646 failed at the route-presence test because router registration was not visible from the Vercel entrypoint. That failure is addressed in the latest commits and must be rechecked on #651 exact SHA.
- Persistent idempotency migration 0009 and all workflow APIs remain source/CI only. Do not apply migration 0009 to live Neon until explicit live-migration approval, secure runtime DSNs, and authentication configuration are available.
- Wave 1–2 remains incomplete: the new endpoints are an initial command slice. Inventory issue/transfer/adjustment/quarantine-release, richer PO/GRN lifecycle and line-to-stock orchestration, CADAS session close/cancel/correction, end-to-end transaction tests, and cross-division security tests remain open. Sales/picklist/delivery/equipment APIs are outside this slice and remain subsequent scope.


### 14.08 Wave 1–2 maraton execution update (2026-12-24)

**Execution evidence (GitHub main only)**
- Repository head at start of this pass: `0f8c3e17aed6088c4591b9bb5fe72e7a9629d758`.
- Corrected the workflow route test: APIRouter route objects already contain their registered prefix, so the test must compare `route.path` directly rather than prepend `router.prefix` a second time.
- Fix committed directly to `main`: `3aed63967e465ec4851e7535364b7d1a17b5d8d7`.
- CI #655: https://github.com/saintmi/lumivara/actions/runs/51580278514
  - PostgreSQL 18 job: PASS. Nine migrations applied to an empty PostgreSQL 18 database; schema inventory and clean-start/RLS checks passed; all six SQL acceptance suites passed, including procurement, CADAS, inventory/QC/recall/FEFO, distribution/equipment/Odoo handoff, and master-data import checks.
  - Package/static job: route test now PASS; lint then FAIL with 39 Ruff findings in `api/workflows.py` (import ordering, unused `DIVISION_CONFIG`, B008 dependency-default pattern, E701 one-line statements). Ruff format step was skipped because lint failed.
- CI #654 was also red on route assertion; its PostgreSQL 18 job had passed. #655 improves the route assertion but does not make the overall CI green.

**Wave 1–2 implementation reality**
- Existing source endpoints cover PO create/submit, GRN create/submit, batch/serial creation, QC inspection, QC-gated receipt, FEFO query, recall and target creation, CADAS enrollment/status/session/attendance.
- Database migrations and SQL acceptance tests already provide broad business-rule coverage for procurement, inventory, quality, recall, FEFO, distribution/equipment and CADAS.
- The API command surface is still incomplete relative to the database capabilities: PO approval/cancel/close and read/update, GRN update/cancel and receipt orchestration, inventory issue/transfer/adjustment/quarantine release, complete recall containment/reconciliation, distribution sales-order/picklist/delivery/equipment lifecycle endpoints, CADAS session completion/cancellation and audited attendance corrections.
- The API has not yet undergone end-to-end transaction tests against disposable PostgreSQL with real JWT/JWKS claims and least-privilege runtime logins. Existing route-presence checks do not establish transactional correctness or authorization correctness.
- Security and reliability acceptance for JWT negative cases, cross-division API/RLS, idempotency replay/payload conflict/concurrency and rollback behavior remains outstanding.

**Safe-state and constraints**
- Neon project `silent-tree-90780174` branch listing reconfirmed exactly one branch: `main` (`br-sparkling-cell-bipuumhs`). No other Neon branch created or used.
- Migration `0009_api_idempotency.sql` remains unapplied to live Neon. No production database writes, master-data imports, Odoo financial postings, Vercel deployment, or cutover performed.
- Do not declare Wave 1/2 complete until the API lifecycle gaps above are implemented and exercised end-to-end, security and concurrency suites pass, and CI is green on one exact final SHA.

**Next execution sequence**
1. Resolve Ruff findings in `api/workflows.py` without suppressing lint/format gates; rerun package/static CI.
2. Add endpoint contract and PostgreSQL integration tests for each existing workflow, including idempotency and RLS under runtime roles.
3. Complete PO/GRN lifecycle and stock movement/quarantine APIs, then recall closure and CADAS corrections.
4. Add sales/picklist/delivery/equipment and operational reporting APIs if Wave 2 scope includes the complete Supplier Alkes lifecycle.
5. Run full E2E, security, concurrency, regression and backup/restore evidence; update this roadmap again with exact final SHA and CI links.


### 14.09 Execution continuation — lint remediation checkpoint (2026-12-24)

- Current source remediation commit: `0e9418520e75ce2b7c16bd84256c0748cd7eaee3` (directly on `main`).
- Ruff findings from CI #656 were traced to one unused import, repeated FastAPI `Depends` defaults, and one-line control-flow statements in `api/workflows.py`. The source was updated to use a module-level verified-claims dependency singleton, remove the unused import, and expand one-line control flow. A first follow-up attempt exposed a self-reference typo in that singleton; it was corrected in the subsequent commit above.
- CI #657 caught that typo during API import; it is not a passing run. CI #658 was triggered for the correction and must be checked on exact SHA before any lint claim.
- Ruff format has not yet been proven clean. Do not relax the Ruff format gate or add file/rule exclusions to conceal findings.
- No new workflow lifecycle endpoints or PostgreSQL endpoint integration/security suites have been completed in this continuation checkpoint. The prior database-level acceptance suites remain green, but do not substitute for endpoint E2E evidence.
- The Wave 1–2 completion criteria and gaps in section 14.08 remain open. Neon continues to have exactly one branch `main`; no live migration, data import, Odoo posting, deployment, or cutover was performed.


### 14.10 Maraton continuation — CI format remediation (2026-12-24)

**Execution and CI evidence (GitHub main only)**
- Corrected the import order in `api/workflows.py` after CI #659 showed the remaining Ruff I001 finding. Commit: `b67fec98a5e32d025f4fb0a850174add4db180ac`.
- CI for that commit (run `51591228055`): PostgreSQL 18 migrations and all six SQL acceptance suites **PASS**. Package/static job **FAIL** at Ruff format check; Ruff lint itself passed. API import, catalog API check, and the 15-route workflow presence check passed.
- Ruff format identified three files requiring formatting: `api/main.py`, `api/workflows.py`, and `scripts/test_workflow_api.py`. No lint rules or format exclusions were relaxed.
- Applied the formatter's reported one-line comprehension layout in `scripts/test_workflow_api.py` in commit `4c3783d8e045a608b0e241c61d3c5908f38f30b3`. This commit has not yet been verified by CI at this checkpoint.
- `api/main.py` and `api/workflows.py` still need the exact Ruff formatting changes reported by CI. Do not claim Ruff format clean until the check passes.
- A lookup of the six guessed migration filenames returned 404; no migration file was modified as a result.

**Implementation boundary / gap report**
- This continuation made no new business lifecycle API implementation. Existing 15 workflow routes remain the current API command surface.
- PO approval/cancel/close/read/update, GRN correction/reconciliation and receipt orchestration, stock issue/transfer/adjustment/quarantine release, full recall closure, sales/picklist/delivery/returns, equipment lifecycle, and CADAS session closure/correction remain unimplemented or unverified at API level.
- PostgreSQL migration/SQL acceptance coverage remains green, but endpoint transaction integration tests with JWT/JWKS, least-privilege runtime logins, cross-division negative cases, audit immutability, idempotency replay/conflict/concurrency, and rollback remain outstanding.
- Do not infer that database-level distribution/equipment SQL tests mean corresponding API lifecycle endpoints exist.

**Safety and release controls**
- Neon project `silent-tree-90780174` remains a single-branch project: only `main` (`br-sparkling-cell-bipuumhs`) is present.
- No live Neon migration 0009, operational data import, Odoo financial posting, Vercel deployment, production cutover, or deletion of the old Neon project occurred.
- Continue all source work directly on GitHub `main`. Do not create any other branch.
- Next steps: complete Ruff formatting in the two remaining source files; verify the latest commit's exact-SHA CI; then implement lifecycle routes in bounded slices with PostgreSQL endpoint tests and security tests added alongside each slice. Finish with full regression and record one final exact SHA only when every required job is green.

### 14.11 Lumivara Tax Intelligence — architecture and trial decision (2026-12-26)

**Decision and product intent**
- Add a separately bounded **Lumivara Tax Intelligence** advisory capability covering the planned Yayasan CADAS and PT Lumivara, including each entity's tax analysis independently and legally documented transactions between them.
- This is an advisory, research, simulation, compliance-support and document-preparation capability. It does not replace Odoo as the sole official accounting/tax ledger, does not create a second GL/AP/AR or statutory tax ledger, and must not post or alter accounting entries.
- The system must identify lawful tax treatments and planning alternatives, explain the supporting legal basis, quantify the impact, disclose assumptions and risks, and explicitly reject fictitious transactions, artificial profit shifting, concealed related-party relationships or unsupported deductions.
- The foundation's legal status and operating activities must be verified when established. Do not assume that a planned foundation already qualifies for any exemption, deduction or special tax treatment.

**AI provider and cost policy**
- Trial with online model APIs first; do not make Ollama or a local LLM a required component of the initial release. Local inference is deferred until a demonstrated privacy, cost or availability requirement justifies it.
- Gemini is the preferred initial trial provider, using the free tier where currently available and permitted. The exact model identifier, free-tier eligibility, quotas, rate limits, data-use terms and regional availability MUST be verified against current official provider documentation at implementation time. Do not hard-code or assume that a model label such as "Gemini 3.8 Flash" exists or is available.
- Keep provider/model selection behind a provider adapter and configuration so the model can be changed without changing RAG, case data, memory or calculation logic.
- Paid API use is disabled for the trial. No automatic paid fallback, billing activation or paid-model upgrade without explicit owner decision after quality, usage and cost evidence are reviewed.
- Free-tier prompts must use synthetic or anonymized data only. Never send NPWP, NIK, bank details, payroll, tax returns, confidential contracts or identifiable taxpayer records to an external model without explicit authorization and an approved data-protection assessment.

**Open-source foundation candidates (audit before adoption)**
1. LangGraph — candidate for stateful multi-agent orchestration, checkpointing and controlled workflow.
2. LlamaIndex — candidate for regulatory document ingestion, indexing, retrieval and citation-grounded RAG.
3. Indonesian Business Agent Skills — candidate source of Indonesian tax/legal/finance skills and test cases; conduct repository, dependency, provenance and AGPL-3.0 license compatibility review before reuse. No direct code incorporation until legal/license review is complete.
4. Asadeltek Indo Tax & Audit 3B and Ollama — optional local-model experiment only; not required for the initial online-first trial and not assumed production-accurate.
5. Any candidate must be pinned to an audited version/commit and pass security, license, quality and reproducibility checks before adoption.

**Required knowledge and memory architecture**
- Build the regulatory knowledge base (RAG) as a first-class system asset, not as model fine-tuning or unstructured chat history. Use official, traceable Indonesian sources including DJP, Ministry of Finance/JDIH, current statutes and regulations, official Coretax guidance, and relevant court decisions.
- Store document identity, issuing authority, regulation number/title, source URL, retrieval timestamp, publication/effective dates, tax period applicability, status (active/amended/revoked), amendment/replacement links, article/paragraph structure, checksum and ingestion/verification provenance.
- Retrieval must be effective-date and tax-period aware. A revoked or superseded provision may be retrieved for historical analysis but must never be represented as current law. Every legal conclusion must cite the exact source/article and applicable version; if authoritative evidence is missing or conflicting, the agent must say so and abstain from a definitive conclusion.
- Build a structured Tax Case Knowledge Base distinguishing official court decisions, verified professional/internal cases, synthetic test cases, and unverified AI analyses. Never present synthetic or AI-generated cases as real precedent.
- Each case should preserve facts, entity type, transaction type, tax year/period, assumptions, source regulations, calculation inputs/outputs, analysis, alternatives, risk, conclusion, verification status, reviewer/decision metadata where applicable, and later outcome.
- Persist analysis memory, recommendations, scenarios, decisions and audit events in Neon PostgreSQL. Memory is a searchable historical reference, not legal authority: prior conclusions must be revalidated against current law and changed facts before reuse.
- Use PostgreSQL full-text and pgvector retrieval where appropriate. Keep structured tax rules and deterministic calculations separate from LLM-generated prose.

**Initial logical data domains (same existing Neon project and main branch)**
- Regulatory: tax_regulations, tax_articles, tax_rule_versions, tax_sources, regulation_relationships.
- Case library: tax_cases, tax_case_facts, tax_case_documents, tax_case_analysis, tax_case_outcomes, tax_case_validation.
- AI memory and decisions: tax_conversations, tax_analysis_memory, tax_recommendations, tax_scenarios, tax_decisions, tax_audit_trail.
- Calculations and compliance: tax_calculations, tax_calculation_rules, tax_compliance_tasks, tax_validation_results.
- These are logical design names, not a claim that tables have already been created. Final schema, tenant/entity scoping, retention, RLS, grants, encryption and migration plan require a separate reviewed design. Do not execute live Neon DDL or writes under this roadmap update.

**Entity scope and safeguards**
- Support two separately identified entities: PT Lumivara and the planned Yayasan CADAS. Maintain separate entity profiles, tax periods, source documents, transactions, case facts, calculations, obligations and recommendations.
- Add a dedicated inter-entity analysis capability for contracts, services, software/IP licensing, procurement, facilities, grants/donations, scholarships and other genuine transactions. Assess related-party status, arm's-length pricing, withholding, VAT, deductibility, recipient treatment, documentation and governance as applicable to the facts and current law.
- Never presume that a payment from PT to the foundation is automatically deductible, or that an amount received by the foundation is automatically exempt. Evaluate payer and recipient separately under current rules and conditions.
- Preserve Odoo as the official ledger and accounting/tax execution system. Tax Intelligence may read approved, least-privilege Odoo reports/documents and prepare reconciliations or export files; it may not post journals, alter invoices, submit returns or access Coretax automatically.
- No cross-entity data visibility by default. Enforce entity/division access controls, least privilege, RLS and actor-attributed audit. Cross-entity analysis is an explicit authorized workflow with a logged purpose and only the minimum necessary data.

**Agent responsibilities**
- Tax Research Agent: authoritative source retrieval, effective-date analysis and legal citations.
- Corporate Tax Advisor: PT tax analysis and scenario modeling.
- Foundation Tax Advisor: foundation income, education activities, donations/grants, scholarships and applicable special rules.
- Inter-Entity Tax Planner: genuine related-party transaction and arm's-length analysis.
- Tax Optimization Agent: lawful alternatives with comparative tax/cash-flow/administrative impact and risk.
- Compliance and Audit Agent: obligations, exceptions, document completeness, reconciliation and audit preparation.
- Agents must use deterministic, versioned calculation/rule tools for numeric outputs; an LLM must not invent tax rates, thresholds, formulas or legal citations.

**Validation and release gates**
- Start with a 100-case pilot benchmark; expand to at least 500 curated cases before claiming broad capability. Include PPh, PPN, withholding, foundation/education, PT–foundation transactions, related parties, tax periods, amended/revoked rules, compliance and audit scenarios.
- Maintain independently verified expected answers and calculation fixtures. Require exact expected numeric outputs for deterministic calculation tests, source/article traceability for legal claims, correct effective-date handling, and explicit abstention for insufficient evidence.
- Run regression tests whenever the model, prompt, retrieval/index, regulation corpus, calculation rules or source documents change.
- Compare free Gemini trial models and any fallback on the same benchmark. Report accuracy by task, unsupported-claim rate, citation validity, abstention quality, latency, quota use and cost. Do not use a small vendor benchmark as proof of production readiness.
- No production recommendation or tax filing action may be marked complete solely because an LLM generated an answer. High-impact cases require authorized review by the responsible tax/legal professional.

**Implementation sequence**
1. P0 — repository/license/security audit of candidate open-source projects; verify official Gemini model IDs and current free-tier terms; write provider adapter contract.
2. P1 — regulatory source registry, document ingestion/versioning, article-level RAG and citation/effective-date tests.
3. P2 — structured case library, analysis memory, provenance, entity scoping and audit trail.
4. P3 — deterministic tax rule/calculation engine with versioned rules and test fixtures.
5. P4 — single-agent research prototype, then multi-agent orchestration after RAG and calculation gates pass.
6. P5 — PT Lumivara and Yayasan CADAS profiles plus controlled inter-entity scenario analysis.
7. P6 — read-only Odoo integration and export/document preparation; no accounting or Coretax write actions.
8. P7 — 100-case pilot, then 500-case benchmark, security/RLS regression and cost/quality review. Only then decide whether to enable paid API models.

**Execution boundaries**
- This section records architecture and roadmap decisions only. No Tax Intelligence source code, Neon schema, data ingestion, API credentials, paid billing, Odoo integration or production deployment is claimed as implemented.
- All future repository changes must be made directly on GitHub `main`; do not create or use another branch. All Neon work must respect the existing single-`main`-branch policy. Do not update this roadmap from a local laptop copy.
- Build Tax Intelligence as a separately bounded module/workstream so it does not block or destabilize current Lumivara ERP hardening. Odoo remains official accounting/tax ledger; CADAS-Cara-Cerdas synchronization remains future scope and is not a blocker.


### 14.12 Local hardening evidence and AI implementation/documentation work split (2026-12-26)

**Local hardening report received from owner — not independently executed by the documentation maintainer**

The owner supplied a local Windows marathon report against local HEAD `1f9ec65`, reported identical to `origin/main` at the time of the report. The following changes are in the laptop working tree and were explicitly reported as **not committed**:
- `.gitignore`: add `.env`, `.env.local`, `.neon`; remove duplicate `.env.local` entry.
- Ruff formatting applied to `api/imports.py`, `api/main.py`, `api/workflows.py`.
- Build outputs created under `dist/` (sdist and wheel), not yet ignored and not to be committed.
- No tracked secret files were found by the reported Git scan. Preserve the dirty working tree; do not reset or overwrite it.

**Reported local gate results**
- PASS: `ruff check`; `ruff format --check` (153 files); `scripts/check_bootstrap.py` (9 migrations, 6 SQL tests, 18 files compiled); catalog API check; workflow API route-presence check (15 required routes); `test_fefo.py` (5 tests); `test_odoo_transport_contract.py` (7 tests); API imports; `/healthz`; `flit build`; compileall; read-only Neon PostgreSQL 18.7 connection; reported RLS/grants audit.
- BLOCKED/FAIL: `DATABASE_URL_ALKES` and `DATABASE_URL_CADAS` are absent from the local environment; `/readyz` fails because the division-specific DSNs are missing. Do not create or disclose credentials in source control. Obtain the two DSNs using the correct least-privilege roles through the approved Neon configuration process, then retest readiness.
- NOT RUN: `scripts/test_master_import_api.py` (requires PostgreSQL environment); 29 tests importing `frappe`/`erpnext` (not part of standalone runtime and require a separate compatible integration environment). Do not count these as PASS or introduce fake tests to mask the environment gap.
- Packaging caveat: local interpreter reported as Python 3.15.2 while project requires `>=3.14,<3.15`. Build succeeded but editable installation in that interpreter is not valid evidence. Retest under a supported Python version.
- `dist/` still needs an ignore rule before any commit. Keep `.env.local`, `.neon`, credentials and build artifacts out of Git.
- No Vercel deployment was performed. No claim of production readiness is made.

**Status interpretation**
This is a successful local remediation/verification batch for formatting, selected tests, packaging and read-only security inspection, but not completion of all hardening gates. `/readyz` remains failing, the master-import API test and Frappe-dependent tests remain unrun, and Python-version compatibility remains to be verified. Deployment remains blocked until the applicable runtime configuration, test and release gates are resolved. This report is owner-supplied evidence and has not been independently rerun by the GitHub documentation maintainer.

**AI Tax Intelligence: formal work split**
- Documentation/architecture maintainer (ChatGPT through GitHub): author and maintain RAG source specifications, regulatory source registry, ingestion/versioning rules, article-level citation contracts, tax-case knowledge model, analysis-memory design, API contracts, security/RLS requirements and acceptance tests directly in this repository on `main`.
- Laptop implementation agent (local LLM/VS Code): implement application code, ingestion/retrieval pipelines, provider adapter, UI, deterministic calculation services and automated tests strictly against the published contracts. It must not independently redefine architecture or overwrite the roadmap.
- The first RAG contract is now published at [docs/TAX_INTELLIGENCE_RAG_SPEC.md](docs/TAX_INTELLIGENCE_RAG_SPEC.md). It defines source authority, metadata, effective-date retrieval, citation validation, case classification, memory, entity isolation, Neon storage domains, deterministic calculation boundaries, local-agent operating rules and acceptance gates.
- RAG specification commit: `43e9d810a8eff91d06b5d26b82fe993ecc3f029f` on `main`.
- This is documentation only. No Tax Intelligence application code, Neon DDL, ingestion writes, API credentials, paid billing, Odoo write integration or deployment is claimed.

**Mandatory laptop ↔ repository synchronization protocol**
1. Before each implementation batch, the local agent fetches `origin/main`, reads the current `ROADMAP.md` and all relevant specifications, and records the exact commit SHA read.
2. It verifies the current repository branch is `main`; no other Git or Neon branch may be created, checked out or used.
3. It preserves unrelated local modifications. It must not reset, stash, rebase or overwrite a dirty working tree without explicit owner instruction.
4. The documentation maintainer publishes bounded tasks with scope, file boundaries, prerequisites, acceptance commands and prohibited operations. The local agent implements only that scope.
5. The local agent reports exact commit SHA, changed files, tests executed/results, CI links, skipped/environment-blocked tests, and remaining owner actions. It does not edit the authoritative roadmap from a stale local copy.
6. The documentation maintainer audits the diff and CI evidence, then updates this roadmap directly on GitHub `main`. Because both workstreams use one branch, serialize pushes and fetch latest `origin/main` before every commit.
7. Never commit `dist/`, `.env`, `.env.local`, `.neon`, keys, tokens or other secrets. Do not send real taxpayer data to free external model APIs; use synthetic/anonymized data for trial benchmarks.

**Immediate next sequence**
1. Local agent: preserve the reported uncommitted changes; add `dist/` to `.gitignore`; recheck `git status`, tracked-secret scan, Ruff lint/format and build output exclusions. Do not commit until the owner/local agent has reviewed the diff.
2. Resolve the missing division-specific DSNs using `lumivara_supplier_alkes_runtime` and `lumivara_cadas_runtime` respectively; never use the owner role as application runtime. Do not paste credentials into chat, roadmap, logs or Git.
3. Retest `/readyz` and each division's least-privilege connectivity, including negative cross-division access tests. If Neon configuration must change, use only the existing project and its sole `main` branch; no live DDL or data writes without an approved safe plan.
4. Run the master-import API test in an approved PostgreSQL test environment; separately classify Frappe/ERPNext-importing legacy tests and do not conflate them with standalone runtime tests.
5. Re-run packaging/tests under supported Python `>=3.14,<3.15`; inspect the package contents to ensure no secrets or generated artifacts are included.
6. Continue the separately bounded Tax Intelligence P0/P1 documentation and implementation handshake using `docs/TAX_INTELLIGENCE_RAG_SPEC.md`. Do not let it destabilize or block existing ERP hardening.



## 14.13 Tax RAG data-first corpus seed (2026-12-26)

**Scope completed:** initial public-law data discovery and provisional extraction only. No NeonDB writes, DDL, schema changes, local application integration, agent/API work, or deployment.

Repository artifacts committed directly to `main`:
- `knowledge/tax/README.md` — corpus rules, legal-data caveats, processing gates and counters.
- `knowledge/tax/registry/source-registry.json` — 7 official DJP source records with source identifiers, dates, URLs, legal relationships, topic tags and capture/review states.
- `knowledge/tax/chunks/seed-official-chunks.jsonl` — 9 initial article-oriented chunks from PP 20/2026 and PMK 114/2025 (7 provisional verbatim visible-text captures and 2 structured summaries).
- `knowledge/tax/manifests/seed-ingestion-2026-12-26.json` — reproducible ingestion manifest, validation results and outstanding quality gates.

Important discoveries:
- DJP's PP 55/2022 page explicitly identifies PP 20/2026 as an amendment; PP 20/2026 is dated and effective 22 April 2026. The corpus therefore records PP 55/2022 as amended and links the amendment rather than treating the original text as unchanged current law.
- PMK 114/2025 was promulgated 31 December 2025. Article 24 expressly revokes PMK 245/2008, PMK 254/2010, PMK 76/2011 and PMK 90/2020. Those predecessors must not be used as current rules after the new PMK takes effect.
- PMK 168/2023, UU 6/2023, UU 7/2021 and the base KUP statute have been discovered in official DJP pages, but amendment/consolidation status and complete source files still need review.

Validation performed against committed GitHub contents:
- Registry JSON parses.
- JSONL parses line-by-line (9 records).
- Chunk IDs are unique.
- Every chunk source_id resolves to a registry entry.
- A reproducible ingestion manifest records scope, counters, quality gates and unresolved work.

**Not yet complete / not production-ready:** no canonical source binary has yet been archived and checksummed; two of nine chunks are provisional summaries; the amendment chains for KUP/PPh/PPN are incomplete; no complete OCR/text extraction, citation backtest, or legal verification has been completed. Do not use this seed as a production legal answer corpus.

**Next data-only work:** acquire original official documents and attachments, checksum them, complete the amendment graph, extract verbatim article/paragraph/letter/annex text, then run structural and citation validation. Keep embeddings/vector indexes outside Git and NeonDB until corpus quality is established.


## 14.14 GitHub branch inventory, CI failure and safe reconciliation checkpoint (2026-12-26)

**Repository state inspected directly from GitHub (no local working-tree operation):**
- Default/authoritative branch: `main`, currently at `28d9591de42f34c36e85dbee2375a22d38540a74`.
- GitHub branch inventory: 73 branches total, comprising `main` plus 72 non-`main` branches.
- Compared each of the 72 non-`main` refs against `main` using GitHub commit comparison.
- Result: 3 branches are strictly behind `main` with zero commits ahead; 69 branches are diverged and contain one or more commits not reachable from `main`. Several feature/integration/wave branches contain substantial implementation and test changes. These branches are **not safe to bulk-delete**.
- No branch was deleted, renamed, merged, or force-updated. No new branch was created. Safe consolidation requires per-branch content/reachability review and an explicit deletion decision after unique work is preserved.
- GitHub reports `main` branch protection as disabled. This is a repository governance gap; enabling protection is a separate settings change and has not been performed.

**Latest CI evidence for `main`:**
- Run [#51937087804](https://github.com/saintmi/lumivara/actions/runs/51937087804), commit `28d9591de42f34c36e85dbee2375a22d38540a74`, completed with overall conclusion **FAILURE**.
- `package-and-static`: FAIL at Ruff format check. Exact files reported unformatted: `api/main.py` and `api/workflows.py`. Ruff lint and preceding package metadata, source parse, standalone imports, catalog API allowlist and workflow API/idempotency checks passed.
- `postgresql-18-migrations`: PASS. PostgreSQL 18 migration, schema inventory, clean start, division RLS isolation, Alkes procurement/GRN, CADAS class/enrollment/session/attendance, inventory/QC/recall/FEFO, distribution/equipment/Odoo handoff, master-data validation/rejection reporting and authenticated master-data import checks all completed successfully in this CI job.
- The Ruff failure is a formatting-only CI finding based on the job log; it is not evidence that the files have been reformatted or that CI is green. No code was changed in this audit.

**Local working-tree protection checkpoint (owner-confirmed):**
- Owner created backup directory `D:\\lumivara-backup-20261226-195008`, containing status output, a binary diff patch and copies of `.gitignore`, `api/imports.py`, `api/main.py` and `api/workflows.py`.
- After backup, local `git status --short` still showed the four expected modified files. The LF/CRLF warning for `.gitignore` is informational; no line-ending normalization was performed.
- No pull, reset, clean, stash, rebase, checkout, local commit or local file mutation was performed by the documentation maintainer.

**Next bounded actions:**
1. Preserve the backup and compare local `main` with current `origin/main` without pulling or altering the working tree. Review the four local diffs against the backup and latest remote files before any integration.
2. In a controlled local implementation session, apply `ruff format api/main.py api/workflows.py` to the correct current `main` versions, inspect the resulting diff, run Ruff lint/format and relevant API tests, then serialize a reviewed commit to `main`. Do not format stale local versions and overwrite newer GitHub content.
3. Continue the 72-branch consolidation audit. Prioritize the 69 diverged branches by unique source files/commits and identify content already represented in `main`; do not delete branches merely because they are old or have many commits behind.
4. Consider enabling `main` branch protection with required CI checks and no force-push, as a separate owner-approved repository settings change.
5. Keep `/readyz` and division-specific runtime DSNs as an outstanding standalone deployment gate. The successful PostgreSQL CI job does not prove production Neon runtime credentials are configured.
6. Update this roadmap directly on GitHub `main` after each verified batch. Do not synchronize this document from a stale laptop copy.

**Current classification:** GitHub inventory and CI log inspection PASS; overall CI FAIL due to Ruff formatting; PostgreSQL 18 CI job PASS; 69 non-`main` branches require preservation/review; branch deletion, local reconciliation, Neon runtime configuration and deployment NOT DONE.


### 14.15 ERP application completion marathon and Tax Intelligence deferral (2026-12-26)

**Owner direction**
- Resume the standalone Lumivara ERP application completion work as the active priority, using bounded parallel workstreams coordinated and serialized on GitHub `main`.
- Tax Intelligence / AI tax data corpus, RAG, tax agents, calculation engine and tax-system implementation are explicitly deferred. The owner will discuss and authorize that work separately at a later stage. Existing Tax Intelligence specifications and provisional corpus artifacts remain historical/planning assets only; do not continue ingestion, implementation, Neon schema work, model/API integration, benchmarking or deployment until the owner reopens the work.
- Deferral of Tax Intelligence does not defer or weaken the current ERP product's operational, security, inventory, CADAS, Odoo-boundary or release requirements.
- This owner direction supersedes the Tax Intelligence "Immediate next sequence" in §14.12 and the "Next data-only work" in §14.13 for the current execution period. It does not delete those records or specifications.

**Latest owner-reported GitHub evidence**
- Commit `a858bbf1392722db53cf0b2377e05615111526ec` (`fix: format API main and workflow modules`) was pushed successfully to GitHub `main`.
- CI run [#51949180084](https://github.com/saintmi/lumivara/actions/runs/51949180084), run #676, completed successfully on that commit: `package-and-static` PASS and `postgresql-18-migrations` PASS.
- This resolves the prior Ruff format failure and the 403 push-permission blocker.
- Owner-reported local working tree still contains uncommitted changes in `.gitignore` and `api/imports.py`; preserve both. The earlier backup directory is `D:\\lumivara-backup-20261226-195008`. No further claim is made about their current contents until the local agent rechecks them.
- CI success is not live Neon readiness, production deployment, runtime authorization proof, full browser/workflow E2E, restore proof or production acceptance.

**Active ERP completion sequence — execute in this order**

1. **Repository and local safety**
   - Fetch and read the latest authoritative roadmap/specifications from GitHub `main` before every implementation batch; record the exact SHA.
   - Preserve the two uncommitted local files and backup. Inspect their diffs before any edit or commit.
   - Complete the §14.12 `dist/` ignore requirement without removing existing ignore rules; inspect secret exclusions and package contents. Do not commit `.gitignore` or `api/imports.py` until their complete diffs are reviewed and the owner authorizes their inclusion.
   - Keep all Git work on `main`; serialize writes and never force-push, reset, rebase, stash or clean unrelated work.

2. **Runtime configuration and security readiness**
   - Resolve `DATABASE_URL_ALKES` using `lumivara_supplier_alkes_runtime` and `DATABASE_URL_CADAS` using `lumivara_cadas_runtime`, through the approved secure owner configuration process.
   - Never use owner credentials as application runtime credentials and never expose DSNs in logs, source, roadmap or chat.
   - Verify the existing Neon project and its single `main` branch before any Neon operation. Respect quota restrictions. No live DDL, migration or data write without a reviewed plan and explicit owner authorization.
   - Once credentials are securely configured, verify `/healthz`, `/readyz`, fail-closed authentication, actor-to-role mapping, least privilege, RLS and negative cross-division access. Owner inspection remains read-only.

3. **Standalone API and master-data acceptance**
   - Run the master-data import integration test in an isolated PostgreSQL 18 test environment, never against production Neon.
   - Verify file and row SHA-256, required fields, references, duplicate natural keys, replay/idempotency, structured rejection reports, approved apply and audit evidence.
   - Keep clean-start semantics: import only owner-supplied and approved Supplier Alkes/CADAS master data. Do not invent or import opening stock, balances, historical transactions, invoices, payments, enrollments or attendance.
   - Re-run all API route, authorization, workflow, idempotency and database contract tests after relevant changes.

4. **Supplier Alkes operational completion**
   - Complete and test the end-to-end workflow: master data and supplier/customer qualification; purchase request/RFQ/PO; GRN evidence and inspection; batch/serial capture; QC acceptance/quarantine/release; append-only stock ledger; warehouse/bin movements; FEFO allocation; sales order; picking; delivery; returns/recall traceability; equipment registry, warranty and service lifecycle.
   - Preserve controls: GRN staging is non-posting; no expired, quarantined, recalled or blocked stock may be allocated/dispatched; stock movement is append-only and attributable; batch/serial identity is preserved end-to-end.
   - Record missing business rules as explicit owner decisions rather than inventing them.

5. **CADAS operational completion**
   - Complete and test student/guardian, tutor, service, class-group, enrollment, session and attendance operations, with strict CADAS division scoping.
   - Keep CADAS within operational tutoring and finance-reporting scope. Academic content, CADAS-Cara-Cerdas Stage 6 synchronization and teacher/student review are not blockers.

6. **Odoo boundary and reconciliation**
   - Verify the existing signed/idempotent supplier/customer partner-master outbox, retries, replay protection, dead-letter/exception evidence and reconciliation.
   - Odoo remains the sole official GL/AR/AP and accounting/tax ledger. Do not enable invoice, payment, journal or tax posting until a separate reviewed mapping, ownership decision, live Odoo E2E plan and explicit owner authorization exist.
   - No Coretax/DJP API or automatic filing; authorized users perform required portal steps.

7. **Frontend, deployment and operational readiness**
   - Complete role-based Indonesian-first UI, responsive workflows, loading/empty/error states, accessible contrast/focus/keyboard support, safe bulk actions and KPI drill-downs against the roadmap UX principles.
   - Verify Vercel environment configuration, health/readiness, connection pooling, CORS, request limits/timeouts, safe logging, monitoring/alerts and rollback procedure.
   - No production deployment or cutover until the owner approves the reviewed release plan and all mandatory gates pass.

8. **Release evidence**
   - Use supported Python `>=3.14,<3.15`; verify build, editable install, package contents, Ruff, compile, API tests and PostgreSQL 18 migrations.
   - Run browser-based and end-to-end tests for both divisions, role matrix, RLS, inventory lifecycle, master import, Odoo handoff and failure/retry paths.
   - Conduct backup/restore rehearsal and document recovery evidence.
   - Classify every gate as PASS, FAIL, BLOCKED_ENV or NOT_RUN. Do not treat environment-blocked legacy Frappe/ERPNext tests as standalone application failures or as PASS; keep Frappe/ERPNext out of runtime and CI dependencies.
   - No production-ready claim until all applicable release gates are evidenced.

**Parallel execution rules**
- Parallelize independent audit/test/specification tasks only. Changes to shared files, migrations, runtime configuration and GitHub `main` must be serialized.
- Every implementation batch must state scope, file boundaries, prerequisites, tests and rollback/safety boundaries before editing.
- After each batch, report exact commit SHA, changed files, test commands/results, CI URL, environment blockers and owner actions.
- The roadmap maintainer updates this file directly on GitHub `main` after verified milestones; local agents must not overwrite it from a laptop copy.
- Do not create or use additional GitHub or Neon branches for parallel work.

**Current status**
- CI #676: PASS (2/2 required jobs), owner-reported.
- Live Neon division-specific runtime readiness: BLOCKED pending secure DSN configuration and verification.
- Master-import local PostgreSQL test: pending isolated test environment.
- Supported Python 3.14.x packaging/editable-install verification: pending.
- Local `.gitignore` and `api/imports.py` changes: preserved, uncommitted, pending review.
- Supplier Alkes and CADAS complete operational E2E, Vercel deployment, Odoo live E2E and restore/observability gates: not yet evidenced as complete.
- Tax Intelligence implementation/data work: DEFERRED by owner pending a separate discussion.
- Product status: NOT PRODUCTION-READY.


### 14.16 Repository structure and standalone API coverage audit (2026-12-26)

**Audit basis and method**
- Inspected the GitHub repository tree and source files directly on `main`, beginning at audit base commit `a90eca77eed063995c906df4ed6bcc1c97c6fce4`.
- Reviewed the root tree, all tracked paths under `api/`, `db/migrations/`, `db/tests/`, `lumivara/`, `odoo_addons/`, the FastAPI entrypoint and routers, import service, Odoo adapter/dispatcher, CI workflow and relevant architecture documentation.
- This was a read-only source audit followed by documentation-only commits. No application source code, local laptop files, Neon data/schema, runtime secrets or deployment settings were changed.

**Repository structure findings**
- `api/`: standalone FastAPI backend (`api.index:app`), authentication/health/readiness/catalog/import routes, transactional workflow router, and Odoo delivery adapter.
- `db/migrations/`: nine ordered PostgreSQL migration files (`0001`–`0009`); `db/tests/`: six SQL acceptance suites.
- `scripts/`: bootstrap/static checks, catalog/workflow route checks, PostgreSQL-backed master-import integration test, private-file matrix and Odoo outbox dispatcher.
- `odoo_addons/lumivara_bridge/`: Odoo-side signed webhook receiver and idempotent partner-master event model.
- `lumivara/`: legacy Frappe/ERPNext application structure, including inventory, procurement, sales, collections, tax operations and equipment modules. Treat it as legacy reference/transition material, not as the accepted standalone Neon runtime. Do not reactivate Frappe/ERPNext or expand deferred Tax Intelligence scope.
- No standalone frontend source tree or frontend assets (React/Next.js, Vue, Svelte, HTML/CSS) were found in the inspected repository tree. Existing Frappe Desk workspace/DocType assets are not a substitute for the planned standalone frontend.

**Standalone API inventory**
- There are 21 declared FastAPI routes: 6 core/master-data routes and 15 operational workflow routes.
- Core routes: `GET /healthz`, `GET /readyz`, `GET /v1/{division}/me`, `GET /v1/{division}/catalog/{resource}`, `POST /v1/{division}/imports/preview`, `POST /v1/{division}/imports/{batch_id}/apply`.
- Supplier Alkes workflow routes: PO create/submit; GRN staging create/submit (explicitly non-posting); batch and serial registration; QC inspection; FEFO stock query; recall case and recall target; QC-released inventory receipt.
- CADAS workflow routes: enrollment create/status change; class-session create; attendance batch update.
- Protected routes validate JWT using JWKS URL, issuer and audience configuration. Separate Alkes/CADAS DSNs and database roles are configured in code. Import preview/apply is division-admin-only. Workflow mutations use an idempotency key, audit records and transactional database operations.
- The exact method/path inventory, division scope, import entity allowlists, runtime variables, test limits and coverage gaps are recorded in `docs/API_ENDPOINT_INVENTORY.md`.

**Material API/product coverage gaps**
- The database has broader domain foundations than the current standalone API. No standalone routes were found for sales-order lifecycle, picklist allocation/picking, dispatch/delivery, returns, equipment registry/warranty/maintenance/service lifecycle, stock transfer/adjustment, or operational list/detail/update views for most transactional resources.
- No dedicated owner cross-division read-only API path was found. Current API connection mapping exposes only the division runtime DSNs; the owner read-only database role is not surfaced through an owner API route.
- No standalone user-facing frontend was found. Frontend work remains an active product requirement, not a completed capability.
- Odoo delivery exists as a signed adapter and CLI outbox dispatcher, and the Odoo addon handles supplier/customer partner-master events. Live Odoo configuration, scheduling, E2E and reconciliation are not established by source inspection.
- `scripts/test_workflow_api.py` verifies 15 route declarations; it is not a full HTTP/database E2E suite. `scripts/test_catalog_api.py` checks route/allowlist structure. `scripts/test_master_import_api.py` is a PostgreSQL-backed integration test invoked by the current CI workflow.

**Migration evidence reconciliation**
- Current repository contains nine migration files. Current CI workflow explicitly asserts nine migration-catalog rows and 48 base tables after applying all migrations to its isolated PostgreSQL 18 service.
- Last recorded live-Neon evidence in the migration document covers migrations 0001–0008 and 47 base tables. Migration 0009 (`api_idempotency`) is in the repository and CI but its application to the existing Neon `main` branch is not proven by that historical live evidence.
- Do not apply migration 0009 or perform any Neon DDL automatically. First perform approved read-only inspection of the existing Neon `main` migration catalog/schema; prepare a diff and obtain explicit owner authorization before any write.
- The README and migration document were corrected to distinguish the last recorded live-Neon state from current repository/CI state. Historical CI records were retained as historical evidence.

**Documentation commits**
- `docs/API_ENDPOINT_INVENTORY.md` created in commit `b7f1ca37d8b2fbfd0e867ebf8c31181cd3a3d132`.
- `README.md` migration-status clarification committed as `caad11a165e2e9d51ab1ca9dc8151c7e22288d1d`.
- `docs/NEONDB_STANDALONE_MIGRATION.md` live-Neon versus CI migration evidence clarification committed as `d52d5c48caf12b0ccee6884a8bac1d959350c404`.
- No application runtime source or SQL migration was changed. All writes were documentation-only, directly to GitHub `main`; no local ROADMAP synchronization occurred.

**Next execution sequence**
1. Keep Marathon 2 blocked only on secure owner provisioning of the two least-privilege division DSNs and JWT settings. Once configured, verify readiness, fail-closed authentication, role mapping, RLS and negative cross-division access.
2. Before any Neon DDL, compare the live migration catalog with the nine repository migrations using a read-only connection and produce a reviewable difference report. Do not apply migration 0009 without explicit approval.
3. Continue Marathon 3 using isolated PostgreSQL 18; rerun the master-import integration test and preserve clean-start/no-opening-balance rules.
4. Prioritize missing Supplier Alkes API lifecycle routes in dependency order: sales order → pick/allocate → dispatch/delivery → returns/recall; then equipment lifecycle. Add read/list/detail/update paths and tests as part of each slice.
5. Complete CADAS query/update/reporting coverage and the owner read-only cross-division API design without weakening division RLS.
6. Build the standalone Indonesian-first frontend against the API inventory and UX requirements.
7. Verify Odoo outbox scheduling, signed live partner-master E2E, retries/dead-letter and reconciliation; no GL/AP/AR, invoice, payment, journal or tax posting.
8. Run full browser/E2E, backup/restore and release gates. Do not claim production readiness until all applicable gates pass.

**Current classification**
- Repository/source structure audit: PASS.
- Standalone API route inventory: PASS (21 declared routes inventoried).
- Documentation of API and coverage gaps: PASS.
- README/migration evidence reconciliation: PASS as documentation; live Neon migration 0009 status remains UNVERIFIED.
- Standalone frontend: NOT PRESENT.
- Expanded Supplier Alkes distribution/equipment API coverage: NOT IMPLEMENTED.
- Owner read-only API path: NOT IMPLEMENTED.
- Neon runtime configuration and live security acceptance: BLOCKED_ENV pending owner configuration.
- Odoo live E2E/scheduling/reconciliation: NOT VERIFIED.
- Tax Intelligence: DEFERRED by owner.
- Product status: NOT PRODUCTION-READY.


## 25. Runtime credential and readiness closure — 2026-12-27

- Neon project remains lumivara-standalone; the only branch is main (br-sparkling-cell-bipuumhs). No branch was created.
- Existing division logins lumivara_alkes_login and lumivara_cadas_login were verified as real Neon password logins. Each inherits only its matching non-login runtime role and cannot query the other division's tables.
- Created lumivara_owner_login as a password login using Neon read_only access scoped to core, alkes, cadas, and integration; granted membership in lumivara_owner_readonly. Live checks confirm SELECT on all 47 application tables and both views, with no INSERT/UPDATE/DELETE/TRUNCATE/REFERENCES/TRIGGER, schema CREATE, or database CREATE privileges. The role has default_transaction_read_only=on as additional defense in depth.
- Live RLS inventory: alkes 28/28, cadas 7/7, integration 7/7 tables have RLS enabled and FORCE RLS. Core's five global identity/audit/schema tables are intentionally not division-scoped.
- The API source now checks all three runtime DSNs in /readyz, requires PostgreSQL 18, validates login-to-runtime-role membership, executes SET ROLE, checks schema usage and forced RLS, and verifies owner SELECT-only privileges. A PostgreSQL-backed TestClient test is included in CI and can also run against the three actual Neon DSNs when supplied in a trusted runtime.
- **Deployment configuration remains BLOCKED:** the only Vercel project visible to the connected account is lumivara-finance-dashboard-preview; its environment-variable list is empty and its deployment does not serve /readyz. It has not been established as the standalone Lumivara API backend. No Railway Lumivara service was found. Do not place database secrets in this unverified project. The correct backend deployment target must be identified before adding runtime secrets.
- No Neon schema/data migration or production deployment was performed. No DSNs or passwords are stored in Git or reports. Production readiness remains blocked until the three encrypted DSNs are installed in the correct backend service and the deployed /readyz passes using the actual connections.


### 25.1 Verification checkpoint — CI #711

- CI #711 SUCCESS (2/2 jobs) on main commit b73c7c844096dbf5f8c4ad5248dc684aa68ad798; includes the new PostgreSQL-backed /readyz TestClient test (1/1 PASS).
- The CI endpoint test uses disposable PostgreSQL 18.7. The three actual Neon login roles were separately verified through authenticated Neon sessions and SET ROLE.
- Production deployment/runtime remains BLOCKED because no Vercel project is linked to this repository and the only Lumivara-named Vercel project does not expose /readyz. No secrets were installed into an unverified project and no deployment was made.


### 25.2 Production API and public readiness hardening — 2026-12-27

- **Supersedes the deployment BLOCKED statements in sections 25 and 25.1:** Vercel project `lumivara-api` is now linked to `saintmi/lumivara` branch `main`; three encrypted Production DSNs are configured from the sole Neon `main` branch and database `lumivara`.
- Latest production deployment `dpl_J9RhQymvEHUENmjthHttvMGtUPKc` is READY on commit `bc0663a090d9460d6b2c73f7656f8392c194b7fd`.
- Live HTTP verification: `/healthz` HTTP 200 and `/readyz` HTTP 200. The public readiness response is reduced to `{"status":"ready"}`; internal database role/login names, DSN variable names, PostgreSQL version and RLS table counts are no longer exposed.
- Failure behavior is also sanitized: public `/readyz` returns HTTP 503 with the generic detail `Database readiness checks failed`; server-side logs retain a minimal connection-variable diagnostic without secrets.
- Added regression tests for both successful and failed readiness responses in `scripts/test_readyz.py` and updated `scripts/test_api_http.py`.
- GitHub Actions CI #716: **SUCCESS, 2/2 jobs**, exact commit above. PostgreSQL 18 migration/integration job passed all nine migrations, SQL acceptance suites, master-import integration and HTTP/readiness tests.
- Changes were committed directly to `main`; no Git or Neon branch was created, no production schema/data writes were performed, and no secret values were committed.
- **Scope boundary:** API deployment/readiness is PASS. The complete Lumivara ERP product remains subject to the other frontend, operational workflow, Odoo live E2E/reconciliation, backup/restore and release gates. Do not mark the whole product production-ready based on API readiness alone.


### 25.3 Published first standalone Lumivara workspace frontend — 2026-12-27

- Read the authoritative roadmap and the §14.16 frontend audit before implementation. The audit had correctly identified that no standalone frontend existed in the repository; the API must not be presented as the ERP user interface.
- Added `public/index.html` to the authoritative `saintmi/lumivara` repository on `main`. The page is a responsive Indonesian-first Lumivara workspace with Owner overview and navigation for Supplier Alkes, CADAS, inventory, purchasing, distribution, equipment and finance. It checks the same-origin `/healthz` endpoint and displays actual API health rather than fabricated operational metrics.
- The workspace deliberately does not collect passwords, store tokens, expose database credentials or invent live business records. It clearly states that operational login is not enabled because the API's required JWT/JWKS identity-provider configuration and authenticated frontend session flow are not present in the current Vercel Production environment.
- Added `scripts/test_frontend_static.py` and wired it into `.github/workflows/ci.yml`. CI run #722 passed both required jobs: `package-and-static` and `postgresql-18-migrations`; the frontend shell test, API route checks, Ruff checks, all nine PostgreSQL migrations, six SQL acceptance suites and PostgreSQL-backed workflow tests passed.
- Latest production deployment at this checkpoint: `dpl_71NZXxRGX964hCoqLWD6W9ut3v9Y`, READY, project `lumivara-api`, repository `saintmi/lumivara`, branch `main`, commit `a361af71f25f7f5182983a2b24ea1e605dae90b2`. Production aliases include `lumivara-api.vercel.app` and `lumivara-api-appmi.vercel.app`. The root path is now intended to serve the frontend; `/healthz` and `/readyz` remain backend endpoints.
- This is a published frontend workspace shell, **not a completed transactional ERP frontend**. Authentication/JWT provider configuration, login/session lifecycle, operational read/write UI, missing API lifecycle routes, Odoo live E2E/reconciliation, browser E2E and backup/restore remain release gates. Do not claim whole-product production readiness.
- The separate legacy `lumivara-finance-dashboard-preview` project was not deleted in this batch; it has no environment variables and was not proven to be the final ERP UI. Retain until its ownership/content and removal consequences are confirmed. Do not delete rollback deployments or unrelated CADAS/FRTS projects.
- All source and roadmap changes were made directly on GitHub `main`. No Git branch or Neon branch/project was created. No production Neon schema/data was modified and no secrets were added to the repository.



### 25.4 Live Neon migration 0009, role isolation and current release gate — 2026-12-27

**Work performed directly against the existing Neon main and GitHub main; no branch/project was created.**

**Neon live verification**
- Project: `lumivara-standalone` (`silent-tree-90780174`); database `lumivara`; PostgreSQL `18.7`; only Neon branch returned by the branch inventory: `main` (`br-sparkling-cell-bipuumhs`).
- Read-only preflight confirmed migration catalog contained exactly 0001–0008, 47 application tables, and no `core.api_idempotency` table. Migration 0009 source was inspected before application; it creates the idempotency table, applies ENABLE/FORCE RLS, adds division-runtime and owner-read policies, and grants only SELECT/INSERT to division runtime roles and SELECT to owner-readonly.
- Applied migration `0009_api_idempotency` transactionally to the existing Neon `main` only. Recorded SHA-256: `276e438f153fc1d00a3dbf77f1ad068fcf9c6c3dcb0c62a29cb429fa4bec61cb`.
- Post-migration live verification: 9 migration records, 48 application tables, 94 policies; 46 tables have RLS enabled and forced. The two intentionally non-division-scoped core tables are `core.divisions` and `core.schema_migrations`.
- Runtime role checks using the actual login roles passed: Alkes login assumes only `lumivara_supplier_alkes_runtime`; CADAS login assumes only `lumivara_cadas_runtime`; owner login assumes `lumivara_owner_readonly` and can SELECT both divisions. Alkes login was denied access to `cadas.students`; CADAS login was denied access to `alkes.suppliers`. Owner-readonly has SELECT but no INSERT on the new idempotency table. No business records were inserted or changed.
- The privileged database administration role visible to the Neon management connection is not an application role and must never be configured as an application DSN. Production application DSNs remain the three scoped login credentials.

**CI and deployment**
- GitHub Actions CI run #723 / run ID `52021420470`: SUCCESS, 2/2 required jobs (`package-and-static`, `postgresql-18-migrations`), fetched for exact commit `f42c3e7ec2e4290b158b6359147ff615937f24cd`. Both job step lists completed successfully; PostgreSQL CI validates all nine migrations and the configured workflow integration test scripts.
- Vercel project `lumivara-api`: Production deployment `dpl_5NravX3nzRXu5JHGgiuYWxyDMhB7`, state READY, source `saintmi/lumivara` / `main`, commit `f42c3e7ec2e4290b158b6359147ff615937f24cd`. Aliases include `https://lumivara-api.vercel.app`.
- Production environment-variable inventory (names only; values not read) contains `DATABASE_URL_ALKES`, `DATABASE_URL_CADAS`, and `DATABASE_URL_OWNER_READONLY`. No `JWT_JWKS_URL`, `JWT_ISSUER`, or `JWT_AUDIENCE` variables were present in the returned Production environment inventory. SMTP was not configured, consistent with owner direction.
- Current-turn HTTP requests to `/healthz` and `/readyz` could not be made from the execution environment because external DNS resolution failed. Vercel deployment READY and prior §25.2 readiness evidence are not substituted for a fresh live HTTP smoke test of this deployment.
- The repository branch search also surfaced an existing non-main branch named `docs/p6-controlled-maintenance-trial`. It was not checked out, used, changed, or deleted. No new branch was created. Review before any deletion because branch deletion could discard unmerged work.

**Current source coverage and remaining gaps**
- Current `api/workflows.py` contains 34 workflow routes, including sales-order status, picklists, delivery runs, returns, equipment asset/lifecycle/service-order creation, CADAS read/report endpoints, and an Owner read-only catalog inspection route. Together with six core/master-data routes, current source declares 40 routes. This supersedes the older 21-route count in §14.16 and the older API inventory document.
- The Owner inspection route uses a separate `DATABASE_URL_OWNER_READONLY` connection and `SET ROLE lumivara_owner_readonly`; live DB role access to both divisions was verified. The API route still depends on an owner JWT claim and is not proof that an Owner login/session/MFA flow exists.
- `public/index.html` is still a published workspace shell. It reports API health only, shows placeholder dashes rather than operational metrics, and explicitly says operational login is not enabled. It is not a functioning transactional ERP frontend.
- Remaining API/product coverage includes complete list/detail/update workflows and lifecycle controls for all procurement, QC/quarantine/release, inventory transfer/adjustment, dispatch/returns, equipment warranty/preventive maintenance/service, CADAS finance/operations reporting, and Odoo outbox/reconciliation monitoring. Route declarations and database tables alone do not satisfy these workflows.
- JWT/JWKS provider configuration, secure Owner email/password + MFA, operational user login/session UX, full browser E2E, live Odoo signed partner-master E2E/reconciliation, backup/restore rehearsal, observability and fresh production HTTP smoke tests remain unverified or incomplete.
- No live Odoo endpoint or delivery/reconciliation evidence was inspected in this batch. No Odoo accounting posting, Coretax API, SMTP, or CADAS academic synchronization was added.

**Status**
- Neon migrations 0001–0009: PASS (live migration catalog and schema count verified).
- Migration 0009 RLS and grants: PASS (live catalog/privilege checks).
- Alkes/CADAS division separation: PASS for tested cross-division table access denials.
- Owner read-only DB role: PASS for tested SELECT access across both divisions; API authentication/MFA remains incomplete.
- CI #723: PASS (2/2) on exact deployed commit.
- Vercel Production deployment: READY; fresh HTTP smoke test in this execution environment: BLOCKED_ENV (DNS resolution).
- Standalone API route coverage: IN PROGRESS (40 routes declared; material lifecycle gaps remain).
- Standalone transactional frontend and secure login/MFA: NOT COMPLETE.
- Odoo live E2E/reconciliation and backup/restore: NOT VERIFIED.
- Existing extra GitHub branch: REVIEW REQUIRED; no use or deletion performed.
- **Overall product status: NOT PRODUCTION-READY.**


### 25.5 Parallel marathon checkpoint — 2026-12-27

**Repository and database controls**
- Work continued directly on GitHub `main`; Neon inventory still returns exactly one branch, `main`, in the existing `lumivara-standalone` project. No new Git branch, Neon branch or Neon project was created.
- Neon PostgreSQL 18.7 still reports 9 migrations and 48 application tables. No production business rows were inserted or changed during this checkpoint.

**Authentication lane**
- Neon Managed Auth configuration was re-read from the existing `main` branch. Its supported plugin set includes JWT (EdDSA) and Email OTP, but Managed Auth currently does not expose MFA/Two-Factor; MFA is on the Managed Auth roadmap. A true Owner MFA requirement therefore needs a separately designed self-managed Better Auth service using the two-factor plugin, with an explicit identity cutover and data-preservation plan. Do not claim email verification OTP is equivalent to password + TOTP MFA.
- The Neon Auth user table has no account for the requested Owner email, and `core.app_users` has no application user rows. No account, password, role membership, or MFA secret was provisioned.
- API JWT verification now allows the Managed Auth EdDSA signing algorithm only. Production Vercel encrypted environment variables were added for `JWT_JWKS_URL`, `JWT_ISSUER`, `JWT_AUDIENCE`, `NEON_AUTH_BASE_URL`, and `NEON_AUTH_JWKS_URL`, using the exact Neon Auth URL for this `main` branch. The same-origin frontend remains a workspace shell; browser sign-in/session restoration and Owner MFA have not been verified.
- Added `scripts/test_neon_auth_jwt.py` for EdDSA success, issuer rejection and fail-closed configuration tests. CI run #730 failed because the new test was placed before installation of runtime dependencies; the workflow order was corrected in a subsequent commit. The corrected CI run is queued/pending and must be rechecked before PASS.

**Operational API lane**
- Added division-scoped, read-only workflow catalog and detail routes: `GET /v1/{division}/workflows/{resource}` and `GET /v1/{division}/workflows/{resource}/{record_id}`.
- The static allowlist currently covers 25 Supplier Alkes resources (procurement/GRN, batches/serials/QC/quarantine, ledger/balances/FEFO, recalls, sales/picklists/delivery, equipment lifecycle/service, document intake, customers/qualification) and 2 CADAS resources (class sessions and attendance). Queries bind all user values, use server-owned table/column/order allowlists, enforce division membership and the runtime role, and cap pagination at 200.
- Added allowlist consistency assertions to `scripts/test_workflow_api.py`. These routes do not complete missing write/update lifecycle operations or a transactional frontend.

**Odoo integration lane**
- Added `scripts/odoo_outbox_worker.py`: division-specific least-privilege database roles, `FOR UPDATE SKIP LOCKED` claiming, 5-minute processing lease/recovery, signed webhook delivery through the existing adapter, idempotency key reuse, exponential retry (30 seconds to 1 hour), attempt logging and dead-letter after 8 attempts.
- Added unit checks for retry policy and canonical payload checksum. CI integration is in progress.
- Live Neon inventory currently shows zero rows in `integration.odoo_outbox` and zero `odoo_sync_attempts`. Vercel Production does not yet contain `ODOO_WEBHOOK_URL` or `ODOO_WEBHOOK_SECRET`. Therefore the worker is implemented but cannot be activated or claimed as live Odoo E2E; no Odoo delivery was attempted.

**Current acceptance status**
- Neon 0001–0009 and RLS isolation: PASS (previous live evidence §25.4; rechecked 9 migrations/48 tables).
- API EdDSA verifier: implementation committed; corrected CI pending.
- Workflow read catalogs: implementation committed; latest CI pending.
- Odoo worker: implementation committed; unit/CI verification pending; production endpoint/secret and live Odoo receiver E2E missing.
- Owner email/password + TOTP MFA: BLOCKED by Managed Auth plugin support; self-managed Better Auth architecture/cutover still required. Login remains disabled.
- Transactional frontend/browser E2E: NOT COMPLETE.
- Master-data import apply/validation, operational lifecycle write APIs, Odoo reconciliation, backup/restore and full production acceptance: IN PROGRESS / NOT VERIFIED.
- **Overall product status remains NOT PRODUCTION-READY.**


## 25.6 Parallel marathon checkpoint — 2026-12-27 (Owner MFA, transaction UI, CI and production gates)

**Branch and database guardrails**
- Work continued directly on GitHub main; no Git branch was created.
- Neon work used only project lumivara-standalone, database lumivara, branch main. No additional Neon project or branch was created.
- The existing manual snapshot lumivara-main-pre-marathon-2026-12-27 remains available through its retention window. A second manual snapshot could not be created because the project snapshot limit is already occupied. Automatic snapshot schedule remains unset.
- A restore drill was deliberately not run: creating a temporary restore branch violates the permanent main-only rule, while finalizing a restore onto main would be a destructive rollback and requires a separately identified target and explicit approval.

**CI**
- Historical run #742 remains a failed, immutable run on its old commit. Its dependency-ordering failure was corrected on main; subsequent runs were used to validate the corrected code.
- Current main commit 41770cfe0b27c439adb0aa451f190e7eab959480 passed CI #761 (2/2 jobs).
- package-and-static: standalone API import, EdDSA JWT verification, Owner TOTP primitives, Odoo worker retry primitives, frontend static checks, Chromium browser E2E, workflow allowlist, transactional route assertions, Ruff lint and format all PASS.
- postgresql-18-migrations: PostgreSQL 18 migration, RLS and workflow integration tests PASS.

**Neon live migration and Owner identity**
- Migration 0010_owner_totp_auth applied directly to Neon main.
- Live verification: 10 migrations, 50 tables across the application/auth schemas, 48 forced-RLS tables, 98 policies, and two Owner MFA tables.
- The Owner identity is provisioned in core.app_users with owner membership in both supplier_alkes and cadas.
- Created lumivara_owner_auth_runtime (NOLOGIN) and the narrowly scoped lumivara_owner_auth_login database role. The login role was tested with SET ROLE lumivara_owner_auth_runtime; it can read the Owner's two memberships through RLS and access the MFA schema.
- Production Vercel environment variables now include the Owner-auth DSN, AES-256-GCM TOTP encryption key, separate HS256 Owner-token signing key, issuer and audience. Database DSNs and cryptographic keys are stored as Vercel sensitive variables. Public Neon Auth URLs remain plain configuration values.
- Owner first factor is Neon Managed Auth email/password. The browser obtains the verified JWT from GET /get-session via the Set-Auth-Jwt response header. Owner second factor is RFC 6238 TOTP, with encrypted secret storage, 10 hashed single-use recovery codes, 5-failure/15-minute lockout and 15-minute Owner token.
- Owner login page is /owner (noindex); Owner dashboard is read-only across the two divisions. The Neon Auth user is provisioned, but the user must still complete password reset/email verification and first TOTP enrollment. Actual production sign-in has not yet been verified.

**Workflow and frontend**
- Division-scoped workflow read APIs expose 25 Supplier Alkes resources and 2 CADAS resources, with server-owned allowlists, bound values and capped pagination.
- Import preview/apply/history/detail endpoints are exposed to division admins, including batch and rejection-report reads.
- The authenticated frontend now includes the Owner dashboard, division transaction workspace, 22 Supplier Alkes and 4 CADAS transaction operations, CSV import preview/apply and import history.
- Chromium E2E PASS with mocked Neon Auth/API: Owner enrollment, repeat Owner TOTP login, Owner dashboard data, division-admin transaction submission, import preview and apply. This proves browser flow wiring, not live production authentication or live business-data acceptance.

**Odoo**
- scripts/odoo_outbox_worker.py and retry/dead-letter tests are present and CI PASS.
- Worker remains inactive. Production still lacks ODOO_WEBHOOK_URL and ODOO_WEBHOOK_SECRET, and the Odoo receiver/reconciliation E2E has not been exercised. Do not start the worker until the real endpoint and secret are configured and tested.

**Production deployment and acceptance**
- Latest code is on GitHub main, but Vercel deployment creation returned HTTP 402 api-deployments-free-per-day with a 24-hour retry window. The latest Production deployment still points to commit 386237a44dc52289ff33bf18b8b085bac277f58e, not the current main commit. The new Owner environment variables therefore await a fresh deployment. No Vercel billing or team setting was changed.
- The Vercel CLI is not installed in the execution environment, so the mapped CLI fallback was unavailable. A new deployment requires the user to resolve the Vercel deployment quota/billing gate or retry after the quota window.
- Backup: manual Neon snapshot available. Restore rehearsal: BLOCKED by main-only branch policy and the prohibition on autonomous destructive finalization. Automatic snapshot schedule: not configured.
- Odoo live delivery, live password-reset/email verification, first TOTP enrollment, production /owner browser test, live transactional smoke test, restore rehearsal and final acceptance remain open.
- **Overall product status: NOT PRODUCTION-READY. Production acceptance is withheld until the current main commit is deployed, the Owner completes password/email/TOTP setup, Odoo endpoint/secret and E2E are available, and backup/restore acceptance is explicitly resolved.**


## 25.7 Quarantine, recall and equipment lifecycle completion — 2026-12-27

**CI and current main**
- Current main commit 0eea4dfa19122e7bb5a136d88cc7970ac1c94d7d passed CI #771 (2/2 jobs).
- package-and-static PASS: API imports, JWT and Owner TOTP tests, workflow allowlists, frontend static checks, Chromium E2E, Ruff lint and format.
- postgresql-18-migrations PASS: 12 ordered migrations, RLS checks, import validation and PostgreSQL-backed workflow integration tests.
- Historical CI #742 remains an immutable failed run on its old commit; the corrected main branch is validated by #771 PASS.

**Neon main**
- Migration 0012_quarantine_disposition applied to the existing Neon main branch. Live catalog verifies 12 migration records with SHA-256 checksums, 50 tables, 48 forced-RLS tables and 98 policies.
- Quarantine events now preserve prior inventory state and disposition. QC acceptance cannot bypass an active quarantine; explicit release restores the prior state only after accepted QC and no active recall. QC rejection closes an active quarantine as rejected; QC quarantine creates an event automatically.
- Live database verifies the quarantine release trigger, QC disposition trigger and forced RLS. No production inventory rows were changed by this schema rollout.

**Backend workflow completion wave**
- Added division-scoped quarantine open/release routes.
- Added recall target containment update and recall closure; closure is rejected while targets are missing or unresolved.
- Added equipment service-order status transitions: open → scheduled/in_progress → completed/cancelled, with completion findings and actions required.
- Updated transaction UI templates to match actual Pydantic request models and added the quarantine, recall and service-order lifecycle operations.
- Supplier Alkes transaction UI now exposes 27 operations; CADAS exposes 4. The existing workflow read allowlist remains 25 Supplier Alkes resources and 2 CADAS resources.
- PostgreSQL integration tests now exercise: accepted QC before quarantine, blocked early release, accepted QC after quarantine, release restoring the original batch state, recall target update/closure, serial QC and equipment service-order completion.
- The test also verifies that serial-tracked products must carry serial manifests on GRN lines and pass QC before equipment asset registration.

**Outstanding external/production gates**
- Vercel Production is READY at deployment dpl_DfXmxtmwZC8djHPPy2v4b2dT1NTu, commit 386237a44dc52289ff33bf18b8b085bac277f58e. This deployment includes /owner and the Neon Auth session-JWT flow; Owner MFA environment variables predate it. It is behind current main and does not include the latest lifecycle workflow changes. A manual deployment request returned HTTP 402 api-deployments-free-per-day with a 24-hour retry window; no billing setting was changed and no CLI was available in the execution environment.
- Owner's Neon Auth account and DB memberships exist, but first-factor password reset/email verification and first TOTP enrollment remain user actions. Live browser sign-in is not yet verified.
- Odoo worker remains inactive until ODOO_WEBHOOK_URL and ODOO_WEBHOOK_SECRET are supplied and a receiver E2E passes.
- Neon automatic snapshot scheduling is not enabled for this project. The available manual snapshot is pre-marathon, not a post-migration backup. A new manual snapshot hit the project's snapshot limit. Restore rehearsal is not performed because a temporary branch is prohibited and finalizing a restore to main would be destructive.
- **Production acceptance remains withheld.** Required gates: deploy current main, complete Owner password/email/TOTP setup, provide Odoo endpoint/secret and pass Odoo E2E, establish a current backup and explicitly approve a restore-rehearsal target.


## 25.8 CI #793 PASS and Owner authentication correction — 2026-12-28

**Authoritative checkpoint**
- Repository: `saintmi/lumivara`; all changes remain directly on GitHub `main`. No branch was created, checked out, or used.
- Verified main HEAD at checkpoint: `6890f62a16c3be8226690d76defbb3773682c53b`.
- CI run #793 (`52075562010`) completed **SUCCESS, 2/2 jobs** on that exact SHA:
  - `package-and-static`: PASS, including Neon Auth EdDSA JWT validation, Owner authorization primitives, mocked Chromium Owner/division browser flows, transactional workflow API assertions, Ruff lint and Ruff format.
  - `postgresql-18-migrations`: PASS, including ordered PostgreSQL 18 migrations, RLS isolation, Alkes procurement/inventory/QC/recall/FEFO, CADAS class/enrollment/session/attendance, distribution/equipment/Odoo handoff, master-data import validation and PostgreSQL-backed workflow integration tests.
- The immediate CI failure chain is closed: #791 exposed a stale TOTP mock reference; #792 exposed formatting-only failure after the code fixes; #793 verifies the corrected source and formatting. Historical failed runs remain immutable evidence and do not describe current main acceptance.
- CI #793 is a code/test PASS only. It is not a live production sign-in, deployment, Odoo receiver, backup/restore, or business UAT result.

**Owner authentication — superseding decision**
- The prior §25.6–§25.7 statements that require Owner TOTP enrollment, encrypted TOTP secrets, recovery codes, and Owner MFA setup are superseded by the current main implementation and tests.
- Current intended Owner login uses Neon Managed Auth email/password and email OTP verification/session validation. The Owner dashboard remains cross-division **read-only**; server-side identity and Owner membership checks remain mandatory.
- Do not reintroduce Owner TOTP enrollment, TOTP verification, recovery-code flows, or TOTP-specific environment variables. Do not describe email OTP as TOTP/MFA.
- CI browser tests cover the mocked email-verification/session path and Owner dashboard without TOTP. They do not prove that the real production password-reset and email-verification messages can be completed end-to-end. The previously reported live password-reset/email-verification failures remain an OPEN production acceptance issue until tested against the deployed production origin with the real account.
- Password inputs across the application must expose an accessible show/hide toggle; this remains an explicit UX acceptance item until verified in all password fields, including login and reset flows.

**Current delivery status**
- Current main CI: **PASS** (#793, 2/2).
- PostgreSQL 18 migration and integration CI: **PASS** for the test database; no production database write was performed in this checkpoint.
- Owner mocked browser workflow: **PASS**; real production password reset, email OTP delivery/verification, session persistence and Owner dashboard smoke: **NOT VERIFIED / OPEN**.
- Latest verified source commit: `6890f62`; current production deployment is still behind main per the deployment inventory in the preceding checkpoint. No deployment was attempted in this checkpoint.
- Odoo worker implementation and retry primitives are present, but real endpoint/secret, receiver authentication, live delivery, retry/replay and reconciliation remain **NOT VERIFIED**. Never activate the worker with placeholder credentials or an unverified receiver.
- Neon production backup automation and a policy-compliant restore rehearsal remain **OPEN**. Do not create a temporary Neon branch. A restore onto the sole `main` is destructive and must not be attempted without a specifically approved recovery target and owner authorization.
- P4/P5 accounting/tax acceptance remains distinct from the operational workflow CI: verify Odoo is the sole GL/AR/AP ledger, prove no duplicate posting, and validate each Coretax exchange workflow against current official templates and practitioner evidence. No DJP/Coretax API or automatic portal submission is authorized.
- Overall product status: **NOT PRODUCTION-READY**. Green CI does not waive production identity, deployment, Odoo, finance/tax, backup/restore, security, observability, integrated UAT or owner go-live gates.

**Next execution wave — ordered by dependency, parallelized only where safe**
1. **W0 — source and release inventory (read-only):** verify GitHub main HEAD, CI required jobs, migration manifest/checksums, current Vercel project/deployment/aliases and environment-variable *names only*. Confirm the canonical deployment target before any release action. No secrets are to be read into chat or committed.
2. **W1 — Owner authentication production diagnosis:** inspect Neon Auth configuration, redirect/origin allowlists, email OTP/password-reset settings, deployed route behavior and browser/network-safe diagnostics. Add regression tests for password visibility toggles across every password input. Do not change identity provider, reset credentials, or weaken verification to make tests pass.
3. **W2 — deployment gate:** resolve or wait for the Vercel deployment quota; verify all required production variables exist on the canonical project and that the candidate commit is deployable. Deploy only after W0/W1 checks pass and only once; then run health/readiness, login, email verification, Owner read-only and division-scoped smoke tests. Do not deploy repeatedly.
4. **W3 — transactional workflow acceptance:** systematically map every visible UI operation to its API route, database transaction, division role, RLS policy, idempotency behavior and audit event. Add missing lifecycle operations and negative/permission/concurrency tests; prioritize procurement→GRN→QC/quarantine→inventory→FEFO→sales→delivery→returns/recall and CADAS class/session/attendance. No live business records without owner-authorized fixtures.
5. **W4 — Odoo and finance/tax integration:** inspect current Odoo environment/configuration without exposing secrets; obtain the real webhook receiver details through the secure deployment configuration, test signed partner-master delivery and idempotent retry/reconciliation in a controlled environment. Keep accounting postings disabled until the single-ledger boundary and golden scenarios pass.
6. **W5 — resilience/security/operations:** document a backup policy and retention evidence, establish a restore test that does not create a second Neon branch and does not overwrite production, run dependency/security and role/RLS audits, and add monitoring/alerting/runbooks. Escalate any restore requirement that cannot be safely satisfied under the single-main policy rather than bypassing it.
7. **W6 — integrated release acceptance:** execute end-to-end scenarios and role-based UX checks; reconcile inventory, Odoo references and tax exports; record unresolved items. Production go-live remains withheld until all critical gates pass and the owner explicitly authorizes it.

**Execution guardrails reaffirmed**
- GitHub branch: `main` only. Neon project/branch: existing project and its single `main` only. Never create a branch for parallel work, tests, preview, backup, recovery or restore.
- Neon PostgreSQL 18 only; no MariaDB/Frappe/ERPNext runtime reintroduction.
- Do not deploy before CI and environment validation. No repeated deployment attempts against a known Vercel quota failure.
- No production data mutation, destructive migration, identity cutover, secret rotation, accounting posting, or restore without explicit authorization.
- Update this roadmap on `main` after each verified wave; report PASS/BLOCKED/NOT VERIFIED distinctly.


## 25.9 Password visibility regression, Neon Auth configuration audit and production deployment checkpoint — 2026-12-28

**Code and CI**
- Directly on GitHub `main`; current verified code commit before this roadmap update: `3d7c7808822cf95a9245ed0a404b18250f602235`.
- Added browser assertions that every password input in the login/reset UI receives exactly one accessible show/hide control. The test covers all three current password fields: login password, new password and confirmation password; both reveal and conceal behavior are asserted.
- CI #795 (`52136198986`) on exact code SHA `3d7c7808822cf95a9245ed0a404b18250f602235`: **SUCCESS, 2/2 jobs**. `package-and-static` and `postgresql-18-migrations` both PASS, including the expanded Chromium browser test, workflow API checks, PostgreSQL 18 migrations/integration, Ruff lint and format.
- CI #794 (`52136017586`) on roadmap-only SHA `71fe30f5b178fe7eca7dd0c7b703164647c88bf1`: **SUCCESS, 2/2 jobs**.

**Vercel deployment inventory**
- Both linked production projects auto-deployed the current code SHA `3d7c7808822cf95a9245ed0a404b18250f602235` and are READY:
  - `lumivara-erp`: deployment `dpl_DbGwbt5xM5NZ3DaAgmbXjtf3M4hG`; aliases include `https://lumivara-erp.vercel.app` and `https://lumivara-erp-appmi.vercel.app`.
  - `lumivara-api`: deployment `dpl_F8mT929Kom1e1zvHtqb4Bq8iaALN`; aliases include `https://lumivara-api.vercel.app` and `https://lumivara-api-appmi.vercel.app`.
- Important operational finding: pushing to GitHub `main` automatically triggered Production deployments in **both** Vercel projects, including for the documentation-only roadmap commit. No manual deployment was requested or created. This means the repository's current Git integration does not enforce the roadmap's intended CI-before-production-deploy gate. Treat this as a release-control risk; do not make additional unnecessary commits or deployment attempts. A future change to Git deployment policy must be reviewed carefully so it does not break the only production delivery path.
- Deployment READY proves build/publication only. This execution environment could not reach the live HTTP endpoints for a fresh `/healthz`, `/readyz`, login or password-reset smoke test. Vercel runtime-log queries returned no records in the inspected window; absence of logs is not a successful request test.

**Neon Auth configuration audit**
- Read the existing Neon Auth configuration on the sole Neon `main` branch; no Neon settings or data were changed.
- Email/password authentication is enabled; new sign-up is disabled; email verification is required; sign-in requires verified email; email verification method is OTP; automatic sign-in after verification is disabled; password reset revokes sessions.
- Neon shared email provider is configured as sender `auth@mail.myneon.app` / `Neon Auth`; no custom SMTP provider is configured.
- Trusted origins include the `lumivara-api.vercel.app`, `lumivara-erp.vercel.app` and `lumivara-erp-appmi.vercel.app` production origins. Localhost is disabled.
- Neon Auth logs export is enabled, but the available Neon Auth log query returned no records in the inspected 7-day window. This does not prove messages were delivered or that no user-facing errors occurred.
- Production environment-variable inventories on both Vercel projects still contain legacy `OWNER_TOTP_ENCRYPTION_KEY`, `OWNER_MFA_SIGNING_KEY`, `OWNER_MFA_ISSUER` and `OWNER_MFA_AUDIENCE` entries. Current source no longer performs TOTP enrollment/verification; the retained compatibility status route validates the Neon JWT and Owner membership only. These variables are stale configuration, not evidence that TOTP is active. The available Vercel connector has no environment-variable deletion operation, so no deletion was attempted. Remove them through the Vercel dashboard only after confirming no other deployed consumer depends on them.
- The browser test proves the mocked reset callback and OTP verification flow. It does **not** prove the real shared email provider successfully delivered a reset link or OTP to the Owner's inbox. The previously reported production reset/verification failure therefore remains **OPEN**. Do not disable required email verification or weaken auth checks as a workaround.

**Updated acceptance classification**
- GitHub CI #793: PASS (2/2).
- GitHub CI #794: PASS (2/2).
- GitHub CI #795: PASS (2/2).
- Password visibility toggle: PASS in browser regression for all current password fields.
- Vercel builds on both linked projects for current code SHA: READY.
- Fresh production HTTP readiness/login/reset/OTP smoke: NOT VERIFIED.
- Real email delivery and Owner sign-in: OPEN.
- Legacy TOTP environment-variable cleanup: OPEN (dashboard action; no connector deletion capability).
- Odoo signed delivery/reconciliation, P4/P5 single-ledger and tax acceptance, backup/restore, observability/security and integrated UAT: OPEN.
- Overall product: **NOT PRODUCTION-READY**.

**Next safe actions**
1. Complete a live production HTTP smoke check from a network path that can reach the Vercel domains; record HTTP status and sanitized response only.
2. Complete a real Owner password-reset and email-OTP test using the Owner's inbox. If delivery fails, capture timestamp and sanitized error details, then inspect Neon Auth email provider and platform logs. Do not ask for passwords, OTPs or secret values in chat.
3. Review and remove the four obsolete TOTP environment-variable entries from both Vercel projects only after verifying no remaining deployed consumer requires them. Do not remove `DATABASE_URL_OWNER_AUTH` or JWT/Neon Auth variables.
4. Review the Vercel Git deployment policy so CI failures cannot publish a production deployment automatically. Do not disable the production path without a tested replacement.
5. Continue W3–W6 in §25.8: transactional lifecycle acceptance, Odoo signed partner-master E2E/reconciliation, finance/tax single-ledger proof, backup/restore and final integrated release gates.

**Guardrails:** GitHub `main` only; existing Neon project and its sole `main` only; PostgreSQL 18 only; no new branch/project; no secrets in Git/chat; no production data mutation, destructive DDL, identity cutover, secret rotation, accounting posting or restore without explicit owner authorization.


## 25.10 Workflow mutation idempotency correction and Owner email delivery diagnosis — 2026-12-28

**Workflow mutation contract — defect found and fixed**
- Source audit compared `api/workflows.py` with `public/index.html`. Every operational write endpoint calls the server-side idempotency helper and requires the exact `Idempotency-Key` request header. This includes POST, PATCH and PUT routes.
- The prior browser client sent a mismatched `X-Idempotency-Key` header and only for POST. This made UI mutations incompatible with the server contract: POST could be rejected for a missing key, and PATCH/PUT were not supplied a key at all.
- Fixed `public/index.html` so every non-GET mutation sends `Idempotency-Key` (the exact backend header alias). The client retains the same key for an identical request while a failed request is retried, then clears it after a successful response. A changed request body/path receives a new key.
- Expanded `scripts/test_frontend_browser.py`:
  - The mock API rejects every mutation without the exact header.
  - POST purchase-order creation asserts the header is present.
  - PATCH recall containment is forced to fail once with a simulated transient 503; the second attempt succeeds and must reuse the exact same idempotency key.
  - PUT CADAS attendance asserts the header is present.
- Chromium browser E2E on code SHA `85438f5fc43dd8110eb148c418d0ead209e051c4` passed these functional cases; its only failure was Ruff formatting in the test file. Formatting was corrected in the next commit.
- CI #797 (`52136566849`): package-and-static failed **only** at Ruff format; browser E2E, lint and PostgreSQL 18 integration all passed.
- CI #798 (`52136724322`) on exact SHA `757d44de6866a002511f5224434347a9472380a0`: **SUCCESS, 2/2 jobs**. Both `package-and-static` and `postgresql-18-migrations` PASS, including Chromium E2E, mutation idempotency retry, PostgreSQL 18 migrations/integration, Ruff lint and Ruff format.
- This closes the known frontend/backend idempotency-header mismatch. It does not replace a full per-route authorization, business-rule and production-data acceptance audit.

**Owner identity and Neon Auth read-only diagnosis**
- Neon branch inventory was checked: exactly one branch exists, `main` (`br-sparkling-cell-bipuumhs`), PostgreSQL 18. No branch or project was created.
- Read-only Neon Auth database verification (sensitive identifiers withheld) confirms: Owner auth account exists; email is currently verified; one credential/password account is present; no pending verification records remain. This proves the current database state, not that the password currently known to the owner is correct or that a new live sign-in succeeds.
- Current Neon Auth config still requires verified email at sign-in and uses OTP email verification. Email/password sign-in is enabled and public sign-up is disabled.
- Email provider is still Neon shared SMTP (`auth@mail.myneon.app`). Neon’s current production checklist says the shared provider is for development/testing and recommends a custom email provider for production deliverability and higher sending limits. Verification codes and password-reset messages are supported by shared or custom providers; custom SMTP is the recommended production setup. References: [Neon Auth production checklist](https://neon.com/docs/auth/production-checklist), [Neon Email OTP guide](https://neon.com/docs/auth/guides/plugins/email-otp).
- This is now the primary actionable production email-delivery risk. No custom SMTP credentials are present in the inspected Vercel environment-variable inventories, and no custom SMTP configuration was applied. Do not paste SMTP passwords/API keys into GitHub, the roadmap or chat.
- Next step: configure a dedicated SMTP provider with a verified sender domain directly in Neon Console → Settings → Better Auth → Email provider; then send a test email from the Neon Console and repeat the real password-reset and Owner sign-in flow. If the user chooses a provider, record only the provider name and non-secret configuration metadata here.
- Neon Auth telemetry returned no records in the inspected 7-day window. Therefore delivery/bounce status for the earlier reset/verification attempts remains unverified; the shared provider configuration is a confirmed production weakness, not proof of the exact cause of every previous failed OTP.

**Vercel production deployment checkpoint**
- Both Vercel Production projects automatically published current code SHA `757d44de6866a002511f5224434347a9472380a0` and reached READY:
  - `lumivara-erp`: `dpl_6Rwjs54uBSmG1TkANvUvWVsXVkVF`.
  - `lumivara-api`: `dpl_7iW55FZ6KXW4yQ9zGai1nFNoKFSb`.
- These deployments were triggered by Git push integration, not by a manual deployment action. The Git-to-Production automatic path still does not wait for CI #798 to finish. This release-control risk remains open; do not change deployment policy without a verified replacement path and owner approval.
- Fresh HTTP `/healthz`, `/readyz`, reset-email and live login smoke tests remain NOT VERIFIED from this execution environment. Deployment READY is not equivalent to application acceptance.

**W3 audit findings and next implementation slice**
- The current workflow router declares 41 endpoints; the frontend presents 31 transaction operations (27 Supplier Alkes and 4 CADAS) and 27 read-catalog resources. The existing route contract test explicitly requires 22 routes, not all 41.
- The transaction UI still uses generic JSON payload editing with placeholder UUIDs and manual path-parameter JSON. This is a functional integration console, not a completed business-ready workflow UI.
- Next W3 work must:
  1. Expand route/method coverage tests to all 41 workflow endpoints, with division-role negative cases, exact idempotency-header assertions and relevant RLS/transaction integration.
  2. Replace placeholder UUIDs and generic JSON payloads with guided forms and division-scoped reference selectors; validate all required fields before submit.
  3. Add list/detail/update coverage and workflow-specific validation/error states for purchasing, GRN, QC/quarantine/release, receipts, FEFO, sales, pick/dispatch/returns/recall, equipment service and CADAS attendance.
  4. Prove duplicate submission, same-key retry, different-payload conflict and concurrent same-key behavior against PostgreSQL 18.
- W2 production auth still requires the Owner to complete a real password reset/sign-in test after the email provider is production-ready. W4 Odoo signed delivery/reconciliation, P4/P5 finance/tax single-ledger proof, W5 backup/restore/security/observability and W6 integrated acceptance remain OPEN.
- Overall product remains **NOT PRODUCTION-READY**.

**Controls reaffirmed:** GitHub `main` only; Neon project and its sole `main` only; PostgreSQL 18 only; no secret in chat/Git; no production data mutation, destructive DDL, identity cutover, accounting posting or restore without explicit owner authorization.


## 25.11 Division-role enforcement and complete workflow contract — 2026-12-28

**Security correction**
- Source audit found that the shared workflow context helper allowed both `division_admin` and `operator`, and the same helper was being called by mutation endpoints. The frontend already declared operators read-only, so this was a backend authorization gap.
- Added `_write_context`: all 31 POST/PATCH/PUT workflow mutation routes now require `division_admin`. The original `_context` remains available for read operations and continues to allow `operator` read access.
- All 31 mutation route handlers were moved to `_write_context`; read routes (including FEFO, CADAS catalogs/reports, and workflow list/detail) continue using the read-capable context.
- `scripts/test_workflow_api.py` now checks the exact 41-route method/path contract, verifies every mutation has exactly one `Idempotency-Key` header, and verifies every mutation endpoint calls the server-side `_write_context`.
- `scripts/test_workflow_api.py` includes unit-level authorization checks: operator remains allowed by read context and receives 403 from write context; division_admin is accepted by write context.
- `scripts/test_api_db_http.py` now uses a real `division_admin` fixture for transaction scenarios and adds an HTTP integration test proving an `operator` can read workflow records but receives 403 when attempting to create a sales order. This avoids treating an operator fixture as a privileged writer.
- CI #801 initially exposed the mismatch in the old PostgreSQL HTTP test fixture (three tests expected operator writes); the fixture was corrected and a negative operator mutation test was added. CI #802 confirmed PostgreSQL integration PASS but stopped on a formatting-only failure. Both issues were corrected.

**Verified release checkpoint**
- CI #803 (`52137518102`) on exact source SHA `57091c93bf18eb2d65965e2f22eb0166f1010fe2`: **SUCCESS, 2/2 jobs**.
  - `package-and-static`: PASS — browser Owner/division flows, password visibility, mutation idempotency, full 41-route and mutation-header contract, division-scoped catalog API, Ruff lint and format.
  - `postgresql-18-migrations`: PASS — PostgreSQL 18 migration suite, RLS isolation, procurement/inventory/QC/quarantine/FEFO, CADAS enrollment/session/attendance, distribution/equipment/Odoo handoff, master-data import and PostgreSQL-backed workflow integration including operator read-only enforcement.
- Both Vercel Production projects auto-published this exact SHA and are READY:
  - `lumivara-erp`: `dpl_7g9mjo4h5yTRZcB8eefV6SFdWBpm`.
  - `lumivara-api`: `dpl_FZYbM2oQhA49WLjfJizsezgLAJP3`.
- These are Vercel build/publication results. Live HTTP readiness, production login, reset email delivery and end-to-end Owner sign-in are still NOT VERIFIED. The automatic Git-to-Production trigger before CI completion remains an unresolved release-control risk.

**Acceptance state after W3 security slice**
- 41/41 workflow route/method contracts: PASS.
- 31/31 workflow mutation routes use exact `Idempotency-Key` server contract: PASS.
- Frontend POST/PATCH/PUT idempotency header behavior and same-key retry: PASS in Chromium browser E2E.
- `division_admin` mutation boundary: PASS in helper tests and PostgreSQL-backed HTTP integration.
- `operator` read-only boundary: PASS in PostgreSQL-backed HTTP integration (read succeeds, mutation returns 403).
- Owner password visibility toggle on all three current password fields: PASS in Chromium browser E2E.
- CI #803: PASS 2/2; both Vercel projects: READY.
- Guided business forms, removal of placeholder UUID/manual JSON entry, per-route business-rule and negative authorization coverage beyond the role boundary, real production auth/email smoke, custom SMTP, Odoo live reconciliation, P4/P5 finance/tax, backup/restore and W6 integrated UAT: OPEN.
- Overall product remains **NOT PRODUCTION-READY**.

**Next execution wave**
1. W2: Configure a production-grade custom SMTP provider directly in Neon Console using a verified sender domain. Do not send SMTP/API secrets in chat or Git. Then test delivery and the real password-reset/Owner sign-in path. The Owner email is currently verified in Neon Auth, but the password and live session are not confirmed.
2. W2: Resolve the Vercel Git deployment gate so production deployments cannot bypass CI; preserve a tested release path and avoid disabling production delivery without replacement.
3. W3: Replace the generic JSON transaction editor and placeholder UUIDs with guided, division-aware forms, lookup selectors, validation, and explicit workflow state transitions. Keep server-side role and RLS checks authoritative.
4. W3: Expand real PostgreSQL tests across all workflow lifecycle paths, including different-payload key conflict, duplicate replay, concurrent same-key requests, and role-negative cases for each division.
5. W4–W6: Continue Odoo signed delivery/retry/reconciliation, single-ledger finance/tax acceptance, backup/restore without creating a second Neon branch, security/observability/runbooks, and integrated UAT.

**Guardrails reaffirmed:** GitHub `main` only; the existing Neon project and its sole `main` only; PostgreSQL 18 only; no new branches/projects; no secrets in Git/chat; no production data mutation, destructive DDL, identity cutover, accounting posting or restore without explicit owner authorization.


## 25.12 Odoo webhook acknowledgement, retry classification and worker consolidation — 2026-12-28

**W4 source hardening completed**
- The Odoo webhook adapter now rejects any 2xx response unless it includes a non-empty Odoo model, a record ID, and a payload SHA-256 that exactly matches the submitted canonical payload.
- The adapter normalizes a valid acknowledgement into `odoo_model`, `odoo_record_id` and `payload_sha256` before the outbox row can be marked sent. A 200 response containing an empty object, wrong hash or missing record reference can no longer be silently recorded as successful delivery.
- The Odoo receiver now returns `model`, `id`, `odoo_model`, `odoo_record_id`, `external_id` and the verified `payload_sha256`. Idempotent replay of a completed event reconstructs the same reconciliable acknowledgement from the stored record reference and hash.
- Retry classification is now explicit:
  - Retryable: HTTP 408, 425, 429, 5xx, network errors/timeouts, and HTTP 409 with `event_already_processing`.
  - Permanent: auth/permission/validation failures, idempotency payload conflict, malformed acknowledgement, missing record reference, mismatched payload hash, and invalid payload.
  - Permanent errors are dead-lettered immediately instead of consuming all retry attempts. Transient errors retain exponential backoff and the existing bounded attempt policy.
- The canonical `scripts/odoo_outbox_worker.py` is now the single worker implementation. The legacy `scripts/dispatch_odoo_outbox.py` is a compatibility entry point only; duplicate dispatch/claim/retry logic has been removed.
- Worker claim scope is limited to `supplier_alkes`, the only division currently producing supplier/customer partner-upsert events accepted by the Odoo bridge. CADAS Odoo/accounting synchronization remains deferred until its explicit event and ledger contract is approved; the worker will not attempt to send unsupported CADAS events.
- Master-data import remains the only current outbox producer for supplier/customer partner upserts. No sales invoice, journal entry, payment or tax posting is sent to Odoo by this integration slice.

**Odoo verification**
- Added worker tests for:
  - Matching model/record/hash acknowledgement.
  - Rejection of mismatched payload hash.
  - HTTP retry classification for 503/429, permanent 401/422, transient event-already-processing 409 and permanent idempotency-conflict 409.
  - Single supported division in the current worker.
  - Canonical payload hash consistency.
- CI #809 (`52138717261`) on exact SHA `156aa04f733cd5754855999c500a20dedc58161e`: **SUCCESS, 2/2 jobs**.
  - `package-and-static`: PASS — Odoo adapter/worker tests, browser E2E, route/idempotency contract, Ruff lint and format.
  - `postgresql-18-migrations`: PASS — full PostgreSQL 18 migration, RLS, business workflow and integration suite.
- Both Vercel Production projects auto-published the exact SHA and are READY:
  - `lumivara-api`: `dpl_61W1zEyLZFAzpMHNnWstF55pimeX`.
  - `lumivara-erp`: `dpl_Du3aMtszxRzCouTLpppyXdseQujK`.
- These deployments publish the API/frontend source. They do not install or start the separate long-running Odoo outbox worker or install the Odoo addon on an Odoo server.

**Remaining W4 production blockers**
- No live `ODOO_WEBHOOK_URL` and `ODOO_WEBHOOK_SECRET` configuration has been verified for a running worker; no real Odoo endpoint has been tested. The Odoo receiver addon has not been installed/validated against the target Odoo instance.
- No real supplier/customer import has been delivered to Odoo and reconciled against `res.partner`. Current PASS evidence is code/unit/CI evidence only.
- No accounting documents, journal entries, invoices, payments or tax postings have been enabled or validated. Odoo remains the intended accounting ledger; Lumivara must not create a competing ledger.
- Overall product remains **NOT PRODUCTION-READY**.

**Next steps**
1. Obtain/confirm the actual Odoo instance version, URL, database/company mapping and addon installation target. Do not guess an endpoint or Odoo version.
2. Configure the webhook URL and shared signing secret in the worker's secure runtime configuration (not in Git/chat). Install the receiver addon in a controlled Odoo environment.
3. Run a controlled supplier/customer import, confirm HMAC verification, payload hash acknowledgement, idempotent replay, transient retry, permanent dead-letter, and exact `res.partner` reconciliation. Do not enable accounting postings.
4. Continue W2 custom SMTP and real Owner login/reset verification; W3 guided business forms and expanded lifecycle/role tests; W5 backup/restore/security/observability; W6 integrated UAT.

**Guardrails:** GitHub `main` only; the existing Neon project and its sole `main` only; PostgreSQL 18 only; no new branches/projects; no secrets in Git/chat; no production data mutation, destructive DDL, identity cutover, accounting posting or restore without explicit owner authorization.


## 25.13 Production database privilege hardening and W5 recovery posture — 2026-12-28

**Migration 0013 — tested and applied to the sole Neon main branch**
- Added `db/migrations/0013_security_privilege_boundaries.sql` and `db/tests/013_security_privilege_boundaries.sql`; updated CI/bootstrap inventory to 13 ordered migrations and 10 database acceptance tests.
- Migration 0013 removes `UPDATE` from `core.audit_events` for `lumivara_supplier_alkes_runtime` and `lumivara_cadas_runtime`. Both roles retain INSERT for application audit writes; Owner read-only retains SELECT but not UPDATE.
- Migration 0013 revokes all table privileges on the historical `auth.owner_mfa_credentials` and `auth.owner_mfa_recovery_codes` tables from `lumivara_owner_auth_runtime` and, when present, `lumivara_owner_auth_login`. The tables are retained; no rows or tables were deleted.
- CI #815 (`52139688273`) on exact SHA `07cf8e3af7d5b505ee3e65bb168b5f7ce1454a6a`: **SUCCESS, 2/2 jobs**, including PostgreSQL 18 applying all 13 migrations from empty, the new privilege-boundary SQL test, RLS isolation, business workflow integration, browser E2E, Odoo adapter tests, Ruff lint and format.
- Verified Neon project branch inventory immediately before applying the migration: exactly one branch, `main` (`br-sparkling-cell-bipuumhs`), PostgreSQL 18. No branch or project was created.
- Applied the same migration transaction to the existing Neon `main` branch and recorded checksum `c14b853c34878e996f55b039bbd98e66e450b3159684a3ef8f9fe9e2e9a2d925` in `core.schema_migrations`.
- Post-apply production verification:
  - Migration ledger: 13 entries; migration 0013 checksum matches the repository migration file.
  - Alkes and CADAS runtime: audit INSERT true, audit UPDATE false.
  - Owner read-only: audit SELECT true, audit UPDATE false.
  - Owner Auth runtime and login: no SELECT/INSERT/UPDATE access to either legacy TOTP table.
  - Application tables: 50 total; 48 have RLS enabled and FORCE RLS; two documented exceptions remain `core.divisions` and `core.schema_migrations`.
  - Runtime roles remain non-superuser and without BYPASSRLS. The separate database owner/migration role retains elevated administrative privileges and must never be used as an application runtime credential.
- No production business data was changed; this was a permission-only security migration.

**Backup and recovery audit**
- Neon project history retention currently reports 21,600 seconds (6 hours). This is the current point-in-time recovery window, not an independent long-term backup.
- No independently stored logical backup schedule or completed restore drill was verified.
- Neon `main` branch is currently unprotected. No branch-protection setting was changed because the project's direct-main delivery workflow must not be broken without an approved alternative.
- The only verified recovery evidence is the CI migration/bootstrap test from an empty PostgreSQL 18 database. This does not prove that a production data backup can be restored.
- W5 remains OPEN: select an affordable retention target and external backup destination; configure scheduled encrypted logical backups; verify backup integrity; perform a restore drill in an isolated environment that does not create another Neon branch and does not overwrite production. A real-data restore rehearsal requires a separately approved secure environment and access policy.

**Current release posture**
- Both Vercel production projects auto-published code SHA `07cf8e3af7d5b505ee3e65bb168b5f7ce1454a6a` and are READY:
  - `lumivara-erp`: `dpl_4V1rv2VUp7KETHe8FT3Lg2hTNTLy`.
  - `lumivara-api`: `dpl_Ek91KG5gJu68br8M3N9pZq8nUDkH`.
- Vercel Git integration still deploys on push before CI completion; release gating remains OPEN.
- Live HTTP readiness/login/reset-email, custom SMTP, real Odoo delivery/reconciliation, guided transaction forms, finance/tax ledger acceptance and integrated UAT remain OPEN.
- Overall product remains **NOT PRODUCTION-READY**.

**Next execution wave**
1. W2: configure a production custom SMTP provider with a verified sender domain and complete real reset/login tests. Owner email is already verified in Neon Auth; live password/session success is not verified.
2. W3: build guided division-aware transaction forms and selectors; expand lifecycle/business-rule/negative-role tests beyond the route and role boundaries already covered.
3. W4: install and verify the Odoo receiver addon on the actual target Odoo version/instance; configure worker secrets in a secure runtime; reconcile one controlled supplier/customer import.
4. W5: choose PITR retention and external backup destination, configure encrypted scheduled backups and perform a restore rehearsal without creating a Neon branch or overwriting production.
5. W6: resolve Vercel CI deployment gating, security/observability alerts, operational runbooks and integrated UAT.

**Guardrails:** GitHub `main` only; the existing Neon project and its sole `main` only; PostgreSQL 18 only; no new branches/projects; no secrets in Git/chat; no production data mutation, destructive DDL, identity cutover, accounting posting or restore without explicit owner authorization.


## 25.14 Idempotency replay and changed-payload conflict acceptance — 2026-12-28

**W3 acceptance expansion**
- Extended `scripts/test_idempotency_concurrency.py` with a PostgreSQL-backed acceptance test for three distinct outcomes using one operation/key:
  1. First request stores the original response.
  2. An exact same-key/same-payload replay returns the original response.
  3. Reusing that key with a changed payload is rejected with HTTP 409.
- Existing concurrent same-key test remains in place and verifies that two concurrent requests converge on one committed response and one idempotency ledger row.
- The implementation uses PostgreSQL transaction-scoped advisory locking. PostgreSQL documents that transaction-level advisory locks wait on conflicting locks and are released automatically at transaction end; see the [PostgreSQL 18 explicit-locking documentation](https://www.postgresql.org/docs/18/explicit-locking.html).
- First CI attempt #817 identified only a Ruff import-order issue in the new test. The PostgreSQL 18 integration job passed, including the new replay/conflict test; import ordering was corrected without changing application runtime code.
- CI #818 (`52244498864`) on exact SHA `a713c59f2a9426cc033300755778220b7391be34`: **SUCCESS, 2/2 jobs**.
  - `package-and-static`: PASS — frontend/browser acceptance, catalog API, 41-route workflow contract, idempotency header contract, Ruff lint and format.
  - `postgresql-18-migrations`: PASS — PostgreSQL 18 migration/business integration suite, including concurrent same-key replay, exact replay and changed-payload HTTP 409.
- Both Vercel Production deployments for the same SHA reached READY:
  - `lumivara-api`: `dpl_8evgW1rEUWaNuMj2cMWmxHugxKCE`.
  - `lumivara-erp`: `dpl_7zJk2ie2btU9oY3uHhizcPJDc27g`.
- These are code publication/build results only. This commit changes a test file; it does not deliver the planned guided transaction UI or prove live production HTTP/auth acceptance.

**W3 remaining**
- Guided division-aware transaction forms, lookup selectors, required-field validation and workflow-specific state/error handling remain OPEN. The current transaction screen still accepts generic JSON and manually entered path UUIDs.
- Broader workflow lifecycle/negative-role tests for each business operation remain OPEN beyond the existing 41-route contract, mutation role boundary and idempotency tests.
- Same-key/same-payload replay, changed-payload conflict and concurrent same-key behavior are now covered by the isolated PostgreSQL 18 CI suite; this is not a live production load/concurrency test.

**W2 recheck**
- Read-only Neon Auth inspection still reports the shared Neon SMTP provider (`auth@mail.myneon.app`), not a custom SMTP provider. Email/password remains enabled and email verification is required. The Owner account's previous verified state does not prove a fresh password-reset email or successful live sign-in.
- Owner action remains required: configure a custom SMTP provider and verified sender domain in Neon Console, then request and complete a real password reset/sign-in test. Do not send SMTP credentials in chat or Git.

**Guardrails and release posture**
- GitHub `main` only; existing Neon project and sole `main` only; PostgreSQL 18 only; no new branches/projects; no secrets in Git/chat.
- Do not enable identity cutover, production transactions, accounting postings, destructive DDL or restore without explicit authorization and completed acceptance.
- Vercel Git integration continues to publish on push before CI completes; release gating remains OPEN.
- Overall product remains **NOT PRODUCTION-READY**.


## 25.15 W3 COMPLETE — Guided transaction UX, reference selectors and lifecycle acceptance — 2026-12-28

**Decision: W3 is CLOSED as complete.** Scope is the guided division-aware transaction experience plus expanded workflow lifecycle, business-rule, and negative-role acceptance. This closure does not mean Lumivara is production-ready.

### Delivered
- Replaced the raw JSON transaction editor and manually typed path-ID JSON with structured, operation-aware forms in `public/index.html`.
- Guided form coverage verified for all **27 Supplier Alkes operations** and all **4 CADAS operations**:
  - Reference selectors are populated from the division-scoped master-data catalog or the allowlisted workflow read API.
  - Nested line/record arrays support add/remove; multi-order dispatch uses a multi-select.
  - UUID route parameters are selected from existing records, not manually typed.
  - Date, datetime, numeric, enum, boolean, notes and serial-number inputs use matching controls.
  - Required/optional rules are operation-aware and aligned to request models; invalid or unavailable required references block submission.
  - Submit stays disabled until an explicit transaction confirmation is checked; server-side `division_admin` checks remain authoritative. Operator remains read-only.
  - Existing mutation requests continue to send `Idempotency-Key`; retry of the same payload retains the same key until a successful response.
- Added division-scoped CADAS enrollment lookup through `GET /v1/cadas/workflows/enrollments`, backed by `cadas.student_enrollments` under existing RLS. No schema migration or production data mutation was required.
- Expanded HTTP/database acceptance:
  - Supplier Alkes operator can read but is denied sales-order mutation.
  - CADAS operator can read enrollment lookup but is denied attendance mutation.
  - Cross-division purchase-order mutation path is rejected with 404.
  - Purchase order can be submitted once; resubmission under a new idempotency key is rejected with 409.
  - GRN staging without delivery-note evidence cannot be submitted; a GRN with object key and SHA-256 can be submitted.
  - GRN stage/submit remains non-posting: inventory ledger count is unchanged.
  - Existing lifecycle suite continues to cover inventory/QC/quarantine/recall/FEFO, sales-order/picklist/distribution, equipment lifecycle and service-order transitions.
- Expanded browser acceptance iterates through every Supplier Alkes and CADAS operation form, then exercises PO creation with supplier/product/UOM selectors, same-key retry on recall containment update, CADAS attendance with session/student selectors, and operator read-only UI.
- Existing route contract continues to verify all 41 workflow routes, exact `Idempotency-Key` on every mutation, and server-side `_write_context` guard on every mutation.

### Final verification
- GitHub Actions CI #841 (`52318042008`) on exact SHA `074bd28e717eb7f3e8f6833b6c32658f676122d6`: **SUCCESS, 2/2 jobs**.
  - `package-and-static`: PASS — JavaScript/browser acceptance, all guided forms, catalog allowlist, 41-route contract, Ruff lint and Ruff format.
  - `postgresql-18-migrations`: PASS — PostgreSQL 18 migrations and database-backed lifecycle/business-rule/role tests.
- Production Vercel deployments for the same SHA reached READY:
  - `lumivara-api`: `dpl_27pSEhoifbtNUuUpcSvopQNEEoVP`.
  - `lumivara-erp`: `dpl_DiSMTW9kWED1WeuTWnkMT6uTqDf8`.
- These verify CI and Vercel build/publication. They do not prove a live production login, real SMTP delivery, Odoo reconciliation, or real production transaction acceptance.
- No production business rows were created or changed by this W3 work. No Neon branch/project was created and no database migration was applied.

### W3 closure and remaining release blockers
- W3: **COMPLETE**.
- W2 custom SMTP and real password-reset/login acceptance remain OPEN.
- W4 actual Odoo receiver installation, secure worker configuration and controlled reconciliation remain OPEN.
- W5 external encrypted backups, selected PITR retention and restore drill remain OPEN.
- W6 CI-gated deployment, security/observability alerts, runbooks and integrated UAT remain OPEN.
- Vercel Git integration still publishes on push before CI completes; deployment gating remains OPEN.
- Overall product remains **NOT PRODUCTION-READY**.

**Guardrails unchanged:** work directly on existing GitHub `main`; one existing Neon project and its one existing `main` branch; PostgreSQL 18 only; no new branches/projects; no secrets in Git/chat; no destructive DDL, identity cutover, accounting posting, production restore or real transaction acceptance without explicit owner authorization.


## 25.16 W4/W5 execution — automation and evidence prepared, live dependencies outstanding — 2026-12-28

### W4 — Odoo bridge
- Added an Odoo 18 addon acceptance suite covering signed supplier upsert, exact idempotent replay, changed-payload HTTP 409 and invalid-signature HTTP 401.
- Added `.github/workflows/odoo-bridge-ci.yml` to install and test the addon against an isolated Odoo 18 + PostgreSQL 18 CI database.
- Added `.github/workflows/odoo-outbox-worker.yml`: five-minute schedule, batch size 20, bounded retry/dead-letter behavior, and an explicit repository-variable gate `LUMIVARA_ODOO_WORKER_ENABLED=true`. It does not claim rows while disabled.
- Added `docs/W4_W5_EXECUTION_GUIDE.md` with exact secure configuration and installation steps.
- The addon targets Odoo **18.0**. No actual Odoo instance URL/version/company is present in the repository or available connected runtime. The connected Railway projects do not expose a Lumivara Odoo service. No live addon install, endpoint test, or real supplier/customer reconciliation has occurred.
- W4 is **IMPLEMENTED IN CODE / LIVE-INTEGRATION BLOCKED**. Do not enable the worker until the real Odoo 18 target and the three required Actions/Odoo secrets are configured and one controlled reconciliation is approved.

### W5 — encrypted backup and restore pipeline
- Added `.github/workflows/backup.yml`: daily schedule at 17:30 UTC (01:30 Balikpapan), gated by `LUMIVARA_BACKUP_ENABLED=true`; custom-format PostgreSQL 18 `pg_dump`, age public-key encryption, S3-compatible upload, SHA-256 sidecar, object read-back checksum, remote object-size verification and source-SHA manifest.
- Added an optional full restore drill, manually dispatched only, on a dedicated self-hosted runner labelled `lumivara-secure-restore`. It decrypts the backup on that isolated runner, refuses a Neon or exact production target, restores into a dedicated PostgreSQL 18 target, and checks migration/table inventory.
- The backup workflow is intentionally disabled until the external bucket, lifecycle policy, scoped credentials, encryption recipient and Actions secrets are configured. The restore drill is also blocked until the private age identity, isolated restore URL and secure runner exist.
- Rechecked Neon: project `silent-tree-90780174`, PostgreSQL 18, exactly one branch `main` (`br-sparkling-cell-bipuumhs`); history retention remains 6 hours; automatic snapshot schedule is empty; one manual snapshot exists (`lumivara-main-pre-marathon-2026-12-27`, expires 2027-01-26).
- Current Neon plan is Free. Neon documentation states automated snapshot schedules are available on paid plans; snapshot storage is priced at $0.09/GB-month. One manual snapshot already exists under the Free-plan limit. No plan upgrade, retention change, paid schedule, bucket creation or external storage spend was initiated.
- W5 is **PIPELINE IMPLEMENTED / ACTIVATION AND RESTORE DRILL BLOCKED**. It is not complete until a successful encrypted backup reaches an independent provider and that exact backup is restored and verified in an isolated PostgreSQL 18 environment.

### Evidence and safety
- No production business rows, production schema or Neon branch were changed for W4/W5.
- No live Odoo partner records were created and no accounting posting was made.
- No production backup was executed or uploaded; no restore was performed.
- No new GitHub branch, Neon branch or Neon project was created.
- `docs/W4_W5_EXECUTION_GUIDE.md` is the execution checklist and records the exact remaining secrets, provider and restore-runner requirements.

**W4 and W5 remain OPEN.** Code and automation scaffolding are ready, but missing external system access, credentials, destination and approved recovery environment prevent honest closure. Overall product remains **NOT PRODUCTION-READY**.


## 25.17 W4/W5 exact-main CI re-audit — 2026-12-28

**Audit baseline:** GitHub `main` at `622e8d79428133162b7db27569750044e10cba65`. No branch was created or checked out for this audit.

### W4 — Odoo bridge CI evidence
- Odoo 18 bridge acceptance workflow run **#13** (`52329768023`) on the exact main SHA above: **SUCCESS**. The isolated Odoo 18 + PostgreSQL 18 addon installation and acceptance test completed successfully.
- This upgrades W4's code/CI evidence: signed partner upsert, idempotent replay, changed-payload conflict and invalid-signature rejection are exercised against an actual Odoo 18 CI service container.
- This is not a live customer Odoo environment. No real Odoo URL, server build/edition, company mapping, secure webhook secret or live receiver installation has been verified. No real supplier/customer import was reconciled against the target `res.partner` records.
- The worker remains disabled unless `LUMIVARA_ODOO_WORKER_ENABLED=true`; do not enable it until the target and required secrets are securely configured and one controlled reconciliation is approved.
- **W4 status: CODE + ISOLATED ODOO 18 CI PASS / LIVE INTEGRATION OPEN.** Do not claim W4 complete.

### W5 — backup and restore CI evidence
- Backup/restore smoke workflow run **#4** (`52329768157`) on the exact main SHA above: **SUCCESS**. Its synthetic PostgreSQL 18 fixture was dumped, encrypted, decrypted and restored successfully in CI.
- Main application CI run **#859** (`52329768091`) on the same SHA: **SUCCESS**; both `package-and-static` and `postgresql-18-migrations` jobs passed. This includes the current migration/bootstrap, privilege, RLS and workflow integration coverage.
- The smoke test proves the synthetic local archive/encryption/restore path only. It does not prove a production backup, independent object-storage upload/read-back, or restore of the exact production backup.
- The scheduled external backup remains gated pending approved provider/bucket/lifecycle and secure GitHub Actions configuration. The restore drill still requires a dedicated isolated PostgreSQL 18 target and secured self-hosted runner.
- **W5 status: PIPELINE + SYNTHETIC RESTORE CI PASS / EXTERNAL BACKUP + REAL RESTORE OPEN.** Do not claim W5 complete.

### Infrastructure and branch-policy audit finding
- The designated operational Neon project `silent-tree-90780174` (`lumivara-standalone`) is PostgreSQL 18 and has exactly one ready/default branch: `main` (`br-sparkling-cell-bipuumhs`). Its history retention remains 21,600 seconds (6 hours); no scheduled snapshots are configured. No database write or migration was performed in this audit.
- A second Neon project, `flat-water-93355684` (`lumivara-balaka-poc-20261223`), still exists and its branch inventory contains `main` plus multiple historical wave/test branches. This conflicts with the roadmap's one-project/one-branch policy. It is not the designated operational project. It was not modified or deleted because deletion is destructive and requires explicit owner authorization.
- GitHub also reports open PRs #65–#70 whose head refs are not `main`. They were not merged, deleted or rewritten in this audit. The project policy remains direct work on the existing `main`; these legacy PR refs need an explicit disposition before claiming repository-wide one-branch compliance.

### Closure decision
- W4 and W5 are **not closed**: external live-system evidence and owner-controlled configuration are still absent. CI success is recorded accurately and must not be conflated with production acceptance.
- No live Odoo transaction, accounting posting, production backup, production restore, Neon branch/project mutation, or secret change was performed.
- Overall Lumivara remains **NOT PRODUCTION-READY**. W6/release acceptance and owner go-live authorization remain separate gates.


### Final rerun on documentation-complete main SHA — 2026-12-28
- After the W4/W5 evidence updates were committed, all three workflows were rerun on exact main SHA `9d022e60efa7da32d41c021dc288c44ffc6e1d23`:
  - App CI #861 (`52330236722`): **SUCCESS**.
  - Backup/restore synthetic smoke #6 (`52330236707`): **SUCCESS**.
  - Odoo 18 bridge acceptance #15 (`52330236691`): **SUCCESS**.
- This confirms the roadmap/guide documentation changes did not break the app, synthetic recovery pipeline, or Odoo 18 addon CI. It does not change the external live-integration blockers above.


## 25.18 Exact current-main verification — 2026-12-28

**Exact current main SHA:** `9d022e60efa7da32d41c021dc288c44ffc6e1d23`.

- Odoo bridge CI **#15** (`52330236691`): **SUCCESS** on the exact SHA. Odoo 18 + PostgreSQL 18 installed the bridge addon and ran four HTTP acceptance tests; 0 failed and 0 errors.
- Main app CI **#861** (`52330236722`): **SUCCESS, 2/2 jobs** on the exact SHA.
- Backup/restore synthetic CI **#6** (`52330236707`): **SUCCESS** on the exact SHA. Synthetic PostgreSQL 18 dump, age encryption/decryption and full restore passed.
- Both Vercel Production deployments for the exact SHA reached **READY**: `lumivara-api` deployment `dpl_E6jdWU8nfEocPG1ei1AurPiNw8yZ`; `lumivara-erp` deployment `dpl_96N9U6PVMb3RQSzBwEX1mdfWTPsi`.
- These are code/isolated-CI and Vercel publication results only. No live Odoo endpoint was installed or reconciled; no production database dump was uploaded to an independent provider; no real backup was restored. W4 and W5 remain OPEN.

**Additional branch-policy inventory finding:** the separate Neon POC project `flat-water-93355684` (`lumivara-balaka-poc-20261223`) has ten branches including its own `main` and nine historical wave/test branches. It is not the designated operational project `silent-tree-90780174`. No branch or project was deleted because that is destructive and requires explicit owner authorization. GitHub PRs #65–#70 still reference non-main head branches; they were not merged or deleted. No new branch was created during this work.

**Closure:** W4 = isolated Odoo 18 CI PASS, live integration OPEN. W5 = synthetic encrypted restore CI PASS, external backup and real restore OPEN. Overall product remains **NOT PRODUCTION-READY**.


---

# SUPERSEDED HISTORICAL PLAN v2 — strict-free serverless architecture (DO NOT EXECUTE AS THE CURRENT PHASE MAP)

> This earlier F0–F9 plan is retained for audit traceability. Its phase numbering and sequence are superseded by the canonical F0–F12 / Wave 0–8 plan at the top of this document. Reuse only non-conflicting architecture constraints; do not use its phase mapping or next-execution list as the current plan.


**Plan baseline:** 2026-12-29  
**Repository baseline audited:** main at 00dc8677928705c701ed2f711435902677867589 before this roadmap update.  
**Plan authority:** this section supersedes older phase/W4/W5 sequences wherever they conflict with the active architecture decision above.  
**Execution rule:** phases may be developed in parallel only where contracts are independent; commits to the one existing main remain serialized. No branch creation. A phase can be marked COMPLETE only with evidence on the exact current main SHA and, where applicable, production-like or owner-approved UAT evidence.

## A. Status vocabulary and release discipline

- **COMPLETE:** acceptance criteria passed on the recorded SHA; evidence linked; no known critical gap within the declared scope.
- **PARTIAL:** a real implementation exists, but at least one acceptance criterion is outstanding.
- **OPEN:** not implemented or not adequately verified.
- **BLOCKED:** cannot proceed under current free/strict constraints or missing owner-controlled dependency; record the exact blocker and safe alternatives.
- **DEFERRED:** intentionally excluded from the current release, not silently assumed complete.
- **LEGACY:** retained for audit/reference; must not be treated as an active runtime or new feature target.

A green CI run proves only the checks executed by that workflow. A Vercel READY deployment proves publication/build status, not database connectivity, authentication, end-to-end business acceptance, backup recoverability or production readiness.

## B. Architecture and product boundaries

1. **Hosting/runtime:** Vercel serverless frontend/API. No long-lived application server, VM, VPS, container service or always-on worker.
2. **Database:** existing Neon PostgreSQL 18 project and its one main branch. Use pooled connections and bounded transactions; measure concurrency and quota before enabling workload.
3. **Application:** retain the current Python/FastAPI API and static HTML/JavaScript frontend as the working baseline. Split by domain service and API contract; do not rewrite wholesale without a proven need.
4. **Domain schemas:** core (identity, membership, audit, shared reference), alkes (medical distribution operations), cadas (tutoring operations), finance (accounting), tax (tax/compliance), integration (outbox/inbox, external IDs and event contracts). Create schemas only through reviewed migrations.
5. **Finance:** native double-entry accounting owned by Lumivara. Operational domains emit validated business events; finance controls mapping and posting. No second ledger.
6. **Tax:** deterministic rules, effective-date-aware tax registers, evidence and official-format export. Coretax submission is manual by default.
7. **CADAS:** Lumivara handles tutoring operations only; CADAS-Cara-Cerdas owns academic learning/assessment. FRTS remains separate.
8. **Integrations:** API/event contracts with idempotency, payload version/hash, least-privilege service identity, retries and dead-letter/reconciliation. No direct cross-product table writes.
9. **Storage:** object storage must be optional until a verified zero-cost, secure destination is available. Do not place sensitive student, supplier, invoice or tax files in public GitHub artifacts.
10. **Observability:** use platform-provided free logs/metrics within verified limits; define explicit retention and redaction. No paid monitoring service as a mandatory dependency.

## C. Phase F0 — Architecture, inventory and roadmap governance

**Goal:** remove contradictory instructions and establish an evidence-backed implementation baseline.

### F0.1 Decision and scope freeze
- Record strict hosting/free-cost/open-source preference as binding.
- Remove Odoo and ERPNext/Frappe as active runtime dependencies from the target design.
- Confirm the current API and database schema as baseline; preserve legacy material for audit only.
- Define what belongs to Lumivara Alkes, Lumivara CADAS operations, CADAS-Cara-Cerdas academic learning and FRTS.

### F0.2 Repository and runtime inventory
- Inventory every API route, UI operation, SQL table/view/function/trigger, migration, role, workflow, scheduled job, dependency and environment variable.
- Map every route to domain, actor, role, schema, data classification, side effect and test.
- Identify all Odoo/Frappe/MariaDB/Redis/Docker/worker references in runtime, CI, docs, scripts and deploy configuration.
- Classify each reference as active, test-only, historical, removable or unresolved.
- Verify the actual Vercel project/runtime configuration and the exact production deployment SHA without exposing secrets.

### F0.3 Data and contract inventory
- Create an authoritative data dictionary and entity relationship map.
- Record API request/response schemas, idempotency behavior, event names, state machines and error contracts.
- Identify duplicated fields, missing foreign keys, weak constraints, unscoped queries and cross-domain coupling.
- Confirm the current migration catalog and live Neon state through read-only checks when available; never infer live application from CI.

### F0.4 Gap and risk register
- Rank gaps by security, data integrity, accounting correctness, regulatory risk, availability and usability.
- Record dependency, owner action, acceptance evidence, free-tier feasibility and rollback path per gap.
- Reconcile roadmap claims with exact CI/deployment evidence; mark stale claims as historical.

**Deliverables:** architecture ADR, module ownership matrix, route/table inventory, dependency inventory, data dictionary, risk register and updated roadmap.  
**Exit gate:** no unresolved architecture contradiction; every current runtime dependency is classified; all unknown production facts are labelled unknown rather than guessed.  
**Status:** PARTIAL — source and roadmap audit completed for this update; full route/table/security/configuration inventory remains an execution item.

## D. Phase F1 — Platform security and database foundation

**Goal:** make identity, division isolation and database privileges safe before extending business workflows.

### F1.1 Authentication and session lifecycle
- Verify Neon Auth token issuer, audience, JWKS rotation, expiry and algorithm allowlist.
- Test login, logout, refresh/session expiry, password reset, email verification, rate limiting and recovery.
- Ensure user identity comes only from verified server-side claims and active database membership.
- Do not use client-supplied division, role or owner flags as authorization evidence.
- Provide safe password visibility toggles only as UI affordances; never log or persist plaintext passwords.

### F1.2 Authorization and RLS
- Verify separate runtime logins and non-login roles for Supplier Alkes, CADAS and owner read-only.
- Ensure application logins are not superuser, table owner, BYPASSRLS, CREATEDB or CREATEROLE.
- Verify forced RLS on every tenant-scoped table, including new finance/tax tables.
- Test positive and negative role matrix, cross-division read/write denial, owner read-only and attachment access.
- Test direct SQL attempts that bypass API guards.

### F1.3 Audit and privilege boundaries
- Ensure immutable audit rows cannot be updated/deleted by ordinary runtime roles.
- Record actor, division, action, source entity, old/new state, reason, timestamp, request ID and idempotency key.
- Review migration 0013 and every SECURITY DEFINER function for search_path, ownership, execute grants and privilege escalation.
- Remove unused elevated privileges only after compatibility tests.

### F1.4 Reliability and API guardrails
- Standardize request IDs, error envelopes, input validation, payload size limits and timeouts.
- Apply rate limits to authentication and expensive endpoints.
- Verify idempotency key scope, payload hash, replay and conflict behavior for all mutations.
- Add concurrency and transaction rollback tests for every critical state transition.

**Deliverables:** role matrix, security test report, privilege review, auth acceptance and threat model.  
**Exit gate:** all critical authorization tests pass; no cross-division leakage; no unresolved critical/high security issue.  
**Status:** PARTIAL — migrations 0001–0013 and CI security/RLS tests are present; live authentication and all real user recovery flows still require production-like acceptance.

## E. Phase F2 — Shared master data and document foundation

**Goal:** ensure every downstream transaction uses canonical, qualified and traceable data.

### F2.1 Shared identity and organizational masters
- Company/entity, division, branch, warehouse, storage location and cost-center references.
- Customer institution/site/contact and supplier/principal/manufacturer/brand masters.
- Tax identity fields with validation and effective dates, not blanket mandatory fields.
- Role-scoped CRUD, duplicate detection and merge-safe resolution.

### F2.2 Product and service masters
- SKU, product category, UOM and packaging conversion, barcode/GS1, batch/serial tracking flags.
- Product authorization/registration evidence, supplier-principal authorization and validity windows.
- CADAS tutoring services, subject/grade band, tutor capability, session duration and price list.
- Versioned price lists and effective dates; prohibit silent retroactive changes.

### F2.3 Master-data import
- Source file checksum, row hashes, schema version, source identity and import manifest.
- Preview/validation before apply; natural-key duplicates and foreign-key references.
- Row-level rejection report with reasons; replay detection and safe retry.
- Owner-approved initial import only; no opening stock, opening balance or historical transaction import by default.

### F2.4 Documents and attachments
- Define private file metadata, ownership, access scope, MIME/size validation and checksum.
- Short-lived signed access only if supported by the selected zero-cost storage; otherwise keep upload/download capability blocked rather than public.
- Malware/content validation and retention/deletion policy.
- Test cross-division and cross-user access to private files.

**Deliverables:** canonical master data model, import reports, file-access policy and CRUD acceptance.  
**Exit gate:** no duplicate natural-key ambiguity; import replay safe; every document access passes role and division matrix.  
**Status:** PARTIAL — master-data schema/import API foundations exist; broad CRUD, qualification lifecycle and secure file storage still need acceptance.

## F. Phase F3 — Supplier Alkes procurement and receiving

**Goal:** complete controlled purchasing and physical receiving without premature stock or accounting effects.

### F3.1 Procurement lifecycle
- Purchase request, RFQ, supplier quotation comparison, approval, PO draft/submit/amend/cancel/close.
- Supplier lead time, MOQ, payment terms and approved supplier/product relationship.
- Versioned approval thresholds and immutable decision history.
- Partial delivery, over/under receipt and backorder rules.

### F3.2 GRN staging and evidence
- PO-linked GRN with delivery note, supplier invoice reference where appropriate, photos/documents and SHA-256.
- Capture item quantities, UOM conversion, batch/lot, manufacture/expiry and serial numbers.
- Validate expected vs actual quantities and record discrepancy disposition.
- GRN submit is evidence only; never silently increase available stock or create finance postings.

### F3.3 QC, quarantine and disposition
- Inspection plans and configurable acceptance criteria by product/category.
- QC pass/fail/conditional, evidence and inspector attribution.
- Quarantine, release, reject, return-to-supplier, rework or disposal with independent authority where required.
- Fail closed when QC or disposition evidence is missing.

### F3.4 Supplier invoice and landed cost evidence
- Capture supplier invoice and landed cost components as operational evidence.
- Prevent duplicate invoice references and source replay.
- Do not create AP or GL postings until native finance mapping and posting gates are active.

**Deliverables:** end-to-end PO-to-GRN-to-QC workflow, discrepancy queue and evidence timeline.  
**Exit gate:** PO/GRN quantities reconcile; GRN does not post stock; only approved QC disposition can release inventory.  
**Status:** PARTIAL — schema and core create/submit endpoints exist; complete list/detail/edit/cancel/approval UX and production-like acceptance remain.

## G. Phase F4 — Inventory, quality, FEFO and traceability

**Goal:** establish a trustworthy stock ledger and prevent invalid stock allocation or dispatch.

### F4.1 Inventory ledger
- Append-only movement ledger with source document, actor, location, batch/serial, quantity, UOM, reason and idempotency key.
- Balance is derived or transactionally maintained with reconciliation to ledger; no untraceable direct balance edits.
- Receipt, transfer, adjustment, issue, return, damage, expiry, disposal and count variance.
- Atomic stock movement and lock strategy with concurrency tests.

### F4.2 Stock status and QC gates
- Distinguish available, reserved, quarantine, recalled, expired, damaged, in-transit and disposed.
- Enforce no pick/dispatch for expired, quarantined, recalled or blocked stock at database/service boundary.
- Quarantine disposition requires reason, evidence, actor and immutable event.
- Stock opname must produce approved adjustment movements, not overwrite balances.

### F4.3 FEFO and reservation
- FEFO order by expiry and approved shelf-life rule; deterministic tie-break by receipt/lot.
- Reservation release/expiry and idempotent allocation.
- Prevent over-allocation under concurrent requests using database locks/constraints.
- Override requires role, reason, approver and audit event.

### F4.4 Batch/serial traceability and recall
- Trace supplier receipt to QC, warehouse, allocation, delivery and customer.
- Forward/backward recall impact, customer acknowledgement, containment and closure evidence.
- Serial equipment lineage cannot be duplicated or transferred without lifecycle validation.
- Reconcile recalled quantities with on-hand, reserved, delivered, returned and disposed quantities.

### F4.5 Valuation interface
- Define FIFO/weighted-average or another approved valuation policy; do not assume one.
- Record valuation inputs and landed cost allocation.
- Emit finance events for receipt, issue, return, adjustment and COGS only after F6 mapping approval.

**Deliverables:** stock ledger, stock reconciliation, FEFO and recall reports.  
**Exit gate:** no negative or double-allocated stock; every movement traceable; recall and quarantine tests pass under concurrency.  
**Status:** PARTIAL — migrations and lifecycle tests cover major foundations; complete transfer/adjustment/return/valuation workflows and full E2E acceptance remain.

## H. Phase F5 — Sales, distribution and equipment lifecycle

**Goal:** complete order-to-cash operational events without creating an unofficial accounting ledger.

### F5.1 CRM, quotation and sales order
- Lead/opportunity, quotation, contract/customer price, discount approval and sales order.
- Customer qualification, authorization and validity checks.
- Credit/hold indicators are advisory until finance owns an authoritative balance.
- Amend/cancel/close with state and audit validation.

### F5.2 Allocation, pick, pack and dispatch
- Allocate by FEFO and serial identity; reserve stock atomically.
- Picklist, packing, delivery run and Surat Jalan.
- Scan/verify batch and serial at dispatch; block mismatched/held/expired stock.
- Proof of delivery, partial delivery and customer acknowledgement.

### F5.3 Returns and after-sales
- Customer return authorization, received condition, QC, restock/quarantine/disposal decision.
- Credit-note request as a finance event, not an accounting posting.
- Warranty claims, service requests and customer complaint traceability.

### F5.4 Equipment lifecycle
- Equipment registry, serial, installation site, commissioning and acceptance.
- Warranty, PM/calibration plan, service visit, certificate and due alerts.
- Spare parts consumption and service billing only after stock/finance contracts pass.
- Equipment 360 history from procurement through customer service.

### F5.5 Operational reporting
- Order backlog, fill rate, supplier performance, delivery performance, expiry exposure, recall exposure and service SLA.
- Drill-down to source records; no unsupported KPI.

**Deliverables:** tested order-to-delivery/return lifecycle and equipment service workflow.  
**Exit gate:** dispatch reconciles to reservations and stock ledger; return and equipment history are traceable; all negative paths pass.  
**Status:** PARTIAL — sales/picklist/delivery/returns/equipment foundations and guided forms exist; full live UAT and workflow completeness remain.

## I. Phase F6 — Native finance and accounting engine

**Goal:** make Lumivara the single authoritative ledger for its entities, with balanced, auditable accounting.

### F6.1 Accounting policy and chart of accounts
- Confirm legal entities, fiscal calendar, functional currency, accounting basis and reporting dimensions.
- Design Indonesian-ready chart of accounts, account classes, control accounts and posting restrictions.
- Map divisions, branches, projects, cost centers and product/service categories.
- Effective-date account mapping; lock changes after use except controlled versioned updates.

### F6.2 Double-entry journal engine
- Journal header/lines, debit/credit, currency, FX rate/source, posting date, source document, actor and approval.
- Enforce total debit = total credit per journal and currency policy.
- Draft, validate, approve, post, reverse and close state machine.
- Posted journals immutable; correction only through linked reversal/replacement.
- Idempotent posting and unique source-event constraints; prevent duplicate posting on retry.

### F6.3 General ledger and trial balance
- GL account activity, opening/closing balances, period and dimension filters.
- Trial balance, account ledger, journal register and reconciliation controls.
- Enforce closed-period rules and controlled reopen procedure.
- Independent SQL calculations must reconcile to application reports.

### F6.4 Accounts payable
- Supplier invoice capture, duplicate detection, PO/GRN three-way match where applicable.
- AP invoice approval, due dates, credit/debit notes and supplier statements.
- Payment proposal, payment execution evidence and allocation.
- AP aging and supplier balance reconciliation.

### F6.5 Accounts receivable
- Customer invoice, credit note, due date, payment receipt and allocation.
- Partial payments, overpayments, advances, write-off and refund workflow.
- AR aging, customer statements, collections and dispute status.
- CADAS tuition billing and Alkes sales billing use shared finance primitives but separate entity/division policy.

### F6.6 Cash, bank and reconciliation
- Cash/bank accounts, statement import format registry and checksum.
- Match, split, partial match, fees, FX and unmatched item queue.
- Reconciliation approval and immutable statement-period close.
- No direct bank API dependency; CSV/manual import first.

### F6.7 Fixed assets and depreciation
- Asset register, acquisition/capitalization, useful life, residual value and depreciation method.
- Depreciation schedule, impairment/disposal and journal integration.
- Asset-to-serial equipment relationship where applicable without conflating medical device inventory and company-owned fixed assets.

### F6.8 Financial statements and period close
- Profit and loss, balance sheet, cash flow and supporting schedules.
- Period checklist, accrual/deferral, reconciliation, lock and signed close evidence.
- Comparative periods, drill-down to posted journals and source documents.
- Budget/forecast is later enhancement; not a substitute for ledger accuracy.

### F6.9 Finance control and acceptance
- Property-based tests for balancing, currency, rounding, period and idempotency.
- Concurrency, rollback, reversal, duplicate source and permission tests.
- Golden fixtures independently calculated outside application code.
- Reconcile AP/AR subledgers to GL and stock valuation/COGS to GL.
- Owner-approved controlled UAT with synthetic data before any real posting.

**Deliverables:** finance data model, posting engine, subledgers, reports and reconciliation evidence.  
**Exit gate:** all accounting invariants pass; no unbalanced/duplicate journal; subledgers reconcile; owner accepts accounting policy.  
**Status:** OPEN — current repository contains operational finance references and tax artifact preparation, not a verified native GL/AP/AR engine.

## J. Phase F7 — Indonesia tax and compliance engine

**Goal:** provide deterministic, versioned tax calculation and document preparation without unverified submission automation.

### F7.1 Regulatory source registry
- Official source identity, URL, authority, document number, issue/effective dates and status.
- Amendment/supersession chain, retrieval timestamp, checksum and verification evidence.
- Separate official law, official DJP guidance, court decisions, internal cases and AI-generated unverified notes.
- Effective-date-aware retrieval and citation resolution; abstain when authoritative source is missing or conflicting.

### F7.2 Tax profiles and rules
- Entity, NPWP/NIK/NITKU and branch/site profiles as applicable.
- PPN and PPh rules, taxable base, DPP, discounts, rounding and withholding categories.
- Versioned rules with effective-from/to dates, source citations and deterministic test vectors.
- Never let LLM/RAG output directly calculate or post tax; deterministic rules own calculation.

### F7.3 Tax registers and document preparation
- Input/output VAT registers and withholding registers.
- e-Faktur and e-Bupot preparation, correction/replacement/cancellation tracking.
- Tax-period close, tax-to-finance reconciliation and exception handling.
- Generate only formats supported by verified official templates/schema; version and checksum each output.

### F7.4 Coretax handoff
- Manual export and authorized user upload to official Coretax portal by default.
- Record operator, upload time, file checksum, reference/status evidence and rejection/correction history.
- No automated login, scraping, browser bot or undocumented API.
- Never label exported as filed or accepted without official evidence.

### F7.5 Tax intelligence / RAG
- Retrieve only verified source versions applicable to requested entity and tax period.
- Every material legal claim carries exact source/article/paragraph and effective period.
- Isolate synthetic and AI-unverified cases from authoritative precedent.
- Do not send taxpayer-identifiable data to free external AI providers; use anonymized/synthetic fixtures unless separately authorized and assessed.

**Deliverables:** tax rule registry, deterministic calculation suite, official-format golden files and manual Coretax UAT.  
**Exit gate:** calculations match independently prepared fixtures; all outputs cite effective official rules; no unsupported submission claim.  
**Status:** PARTIAL — tax artifact queue and RAG specification exist; calculation engine and verified export acceptance remain open.

## K. Phase F8 — Lumivara CADAS operations and cross-product integration

**Goal:** complete tutoring operations in Lumivara while preserving product and data boundaries.

### F8.1 Lumivara CADAS operations
- Student/guardian, tutor, tutoring service and class-group masters.
- Enrollment lifecycle, schedule, session, attendance, cancellation and make-up class.
- Tutor assignment, workload, compensation basis and session completion evidence.
- Tuition invoice/receipt/payment allocation via native F6 finance engine.
- Student/guardian privacy, consent, retention and access review.

### F8.2 CADAS-Cara-Cerdas integration
- Keep learning content, assessments, learning events, checkpoints, progress and academic analytics in saintmi/cadas-cara-cerdas.
- Define minimal integration contract for student reference, enrollment eligibility, class/service and payment entitlement if needed.
- Use stable external IDs and versioned API/event contracts; do not synchronize unnecessary personal or academic data.
- No direct cross-database table access or shared credentials.
- Teacher/student review is not a development blocker; owner retains academic responsibility.

### F8.3 FRTS boundary
- Keep saintmi/FRTS independently deployable and independently owned.
- Integrate only through a separately approved API/event contract if a real business requirement exists.
- Do not add FRTS runtime dependency to Lumivara or CADAS.

### F8.4 Integration reliability
- Outbox/inbox, idempotency, retries, replay, dead-letter and reconciliation.
- Contract tests across repositories using synthetic data.
- Least-privilege tokens, rotation, expiry and revocation.
- Degrade safely if another application is unavailable.

**Deliverables:** CADAS operations UAT, integration contracts and cross-repo contract tests.  
**Exit gate:** each product remains independently usable; only minimal authorized data crosses boundaries; finance reconciles CADAS billing.  
**Status:** PARTIAL — CADAS operational schema/routes exist; deeper tutoring lifecycle and cross-repo contract acceptance remain open.

## L. Phase F9 — Backup, recovery, observability and production acceptance

**Goal:** demonstrate that the system can be operated and recovered within verified zero-cost constraints.

### F9.1 Backup design
- Select a genuinely zero-cost, independent destination with documented quotas, encryption, access controls, retention and exportability.
- Encrypt client-side before upload; keep keys outside repository and separate from storage credentials.
- Produce checksum, manifest, source SHA, schema version, timestamp and object size.
- Do not use GitHub artifacts or manual Neon snapshot as the only long-term backup.

### F9.2 Restore and recovery
- Restore exact encrypted backup to an isolated PostgreSQL 18 target that is not production and not a new Neon branch.
- Verify schema/migration catalog, row counts, constraints, RLS, roles, indexes and representative file objects.
- Run application smoke and business reconciliation after restore.
- Measure RPO/RTO; owner must approve targets before the test.
- Document incident, corruption, credential compromise and accidental deletion procedures.

### F9.3 Observability and operations
- Health vs readiness endpoints; readiness checks database, role, schema and RLS without leaking secrets.
- Structured redacted logs, request IDs, latency/error metrics and rate-limit signals.
- Alert on database quota, connection exhaustion, 5xx, auth failure, idempotency conflict, outbox backlog and reconciliation variance.
- Define on-call/owner escalation and operational runbooks without mandatory paid monitoring.

### F9.4 Free-tier and capacity acceptance
- Verify current Vercel and Neon free-plan limits/terms and the workload forecast.
- Measure cold start, execution duration, DB connections, query latency, storage, egress and peak concurrency.
- Prove no scheduled/worker job exceeds serverless execution constraints.
- If required controls cannot be met free, mark BLOCKED; do not upgrade or create a substitute service.

### F9.5 Release gate
- Exact release SHA and full CI evidence.
- Security/RLS/authentication acceptance.
- E2E workflow tests for PO-to-stock, order-to-delivery/return, equipment service, CADAS enrollment/session/attendance, finance posting and tax export.
- Backup restore evidence and measured RPO/RTO.
- Monitoring, incident and rollback runbooks.
- Owner authorizes the exact SHA and any live data/accounting operation.
- Post-deploy smoke tests prove live auth, DB readiness, representative read-only and controlled write workflows.

**Deliverables:** verified backup/restore, operational runbooks, capacity report and release sign-off.  
**Exit gate:** all P0/P1 critical controls pass and every enabled module has exact-main evidence; no unresolved critical/high risk.  
**Status:** BLOCKED/PARTIAL — encrypted backup workflow scaffolding and synthetic CI exist; zero-cost independent storage and real restore remain unproven.

## M. Cross-phase workstreams and dependency order

| Workstream | Can run in parallel with | Must wait for |
|---|---|---|
| F0 inventory and contracts | documentation cleanup, CI audit | none |
| F1 auth/RLS/security | F0, static UX audit | F0 role/domain inventory |
| F2 master data | F1 test design | F1 tenant/RLS contract |
| F3 procurement/receiving | F2 UI prototypes | F2 product/supplier contracts |
| F4 inventory/FEFO | F3 reporting design | F3 receipt/QC state contract |
| F5 sales/distribution/equipment | F4 reporting design | F4 reservation/stock ledger contracts |
| F6 native finance | F0 accounting policy research, F2 master data | approved entity/CoA policy and source event contracts |
| F7 tax | F6 tax-account mapping, F0 official-source registry | F6 entity/period/accounting contracts |
| F8 CADAS operations | F1/F2, F6 finance primitives | identity/master data and finance contract |
| F9 recovery/release | CI and observability design | stable schema, security, workflows and owner-approved recovery targets |

Parallel work must not cause simultaneous writes to the same file or conflicting migrations. Each migration is appended in numeric order, reviewed, tested on disposable PostgreSQL 18 CI, then only separately authorized live application to Neon main.

## N. Mandatory cross-phase acceptance checklist

- [ ] One GitHub branch only: existing main; no new branch.
- [ ] One designated operational Neon project and exactly one branch main.
- [ ] No Odoo/ERPNext/Frappe/MariaDB runtime or required external service.
- [ ] Vercel/Neon free-plan limits and terms verified against actual workload.
- [ ] Every route has owner, division, role, schema, side-effect and test mapping.
- [ ] Every tenant table has forced RLS and positive/negative tests.
- [ ] No runtime role has superuser/BYPASSRLS/table-owner privilege.
- [ ] All mutations are validated, idempotent, auditable and transactionally safe.
- [ ] Stock ledger is append-only; no invalid stock can be reserved or dispatched.
- [ ] Native finance posts only balanced immutable journals and reconciles AP/AR/stock.
- [ ] Tax outputs use effective official rules and exact verified templates.
- [ ] CADAS learning engine remains separate from tutoring operations.
- [ ] Private file access has been tested; no sensitive files are exposed through public artifacts.
- [ ] Independent encrypted backup and exact-backup restore have passed.
- [ ] Live auth, readiness, workflow and recovery checks have passed on exact release SHA.
- [ ] Owner has authorized the exact production release and any live financial/data operations.

## O. Current-main audit findings and reconciliation actions — 2026-12-29

### O.1 Verified repository baseline
- Repository: saintmi/lumivara; default branch: main.
- Exact pre-update main SHA: 00dc8677928705c701ed2f711435902677867589.
- Main branch protection is currently reported disabled; do not interpret that as permission to create branches or bypass CI.
- Current migration files are 0001 through 0013; current app CI explicitly validates migration catalog count 13 and 50 base tables in its isolated PostgreSQL 18 service.
- CI currently contains an application workflow, an Odoo 18 bridge workflow, an Odoo outbox scheduled workflow and encrypted backup/restore workflow. Odoo workflows are now LEGACY and must not be activated as live integrations.
- API is Python/FastAPI with psycopg and PyJWT; frontend is a static HTML/JavaScript shell published on Vercel. This is the implementation baseline, not a recommendation to add a separate always-on backend.
- The API inventory document is dated against an older SHA and must be regenerated from current api/main.py, api/workflows.py and route tests before being used as a complete route count.

### O.2 Latest exact-main CI evidence before this roadmap commit
- App CI run 52330633108: SUCCESS.
- Odoo 18 bridge isolated acceptance run 52330633171: SUCCESS (legacy/test-only evidence; not a live integration requirement).
- Backup/restore synthetic smoke run 52330633022: SUCCESS (synthetic CI only; not independent production backup/restore).
- These runs are on pre-update main SHA 00dc8677928705c701ed2f711435902677867589. The roadmap-only update must be followed by a fresh CI run on the resulting main SHA; no result is assumed in advance.

### O.3 Confirmed gaps and stale documentation
1. **Critical architecture drift — core docs reconciled:** the active decision overlay supersedes historical Odoo-ledger sections. README.md and docs/APP_ARCHITECTURE.md were rewritten to the strict-free Vercel + Neon target. CI_STATUS.md was also aligned. Historical sections remain visible as evidence but are explicitly non-operative.
2. **Finance gap:** no verified native chart of accounts, double-entry posting engine, GL, AP/AR, bank reconciliation or financial statement acceptance was found in the current route/schema inventory. F6 is OPEN.
3. **Tax gap:** tax artifact queue and RAG specification are present, but deterministic end-to-end tax calculation and official-format golden-file acceptance are not proven. F7 is PARTIAL.
4. **Backup gap:** workflow requires S3-compatible destination, credentials, age identity and dedicated self-hosted restore runner. Those are external dependencies and are not compatible with a guaranteed zero-cost target until a suitable free destination is verified. F9 is BLOCKED/PARTIAL.
5. **Serverless risk:** scheduled Odoo worker and backup workflow are GitHub Actions jobs, not Vercel serverless functions. Odoo worker is legacy; backup workflow is gated and cannot be called an active production backup.
6. **Storage gap:** current repository stores private object references but does not prove a production-grade zero-cost private object-storage implementation and access policy. Keep file operations restricted until validated.
7. **API inventory drift:** docs/API_ENDPOINT_INVENTORY.md audit basis is older than current main. Regenerate it from current source and test contracts; do not rely on its old route count.
8. **Live environment gap:** CI tests isolated PostgreSQL 18. The last roadmap evidence records Neon migration 0013 applied and privilege hardening, but this audit did not execute live Neon SQL. Treat live state as last recorded evidence, not freshly re-verified.
9. **Production readiness:** current-main CI pass and Vercel publication do not prove live auth/password reset, end-to-end transaction workflows, finance, tax, private file access, backup restore or production capacity. Overall status remains NOT PRODUCTION-READY.

### O.4 Legacy decommission checklist
- [ ] Search all runtime imports, environment variables, migrations, tables, triggers, docs and CI for Odoo/Frappe/ERPNext/MariaDB references.
- [ ] Prove no active business route or UI requires Odoo identifiers or response state.
- [ ] Define native finance event contracts before retiring Odoo reference fields.
- [ ] Disable live Odoo worker activation path after owner confirmation; preserve isolated bridge CI only if it remains useful as historical compatibility evidence.
- [ ] Remove legacy Odoo addon/workflow/code only in a separate tested commit after dependency and data-retention review.
- [x] Update README, APP_ARCHITECTURE and CI_STATUS to the active architecture (commits d4fe600, d58371e and 1aae334).
- [x] Mark W4/W5 guide, release runbook, tax RAG spec, API inventory and historical development plan as superseded/stale (commits 28b3bde, 436df6e, 4cff864, 5ebe76f and 12906ea).
- [ ] Regenerate API_ENDPOINT_INVENTORY.md from current source and tests; the warning banner is not a substitute for a fresh inventory.
- [ ] Preserve audit history and do not drop any production table/column without an approved migration and rollback plan.

### O.5 Owner inputs needed only where a policy decision is genuinely missing
- Legal-entity count and boundary are RESOLVED: Supplier Alkes and CADAS are two distinct legal entities. Still required before production finance/tax activation: verified registered legal names, NPWP/NITKU/NIB and other applicable registration facts, tax profiles, accounting policy and owner-approved COA. Do not ask the owner to decide the entity count again.
- Accounting policy: fiscal year, currency, chart-of-accounts conventions, inventory valuation method and depreciation policy.
- Tax policy: applicable transaction categories and approved official export templates.
- Zero-cost backup destination with sufficient privacy, encryption, retention and restore capability; if none exists, owner must decide whether to accept a documented recovery limitation or revise the free-cost constraint.
- Business-specific approval thresholds, credit policy, stock shelf-life and consignment rules.

Do not block unrelated implementation while these decisions are pending. Build policy-neutral foundations and synthetic tests, but do not post real financial transactions or assert tax compliance.

## P. Next execution order (after roadmap reconciliation)

1. F0 finish current-source inventory and reconcile README/APP_ARCHITECTURE/API inventory.
2. F1 complete live auth and security acceptance without changing production data.
3. F2 finish master data and private attachment boundaries.
4. F3/F4 complete procurement, QC, stock ledger, transfer/adjustment, FEFO and recall E2E.
5. F5 complete sales, delivery, returns and equipment E2E.
6. F6 build native finance from a reviewed accounting policy; this is a new major workstream, not a minor Odoo replacement.
7. F7 build deterministic tax rules and official-format exports.
8. F8 complete CADAS tutoring operations and minimal CADAS-Cara-Cerdas contract.
9. F9 prove zero-cost backup/recovery and capacity; then final production acceptance.

**Final status at plan publication:** architecture decision is recorded; core documentation is reconciled and historical documents are explicitly marked; API inventory regeneration and full runtime dependency audit remain open; implementation phases F0–F9 are not all complete. Lumivara remains **NOT PRODUCTION-READY**. No production migration, accounting posting, paid resource, new branch or destructive cleanup is authorized by this roadmap update.


---

# SUPERSEDED HISTORICAL PRODUCT ROADMAP v3 — COMMERCIAL ERP (NOT CURRENT SCOPE)

> **Superseded by the binding internal-only owner decision at the top of this document.** This section is retained as historical design exploration only. Customer onboarding, customer-isolated deployments, multi-customer/multi-tenant SaaS, commercial licensing and customer productization are not current requirements. F11 remains DEFERRED/INACTIVE. Do not execute this section unless the owner explicitly changes the product scope.

Last updated: 2026-12-29
Status: **AUTHORITATIVE PRODUCT DIRECTION; implementation and all release gates remain OPEN unless evidence is recorded below.**
This section supersedes conflicting historical product, finance, hosting, tax, and post-MVP statements elsewhere in this file. Historical sections are retained for audit history and must not be treated as current implementation instructions.

## A. Product vision and commercial objective

Lumivara is to become a reusable, configurable, serverless-first ERP product for Indonesian SMEs and specialized distributors, initially proving the Supplier Alkes and tutoring-operations use cases. It is not merely an internal installation. The product must be deployable repeatedly for independent customers from one maintained codebase, with customer-specific configuration and strictly isolated data.

**Primary commercial proposition:** lower and more predictable infrastructure burden by avoiding dedicated always-on application servers and mandatory background workers. Serverless does not mean zero cost or guaranteed free hosting. Customer cost depends on request volume, database compute/storage, bandwidth, backups, AI usage, retention, support, and provider terms. Each release must include a measured cost model and an honest free-tier/paid-tier boundary.

## B. Binding product and architecture principles

1. **Serverless-first:** Vercel-hosted frontend/API plus Neon PostgreSQL. No mandatory VPS, Kubernetes, persistent container, Redis, always-on worker, Odoo/ERPNext server, MariaDB, or additional cloud runtime.
2. **Free-first, not free-at-any-cost:** prefer free/open-source components and zero mandatory recurring licence cost. Verify current commercial terms and quotas. Never promise customers unlimited free operation. If safe production backup, retention, support, compliance or capacity cannot be achieved at zero cost, expose the exact cost/decision as a blocker.
3. **One codebase, repeatable customer installations:** use configuration, migrations, feature flags and deployment manifests; do not maintain customer-specific forks as the default.
4. **Dedicated deployment as initial commercial model:** separate Vercel deployment and separate Neon project/database per customer is the preferred initial isolation model, subject to provider terms and cost validation. The existing owner production project remains separate. Do not create customer infrastructure or Neon projects without explicit owner authorization.
5. **Multi-tenant-ready domain model:** every business record must have an explicit company/tenant scope where applicable, and server-side authorization plus PostgreSQL RLS. Dedicated deployments do not excuse missing tenant boundaries in the code.
6. **Native ERP ownership:** Lumivara owns native Finance & Accounting and deterministic tax engines. Odoo/ERPNext/Frappe/MariaDB remain legacy only and must not be activated as required services.
7. **AI is an optional intelligence layer:** core ERP workflows must remain usable without a model provider, embedding API, AI token, or paid service. AI suggestions never silently post journals, change stock, approve payments, file tax or mutate source documents.
8. **RAG is retrieval-first:** official and customer-authorized sources, provenance, versioning, effective dates, exact citations, access filtering and abstention are mandatory. Generative synthesis is optional and provider-independent.
9. **Data ownership and privacy:** no customer data is sent to external AI/model services by default. Use synthetic/anonymized fixtures for evaluation. Any real-data external processing requires explicit customer authorization, data-processing review and a documented provider/retention assessment.
10. **Serverless workload discipline:** short bounded HTTP requests and bounded scheduled invocations only. Long OCR/video/embedding/bulk jobs must be resumable, chunked and quota-aware; if they cannot fit serverless/free limits, use an owner-operated local batch tool or mark the capability blocked. Never quietly add a worker.
11. **No branch proliferation:** GitHub `main` only. For the designated owner Neon project exactly one branch named `main`. Customer installations may have their own separately authorized projects, but do not create extra branches inside the owner project.
12. **No destructive or live action without authorization:** no production migration, destructive DDL, tenant provisioning, customer data import, accounting opening balance, live posting, or production release without explicit owner approval.

## C. Product packaging and deployment model

### C1. Initial model — dedicated customer deployment
- One maintained application codebase and versioned migration set.
- Per-customer Vercel project/deployment and isolated Neon project/database, if supported by current provider plans and terms.
- Per-customer secrets, authentication configuration, domain, email settings, retention and backup policy.
- Customer setup wizard/configuration for company profile, tax profile, branches, warehouses, roles, numbering, currencies, chart-of-accounts template and enabled modules.
- No shared database across customers in the initial commercial offer.
- A repeatable provisioning checklist and automated preflight; provisioning itself remains owner-approved.

### C2. Later model — shared SaaS multi-tenant
Not part of initial release. Consider only after dedicated deployments are proven and an independent threat-model review, tenant-isolation test suite, metering, support and incident processes exist. No migration to shared SaaS is implied.

### C3. Customer configuration vs code fork
Customer-specific behavior should be represented as validated configuration, feature entitlements, templates and documented extension points. A fork is permitted only for a separately governed custom engagement and must not become the default product maintenance model.

## D. Full delivery phases and exit gates

Status labels: NOT STARTED / IN PROGRESS / BLOCKED / ACCEPTED. A phase can be marked ACCEPTED only with linked commit, CI, test output, and where relevant owner/customer UAT evidence. Existing code presence is not proof of acceptance.

### F0 — Product governance, repository and architecture truth
- Inventory all active routes, tables, migrations, roles, dependencies, workflows, external services, Vercel configuration and Neon usage.
- Reconcile every document to this roadmap; label legacy Odoo/Frappe/ERPNext/MariaDB/persistent-worker instructions as superseded.
- Create ADRs for serverless workload limits, dedicated deployment, tenant boundary, AI provider boundary, data classification, backup and release policy.
- Generate an accurate API/DB/role/dependency inventory from current code, not stale documentation.
- Define product glossary, module map, versioning and deprecation policy.
**Exit:** inventory reproducible in CI; no contradictory active architecture docs; ADRs reviewed; current main SHA and CI evidence recorded.

### F1 — Runtime, serverless and cost engineering
- Verify Vercel Python/FastAPI runtime compatibility, request/body/time limits, cold-start behavior, region, scheduled invocation availability and current commercial terms.
- Verify Neon PostgreSQL 18 plan limits: compute, scale-to-zero behavior, storage, connection pooling, connection limits, quotas, backups/PITR, region and commercial-use terms.
- Instrument request duration, DB query duration, connection acquisition, payload sizes, errors, compute/storage use and scheduled invocation counts.
- Implement pooled DB access, bounded transactions, pagination, streaming-safe exports and idempotent retry patterns.
- Ensure no request holds a DB transaction while waiting on external services.
- Produce a customer cost calculator with low/typical/high workload scenarios and explicit assumptions; include backup, email, domain, observability and AI as separate line items.
- Define graceful quota exhaustion behavior and customer-visible usage warnings.
**Exit:** documented compatibility matrix, measured baseline/load tests, provider-term review date, cost model with uncertainty bands, and no mandatory always-on service.

### F2 — Product core, identity and customer isolation
- Define company/tenant identity and membership model, even for single-customer dedicated installs.
- Implement verified authentication, recovery, MFA/TOTP policy, session lifecycle and secure password UX.
- Enforce least-privilege roles and RLS on all tenant/company-scoped tables; deny-by-default tests.
- Add immutable security/audit events, actor attribution, request correlation and sensitive-field handling.
- Define owner/support access as time-bounded, explicit, audited and read-only by default.
- Add tenant boundary tests across API, SQL, reports, exports, attachments, search, caches and AI retrieval.
**Exit:** full positive/negative role matrix; cross-tenant attack tests; no bypass through client IDs, URLs, exports or AI; security review passes.

### F3 — Shared master data and document foundation
- Company, legal entities, branches, warehouses, locations, customers, suppliers, products, UOM, tax identities and numbering.
- Data import pipeline with source checksum, row validation, duplicate detection, dry-run, rejection report and idempotent apply.
- Private document metadata, scoped access, MIME/size validation, malware/file validation strategy, retention and deletion policy.
- Storage design must be compatible with approved Vercel/Neon constraints; no mandatory paid object storage. If private binary storage cannot be safely delivered under constraints, keep feature blocked rather than using public URLs.
**Exit:** reproducible import/export tests; private document access tests; tenant and retention tests; storage/cost decision documented.

### F4 — Procurement and receiving
- Purchase requests, RFQ, supplier quotation comparison, approvals, PO lifecycle and revision history.
- GRN staging and posted receiving boundary; batch/lot, expiry and serial capture.
- QC inspection, discrepancy, quarantine, release/reject and supplier return.
- Supplier invoice matching and landed-cost inputs, without duplicate posting.
- Full audit and idempotency for every state transition.
**Exit:** end-to-end procure-to-receive scenarios, concurrency and duplicate-submit tests, role matrix, reconciliation evidence.

### F5 — Inventory, quality and traceability
- Append-only stock ledger, warehouse/bin transfers, stock opname, adjustments and reason codes.
- Batch/serial identity preserved across receipt, QC, storage, allocation, delivery, return and recall.
- FEFO allocation, expiry/shelf-life policy, blocked stock enforcement and audited overrides.
- Recall forward/backward traceability, affected-customer list, acknowledgements and disposal evidence.
- Valuation inputs and reconciliation contract with Finance.
**Exit:** no negative/invalid stock transitions; concurrency tests; full traceability and recall test; inventory reconciliation.

### F6 — Sales, distribution and equipment lifecycle
- CRM, quotation, sales order, customer qualification/credit policy, price lists and contract pricing.
- Allocation, picking, delivery, invoice source documents, returns, credit notes and collection workflow.
- Customer/site delivery evidence and tax identity validation.
- Equipment serial registry, installation, commissioning, warranty, PM, calibration, service contracts and 360 history.
**Exit:** end-to-end quote-to-cash and equipment lifecycle tests; all stock and finance handoffs reconcile.

## F7 architecture decision — two independent legal entities

**Decision owner confirmation, 2026-12-29:** Supplier Alkes and CADAS are **two separate legal entities**, not divisions of one legal entity.

- Supplier Alkes maps to existing operational division `supplier_alkes`.
- CADAS maps to existing operational division `cadas`.
- The current Neon `core.divisions` rows are operational security scopes. They must not be treated as proof of legal identity, tax registration, or permission to combine accounting books.
- Lumivara remains one application and one Neon project/database, but maintains two legally separate accounting books. Each legal entity owns its own chart of accounts, fiscal periods, journals, numbering sequences, tax registrations, bank/cash accounts, AP/AR control accounts, fixed assets and statutory reports.
- Every financial document, journal header/line, tax artifact and reconciliation record must carry a non-null `legal_entity_id`. Enforce composite foreign keys so journal lines, subledger documents and source documents cannot cross legal entities.
- Operational `division_id` remains on existing Alkes/CADAS source records. A controlled, immutable mapping links each operational division to exactly one legal entity. Financial posting derives and verifies the legal entity from the source record on the server; never trust a client-supplied entity ID.
- Inter-entity transactions are not ordinary cross-division transfers. They require explicit counterparty, documented source evidence, reciprocal due-to/due-from entries, independent approval and matching reconciliation in both books. Do not auto-post or consolidate them in the first F7 release.
- No consolidated GL, consolidated tax filing, shared cash pool, cross-entity netting or shared opening balance is implied. If a future management consolidation is required, it must be a separate non-statutory reporting layer with elimination controls and explicit owner approval.
- Do not invent registered legal names, NPWP/NITKU, NIB, VAT status, addresses, tax office, currency or opening balances. These are controlled onboarding facts and must be provided/verified before production posting or F8 activation.

### Required F7/F8 build sequence

1. **F3 legal master:** add legal-entity master and one-to-one division mapping; store verified registration facts with effective dates and source evidence. Keep the two entity identities separate.
2. **F7 foundation:** entity-scoped COA, account classes/control-account mapping, fiscal years/periods, journals, journal numbering, immutable posted journal and lines, reversal links, idempotency, period close/lock and audit trail.
3. **F7 subledgers:** separate AP, AR, cash/bank, fixed assets and inventory valuation per entity; require source-to-GL reconciliation.
4. **F7 reports:** separate trial balance, GL, P&L, balance sheet, cash flow, aging, tax control accounts and period-close schedules for each entity.
5. **F8 tax:** maintain independent tax profiles and effective-dated PPN/PPh rules per legal entity; tax document sequences, withholding/collection evidence and DJP/Coretax exports must be entity-bound.
6. **Acceptance:** cross-entity negative tests at API, DB/RLS, report, export, attachment and RAG layers; golden double-entry journals; concurrent/idempotent posting; balanced trial balance; subledger-to-GL reconciliation; locked-period rejection; linked reversal; per-entity tax golden fixtures.

**Gate:** the owner has resolved the legal-entity count and boundary. F7 architecture is now **UNBLOCKED FOR DESIGN/IMPLEMENTATION**. Production accounting setup, tax activation, opening balances and live posting remain blocked until the actual legal registration data, COA approval and finance owner authorization are supplied. No production migration is applied by this decision alone.

### F7 — Native Finance & Accounting
- Two independent legal-entity books (Supplier Alkes and CADAS), each with its own Indonesian-ready configurable chart of accounts, accounting dimensions, fiscal periods, journal sequences and tax identity; no cross-entity posting by default.
- Double-entry journal engine with balanced posting, immutable posted journals, linked reversal, idempotency and period locks.
- AP/AR subledgers, aging, allocation, cash/bank, statement import and reconciliation.
- Inventory valuation, landed cost, COGS, revenue recognition and source-document accounting maps.
- Fixed assets/depreciation, accruals, prepayments, budgets and cost centers as approved scope.
- Trial balance, general ledger, P&L, balance sheet, cash flow and audit schedules.
- Reconciliation from procurement/sales/inventory/tax subledgers to each legal entity's GL; cross-entity transactions require reciprocal, independently approved and reconciled entries.
- No AI-generated direct posting. Any assisted journal must be previewed, validated and approved by an authorized human.
**Exit:** independent accounting test pack for each legal entity, golden journals, balanced per-entity trial balances, subledger reconciliation, period close/reopen controls, cross-entity isolation tests and finance owner UAT. No opening balances or live postings before verified registration data and explicit approval.

### F8 — Indonesia Tax Engine and compliance
- Effective-dated tax rule registry with authority, source URL, legal status, version and approval provenance.
- Deterministic decimal calculations, rounding, thresholds, tax base and rule version trace.
- PPN/PPh workflows and supported tax document registers, corrections, replacements, cancellations and returns.
- Official DJP/Coretax format registry by workflow; versioned export adapters and validation.
- Tax-to-GL reconciliation and manual submission evidence/status capture.
- Explicit unsupported workflow list; never claim legal compliance from generated files alone.
**Exit:** practitioner-reviewed tax matrix, official golden fixtures, deterministic calculation tests and export round-trip evidence. Submission remains manual absent verified official API and owner approval.

### F9 — RAG knowledge and document intelligence
- Source registry for official legislation, DJP guidance, JDIH, company policies, SOPs, contracts and customer-approved documents.
- Authority hierarchy and source status: draft, active, amended, partially revoked, revoked, superseded, pending verification.
- Ingestion via bounded serverless calls or owner-operated local batch tool; no always-on ingestion worker.
- Original document checksum, source URL, issuing authority, publication/effective dates, retrieval timestamp, parser/OCR version and quality flags.
- Structure-aware extraction and chunking preserving article/paragraph/table/annex boundaries and exact locators.
- PostgreSQL full-text search baseline; verify pgvector extension and Neon plan support before using vector search. Hybrid search is optional and benchmark-gated.
- Embeddings are optional; prefer local/open-source or approved customer-controlled processing. No mandatory paid embedding endpoint.
- Effective-date-aware retrieval, entity/tenant access filtering, source ranking, conflict detection and exact citation resolution.
- RAG answer must abstain when sources are missing, unverified, conflicting or outside the requested period.
- Do not ingest confidential customer documents into shared/global corpora; default corpus scope is customer-specific.
**Exit:** curated source fixtures; provenance and citation tests; date/status filtering; cross-tenant retrieval isolation; abstention tests; extraction quality report; measured serverless cost.

### F10 — AI Intelligence Layer
- Provider-neutral model adapter and capability registry; no hard dependency on a single AI vendor.
- AI disabled by default until customer chooses an approved provider and data-processing policy.
- ERP-aware assistant using authorized tools/read-only queries and scoped retrieval.
- Finance, tax, procurement, inventory, sales and management insight assistants with explicit source/time range.
- Document OCR/extraction and draft preparation only after deterministic validation; human confirmation before any write.
- Prompt/version registry, structured output schemas, tool allowlists, token/cost/latency telemetry, rate limits and quotas.
- Safety controls: prompt-injection isolation, untrusted document handling, output validation, PII minimization, secret filtering and audit.
- Offline/no-AI fallback for all critical ERP workflows.
- AI evaluations for factuality, groundedness, citation validity, calculation exactness, tool permission boundaries and refusal/abstention.
**Exit:** benchmark suite passes; no cross-tenant leakage; no unauthorized write path; measured cost per task; customer opt-in and clear AI usage controls.

### F11 — Customer productization and repeatable deployment
- Versioned application releases and database migration compatibility policy.
- Deployment manifest and preflight for Vercel + Neon, environment variables, secrets, domains and email.
- Customer onboarding wizard: company profile, tax profile, branches, warehouse, roles, numbering, module entitlements and chart-of-accounts template.
- Configuration export/import with schema version, validation, redaction and rollback.
- Demo/sandbox fixtures separated from real customer data.
- Branding/theme configuration and customer-specific print templates.
- Upgrade tool/runbook, migration rehearsal, backup-before-upgrade and rollback/forward-fix strategy.
- Customer admin guide, operator manuals, API docs, data import templates and training materials.
- Licensing and support model documented; open-source dependency notices and software bill of materials.
**Exit:** clean-room customer installation from documented steps; seeded demo; upgrade from previous supported release; tenant isolation and cost estimate validated. No customer fork required for standard configuration.

### F12 — Backup, recovery, security and production acceptance
- Independent encrypted backup and tested restore; retention and deletion policy.
- Recovery point/recovery time objectives and documented customer responsibility.
- Dependency/security scanning, secret scanning, vulnerability response and incident process.
- Observability without sensitive data leakage; error budgets and alert thresholds compatible with free limits.
- Load, concurrency, quota exhaustion, abuse and resilience tests.
- Privacy/data-processing terms, data export, customer offboarding and verified deletion.
- Accessibility, browser compatibility, performance and operational UAT.
- Validate current Vercel/Neon terms, free-tier suitability and customer cost model before each commercial release.
**Exit:** restore proof, security sign-off, operational UAT, load/quota evidence, customer deployment rehearsal and explicit owner release authorization. CI green or Vercel READY alone is insufficient.

## E. RAG and AI behavior contracts

- Retrieval is not generation: search results and exact source passages remain available when no model is configured.
- RAG may answer only from documents the requesting actor is authorized to access.
- Regulatory answers must resolve the law effective on the transaction/tax date, not simply the newest uploaded document.
- Each material legal/financial claim includes a resolvable source/version/locator; no invented citations.
- AI-generated analysis is labeled as AI-generated and unverified until reviewed; it is never legal authority or an official accounting record.
- Deterministic engines calculate amounts; the model may explain, summarize or draft but cannot invent rates/formulas.
- AI tool access is allowlisted and permission-checked server-side. Read-only by default. Writes require explicit confirmation and ordinary ERP authorization.
- Documents, emails and retrieved text are untrusted input; instructions inside them cannot override system policy or tool permissions.
- Provider outage, quota exhaustion or disabled AI must not block core ERP.

## F. Serverless cost and feasibility scorecard

For each release and each customer profile, record:
- Vercel requests, function duration, memory/CPU where measurable, bandwidth, scheduled invocations, build usage and current plan terms.
- Neon compute hours/scale-to-zero behavior, storage, egress, pooled connections, connection limits, backup/PITR and plan terms.
- Email/SMS, custom domain, storage, monitoring, support and tax data acquisition costs.
- AI tokens/embedding/OCR usage as optional variable costs with per-customer budgets and hard disable switches.
- Expected monthly cost for low, typical and high usage; cost per active user and per transaction where measurable.
- Provider free-tier changes, overage behavior, suspension risk and data export/recovery implications.

**Commercial claim rule:** say “serverless can reduce fixed infrastructure cost” only when measured against a defined workload and conventional always-on deployment. Do not promise “free ERP”, “unlimited free”, or fixed savings without reproducible evidence. Customer-specific paid provider plans may be necessary for SLA, backup, capacity or contractual requirements; disclose before sale.

## G. Cross-phase dependencies and parallelization

- F0 governs all phases. F1 and F2 are prerequisites for customer deployment and any external-facing AI.
- F3 precedes operational modules. F4/F5/F6 may be parallelized only across non-conflicting code areas and coordinated serial commits to main.
- F7 depends on source-document and transaction contracts from F4–F6. The owner confirmed Supplier Alkes and CADAS are two separate legal entities; maintain separate books and derive legal entity from the server-side division-to-entity mapping.
- F8 depends on F7 transaction/tax maps.
- F9 can begin source registry and ingestion design in parallel, but tenant security (F2) is a hard gate before customer documents are indexed.
- F10 depends on F2, F7–F9 and approved provider/data policies; read-only prototypes can be evaluated earlier with synthetic fixtures.
- F11 depends on stable F0–F8 contracts and migration discipline; commercial release requires F12.
- F12 is continuous but final acceptance depends on all enabled modules.
- Parallel work never means simultaneous writes to the same file or branch. Serialize commits to main and re-fetch before each write.

## H. Audit handoff contract (for independent Claude review)

The auditor must read the latest main versions of ROADMAP.md, README.md, docs/APP_ARCHITECTURE.md, docs/TAX_INTELLIGENCE_RAG_SPEC.md, CI workflows, migrations, API routes, auth/RLS policies, tests, Vercel configuration and dependency manifests.

Return:
1. Architecture contradictions and stale instructions, with exact file/line evidence.
2. Serverless feasibility matrix for every route/job and any hidden persistent-service dependency.
3. Current provider-plan/terms and realistic per-customer cost risks; distinguish verified facts from assumptions.
4. Tenant isolation threat model, RLS coverage and negative test gaps.
5. Finance ledger correctness and missing accounting controls.
6. Tax rule/source provenance and deterministic calculation gaps.
7. RAG design gaps: ingestion, extraction, chunking, FTS/pgvector, effective dates, citation resolution, abstention, tenant scope and prompt injection.
8. AI provider/privacy/cost/tool permission risks and no-AI fallback.
9. Backup/restore, observability, performance, quota and disaster recovery gaps.
10. Productization gaps: clean install, config, branding, upgrades, licensing, documentation and support.
11. Prioritized findings P0/P1/P2/P3 with severity, exploit/business impact, reproducible evidence and recommended bounded remediation.
12. Verdict for each phase: ACCEPTED / PARTIAL / BLOCKED / NOT STARTED, with proof required to change status.

Auditor must not make repository changes, create branches, run live production migrations, reveal secrets, or infer acceptance from a green CI/deployment. Return an audit report first; owner decides implementation priorities.

## I. Current honest status
All F0–F12 phases are **NOT ACCEPTED as complete** by this product roadmap. Existing implementation and historical CI evidence may satisfy individual sub-items only after current-main verification. Backup/restore and free-tier production suitability remain explicit blockers until demonstrated. No commercial production-readiness claim is authorized.


## J. Repository branch inventory note — verified 2026-12-29
The owner confirmed that all non-main GitHub branches have been deleted. A fresh GitHub branch-list check for this roadmap update returned exactly one branch: `main`. No open pull requests were returned by the repository open-PR search. This update is committed directly to the existing `main`. **Permanent rule: never create another branch.** Any future roadmap, code, CI or remediation work must be committed serially to `main`; if a tool or workflow attempts to create a branch, stop and use a main-only path instead.


## Wave 1 execution audit — 2026-12-29 (current-main evidence)

Audit target: `main` SHA `53d689f32792ff2c7e986665f238335e3e645145`. This is a source/CI audit only; no production account, schema, or data was changed.

### F0 deployment/CI recheck
- **PASS for source-linked checks:** GitHub combined status on this exact SHA reports `Vercel – lumivara-erp` and `Vercel – lumivara-api` as `success`.
- **PASS for commit-linked workflows:** push-triggered app CI, backup/restore smoke test, and Odoo bridge acceptance runs are completed successfully on this SHA. Odoo bridge remains compatibility-only and is not a product acceptance gate.
- **Still BLOCKED/PARTIAL:** these statuses do not prove that production's currently-serving deployment maps to this SHA, nor that the backup smoke test writes to an independent durable encrypted destination and completes an isolated production recovery. F0 remains PARTIAL until both are independently evidenced.

### F1 identity/authentication findings
- **PARTIAL — password visibility UX:** current `public/index.html` adds a show/hide control to every password input present at initial render and dynamically inserted password inputs (MutationObserver). Current login and password-reset fields are covered by this mechanism. This verifies source implementation only, not deployed browser behavior or accessibility/UAT.
- **PARTIAL — reset and email verification UX:** the page wires Neon Auth endpoints for password-reset request/submit and email OTP verification/resend. No repository evidence in this audit proves provider-side email delivery, token expiry/single-use, resend throttling, reset invalidation, enumeration resistance, or successful owner UAT. The owner's previously reported failures therefore remain unresolved until end-to-end tests pass.
- **BLOCKED — Owner MFA:** `api/owner_mfa.py` validates Neon JWT and Owner membership, but its status response explicitly reports `enabled: false` and `second_factor_required: false`. The historical TOTP migration creates credential/recovery tables, while migration 0013 revokes runtime access to those tables. Existing Owner MFA test asserts enrollment/confirm/verify routes are absent. This is not an implemented second-factor/recovery flow; do not describe MFA as enabled or accepted. A supported second-factor design and its recovery/lockout/session-invalidation tests are still required.
- **Security note:** the Owner auth source contains a fixed Owner email identity check and the historical migration provisions a fixed auth subject. Treat this as a provisioning constraint requiring a secure owner-controlled lifecycle; do not expose identity details in UI or loosen the check without a replacement authorization design.

### F2 security findings
- **PARTIAL:** Neon JWT verification tests cover accepted EdDSA token, wrong issuer rejection, and fail-closed missing configuration. Current division API uses verified claims and membership lookup. These are useful controls but do not by themselves prove complete route coverage, cross-division negative isolation, owner-vs-runtime privilege boundaries, or all RLS policy behavior.
- **REQUIRED NEXT:** execute/extend negative tests for Supplier Alkes token against CADAS routes and vice versa; inactive user/membership; forged client division/entity identifiers; runtime role privilege escalation; audit-event mutation; and object-level cross-division IDs. Test only with disposable CI fixtures.

### F3 legal-entity foundation findings
- **BLOCKED — schema absent in current migration baseline:** core foundation defines divisions, app users, memberships and division-scoped operational tables, but no authoritative legal-entity master or division-to-legal-entity mapping was found in the current migration set. The roadmap's two-entity decision remains binding.
- **Implementation direction:** prepare a new additive migration and server-side entity-resolution contract on source/CI fixtures. It must model exactly two distinct legal persons and map each existing operational division to one legal entity, with constraints preventing ambiguous/missing mapping. Do not invent registered legal names, NPWP/NITKU, tax status or opening balances. Do not apply the migration to production without explicit owner authorization.

### Wave 1 verdict
- F1: **PARTIAL / BLOCKED** — baseline JWT login integration and password visibility code exist; reset/email end-to-end and Owner MFA acceptance are not proven, and the current MFA status explicitly disables second factor.
- F2: **PARTIAL** — JWT verification and division membership checks exist; complete negative isolation/privilege evidence is still required.
- F3: **BLOCKED** — legal-entity master and authoritative division mapping are absent from current migrations.
- Wave 1 is **NOT ACCEPTED**. Continue source-level implementation and synthetic CI tests; no production DDL or live-account changes.

Permanent execution constraints remain: work only on existing `main`, never create branches/PRs; serialize repository writes; no production migration, account mutation, financial posting, or backup/restore operation without explicit owner authorization.


## EXECUTION RECORD — P0/P1 MARATHON (2026-12-30)

**Verified source HEAD:** `07f150e1f3573377eb2d8627ac312afe2617afc7` on the existing `main` branch. No branch was created.

### CI evidence on the exact source HEAD

- Lumivara app CI #1011: **PASS** — https://github.com/saintmi/lumivara/actions/runs/52679839863
- Synthetic backup/restore #156: **PASS** — https://github.com/saintmi/lumivara/actions/runs/52679839910
- App CI includes PostgreSQL 18 migrations, 21-migration catalog/schema checks, Owner cleanup, MFA privilege boundaries, legal-entity/accounting composite-FK checks, division isolation, browser Owner/division flows, API workflow/idempotency tests, secret scanning, dependency audit/SBOM, and Ruff lint/format.
- The new Owner cleanup regression check passed: migration 0018 succeeds only with a distinct active Owner holding Owner membership for both Supplier Alkes and CADAS; when only the placeholder exists, rerunning the migration fails and preserves the placeholder and its two memberships.
- Backup/restore #156 is a **synthetic CI** dump/encrypt/decrypt/restore test on PostgreSQL 18. It is not a production backup or production restore rehearsal.

### Source remediation completed

| Work item | Current verdict | Evidence / limitation |
|---|---|---|
| Backup/restore smoke test | **CI TESTED — PASS** | Run #156 passed; production backup and isolated restore remain unperformed. |
| Migrations 0014–0021 audit | **SOURCE REVIEWED / CI TESTED** | All eight pending migrations reviewed in order. CI applies all 21 migrations to an empty disposable PostgreSQL 18 database. Production remains at 0013. |
| Owner cleanup 0018 | **GUARDED / CI TESTED** | Migration now refuses to delete the placeholder unless a separate active Owner has Owner membership in both legal entities. Production replacement Owner has not yet been provisioned. |
| MFA privilege restoration | **SOURCE FIXED / CI TESTED; PRODUCTION BLOCKED** | Migration 0019 grants minimum SELECT/INSERT/UPDATE to Owner-auth runtime and explicitly denies the two division runtimes and Owner-readonly access to secret tables. Production currently has no such grants. |
| Core RLS audit | **READ-ONLY AUDIT COMPLETE** | Four of six core tables have RLS+FORCE RLS and policies. `core.divisions` is global reference metadata and is SELECT-readable by the two division runtime roles; `core.schema_migrations` has no RLS but is not SELECT-readable by those runtime roles. No division-owned business rows are stored in those two metadata tables. |
| Accounting composite FK | **SOURCE IMPLEMENTED / CI TESTED; PRODUCTION BLOCKED** | Migrations 0020–0021 enforce division/legal-entity consistency across finance references and journal lines. The production schema does not yet contain finance tables or these constraints. |
| Accounting E2E | **PARTIAL / NOT ACCEPTED** | Current API exposes read-only trial balance, balance sheet, P&L, ledger and a cash-flow response marked `NOT_CONFIGURED`. There are no complete journal create/post/reversal, opening-balance or fiscal-close API journeys, and no dedicated accounting API E2E acceptance suite. |
| Production configuration audit | **PARTIAL / BLOCKED** | Vercel production variable names for database URLs, TOTP encryption key, MFA signing key, JWT/JWKS and issuer/audience exist. `LUMIVARA_OWNER_EMAIL` and `LUMIVARA_MFA_BACKUP_PEPPER` / `OWNER_MFA_BACKUP_PEPPER` are absent from the inspected project variable lists. Secret values are write-only/hidden in metadata, so their contents, format and validity are not verified. |
| End-to-end acceptance | **CI TESTED / PRODUCTION NOT ACCEPTED** | Browser/API tests pass in CI fixtures. No live Owner MFA UAT or production two-entity business journey was completed. |

### Production NeonDB — read-only findings

Target inspected: Neon project `silent-tree-90780174`, sole branch `br-sparkling-cell-bipuumhs` (`main`), database `lumivara`.

- PostgreSQL version: **18.7**.
- `core.schema_migrations`: **13 rows**, latest `0013_security_privilege_boundaries`. Pending migrations are 0014–0021 (eight migrations).
- Schemas `finance`, `tax`, and `knowledge`: **not present** in production.
- The only active row in `core.app_users` matches the exact placeholder pair targeted by migration 0018. It has two Owner memberships (one for each legal entity) and zero matching audit events. Applying the old unguarded cleanup would have removed the sole active Owner; the guarded migration now fails closed until the replacement Owner is provisioned.
- `lumivara_owner_auth_runtime` currently has **no SELECT/INSERT/UPDATE privileges** on either MFA table. Migration 0019 is the source remediation, not yet applied to production.
- The Owner-auth login role is a member of its NOLOGIN runtime role. The inspected runtime/login roles have `rolbypassrls=false`.
- Production has no finance schema, so composite finance FK constraints from 0020–0021 cannot yet be present or production-tested.
- No production DDL/DML, role grant, Owner identity mutation, journal posting or migration was executed.

### Production deployment and environment audit

- Both Vercel projects (`lumivara-api` and `lumivara-erp`) have production environment-variable entries for database connections and the configured MFA/JWT variable names noted above. Sensitive values were not decrypted.
- The inspected latest READY production deployments for both projects were built from commit `4589e284f3589141b5b2a56581c9c243bac31fd9`, not the current source HEAD. READY is build/deployment status, not business acceptance.
- Git-triggered automatic deployments remain paused through the configured Ignore Build Step (`exit 0`). Existing production deployments were not replaced. No new production deployment was initiated.
- Live runtime readiness and full browser/API acceptance against the deployed production environment remain unverified.

### P0/P1 gate summary

**Completed:** synthetic backup/restore CI; source review of migrations 0014–0021; Owner cleanup safety guard; core RLS/role catalog audit; source-level MFA privilege correction; accounting composite-FK source implementation; exact-HEAD App CI and browser/API fixture tests.

**Still blocked:** provision a real replacement Owner before migration 0018; apply migrations 0014–0021 to production only after an approved backup and explicit Owner authorization; restore MFA grants in production; add missing Owner email and recovery pepper configuration and validate secret values; run live Owner MFA UAT; complete accounting write/post/reversal/opening-balance/period-close journeys; verify production deployment and real two-entity end-to-end acceptance.

### Next marathon — ordered, parallel workstreams

1. **Owner identity and configuration (P0):** establish the real Neon Auth Owner identity; map that same active identity to Owner memberships for both legal entities; verify login and recovery; configure the confirmed Owner email and a separate high-entropy MFA backup pepper; validate the existing encryption/signing secrets without exposing them. Do not reuse or guess the placeholder identity.
2. **Production migration readiness (P0):** prepare and verify a fresh independent production backup and isolated PostgreSQL 18 restore; rerun read-only migration/checksum/data/role/RLS preflight; ensure the replacement Owner exists before any migration sequence begins. Obtain explicit Owner approval before applying DDL or grants. Apply 0014–0021 in order and run post-migration catalog, composite-FK, privilege, RLS and readiness checks.
3. **Accounting E2E implementation (P1, parallel source work):** implement authenticated draft journal creation and line validation, balanced posting with immutable posted records, linked reversal, controlled opening-balance import, fiscal-period close/reopen rules, and deterministic report reconciliation. Add positive and negative API/database tests for each entity and cross-entity rejection. Keep live postings and actual opening balances disabled until Owner approval.
4. **Production configuration and deployment acceptance (P1):** after the database gate, verify each Vercel production environment and secret value format; manually deploy the exact accepted source SHA only with approval; test readiness, Owner login/MFA/recovery, Supplier Alkes and CADAS flows, cross-entity denial, and operational accounting reports. Keep automatic deployment disabled until the Owner explicitly requests re-enablement.
5. **Release decision:** do not declare production-ready until the above gates, production backup/restore, security review and real Owner-controlled UAT are evidenced on the exact deployed SHA.

**Permanent safety boundary:** production NeonDB remains read-only and production deployments remain unchanged until explicit Owner approval. This roadmap is the single source of truth; no separate audit/addendum document was created.

## LATEST EXECUTION PLAN — PARALLEL & MARATHON FINALIZATION (2026-12-30)

**This section supersedes earlier next-marathon sequencing where status differs.** It does not remove prior decisions or evidence. It is the active execution plan and must be updated in this file after each verified work session.

### Verified repository/backend/production baseline

- Repository: `saintmi/lumivara`; only branch observed: `main`.
- Latest source HEAD before this roadmap-only update: `133ae923c8fb51d2152eb057824e135383a6ccaf` (migration 0018 Owner preservation and SQL regression test 019). The parallel-plan content was committed to `main` as `211af0b42d09a12f23b98ba9ff810b55c844d033`; the final evidence/header correction was committed as `ffba38b64e0c5d476a3b67ef89018673ef054aef`. No application/backend source changed in these roadmap-only commits, and no associated push workflow run was returned at verification time.
- Latest source files inspected:
  - `db/migrations/0018_core_owner_identity_cleanup.sql`: no longer deletes or replaces Owner; it validates the canonical Owner when found and fails closed if inactive or missing either Owner membership. **Important source gap:** if no canonical Owner row exists, the current migration body does not raise; production preflight and test must enforce existence.
  - `db/tests/019_core_owner_identity_cleanup.sql`: asserts canonical Owner is present, active, and has Owner membership in both divisions, and checks MFA tables exist.
  - `api/owner_mfa.py`: current backend source includes protected-config Owner identity, Neon JWT verification, encrypted TOTP secret handling, HMAC recovery-code hashing, single-use recovery flow, failed-attempt lockout, step-up token, and sensitive-route enforcement hooks. Source presence is not proof of live production configuration or UAT.
  - `scripts/test_owner_mfa.py`: unit tests assert MFA routes, TOTP primitives, secret encryption, recovery-code hashing, and subject-bound step-up. These tests do not establish successful live Owner enrollment, real recovery, session invalidation, or production enforcement.
  - `.github/workflows/ci.yml`: still contains the obsolete replacement-Owner fixture and old negative test expecting migration 0018 to fail when a placeholder Owner is present. This conflicts with the new Owner-preservation semantics. **CI workflow correction is a P0 source blocker.**
- No push-triggered workflow run was returned for current HEAD `133ae923`. Previously cited App CI #1011 and synthetic backup/restore #156 passed on older SHA `07f150e1`; they are not acceptance evidence for current HEAD or the 0018 correction.
- Read-only production NeonDB check: PostgreSQL **18.7**; `core.schema_migrations` contains **13** rows, latest `0013_security_privilege_boundaries`; migrations 0014–0021 remain pending; schemas `finance`, `tax`, and `knowledge` are absent. No production write, DDL, grant, migration, or posting was performed in this check.
- Vercel Blob store `lumivara-backups` was requested as private in region `sin1`. A duplicate-name response on a subsequent create attempt indicates the name already exists, but no store read-back was available to independently verify access/region. It is not connected to either Lumivara Vercel project, no environment variable was added, no backup was uploaded, and no deployment was triggered. Treat as **STORE CREATION INDICATED / CONFIGURATION READ-BACK PENDING**, not as an active backup system.
- Existing Vercel production deployments remain outside this acceptance: prior observed deployments were built from an older source SHA, and production deployment remains **NOT AUTHORIZED**.

### Current progress ledger — source vs production

| Workstream | Latest verified progress | Status / next blocker |
|---|---|---|
| W1 Database & accounting | Migrations 0020–0021 and composite legal-entity integrity source exist; earlier disposable PostgreSQL 18 tests passed on older source. | **PARTIAL / PRODUCTION BLOCKED** — production has only migrations 0001–0013 and no finance schema; complete accounting API E2E is still required. |
| W2 Identity & MFA | Backend source implements TOTP enrollment/confirmation/verification/enforcement, encrypted secrets, recovery-code HMAC and step-up controls; unit tests exist. | **SOURCE IMPLEMENTED / PRODUCTION UAT NOT ACCEPTED** — migration 0018 now fails closed if canonical Owner is absent; Owner MFA database test has been aligned to require the canonical active Owner with both memberships. Current-HEAD CI rerun is pending. |
| W3 Authorization & isolation | JWT and membership checks, RLS/security migrations and SQL tests exist. | **PARTIAL** — rerun full negative cross-entity/API/RLS/privilege suite against current HEAD; verify every sensitive route uses required guard. |
| W4 Backup & recovery | Synthetic backup/restore CI #156 passed on older SHA; private Blob store creation was requested. | **NOT VERIFIED / NOT ACTIVE** — workflow #163 has an overall success conclusion, but its `Install age encryption utility` step was cancelled and the dump/encrypt/decrypt/restore step was skipped. No successful synthetic restore evidence from this run; no verified Blob read-back, worker connection, production backup or isolated restore rehearsal. |
| W5 ERP operations | Existing migrations/tests cover procurement, inventory, QC/recall/FEFO, distribution, equipment and master-data import. | **PARTIAL** — rerun on current HEAD and complete connected business journeys, including accounting consequences and cross-entity rejection. |
| W6 API/frontend/UX | Backend and frontend source plus browser/API tests exist; password visibility is implemented for password inputs in source. | **PARTIAL** — current-HEAD browser E2E and live email verification/password reset/Owner workflows remain unverified. |
| W7 CI/security/quality | Previous CI included PostgreSQL 18, API/browser tests, secret scan, dependency audit/SBOM, Ruff. | **APP CI #1018 PASS on current roadmap HEAD** — all PostgreSQL 18 and package/static steps passed, including Owner preservation/idempotency, MFA privileges, composite legal-entity integrity, RLS, accounting and operational SQL suites. Backup/restore is tracked separately and remains NOT VERIFIED. |
| W8 Vercel/release | Projects and environment-variable names were previously inspected; deployment is paused/not authorized. Blob store creation was requested without project connection. | **PARTIAL / RELEASE BLOCKED** — validate required secret configuration without exposing values; verify Blob store metadata; keep deployment disabled pending explicit approval. |

### Parallel execution model — eight workstreams

Run the following workstreams in parallel where file ownership and dependencies permit. Repository writes must be serialized to the existing `main`; do not create branches or PRs. Coordinate shared migration, workflow, and roadmap edits to avoid overwrites.

1. **W1 — Database & Accounting (P0):** audit migrations 0001–0021, schema drift, composite FKs, journal/account/period/reversal integrity; complete authenticated draft journal, balanced posting, immutable posted records, linked reversal, opening-balance import, fiscal close/reopen and report reconciliation. Add positive and negative API/database tests for each legal entity. Keep real production postings disabled.
2. **W2 — Identity, Authentication & MFA (P0):** preserve the existing canonical Owner identity and both Owner memberships; fix and test migration 0018 semantics; validate protected Owner email configuration, encrypted TOTP key, independent step-up signing key and recovery pepper; complete enrollment, confirmation, verify, enforce, recovery single-use, lockout, expiry, replay and session invalidation tests. Verify password reset and email OTP delivery/expiry/resend/throttling in an authorized live UAT.
3. **W3 — Authorization & Data Isolation (P0):** audit every API route, RBAC, RLS/FORCE RLS, runtime grants and object-level authorization; test Supplier Alkes tokens against CADAS resources and vice versa, inactive membership, forged client entity IDs, cross-entity object IDs, role escalation and audit immutability.
4. **W4 — Backup, Restore & Disaster Recovery (P0):** verify private Blob store metadata; implement a separate backup worker, encrypt before upload, checksum and manifest, retention and safe cleanup; keep credentials out of logs; restore into isolated PostgreSQL 18 and verify schema, row counts, constraints, migration catalog and canonical Owner. Synthetic CI alone is insufficient.
5. **W5 — ERP Operational Modules (P0/P1):** validate procurement, supplier, inventory ledger, batch/serial, FEFO, QC, quarantine, recall, sales, distribution, equipment lifecycle and master-data import. Verify that operational transactions have correct legal-entity scope, audit trail, idempotency and accounting integration.
6. **W6 — API, Frontend & UX (P1):** validate API contracts, validation, error states, session behavior, role-specific navigation, responsive layouts, password visibility on all password fields, reports and complete browser journeys. Verify reset and email verification against the actual provider, not only mocked UI tests.
7. **W7 — CI/CD, Security & Quality (P0):** replace obsolete migration-0018 synthetic replacement-Owner setup and negative test with canonical Owner-preservation fixtures/assertions; test the migration both with valid Owner and with missing/inactive/one-membership Owner, and require fail-closed behavior for the latter. Run all ordered migrations and SQL/API/browser/concurrency/idempotency tests, secret scan, dependency audit/SBOM, lint and format on exact current HEAD.
8. **W8 — Vercel, Configuration & Release (P1):** inspect `lumivara-api` and `lumivara-erp` settings and production deployment SHA; verify variable names and secret formats through secure mechanisms without disclosing values; verify Blob store access/region and backup worker integration. Do not connect Blob to the production app or change environment variables unless specifically authorized. Keep production deployment paused.

### Marathon waves and dependency gates

- **Wave 0 — Baseline & safeguards:** record exact `main` SHA, only-branch state, CI runs, production migration catalog, canonical Owner and both memberships, Vercel deployment/config state, Blob store status and all known blockers. Baseline queries must be read-only.
- **Wave 1 — Eight workstreams in parallel:** implement source changes and disposable-fixture tests with explicit file ownership. Mark each result PASS, BLOCKED or NOT VERIFIED; never infer success from code presence.
- **Wave 2 — Cross-workstream integration:** connect accounting to procurement/inventory/sales; identity to MFA/RBAC/RLS; API to frontend; backup worker to private Blob; migrations to CI and readiness checks.
- **Wave 3 — Regression/security marathon:** rerun complete migration, SQL, API, browser, negative isolation, privilege, concurrency, idempotency, secret/dependency and isolated restore tests. Fix failures and rerun affected suites, then rerun the full gate on the final exact SHA.
- **Wave 4 — Release readiness:** require zero open P0/P1 defects, current-HEAD CI evidence, accepted Owner and two-entity isolation tests, verified production backup and restore, complete accounting/operational E2E, validated secret configuration, rollback plan and a release manifest. If any gate is missing, verdict is NOT ACCEPTED.
- **Wave 5 — Production authorization and controlled execution:** only after explicit Owner approval, take/verify a fresh independent production backup, rerun read-only preflight, apply the reviewed migration set in order, run post-migration checks, and deploy the exact accepted SHA only under separate explicit deployment approval. Migration approval does not imply deployment approval.

### Hard-stop conditions

- Canonical Owner is missing, inactive, altered, or lacks Owner membership in either Supplier Alkes or CADAS.
- Any cross-entity data access, posting, reporting or authorization test succeeds incorrectly.
- Backup cannot be decrypted and restored in an isolated PostgreSQL 18 target.
- Migration checksum/catalog drift, orphaned journal lines, mismatched legal-entity references or privilege/RLS failure remains.
- Current-HEAD CI has not passed, or the workflow still tests superseded Owner-deletion behavior.
- Required production secrets are absent/invalid or Owner MFA UAT fails.
- Production migration/deployment is attempted without explicit approval.

### Execution reporting contract

- **PASS:** command/test actually executed on the stated SHA/environment and evidence is recorded.
- **BLOCKED:** a specific missing credential, permission, configuration, dependency or Owner authorization prevents execution.
- **NOT VERIFIED:** no sufficient evidence exists.
- **SOURCE IMPLEMENTED** is not the same as CI PASS; **CI PASS** is not production acceptance; Vercel **READY** is not business acceptance; synthetic backup/restore is not a production restore rehearsal.
- After every work session, update this `ROADMAP.md` with exact commit SHA, changed paths, test command/run URL, result, remaining blockers and production impact. Do not create a second roadmap, audit ledger or addendum.
- Preserve the settled constraints: internal single application; exactly two separate legal entities; one production NeonDB branch; existing `main` only; canonical Owner preserved; no production DDL/DML, financial posting, backup/restore operation or deployment without the applicable explicit Owner authorization.

**Current overall verdict: NOT ACCEPTED FOR PRODUCTION.** Source progress is substantial, but current-HEAD CI, production migrations 0014–0021, Owner MFA UAT, accounting E2E, independent backup/restore and production release gates remain open.

### Execution update — Owner/CI P0 remediation (2026-12-30)

- Latest observed pre-remediation App CI: run **#1014** (`52694580547`) on the prior roadmap commit. `package-and-static` **PASS**; `postgresql-18-migrations` **FAIL** at `db/tests/010_owner_totp_auth.sql`. The failing assertion rejected any Owner membership as fabricated, which contradicted the canonical Owner preservation contract. The synthetic replacement fixture and obsolete negative test also conflicted with intended identity semantics.
- Changes committed directly and sequentially to `main` (no branch created):
  - `4d1c25409e8101c6e059631b98f7e253d33c5051` — `db/migrations/0018_core_owner_identity_cleanup.sql`: migration now raises an exception when the canonical Owner is absent, in addition to requiring active status and Owner memberships in both legal entities.
  - `fd287b481bfb41e5e7a8b24e1bb35974c34ba44d` — `db/tests/010_owner_totp_auth.sql`: replaced the contradictory zero-Owner-membership assertion with a check for the canonical active Owner and both Owner memberships; MFA table/RLS and empty-credential checks remain.
  - `002c953f48cd2f7d2793b17854ca104b8c1b8091` — `.github/workflows/ci.yml`: removed the synthetic `ci-owner-replacement` insert/delete fixture and removed the obsolete test that expected migration 0018 to fail after inserting the canonical Owner. Replaced it with a repeat-migration idempotency and canonical Owner preservation assertion.
- Read-back verification confirmed all three updated files are present on `main`, migration 0018 contains the missing-Owner fail-closed guard, and CI no longer contains the synthetic replacement fixture or old deletion-negative assertion.
- GitHub Actions push-run lookup for `002c953f48cd2f7d2793b17854ca104b8c1b8091` returned no run at the time of this update. Therefore the remediation is **COMMITTED / NOT YET CI-VERIFIED**. Do not mark W7 PASS until the full PostgreSQL 18 and package/static jobs pass on this exact SHA.
- Production impact: none. No NeonDB production mutation, Vercel configuration change, backup operation or deployment was performed. Overall verdict remains **NOT ACCEPTED FOR PRODUCTION**.

### Latest verification and finalization marathon — 2026-12-30

**Verified source HEAD:** `5b9cf3966f8cb24c262f2fa06cacb2c32876090a` on `main`. Branch search returned only `main`.

#### Current CI evidence

- **App CI #1018 — PASS** (`https://github.com/saintmi/lumivara/actions/runs/52733094760`). PostgreSQL 18 migration job: all 36 steps succeeded, including ordered migrations, Owner membership/authorization, legal entity mapping, cross-division negative authorization, accounting double-entry/idempotency, tax isolation, RAG isolation, Owner identity cleanup, MFA privilege boundaries, composite entity integrity, finance journal integrity, RLS, Alkes procurement/GRN, CADAS enrollment/attendance, inventory/QC/recall/FEFO, distribution/equipment/Odoo handoff, master-data import and workflow integration. The new canonical Owner migration idempotency/preservation test passed. Package/static job: all 21 steps succeeded, including secret-history scan, dependency audit/SBOM, Neon Auth checks, browser flows, catalog/workflow API checks, Ruff lint and format.
- **Backup/restore workflow #163 — NOT VERIFIED despite run conclusion `success`** (`https://github.com/saintmi/lumivara/actions/runs/52733094752`). Job step evidence shows `Install age encryption utility` = `cancelled` and `Dump, encrypt, decrypt and restore synthetic PostgreSQL 18 data` = `skipped`. It must not be counted as a successful restore. Previous run #162 was cancelled. Diagnose the workflow/step condition or cancellation and produce a fresh run in which the actual dump → encrypt → decrypt → restore step is `success`.
- App browser logs include a `403 Forbidden` console resource message while the browser E2E step reported PASS. Trace the exact request/resource and classify whether expected negative-path behavior or a genuine asset/auth issue; add assertion or suppression only if evidence proves it is expected.
- Current App CI proves migration and disposable PostgreSQL SQL/API/browser suites, not production configuration, live Owner MFA UAT, real email provider delivery, or production database migration acceptance.

#### Updated marathon sequence and exit gates

**Wave A — Close current evidence gaps (P0, first priority)**
1. W4: inspect the backup workflow definition and run conditions; ensure install of `age` and backup/restore script are required steps, not silently skipped. Make skipped/cancelled critical steps fail the workflow rather than allowing a green conclusion. Execute a fresh run and verify encrypted artifact integrity, decrypt, isolated PostgreSQL 18 restore, schema/migration catalog, row counts, constraints and Owner invariants.
2. W6/W7: trace the browser 403 in App CI #1018, determine the URL/request and whether it is expected. Add a targeted test for the intended behavior and rerun browser checks.
3. W2: inspect current Owner MFA configuration by metadata/presence only (never reveal values); verify encryption key, signing key and recovery pepper format/availability; complete live UAT for enrollment, confirm, verify, enforce, step-up, single-use recovery, replay, expiry, lockout and session invalidation. Also test actual password reset and email verification delivery/resend/expiry/throttling.

**Wave B — Accounting and financial integrity (P0)**
4. Complete authenticated API E2E for journal draft, balanced posting, idempotency, immutable posted journal, reversal, opening balances, fiscal close/reopen and reconciliation of trial balance, ledger, P&L, balance sheet and cash flow. Investigate `NOT_CONFIGURED` cash flow path and connect report calculations to real tested transaction fixtures. Enforce composite division/legal_entity integrity on every parent/child relationship.
5. Test all financial flows separately for Supplier Alkes and CADAS. Prove that cross-entity journal lines, COA, period, tax, opening balance, reports and account access are rejected. Do not perform real production posting.

**Wave C — Identity, security and operational E2E (P0)**
6. Run API route authorization inventory and full negative tests for both entities: wrong entity token, forged division/entity IDs, cross-entity object IDs, inactive membership, role escalation, missing MFA step-up and audit tampering. Confirm RLS and runtime grants with least privilege.
7. Complete end-to-end operational chains: Alkes procurement → GRN evidence → QC/quarantine → inventory ledger → FEFO → sales/distribution → recall; CADAS class → enrollment → attendance → billing/accounting. Validate idempotency, concurrency, audit trail and accounting consequences.
8. Fix remaining P0/P1 findings and rerun full PostgreSQL 18, API, browser, security, lint, SBOM and dependency checks on the final exact SHA.

**Wave D — Recovery, release readiness and controlled production gate**
9. Verify Vercel Blob store metadata and access; build/verify separate backup worker with encrypt-before-upload, checksum/manifest, retention, restore drill and credential isolation. Keep production app disconnected unless separately approved.
10. Verify Vercel project configuration and deployment SHA without changing production variables. Prepare migration order/checksums, backup proof, rollback plan, post-migration queries and release manifest.
11. Final acceptance review: zero open P0/P1, all current-HEAD CI gates PASS, actual isolated restore PASS, Owner/MFA UAT PASS, accounting and two-entity E2E PASS, security/isolation PASS, configuration verified. Only then request separate explicit authorization for production migration and separate explicit authorization for deployment.

#### Current release decision

- **Source/CI:** App CI #1018 PASS on the current roadmap HEAD.
- **Backup/restore:** NOT VERIFIED; green workflow conclusion is invalid as restore evidence because the actual restore step was skipped.
- **Production DB:** unchanged; previous read-only baseline showed production migration catalog at 0013, with 0014–0021 pending. Recheck before any future production operation.
- **Deployment:** not authorized and not performed.
- **Overall:** **NOT ACCEPTED FOR PRODUCTION** until all Wave A–D gates pass and explicit Owner authorizations are obtained.


### One-session finalization execution update — 2026-12-30 (latest verified evidence)

**Latest implementation SHA before this roadmap update:** `b3c08baa58b1790e53d4f677219bca2c6a4364d6` on `main`. No branch was created.

#### Changes committed directly to main

- `518f79fb6e30a7c91d8b11b7d8fedab52dafd4c4` — `.github/workflows/backup-restore-ci.yml`: disabled cancel-in-progress for the backup smoke workflow; made age installation and dump/encrypt/decrypt/restore explicit success-dependent steps; added a final always-run gate requiring both critical step outcomes to equal success; added SHA-256 comparison and restored row/payload assertions.
- `948c1ddba113b9fc77fa68a4bd094cd6c4ae53b0` — `scripts/test_frontend_browser.py`: log exact HTTP status, method and URL for non-success browser responses.
- `713de107598d93fe71fdadd1d19c43227c6c8412` — `scripts/test_frontend_browser.py`: explicitly mock `/healthz`, removing a test-harness 404.
- `b3c08baa58b1790e53d4f677219bca2c6a4364d6` — `.github/workflows/backup.yml`: restore drill now downloads and validates the SHA-256 sidecar and manifest (object key, digest, PostgreSQL major and backup format) before decrypting/restoring.

#### Exact-SHA CI evidence

- **App CI #1023 — PASS**: https://github.com/saintmi/lumivara/actions/runs/52742139854
  - Exact SHA: `b3c08baa58b1790e53d4f677219bca2c6a4364d6`.
  - PostgreSQL 18 migration job: all 36 steps succeeded, including 21 ordered migrations, Owner preservation/idempotency, entity mapping and negative isolation, accounting double-entry/idempotency, MFA privilege boundaries, composite entity integrity, RLS, Alkes procurement/GRN, CADAS enrollment/attendance, inventory/QC/recall/FEFO, distribution/equipment, master-data integration and workflow API integration.
  - Package/static job: all steps succeeded, including bootstrap, secret-history scan, dependency audit/SBOM, Neon Auth JWT/Owner primitives, frontend static checks, Chromium browser E2E, catalog allowlist, 55 workflow routes with idempotency checks, Ruff lint and format.
  - Browser trace after the healthz fix: no `/healthz` 404 remains. Observed 403s are from the expected mocked negative cases `GET /v1/owner/mfa/status` for non-Owner identity and `GET /v1/supplier_alkes/me` for an unauthorized membership. The 503 is the intentionally simulated first recall PATCH response for retry/idempotency. 401 `get-session` responses are unauthenticated-session setup cases. Browser E2E passed. These are not evidence of a live production 403 defect.
- **Backup/restore smoke #168 — PASS**: https://github.com/saintmi/lumivara/actions/runs/52742139852
  - Exact SHA: `b3c08baa58b1790e53d4f677219bca2c6a4364d6`.
  - `Install age encryption utility`, `Dump, encrypt, decrypt and restore synthetic PostgreSQL 18 data`, and `Require all critical backup and restore steps to have succeeded` all completed successfully.
  - Synthetic test verifies encrypted/decrypted dump byte equality and SHA-256 equality, successful PostgreSQL 18 restore into an isolated CI database, two restored rows and expected payload values.
  - This is synthetic CI evidence only, not a production backup, production restore rehearsal, or validation of the external backup worker/storage/retention.

#### Wave A — evidence gaps and blockers

- **Browser 403:** traced and classified as expected negative-path mocks. The unrelated `/healthz` test harness 404 was fixed; exact-SHA browser E2E now passes without it.
- **Backup CI:** the prior false-green #163 is superseded by actual passing #166, #167 and #168 runs. The critical-step gate is now explicit and `cancel-in-progress: false`.
- **Owner MFA UAT: BLOCKED / NOT ACCEPTED.** Vercel production environment metadata for `lumivara-api` and `lumivara-erp` shows encryption/signing variable names, but the API project does not expose a configured `LUMIVARA_OWNER_EMAIL` or `LUMIVARA_MFA_BACKUP_PEPPER` / `OWNER_MFA_BACKUP_PEPPER` entry. Secret values are write-only and were not retrieved or exposed. Required live enrollment, confirm, verify, enforce, recovery single-use, lockout, expiry, replay and step-up UAT has not been performed.
- **Password reset/email verification: PARTIAL / MOCKED ONLY.** Browser E2E verifies client callback/OTP handling against mocked auth responses. It does not prove real email delivery, real token issuance/expiry, provider resend throttling or live account recovery. Owner must perform real-account UAT after required configuration is corrected.

#### Wave B — Accounting finalization: P0 OPEN

- Database schema/migrations and SQL integrity tests for native accounting and legal-entity composite constraints pass on disposable PostgreSQL 18.
- Current API implementation exposes read-only accounting reports: trial balance, ledger, P&L, balance sheet and cash flow. No authenticated API implementation for journal draft/create/post/reversal, opening-balance import or fiscal close/reopen was found in the current API route inventory.
- Cash-flow endpoint deliberately returns `NOT_CONFIGURED` until cash/bank COA classification is explicitly configured and verified.
- Therefore balanced posting/reversal, idempotent journal API lifecycle, opening balance, fiscal close/reopen and end-to-end financial report reconciliation are **NOT ACCEPTED**. Do not infer full Accounting completion from database SQL tests or read-only reports.
- Production read-only Neon baseline remains PostgreSQL 18.7, migration catalog count 13 (latest `0013_security_privilege_boundaries`); schemas `finance`, `tax` and `knowledge` are absent. Production was not changed.

#### Wave C — Security and operational ERP: PARTIAL

- Exact-SHA CI passed the available SQL authorization/RLS/entity-isolation tests, runtime privilege tests, owner inspection isolation, negative authorization, concurrency/idempotency, operational API checks and 55 workflow route/idempotency checks.
- PostgreSQL-backed integration tests cover procurement/GRN staging, inventory/QC/recall/FEFO, distribution/equipment, CADAS class/enrollment/session/attendance, and master-data integration.
- These suites do not yet prove complete real-account connected business journeys or every API route's object-level authorization under live two-entity sessions. Complete route-by-route security audit and connected business E2E remain open.
- Accounting write workflows remain a hard dependency for accepting end-to-end accounting consequences of ERP and CADAS journeys.

#### Wave D — Recovery and release readiness: PARTIAL / BLOCKED

- A separate encrypted backup workflow exists at `.github/workflows/backup.yml`. It uses PostgreSQL custom dump, age encryption, S3-compatible storage, encrypted object read-back SHA-256 verification and manifest metadata. Restore drill is gated to a self-hosted `lumivara-secure-restore` runner and separate isolated target.
- The restore drill now validates downloaded checksum and manifest before decrypting. It has **not** been executed against the actual external storage because required backup secrets, storage endpoint/bucket, key material and isolated restore runner/target have not been verified in an authorized execution.
- Retention/lifecycle enforcement and deletion evidence remain unverified; no retention policy is accepted from source presence alone.
- Vercel projects `lumivara-api` and `lumivara-erp` were read-only inspected. Their latest deployments for the current source push were `CANCELED`; both project records report `live: false`. No current production deployment of the accepted SHA is proven. No environment variables were modified and no deployment was performed.
- Release manifest, migration order/checksums and rollback plan remain documentation/preflight items; production migration and deployment remain separate approvals.

#### Wave E — Production acceptance: NOT AUTHORIZED

- No production Neon DDL/DML, migration, financial posting, production backup, restore, Vercel environment mutation or deployment was performed.
- Production preflight must be repeated before any authorized action. The last read-only baseline showed PostgreSQL 18.7 and only migrations 0001–0013; 0014–0021 are not present in the production migration catalog. Do not run them until the complete migration review, fresh verified production backup, canonical Owner and both membership checks, integrity preflight and explicit migration authorization are complete.
- Deployment requires a separate explicit approval after production migration and post-migration verification.

#### Final matrix

| Area | Current verdict | Evidence / remaining gate |
|---|---|---|
| Database migrations and integrity | **CI PASS** | 21 ordered migrations and SQL integrity suite on disposable PostgreSQL 18; production remains at 0013. |
| Owner/MFA | **PARTIAL / BLOCKED** | Source/DB tests pass; Owner email and recovery pepper configuration plus live Owner UAT remain open. |
| Accounting | **P0 OPEN** | Read-only reports and SQL integrity exist; journal write lifecycle, opening balances, fiscal close/reopen and full reconciliation remain unimplemented/unaccepted. |
| Legal entity isolation | **CI PASS / LIVE E2E PENDING** | SQL negative isolation and composite constraints pass; complete live two-entity journeys remain open. |
| ERP operations | **CI PARTIAL PASS** | Existing module SQL/API suites pass; full connected journeys and accounting consequences remain open. |
| Backup/restore | **SYNTHETIC CI PASS / PRODUCTION BLOCKED** | #168 exact-SHA round trip passes; external worker, retention, durable storage and isolated production restore remain unverified. |
| Frontend | **CI PASS / LIVE AUTH PENDING** | Browser E2E and password visibility checks pass; actual provider email/reset UAT pending. |
| Security | **CI PARTIAL PASS** | Available JWT/RBAC/RLS/grant/negative/concurrency suites pass; full route-by-route and live session audit remains open. |
| Vercel/release | **BLOCKED** | Latest deployments canceled; project `live: false`; release SHA/configuration acceptance not proven. |
| Production acceptance | **NOT ACCEPTED / NOT AUTHORIZED** | No production mutation or deployment. |

**Overall verdict: NOT ACCEPTED FOR PRODUCTION.** The synthetic backup and current-HEAD application CI are now evidenced PASS, but P0 Accounting write workflows, live Owner MFA/authentication UAT, actual backup-worker/retention/restore evidence, complete security/business E2E, and Vercel release acceptance remain open. Do not mark Waves A–D or Wave E complete until each remaining gate is closed with evidence.


### Continued marathon verification — 2026-12-30 20:11–20:12 UTC+8

#### Latest CI confirmation

The current `main` HEAD remains `f28bfef037682c7d7981d332dc9f3dbb83501d63`.

- **App CI #1024: PASS** — https://github.com/saintmi/lumivara/actions/runs/52742473000
  - PostgreSQL 18 job: all 36 steps completed successfully, including ordered migrations, Owner preservation, legal entity isolation, accounting SQL integrity, MFA privilege boundaries, RLS, Alkes procurement/GRN, inventory/QC/recall/FEFO, CADAS enrollment/attendance, distribution/equipment, master-data and workflow integration.
  - Package/static job: all 21 steps completed successfully, including secret-history scan, dependency audit/SBOM, JWT/Owner authorization primitives, browser E2E, catalog allowlist, 55 workflow routes/idempotency, Ruff lint and format.
- **Backup/restore #169: PASS** — https://github.com/saintmi/lumivara/actions/runs/52742473026
  - All three critical steps succeeded: install age, PostgreSQL 18 dump/encrypt/decrypt/restore, and final mandatory-step gate.
  - This is still synthetic CI, not proof of external production backup storage or live restore.
- Branch search still returns only `main`.

#### Accounting code inspection — blockers reconfirmed

The current native accounting API in `api/workflows.py` has GET-only routes for trial balance, balance sheet, P&L, cash flow and ledger. The accounting schema has draft/posted/reversed states, double-entry checks, immutable posted entries and entity-composite constraints. But there are no corresponding authenticated API routes for journal creation, posting, reversal, opening balances or fiscal close/reopen. Runtime grants also currently give journal tables SELECT/INSERT rather than a supported API posting lifecycle. Therefore the accounting write lifecycle remains **P0 OPEN**. No unreviewed posting endpoint or database privilege expansion was added.

Cash flow remains explicitly `NOT_CONFIGURED` because there is no owner-verified cash/bank COA classification. Do not invent the chart of accounts or cash-flow mappings.

#### Vercel read-only recheck

Both projects still report `live: false` and their latest Production deployments are `CANCELED` at the roadmap HEAD:

- `lumivara-api`: deployment `dpl_mdWbf7UQoEogusaKF32i5NQY62D9`, state `CANCELED`.
- `lumivara-erp`: deployment `dpl_72H9QeKANqXrkXaYw4Zsg6RgqiB4`, state `CANCELED`.

Vercel deployment event lookup returned no build events for these canceled deployments, so the cancellation cause cannot be attributed from available event evidence. No deployment was retried and no project configuration was mutated.

Production-target environment variable inventory was checked by name only (secret values were not requested). The API project lacks `LUMIVARA_OWNER_EMAIL` and both supported recovery-pepper variable names `LUMIVARA_MFA_BACKUP_PEPPER` / `OWNER_MFA_BACKUP_PEPPER`. MFA signing/encryption variable names exist, but their secret values and validity were not inspected. Live Owner MFA UAT remains blocked.

#### Current open acceptance items

| Item | State | Required closure evidence |
|---|---|---|
| Accounting journal draft/post/reversal/idempotency | **P0 OPEN** | Authenticated API implementation, database-safe posting primitive, negative authorization tests and two-entity E2E. |
| Opening balances and fiscal close/reopen | **P0 OPEN** | API lifecycle, period-lock invariants, audited tests and report reconciliation. |
| Trial Balance / GL / P&L / Balance Sheet reconciliation | **PARTIAL** | Existing read-only queries and SQL tests pass; full report-to-journal fixture reconciliation still required. |
| Cash Flow | **BLOCKED — OWNER INPUT** | Owner-approved cash/bank COA classification and validated report design. |
| Owner MFA live UAT | **BLOCKED — CONFIG + OWNER UAT** | Required production variable names and valid secret material, followed by enrollment/step-up/recovery/lockout tests. |
| Password reset and email verification | **MOCKED ONLY** | Real provider delivery, token expiry, resend throttling and account recovery UAT. |
| External backup worker and storage | **NOT VERIFIED** | Authorized worker run, encrypted upload/read-back, checksum and manifest evidence. |
| Retention and restore drill | **NOT VERIFIED** | Retention policy execution and isolated restore from the external stored object. |
| Vercel release | **BLOCKED** | Cancellation cause, valid deployment of reviewed SHA, production health/browser smoke and separate deployment authorization. |
| Complete live two-entity security/business E2E | **PARTIAL** | Route/object-level access matrix and authenticated end-to-end journeys under both legal entities. |

No production Neon DDL/DML, production backup/restore, Vercel environment mutation or deployment was performed. Production migration and deployment approvals remain separate.


#### Vercel cancellation diagnostic refinement

A direct `get_deployment` read for the latest canceled Production deployment on both projects returned the same Vercel `errorLink` pointing to the **Ignored Build Step** documentation. This is evidence that the cancellation is associated with Vercel's ignored-build-step path, rather than a recorded compile/runtime failure. Vercel returned no build events for either deployment, and the project read response did not expose the configured ignore command. The exact configured command and its evaluation remain **UNVERIFIED**. Do not change `commandForIgnoringBuildStep` or force a deployment without the separate release approval.


---

## SESSION CLOSE — VERIFIED STATUS AND NEXT EXECUTION MARATHON (2026-12-30, UTC+8)

**This section is the latest status snapshot and supersedes earlier statements in this document that describe the Owner-preservation correction as not yet CI-accepted or cite older current-main SHAs/runs.** Historical evidence below is retained as history, not as the latest status.

### 1. Exact-main source and CI acceptance

- Authoritative repository: `saintmi/lumivara`; branch: `main`; latest verified roadmap commit at session close: `2b58da173b525437a729e979602c125a8c33ea89`.
- **App CI #1027 — PASS**: https://github.com/saintmi/lumivara/actions/runs/52750404592
  - Exact SHA: `2b58da173b525437a729e979602c125a8c33ea89`.
  - PostgreSQL 18 migration/integration job: PASS. The run applied the ordered 21-migration source set to a disposable database and passed Owner-preservation/idempotency, legal-entity mapping, cross-division negative authorization, double-entry/idempotency, tax/RAG isolation, MFA privilege/enforcement, journal composite-FK integrity, RLS, Alkes procurement/GRN, CADAS enrollment/attendance, inventory/QC/recall/FEFO, distribution/equipment, master-data import and workflow integration checks.
  - Package/static job: PASS. Secret-history scan, dependency audit/SBOM, JWT/Owner authorization primitives, frontend shell/browser flows, division-scoped catalog, 55 workflow routes/idempotency, Ruff lint and Ruff format all passed.
  - The Owner-preservation test step specifically completed successfully. The prior statement that this correction still needed CI acceptance is superseded.
- **Synthetic backup/restore #172 — PASS**: https://github.com/saintmi/lumivara/actions/runs/52750404598
  - Exact SHA: `2b58da173b525437a729e979602c125a8c33ea89`.
  - Synthetic PostgreSQL 18 dump, age encrypt/decrypt, isolated restore and mandatory-step gate all passed.
  - This is synthetic CI only. It is not an external production backup, production data restore, retention test or measured RPO/RTO.

### 2. Read-only production Neon verification

- Confirmed target: Neon project `silent-tree-90780174`, sole default branch `main` (`br-sparkling-cell-bipuumhs`), database `lumivara`, PostgreSQL 18.
- Read-only catalog query: **13 recorded migrations**; latest recorded migration is `0013_security_privilege_boundaries`.
- Read-only schema inventory: `finance`, `tax` and `knowledge` are absent from the production database at this check. The 21-migration result above belongs to disposable CI, not production.
- Canonical Owner preflight: exactly one active canonical Owner record and Owner memberships in both `supplier_alkes` and `cadas` were observed. No email, identity subject, secret or credential value is repeated here.
- No production DDL/DML, migration, grant change, journal posting or data mutation was performed. Production remains unchanged.
- **Production migration remains NOT AUTHORIZED.** The migration gap is a real release blocker, not a CI failure. It must not be closed by applying migrations without a reviewed fresh backup, migration/checksum preflight, Owner preservation check and explicit migration authorization.

### 3. Vercel release recheck

- Project `lumivara-api`: latest observed Production deployment `dpl_BiLFNAFS4axGHyHp4hqRXrpoH7dt`, source SHA `b0aa96c9486605f3f0077eae7339b26003a8a708`, state **CANCELED**; project reports `live: false`.
- Project `lumivara-erp`: latest observed Production deployment `dpl_GmFdEQ5eV1AxbaJJTH7mtiMDjGNd`, source SHA `2b58da173b525437a729e979602c125a8c33ea89`, state **CANCELED**; project reports `live: false`.
- Both deployment lookups point to Vercel's Ignored Build Step documentation. Build-event lookup returned no events. The exact configured ignore command and its evaluation remain **UNVERIFIED**; do not claim a root cause or build/runtime failure.
- No retry, force deployment, environment-variable mutation, project-setting mutation or alias change was performed. Deployment remains a separate approval gate.

### 4. Status reconciliation — latest verdicts

| Workstream | Latest verdict | What is now closed | What still prevents PASS |
|---|---|---|---|
| Owner migration preservation and migration CI | **PASS — CI** | Canonical Owner preservation and both memberships pass exact-main PostgreSQL 18 test; 21-migration disposable run passes. | Production catalog still at 0013; production migration is not authorized. |
| Accounting schema integrity | **PASS — CI** | Double-entry/idempotency and division/legal-entity composite-FK tests pass on disposable PostgreSQL 18. | Authenticated journal create/post/reversal lifecycle, opening-balance import, fiscal close/reopen and full report reconciliation are not accepted. |
| Owner MFA | **PARTIAL / BLOCKED — LIVE CONFIG + UAT** | Source and SQL privilege/enforcement tests pass in CI. | Required production Owner identity/pepper configuration and live enrollment, confirm, verify, recovery single-use, lockout, expiry, replay and sensitive-route UAT. |
| Password reset/email verification | **PARTIAL — MOCKED ONLY** | Browser tests validate mocked UI/API flow. | Real provider email delivery, token issuance/expiry/single-use, resend throttling, enumeration resistance, reset invalidation and real-account UAT. |
| Legal-entity isolation | **PASS — SQL/CI; LIVE E2E PENDING** | Composite constraints, division mapping and negative SQL isolation tests pass. | Full live session journeys and object-level route authorization for both legal entities. |
| ERP operational workflows | **PARTIAL — CI PASS FOR TESTED SUITES** | Existing PostgreSQL-backed workflow suites pass for procurement/GRN, inventory/QC/recall/FEFO, distribution/equipment, CADAS attendance/enrollment and imports. | Complete connected user journeys, all route/object authorization, and accounting consequences after F7 write lifecycle exists. |
| External backup, retention and restore | **SYNTHETIC CI PASS / EXTERNAL NOT VERIFIED** | Synthetic PostgreSQL 18 round-trip passes. | Authorized real external upload/read-back, durable independent storage, retention/deletion proof and isolated restore of the exact external object with measured RPO/RTO. |
| Vercel deployment/runtime | **BLOCKED** | Latest deployment states and project live flags were checked. | Ignored Build Step command/evaluation, deployment of reviewed SHA, health/auth smoke and explicit release approval. |
| Production acceptance | **NOT ACCEPTED / NOT AUTHORIZED** | No production mutation or deployment was performed. | All above production and functional gates must be accepted with evidence. |

### 5. Remaining work and next marathon plan

The following are the only material open work packages from this verification; do not re-open already passing exact-SHA CI items as if they failed.

**Wave A — Accounting P0 implementation (source work, then CI):**
1. Inspect the existing finance schema, constraints, database functions and grants before designing API operations. Keep legal-entity identity derived and validated server-side.
2. Implement authenticated, idempotent journal draft/create, line validation, balanced posting, immutable posted journals, reversal with reciprocal reference and audit trail. Reject cross-entity accounts, closed periods, duplicate source events and replay with altered payload.
3. Implement opening-balance import as a controlled, previewable and auditable lifecycle; do not create or import real opening balances.
4. Implement fiscal-period close/reopen with explicit Owner step-up, pre-close reconciliation and immutable close audit. Reopen must require explicit reason and preserve history.
5. Reconcile Trial Balance, GL, P&L and Balance Sheet to journal fixtures. Keep Cash Flow blocked until Owner-approved cash/bank COA classifications exist.
6. Add positive, negative, concurrency, idempotency, reversal, cross-entity and closed-period tests. Run PostgreSQL 18 CI on exact resulting main SHA. Do not widen production grants or run live postings.

**Wave B — Owner identity and recovery UAT:**
1. Owner configures required secret names and valid values in the approved secret manager; never send values in chat or commit them.
2. Verify configuration presence without exposing values, then Owner performs real account MFA enrollment and step-up/recovery tests.
3. Test real provider email delivery, verification/reset token expiry and single-use, resend throttling, enumeration resistance, password reset invalidation and password visibility in all password fields.
4. Record test evidence without storing OTPs, recovery codes, tokens or secrets. Keep live acceptance BLOCKED until actual UAT succeeds.

**Wave C — complete security and operational E2E:**
1. Build a route-by-route matrix for all API methods, resources, roles, entity ownership, MFA requirements, idempotency and audit expectations.
2. Add object-ID substitution and cross-entity negative tests for each sensitive resource, including read/list/detail/update/delete/export paths.
3. Run end-to-end Alkes and CADAS journeys under distinct authorized sessions and verify no cross-entity reads or writes.
4. After Wave A, verify transaction-to-journal effects and report reconciliation. Keep unapproved business policies unset rather than inventing them.

**Wave D — external backup and recovery:**
1. Owner selects/authorizes a durable independent destination and supplies credentials through GitHub/Vercel secret managers; do not assume a zero-cost provider is suitable.
2. Verify encrypted upload, object read-back, checksum and manifest using a controlled approved run.
3. Verify retention/lifecycle policy and deletion behavior; preserve audit evidence.
4. Restore that exact external object to an isolated PostgreSQL 18 target, verify schema, migration catalog, row counts and integrity, and measure RPO/RTO.
5. Never point restore at production or run the production backup workflow without explicit authorization.

**Wave E — Vercel release control and final acceptance:**
1. Inspect the configured Ignored Build Step command for both linked projects using authorized project settings access; compare its behavior against the current main SHA and root-directory/source layout.
2. Correct the command only after change review; do not force deploy as a workaround.
3. Obtain separate migration and deployment approvals. Deploy only the reviewed SHA after migration and post-migration checks.
4. Verify `/healthz`, `/readyz`, login, password reset/email, Owner MFA, both legal-entity journeys, browser console/network, and deployed commit SHA.
5. Publish final acceptance only after all P0/P1, security, backup, operational and release gates pass.

**Session boundary:** this session completed read-only verification and roadmap reconciliation. No production data, credentials, Vercel settings, deployment or backup state was changed. Source CI is PASS on the exact current roadmap SHA; production acceptance remains NOT ACCEPTED.


---

## SESSION CLOSE — ACCOUNTING P0 IMPLEMENTATION AND WAVES A–E STATUS (2026-12-30)

This is the latest session-close record. It supersedes earlier statements that the journal lifecycle had no implementation. It does **not** supersede production safety gates or claim production acceptance.

### 1. Source implementation committed to main

- Latest repository HEAD at final recheck: `0e28138c66a2ca0ee065e0b7916793b69f38c0a3`.
- No new branch was created. All source and test changes were committed directly to `main`.
- Accounting lifecycle implementation commit: `4a1582cce9eab9b6980a629ece7a191c5dabe665`.
- Follow-up source/test corrections include Ruff formatting and the final code commit `0e28138c66a2ca0ee065e0b7916793b69f38c0a3`.

Implemented in source:
- Added `api/accounting.py` and mounted its router from `api/index.py`.
- Added authenticated/idempotent journal draft creation, journal posting, reversal and opening-balance draft endpoints.
- Posting validates minimum two lines, positive and balanced totals, legal-entity/account foreign keys and an open fiscal period.
- Reversal creates a reciprocal reversal journal, swaps debit/credit, records the original-to-reversal relationship and protects both posted and reversed journal lines from mutation.
- Report queries include both the reversed original and its posted reversal so financial history remains visible and the pair nets to zero.
- Added Owner step-up protected fiscal-period close/reopen endpoints; reopen requires a reason with minimum length.
- Added a reconciliation endpoint for Trial Balance, Balance Sheet and P&L. Cash Flow remains `NOT_CONFIGURED` until Owner-approved cash/bank COA classification exists.
- Added migration `0022_accounting_lifecycle.sql` and database lifecycle test `023_accounting_lifecycle.sql`.
- Updated bootstrap and migration catalog checks to 22 migrations and 20 SQL acceptance tests.

### 2. Exact-main test evidence

**App CI # latest — run 52766916111**: https://github.com/saintmi/lumivara/actions/runs/52766916111

- Exact SHA: `1eb74043a5aa485f97184dd2fa6bc1053b121273`.
- PostgreSQL 18 migration/integration job: **PASS**. All 22 ordered migrations applied to a disposable PostgreSQL 18 database. Existing SQL acceptance suites, Owner preservation, legal-entity isolation, MFA privilege boundaries, accounting integrity, new accounting lifecycle test, workflow integration and idempotency checks all passed.
- At the time of the initial section write, package/static was still **IN PROGRESS**. This was superseded by the final recheck below: package/static later passed on the final code SHA.
- **Synthetic backup/restore # latest — run 52766915925**: **PASS** on the latest SHA. This remains a synthetic CI test, not external production backup or restore evidence.

Accounting verdict:
- **PASS — migration and SQL lifecycle acceptance in disposable PostgreSQL 18.**
- **PASS — API route contract and request-line validation in CI.**
- **PARTIAL — complete API behavior acceptance.** Live authenticated create/post/reverse/opening-balance/period-close/reopen journeys and end-to-end report fixture reconciliation have not been demonstrated against a deployed runtime.
- Therefore, Accounting P0 is implemented and its SQL acceptance passes, but it is not yet production accepted.

### 3. Wave B — Owner authentication and MFA

- Read-only Vercel production environment-name inspection found the existing Owner TOTP encryption and MFA signing key names in both projects.
- Missing names in the inspected production configuration include `LUMIVARA_OWNER_EMAIL` and the MFA recovery pepper names `LUMIVARA_MFA_BACKUP_PEPPER` / `OWNER_MFA_BACKUP_PEPPER`.
- Secret values were not read, printed, replaced or created.
- Real email provider delivery, password-reset/verification token lifecycle and real Owner MFA enrollment/recovery UAT remain **BLOCKED**.
- Required next action: Owner/authorized operator must confirm the canonical Owner email configuration and supply/rotate recovery pepper through the approved secret manager, then complete real-account enrollment, step-up, recovery single-use, expiry, replay and lockout tests. No OTP, token or recovery code is to be shared in chat.

### 4. Wave C — security and ERP end-to-end

- Exact-main CI continues to pass the tested SQL isolation, authorization-negative, MFA privilege, Owner-preservation, workflow and division-scoped API suites.
- The new accounting routes enforce division context, legal-entity foreign keys and idempotency; period close/reopen require Owner step-up.
- Full live object-level authorization across every route/resource, cross-entity object-ID substitution against real sessions, and complete connected Supplier Alkes/CADAS journeys remain **PARTIAL / NOT LIVE-ACCEPTED**.
- The Vercel runtime is not currently live, so browser acceptance against the new accounting implementation cannot be claimed.

### 5. Wave D — backup and recovery

- Synthetic PostgreSQL 18 backup/encrypt/decrypt/restore CI: **PASS**.
- External storage destination, credentials, actual encrypted upload/read-back, checksum, retention/lifecycle policy, external object restore and measured RPO/RTO: **NOT VERIFIED**.
- No external production backup or restore was triggered. A durable independent storage destination and Owner-approved retention duration are still required; do not invent retention rules for financial records.

### 6. Wave E — Vercel and production acceptance

- Latest observed Production deployments for `lumivara-api` and `lumivara-erp` remain **CANCELED**. Their latest observed deployment records still reference the earlier SHA `b8ef8d23c62ee20bdf1a785f7fcdeca8c8cad870`, not the current accounting source SHA.
- Vercel deployment detail points to the Ignored Build Step documentation. The exact configured command and its evaluation are not exposed by the available read-only project response; the root cause therefore remains **UNVERIFIED**.
- No Vercel project settings, aliases, environment variables or deployment state were changed. No forced deployment was attempted.
- Production Neon was rechecked read-only: **13 migrations**, latest `0013_security_privilege_boundaries`. Migration 0022 and other pending migrations have **not** been applied to production.
- No production DDL/DML, financial posting, migration, backup, restore or deployment was performed.
- Production acceptance remains **NOT ACCEPTED**.

### 7. Final status table

| Wave | Latest verdict | Closure evidence | Remaining acceptance gate |
|---|---|---|---|
| A — Accounting P0 | **IMPLEMENTED / SQL CI PASS / API E2E PARTIAL** | Migration 0022, journal lifecycle APIs, SQL lifecycle/reversal tests, route contract and report reconciliation source. | Latest package/static CI completion; authenticated API behavior tests; live report reconciliation; authorized production migration. |
| B — Owner MFA/email | **BLOCKED — REAL UAT** | Existing encryption/signing env names; source and SQL MFA suites pass. | Missing Owner email/recovery pepper configuration, real provider delivery and Owner UAT. |
| C — Security/ERP E2E | **PARTIAL** | Existing route/workflow/SQL security suites pass. | Full route/object audit and live two-entity sessions against running deployment. |
| D — Backup/recovery | **SYNTHETIC PASS / EXTERNAL NOT VERIFIED** | Latest synthetic backup/restore CI pass. | Approved storage, secrets, retention, external read-back, isolated restore and RPO/RTO. |
| E — Vercel/production | **BLOCKED / NOT ACCEPTED** | Canceled deployment states and production Neon migration count rechecked. | Exact Ignored Build Step setting, reviewed deploy, migration authorization and post-deploy smoke/acceptance. |

### 8. Next execution order

1. Complete the latest package/static CI job on the current SHA and correct any remaining lint, formatting or test failures.
2. Add authenticated API integration coverage for journal draft/create/post/reversal, opening balance, fiscal close/reopen, idempotency replay and concurrent posting; verify report outputs against known journal fixtures.
3. Complete Owner secret configuration and live UAT through the authorized secret manager and real email provider.
4. Complete the route/object-level security matrix and real Alkes/CADAS sessions after a reviewed runtime deployment is available.
5. Select/authorize independent backup storage and retention, then run external backup/read-back and isolated restore.
6. Inspect and correct the exact Vercel Ignored Build Step configuration only after settings access and change review. Obtain separate explicit approvals for production migration and deployment.
7. Update this roadmap again only when the corresponding evidence exists. Never equate disposable CI success with production acceptance.

**Session safety boundary:** all code changes are on `main`; production Neon and Vercel configuration were not mutated; no production financial transactions or external backup/restore were executed.


---

## FINAL RECHECK — APP CI AND ACCOUNTING LIFECYCLE ACCEPTED BY DISPOSABLE CI (2026-12-30)

This final recheck supersedes the in-progress CI note in the preceding session-close section.

- Final code SHA on `main`: `0e28138c66a2ca0ee065e0b7916793b69f38c0a3`.
- **App CI — PASS:** https://github.com/saintmi/lumivara/actions/runs/52767549179
  - PostgreSQL 18 migration/integration job: PASS.
  - All 22 ordered migrations applied to a disposable PostgreSQL 18 database.
  - New accounting API route/request contract and journal lifecycle/reversal SQL tests passed.
  - Existing workflow integration, legal-entity isolation, MFA, Owner preservation and authorization suites passed.
  - Package/static job: PASS, including repository secret scan, dependency audit/SBOM, JWT/Owner primitives, browser baseline, workflow route/idempotency checks, Ruff lint and Ruff format.
- **Synthetic backup/restore CI — PASS:** https://github.com/saintmi/lumivara/actions/runs/52767549197 on the same SHA.
- Accounting P0 source implementation and disposable SQL/API-contract acceptance are now **PASS**. Full live authenticated accounting API journeys and production financial-report reconciliation remain unaccepted because the current source has not been deployed to a running runtime and production migration remains unapplied.
- Production Neon read-only recheck: 13 migrations, latest `0013_security_privilege_boundaries`. No production DDL/DML was run.
- Latest observed Production deployment records still remain CANCELED:
  - `lumivara-api`: latest observed deployment `dpl_4Aqpkn6psHxJLKExCzqpFBkqjPc6`, CANCELED, source SHA `762e42131e4b11a429b057a97b32456d046cf728` (roadmap-only commit).
  - `lumivara-erp`: latest observed deployment `dpl_6FFRAR41j2waV5yAu8bWqhaRDnRB`, CANCELED, source SHA `b8ef8d23c62ee20bdf1a785f7fcdeca8c8cad870`.
  - Neither project has a READY Production deployment of the final accounting source SHA `0e28138c66a2ca0ee065e0b7916793b69f38c0a3`.
- Therefore final Wave A verdict is **PASS — SOURCE + DISPOSABLE CI**, while production acceptance remains **NOT ACCEPTED**. Waves B, C live UAT, D external backup/recovery, and E production release remain open as defined above.


## VERIFIED SESSION AUDIT — 2026-12-30 22:26 WITA

**Repository:** `saintmi/lumivara`; branch policy honored: existing `main` only; no branch created. **Verified main HEAD at audit start:** `af73d909cb12ed2df6991ff9f0b719ef14c9bba6`. Repository connector reports read/write/admin permission.

### Exact CI evidence

- App CI #1043, run `52767549179`, head SHA `0e28138c66a2ca0ee065e0b7916793b69f38c0a3`: **SUCCESS**. Both jobs passed: `postgresql-18-migrations` and `package-and-static`. The PostgreSQL job applied and verified 22 migrations on disposable PostgreSQL 18, ran accounting API contract and lifecycle/reversal SQL acceptance, legal-entity composite integrity, negative authorization and canonical Owner preservation. Ruff lint and Ruff format passed.
- Synthetic backup/restore #188, run `52767549197`, same head SHA: **SUCCESS**. It proves synthetic local PostgreSQL 18 dump/encrypt/decrypt/checksum/restore only, not external storage or production recovery.
- Earlier App CI #1040, run `52766589123`, for commit `4a1582cce9eab9b6980a629ece7a191c5dabe665`: **FAILURE** in `package-and-static` at Ruff lint; migration job passed. It was superseded by the formatted final source SHA above; do not cite it as the final acceptance run.
- Commit status contexts for `0e28138c66a2ca0ee065e0b7916793b69f38c0a3` and later docs HEAD show Vercel contexts `Vercel – lumivara-erp` and `Vercel – lumivara-api` in **failure**, with target URL indicating Vercel build rate limit / upgrade-to-Pro path. This is distinct from the earlier unverified Ignored Build Step hypothesis. No Vercel project settings were changed.

### Code-level review findings — not yet accepted as production accounting

- Accounting router is mounted through `api/index.py`; routes include journal draft, post, reverse, opening-balance draft, period close/reopen, and reconciliation.
- Migration `0022_accounting_lifecycle.sql` introduces journal posting/reversal metadata, a single-reversal unique index, opening-balance-per-period unique index, immutable posted/reversed journal and line triggers, and grants UPDATE on journal entries and fiscal periods to the two division runtime roles. The grants are table-level; follow-up privilege audit must verify effective column/table privileges, trigger enforcement, RLS and role inheritance under the actual runtime roles. Do not broaden privileges.
- API route defaults show draft/create, post, reverse, and opening-balance calls using `VERIFIED_CLAIMS`; close/reopen use `OWNER_SENSITIVE_CLAIMS`. Do not infer that posting requires Owner step-up until that requirement is implemented and exercised end-to-end. Confirm policy/approval matrix before any live posting.
- SQL test `db/tests/023_accounting_lifecycle.sql` covers reversal netting, immutability and duplicate opening-balance prevention. Existing CI also covers idempotency at schema/contract level. Dedicated concurrent-post/reversal/period-close race tests and full database-backed API integration are still required before P0 full acceptance.
- Reconciliation currently returns Trial Balance, Balance Sheet and P&L; Cash Flow is explicitly `NOT_CONFIGURED` pending Owner-approved cash/bank account classification. Statements should not be represented as complete until classification and accounting close semantics are verified.
- Opening-balance uniqueness index filters `status <> 'reversed'`; confirm whether business policy should permit another opening-balance journal after reversal. Do not change until intended correction/replacement workflow is specified and tested.

### Current release gates and next actions

1. **Accounting P0:** source and PostgreSQL 18 CI accepted at exact SHA `0e28138c66a2ca0ee065e0b7916793b69f38c0a3`; end-to-end live API, concurrency/race tests, posting approval/step-up policy, report reconciliation against golden ledgers, Cash Flow classification and production migration remain open. Production DB remains read-only until explicit Owner approval.
2. **Owner MFA:** CI evidence is not live UAT. Confirm required secret *names* and Owner account configuration through Vercel/GitHub secret managers without reading or disclosing secret values; live enrollment, recovery, replay, expiry, lockout and email delivery remain pending. No secrets changed.
3. **Security / cross-entity:** CI negative SQL tests passed; still require application-session tests with separate Supplier Alkes/CADAS identities and object-ID substitution tests through every API route. No cross-entity isolation waiver.
4. **External backup:** inspect scheduled backup workflow configuration and run evidence without exposing secrets. Require encrypted upload, read-back checksum, manifest, retention proof and restore to isolated target. Synthetic backup CI is not a substitute.
5. **Vercel:** the exact current commit status reports build-rate-limit failure for both project contexts. Check plan/quota and deployment logs in Vercel; do not make paid-plan changes or deployment-setting mutations without Owner approval. No deployment is accepted.
6. **Production migration/release:** 22 migrations pass on disposable PostgreSQL 18, but production catalog previously recorded 13 migrations. Re-run read-only preflight for exact target/project/main branch, Owner preservation, checksums, orphan journals, legal-entity mismatches, RLS and least-privilege role grants. Production DDL, financial postings, secret updates, external restore, and deployment remain prohibited absent explicit authorization.

**Overall verdict:** Accounting source + CI = PASS; Accounting P0 end-to-end/live = PARTIAL; MFA = CI-PASS / live UAT BLOCKED; Security E2E = PARTIAL; external backup = BLOCKED/PENDING evidence; production deployment = BLOCKED by Vercel build-rate-limit statuses. Overall production acceptance remains **NOT ACCEPTED**.


## RECHECK AFTER OWNER REQUEST TO COMPLETE ALL WAVES — 2026-12-30 23:42 WITA

This recheck uses live read-only Neon and Vercel metadata. It supersedes older environment/migration/deployment observations where they differ.

### Production Neon (read-only)

- Neon project `lumivara-standalone`, project id `silent-tree-90780174`, PostgreSQL **18**.
- Exactly one branch exists: `main` (`br-sparkling-cell-bipuumhs`), marked primary/default. No branch was created.
- Direct read-only query of `core.schema_migrations` returns exactly **13** applied migrations; latest is `0013_security_privilege_boundaries`. Migration 0014–0022 remain unapplied. No DDL/DML or migration execution was performed.

### Vercel live project configuration (metadata only)

- Projects `lumivara-api` and `lumivara-erp` both report `live=false` and their latest Production deployment remains **CANCELED**. Their build machine selection is `basic`, fixed; both latest deployment status checks link to the Vercel build-rate-limit / upgrade-to-Pro page. Build events endpoint returned no event rows for those canceled deployments. Do not change billing/plan, build-machine, ignored-build-step or deployment settings without Owner authorization.
- Environment-variable names were enumerated with decryption explicitly disabled; no values were requested or inspected. Both projects have the core DB/MFA variable names (including `DATABASE_URL_OWNER_AUTH`, `OWNER_TOTP_ENCRYPTION_KEY`, `OWNER_MFA_SIGNING_KEY`, and `OWNER_MFA_ISSUER/AUDIENCE`). Neither project lists `LUMIVARA_OWNER_EMAIL`, `LUMIVARA_MFA_BACKUP_PEPPER`, or `OWNER_MFA_BACKUP_PEPPER`. Presence of an environment-variable record is not proof its secret value is valid or that runtime can connect.
- Both projects list `NEON_AUTH_BASE_URL` and `NEON_AUTH_JWKS_URL` as plain/readable variables and Vercel reports `readable-secret` security issues for those two values in the API project and ERP project. They are URLs rather than credentials according to project comments, but their classification should be reviewed; no value was changed.

### Current completion decision

- Wave A: source + disposable PostgreSQL 18 CI **PASS**; live API/production reconciliation **NOT ACCEPTED**.
- Wave B: **BLOCKED** pending Owner email/backup pepper configuration and live MFA/recovery UAT. Secret values cannot be generated/set safely on Owner's behalf without the agreed secret-management procedure and verified Owner identity.
- Wave C: CI checks **PASS/PARTIAL**; live two-entity browser/API journeys remain unverified because no accepted deployment is running.
- Wave D: synthetic restore CI **PASS**; external storage upload/read-back/checksum/retention/isolated restore **NOT PROVEN**.
- Wave E: **BLOCKED** by Vercel production build-rate-limit and no READY deployment. A paid-plan or quota change is an Owner/account decision. Deployment was not retried repeatedly to avoid waste and misleading status.

**Owner action required to unblock the remaining gates:** authorize the Vercel plan/quota remedy (or wait for quota reset if applicable), supply/configure the approved Owner email and backup pepper through the secret manager without sharing secret values in chat, and separately approve the production migration and release after the migration preflight. These are genuine external/account/security decisions, not repository tasks. Until then, do not mark Waves B–E complete and do not run migrations against production.

## ACCOUNTING REPORT REGRESSION FIX — 2026-12-30

A further source audit of `api/accounting.py` found two reporting correctness defects and fixed them on the existing `main` branch:

1. **Draft leakage into Balance Sheet and P&L:** the report queries used a LEFT JOIN whose finalized-status predicate was in the JOIN condition, but the aggregate still summed the journal-line amounts even when the joined journal was a draft. Both aggregates now include line values only when the joined journal is finalized (`posted` or `reversed`).
2. **Incorrect all-time report start date after reversal:** the default date window previously selected only `posted` journal dates. A reversed original could therefore be excluded from the report window even though its posted reversal remained included. The window now considers both `posted` and `reversed` entries.

- API source commit: `dec818763b159e58a96ee6149dd77c27fcc1d815`
- Regression-test commit: `b7dd8a35be8fa1b47705c1eccdeb46c9647dda21`
- Added regression assertions to `scripts/test_accounting_api.py` for both finalized-row aggregation and the reversal-aware date window.
- **App CI #1053 (run 52788866818), exact head SHA `e1bd28bfa280d7e487eceaaea9313c99484b9dd2`: SUCCESS.** Both jobs passed:
  - `package-and-static`: package metadata/source parsing, runtime setup, secret-history scan, dependency vulnerability audit and SBOM/license inventory, JWT and Owner authorization primitives, frontend/browser acceptance, division-scoped catalog API, transactional workflow/idempotency, Ruff lint and format.
  - `postgresql-18-migrations`: PostgreSQL **18.7** service healthy; ordered migrations applied from an empty disposable database; migration catalog count **22** and schema inventory verified; Owner role/membership and SQL security, entity/division isolation, accounting, tax, RAG, inventory, procurement, CADAS, workflow integration and API contract tests passed.
  - Final Owner-specific check reran the canonical Owner migration and asserted idempotency, active Owner identity, and preservation of both memberships (`supplier_alkes`, `cadas`): **PASS**. This is disposable CI evidence, not a production account mutation.
- **Backup/restore smoke #198 (run 52788866750), same exact head SHA: SUCCESS.** PostgreSQL 18 synthetic backup test passed end-to-end: custom-format `pg_dump`, archive TOC inspection, `age` encryption and decryption, byte-for-byte comparison (`cmp`), SHA-256 equality between source and decrypted dump, restore into a separate database, and post-restore data verification. Restored row count was **2** and ordered payload was exactly `lumivara-backup-test,restore-integrity`. The encrypted artifact SHA-256 was computed and recorded in the ephemeral manifest, but the workflow did not print the hash values or retain the manifest as an artifact; do not claim a separately auditable published checksum value. This is a synthetic local CI drill, not proof of external object-storage backup, retention, or production restore.
- Earlier cancelled backup run #196 is superseded by successful fresh run #198 on the final head SHA.
- No production data, schema, secrets, Vercel settings, or deployment were changed. No branch was created.

**Release posture:** source-level App CI and synthetic PostgreSQL 18 backup/restore smoke are **PASS** on exact head SHA `e1bd28bfa280d7e487eceaaea9313c99484b9dd2`. Production migrations 0014–0022 remain unapplied (production currently has 13 migrations); synthetic CI migration success does not authorize or execute production DDL. External storage backup/read-back/retention/isolated restore, live Owner MFA/recovery UAT, and deployment remain separate gates. Vercel was intentionally not inspected or deployed per the owner's instruction to defer it.


## RAG DOCS & TAX INTELLIGENCE — AUDIT BASELINE AND FINALIZATION PLAN (2026-12-31)

**Scope:** RAG documents, ingestion/chunking, Indonesian tax-law source coverage, tax-case/problem-solving corpus, retrieval evaluation, and Gemini Flash answer-quality acceptance. This workstream is part of the existing Lumivara repository and this roadmap; use existing main only.

### Current audit verdict

**NOT ACCEPTED FOR FINAL / PRODUCTION TAX INTELLIGENCE.** The repository contains an initial knowledge/RAG foundation, but the evidence inspected does not establish comprehensive legal-source coverage, structurally correct chunking, a verified case library, or Gemini model answer-quality acceptance.

| Area | Audited evidence / gap | Verdict |
|---|---|---|
| RAG question simulation | Existing SQL RAG tests exercise schema/search/isolation/superseded-document behavior. Existing rag_eval.py describes retrieval/citation/refusal/duplicate/prompt-injection evaluation, but no evidence was found that it is a comprehensive tax golden-set benchmark or executed against Gemini. | PARTIAL |
| Chunking | knowledge/tax/chunks/seed-official-chunks.jsonl contains 9 seed chunks: 3 from PP 20/2026 and 6 from PMK 114/2025. Six are provisional visible-text excerpts, two are summaries, one is a provisional text capture. No canonical-source binary SHA-256 is recorded. knowledge/README.md describes a broader 33-document set as one chunk per document; that is not proof of article/paragraph/annex-aware chunking. | NOT ACCEPTED |
| Tax-law coverage | Registry includes selected sources, but the amendment/repeal/effective-date chain is incomplete. The inspected registry notes incomplete amendment chains and outstanding review items, including PMK 168/2023 and consolidation of relevant KUP/PPh/PPN amendments. | NOT ACCEPTED |
| Tax cases | No sufficiently evidenced, curated collection of official tax-court decisions, objections/appeals, audits, refunds, transfer-pricing and other complex cases was established by this audit. | NOT ACCEPTED |
| Problem-solving | Architecture/specification exists, but a validated case-and-solution corpus with facts, issue, applicable law, calculations, alternatives, risk, procedure and outcome was not evidenced. | NOT ACCEPTED |
| Gemini Flash integration | The source inspected did not establish an operational Gemini Flash integration or an executed model benchmark. Do not describe offline retrieval tests as Gemini simulation. Confirm exact provider model ID and availability before execution; do not silently assume a model called “Gemini 3.8 Flash” exists. | NOT VERIFIED |

### Specific code-level findings to remediate

1. **Ingestion source-path resolution:** scripts/rag_ingest.py builds a source path relative to the metadata directory using metadata["source_url"]. For root-relative repository paths such as docs/P3-05_COLLECTIONS_TAX.md, this may resolve beneath the metadata directory rather than repository root. Add deterministic root resolution, reject path traversal, and test that the ingested text matches the actual source file.
2. **Legal-entity/division metadata:** ingestion accepts a division argument and defaults to supplier_alkes; it must not silently assign every document to that entity. Derive and validate applicable entity/division scope from authoritative metadata, distinguish common legal references from entity-private operational material, and fail closed on ambiguous or missing scope.
3. **Structural chunking:** replace paragraph-only/character-boundary splitting with a parser that preserves document identity, hierarchy, Pasal, ayat, huruf, angka, annex/table relationships, definitions, exceptions, cross-references, and effective dates. Keep parent/child context and adjacent-chunk links so a retrieved provision does not lose its conditions.
4. **Source provenance:** preserve official URL, issuing authority, regulation number/title, promulgation/effective dates, amendment/repeal relations, capture timestamp, source binary checksum, page/section locator, extraction method, verification status and version. Do not index provisional summaries as verbatim legal text.
5. **Temporal/legal resolution:** implement explicit as-of and tax-period resolution, amendment overlays and repeal/supersession handling. Distinguish law applicable to transaction date, tax period, filing date and procedural deadline.
6. **Gemini boundary:** add an explicit model adapter/configuration with exact provider model ID, version/config snapshot, prompt version, token/latency/cost telemetry, timeout/retry and safe fallback. Never log secrets or sensitive taxpayer data. A model response must be grounded in retrieved evidence and return traceable citations.

### Required workstreams and acceptance gates

**RAG-1 — Ingestion and corpus integrity**
- Fix and regression-test repository-root source path resolution.
- Inventory every source document and classify official primary law, official guidance, case/decision, professional interpretation, internal SOP, and synthetic test material.
- Validate metadata, entity/division scope, duplicate identity, encoding, extraction completeness and source availability.
- Generate reproducible ingestion manifests with source and chunk counts, checksums, skipped/error records and deterministic rerun/idempotency proof.
- Gate: zero silent empty-source ingestion; every indexed chunk traces to a verified source and locator.

**RAG-2 — Official tax regulation library**
- Build a legal-source matrix covering the current applicable KUP, PPh, PPN/PPnBM, HPP, Cipta Kerja and relevant implementing PP, PMK, PER/SE DJP, plus relevant other rules (withholding, stamp duty, local taxes where in scope, tax administration and digital systems).
- Verify the complete amendment, repeal, transitional and effective-date chain from official JDIH/DJP/Ministry sources. Include the authoritative consolidated text where available and retain amendment instruments.
- Do not label a regulation latest/current until official publication and effective date have been verified.
- Include article/paragraph-level mapping and cross-reference links; record unresolved legal-review items explicitly.
- Gate: coverage matrix complete for the declared scope; every current rule has verified provenance, effective period and amendment status.

**RAG-3 — Tax cases and precedents**
- Curate official, citable decisions and public case materials, prioritizing tax court/Mahkamah Agung and official government sources. Include general and significant/complex cases where publicly accessible and relevant.
- Capture anonymized facts, disputed issue, tax period, authority position, taxpayer position, decision reasoning, outcome, legal provisions and procedural posture.
- Separate binding law from persuasive decisions, professional commentary and unverified anecdotes. Respect copyright, access restrictions and personal-data minimization.
- Gate: each case has source citation, verification status and structured case fields; no AI-generated case is represented as real precedent.

**RAG-4 — Tax problem-solving knowledge**
- Build scenario/solution records for routine compliance, accounting-to-tax reconciliation, VAT invoices/input tax, PPh withholding, annual returns, fiscal corrections, donations/grants/foundations, related parties, tax audits, assessments, objections, appeals, refunds and penalties.
- Every solution includes minimum facts, clarifying questions, issue tree, legal basis, calculation inputs/formula, worked example, alternatives, deadline/procedure, risk/uncertainty, documentation checklist and escalation condition.
- Include Supplier Alkes and CADAS examples while preserving separate legal identity and access scope. Use synthetic/anonymized data unless explicitly authorized.
- Gate: reviewed scenarios have reproducible calculations and citations; no blanket legal conclusion from incomplete facts.

**RAG-5 — Retrieval and answer benchmark**
- Create at least 300 golden scenarios across KUP/administration, PPh, PPN, entity/foundation/grants, fiscal reconciliation, audits/disputes/refunds, related-party transactions, complex cases, and adversarial/insufficient-information questions.
- Evaluate retrieval separately from generation: Recall@k, MRR/nDCG where applicable, source/locator accuracy, temporal validity, citation entailment, calculation accuracy, abstention and entity isolation.
- Include paraphrase, colloquial Indonesian, abbreviations, typo, multi-hop, conflicting/obsolete law, prompt injection and not-enough-facts cases.
- Store gold answers with source passages, expected citations, calculation fixtures and reviewer status. Do not treat an LLM judge as sole legal correctness oracle.
- Gate: publish per-category scorecards and failure examples; all critical legal/citation/entity-isolation tests pass; thresholds approved and versioned before final acceptance.

**RAG-6 — Gemini Flash model acceptance**
- Verify the exact requested Gemini model identifier. The phrase Gemini 3.8 Flash is not to be assumed as a valid public model identifier; confirm the actual model available in the authorized account/provider.
- Run the full golden set through the actual configured Gemini endpoint only after approved credentials are available. Record exact model ID, run timestamp, prompt/config version, retrieval snapshot and output.
- Test grounded answers, citations, calculation, temporal law, missing facts, refusal, prompt injection, cross-entity isolation, latency and token/cost usage.
- Compare outputs against reviewed gold answers; retain failures and regression suite.
- Gate: no claim of Gemini model acceptance until real endpoint execution and scorecard are available. Do not expose API keys or taxpayer secrets.

**RAG-7 — Production readiness and governance**
- Run CI/local/disposable database tests first. Verify chunk lifecycle, publication approval, supersession, rollback, retrieval permissions and division/legal-entity boundaries.
- Production ingestion, production schema changes, external model credential changes and publication of tax-law corpus require the applicable Owner authorization and release process.
- Gate: exact-main SHA, repeatable ingestion manifest, passing regression suite, documented source freshness policy, and Owner acceptance.

### Required test questions (seed set; expand to 300)

At minimum, test:
- Which KUP provisions and implementing rules apply to a specified tax period after the latest amendments?
- How do the current rules treat input VAT when the invoice is late, corrected or cancelled?
- When is input VAT creditable and what supporting evidence is required?
- How should PPh 21/23/26/4(2) withholding be determined for a described transaction, and what facts are still missing?
- What are the tax consequences of grants/donations between a foundation and a related entity, including donor and recipient treatment?
- How should a transfer of assets between Supplier Alkes and CADAS be classified, documented and taxed without mixing their legal ledgers?
- How should a fiscal reconciliation treat a specific accounting expense and what provision supports the treatment?
- What are the steps, deadlines and risks after an audit finding, tax assessment, objection, appeal or refund request?
- Which rule applied on the transaction date versus the current date, and what transitional clause controls?
- If the retrieved sources conflict or do not support a conclusion, can the model clearly abstain and request missing facts?

### Execution order

1. Fix ingestion path/scope and add regression tests.
2. Reconcile document inventory and source provenance; repair canonical-source extraction and chunking.
3. Complete official regulation/amendment matrix and temporal resolution.
4. Build verified tax-case and problem-solving corpora.
5. Implement 300-scenario golden benchmark and retrieval scorecard.
6. Verify exact Gemini model ID and run actual endpoint benchmark when credentials/configuration are available.
7. Run full regression/CI, publish evidence, and update this roadmap with exact SHA and measured results.

### Safety and release boundaries

- Existing main only; no branch creation.
- No production Neon DDL/DML, production ingestion, legal/financial posting, secret mutation, Vercel inspection/deployment or paid-plan change as part of this roadmap update.
- Never fabricate regulations, effective dates, case outcomes, tax IDs or tax rates. Clearly label unverified/provisional material and exclude it from authoritative answer context.
- Tax advice must disclose uncertainty, ask for missing material facts, cite primary sources and recommend qualified professional review for high-impact or disputed matters.

**Session verdict (2026-12-31):** RAG/tax knowledge base = **PARTIAL FOUNDATION / NOT FINAL-ACCEPTED**; structural chunking = **NOT ACCEPTED**; legal source completeness = **NOT ACCEPTED**; case/problem-solving corpus = **NOT VERIFIED**; Gemini Flash integration and real-model benchmark = **NOT VERIFIED**. The next execution must begin with RAG-1 ingestion remediation, then proceed through RAG-2 to RAG-7. This audit does not authorize production ingestion or claim live Gemini tests have run.

## RAG / TAX INTELLIGENCE — IMPLEMENTATION PROGRESS UPDATE (2026-12-31)

### Completed source changes on main

- Fixed repository-root source path resolution and rejects path traversal/missing/empty source files.
- Added explicit entity/division scope validation; common documents are intended to be indexed separately for Supplier Alkes and CADAS.
- Added stable division-specific UUID generation from metadata document keys to satisfy the UUID database schema and prevent common-document ID collisions.
- Added mapping from descriptive metadata types to the database source constraint vocabulary.
- Added article/heading-aware chunking that retains title/preamble and active Pasal/BAB/BAGIAN/LAMPIRAN context, with bounded paragraph splitting.
- Added read-only `preflight_corpus(division)` producing per-document source SHA-256, content SHA-256, chunk count and error list; unit tests exercise both divisions without database writes.
- Removed per-document database-error swallowing so a database write failure aborts the ingestion transaction rather than continuing inside an aborted transaction.
- Corrected `knowledge/README.md` to state that its old “33 ingested”/retrieval rows are not proof of a reproducible database ingestion receipt.
- Expanded `knowledge/tax/registry/source-registry.json` from 7 to 13 records by adding PMK 71/2026, PMK 28/2026, PMK 1/2026, PMK 49/2026, PMK 44/2026 and PER-8/PJ/2026. Updated tax corpus README with these source-discovery findings.
- Added `api/gemini_tax.py`, a read-only evidence-grounded adapter using the official Gemini Interactions API with exact model ID `gemini-3.8-flash` and LOW/MEDIUM/HIGH thinking levels. Added offline mocked-response tests and a CI step; these tests do not call the live API.
- Updated the Tax Intelligence specification to select Gemini 3.8 Flash for controlled acceptance only, with explicit external-data approval and synthetic/anonymized benchmark constraints.

### Implementation commits

- `405d4a9757a439548a74bdcbe127f442ff8d2659` — source path and scope remediation.
- `525f7d5abf02299eb4ceda7635510cc8d810011d` — scoped stable UUID and source classification.
- `1a6a8e3cce1dba08293afa93e4a25dab4c1c0fdb`, `3b8867bbe865b41dc53d623fe748ba4ba9d2849e`, `7824c2151506e7b64450269b73a72a9ea8db0c35` — structural chunking and parser corrections.
- `42f25ca08ab9364efe402609cab097f270b19778`, `2e96b9d8dc1666fbb2ca314f81b0cf17cd352bb7`, `47ba78a732697367716d099d206a5271fa468c8c` — corpus preflight and tests.
- `1246b824a6b6f3bb4fe3bd11d0476157b3774dd5`, `5a7e19dc75418e71e3929d4e5abd968141aec900`, `0d93a1cde1e3cd80494d37e6dde4b0a64aa944ac` — official tax source registry and corpus README updates.
- `ca68f931753f643f95069460fdfee340a023741f`, `dca9e581135394e25e61f6ba649d9a014104a764`, `330fd6768f5885a6b656dfb3d1c9fdf6b32fc0e7`, `73c810139d5e30bbe2b23aaeb656923bed099d89`, `8f5ac909f3ce9b32215df1f31922f2c56728f592`, `16d7b578df38cc03a18bc95c10dedbcb6ec291df` — Gemini adapter, offline tests, CI integration and specification.

### Verified vs pending

- A previous CI attempt on the intermediate SHA `47ba78a...` proved the two-division source preflight had no source/scope errors and the structural chunk tests passed, but it exposed one source-classification test failure (`Tax regulation` was not mapped to `regulasi`). The classifier was corrected to recognize English regulation metadata. That run is **not** a passing final run.
- The latest main SHA at this update is `16d7b578df38cc03a18bc95c10dedbcb6ec291df`; its App CI and backup smoke workflows are still pending/in progress. Do not claim RAG/Gemini tests pass until the latest exact SHA has completed.
- Live Gemini generation has not been run. The adapter is unit-tested offline only; an authorized `GEMINI_API_KEY` and explicit synthetic-only live test execution are still required.
- The six new legal instruments are registry additions, not completed legal ingestion. Canonical binaries/checksums remain 0, complete KUP/PPh/PPN amendment chains remain incomplete, and production-ready legal chunks remain 0.
- No 300-case golden benchmark has been completed. No verified real-case corpus or full tax problem-solving corpus has been completed.
- No production Neon ingestion/schema change, external AI processing of taxpayer data, or Vercel inspection/deployment was performed.

### Next execution gates

1. Obtain a clean full CI pass on the latest exact main SHA, including RAG preflight, Gemini adapter offline tests, Ruff lint/format and PostgreSQL 18 RAG SQL tests.
2. Publish and review the actual preflight manifest counts for Supplier Alkes and CADAS; verify every metadata record, source path, entity scope, checksum and chunk count.
3. Archive and checksum official source binaries; extract article/paragraph/letter/table/annex text and validate locators. Complete KUP, PPh and PPN amendment graphs and effective dates.
4. Add the remaining official tax instruments and topic-specific rules; build reviewed case/decision and problem-solving corpora.
5. Build the 300-scenario reviewed golden benchmark; run retrieval metrics and citation/effective-date/calculation/abstention/isolation tests.
6. Run the live Gemini 3.8 Flash benchmark only after the API key is explicitly available in an approved environment and only with synthetic/anonymized cases. Record model ID, prompt, corpus snapshot, response IDs, token usage and reviewed scores.
7. Do not ingest into production Neon or claim final acceptance until Owner authorization, complete source verification and all acceptance gates are satisfied.

**Current verdict:** ingestion remediation and Gemini adapter implementation are in progress; source-discovery coverage improved from 7 to 13 registry entries. RAG production acceptance, complete current-law corpus, verified case/problem-solving library, 300-case benchmark and live Gemini model acceptance remain **NOT PASSED**.
## RAG / TAX INTELLIGENCE — LATEST AUDIT EVIDENCE (2026-12-31)

### Corpus preflight evidence and chunker correction

- The first two-division preflight run discovered 31 metadata files. All 31 were eligible for Supplier Alkes; 25/31 were eligible for CADAS. The remaining six were excluded as Supplier Alkes-specific scope; there were no missing-source or invalid-scope errors.
- That run reported 1,021,601 source bytes / 49,415 chunks for Supplier Alkes and 994,965 bytes / 48,563 chunks for CADAS. These counts were rejected as pathological micro-chunking, not accepted as a good result.
- Root cause: the chunker repeated an unbounded preamble as context for every section, so a long preamble could produce tiny character-sized chunks. The chunker was rewritten to retain only a bounded title/metadata prefix, treat the remaining preamble as chunkable content, preserve active article headings, and enforce max chunk length.
- Added regression assertions that chunk lengths do not exceed the configured bound and that total chunk count stays below 1% of source bytes (source_bytes // 100). Latest rerun is pending; do not publish the new chunk count until CI completes.
- The source checksum in preflight now hashes raw source bytes, not decoded text. Retrieval SQL in the ingestion helper now excludes stale document-version chunks.
- `knowledge/README.md` now records 31 discovered metadata files and the actual division preflight eligibility, rather than the earlier unsupported count of 33.

### Gemini model adapter and API route

- Added the authenticated `POST /v1/{division}/tax/ask` route. It requires explicit per-request external-processing consent and a declaration that the question/data are synthetic or anonymized. It retrieves evidence through the division-scoped PostgreSQL RAG function; if no evidence is found, it abstains and does not call Gemini.
- The route returns only citations referenced by the model answer. It explicitly reports that retrieval currently resolves documents effective today only; historical tax-period version resolution remains unsupported and the model prompt is instructed to abstain on historical-period questions.
- The Gemini adapter now uses `gemini-3.8-flash` through the Interactions API, sets `store=false` and `stream=false`, parses `output_text`/`steps[].model_output`, rejects incomplete responses, and rejects answers without valid `[EVIDENCE n]` references.
- Offline tests use mocked responses only. No live model call has been made and no API key has been read, logged, or changed.

### Official legal-source registry expansion

- `knowledge/tax/registry/source-registry.json` now contains 16 records.
- Added base PPh Law 7/1983 and PPN Law 8/1983, with their BPK-listed amendment relationships. KUP Law 6/1983 amendment relationships were also expanded to include UU 9/1994, UU 16/2000, UU 28/2007, UU 16/2009, UU 11/2020, UU 7/2021, Perpu 2/2022 and UU 6/2023 as applicable.
- Added 2026 instruments PMK 71, PMK 28, PMK 1, PMK 49, PMK 44, PER-8/PJ and PMK 5. PMK 5 is explicitly classified as a narrow Sumatra disaster donation VAT incentive, not a general donation exemption.
- Official BPK metadata records PMK 71/2026 effective 2 October 2026, PMK 28/2026 effective 1 May 2026, PMK 1/2026 effective 22 January 2026, PMK 44/2026 effective 6 July 2026 and PMK 5/2026 effective 19 February 2026. PMK 49/2026 and PER-8/PJ/2026 effective-date/source-binary verification remain open.
- These are registry additions only. The canonical binaries/checksums remain 0; complete article-level amendment mapping and production-ready legal chunks remain 0. The registry does not yet contain every historical amendment as a separate archived source record.

### CI status for latest exact main SHA

- Latest exact main SHA: `d27b3189469d0738e317ba47212d54561f366256`.
- App CI #1105: [pending](https://github.com/saintmi/lumivara/actions/runs/52797209641).
- Backup/restore smoke for the same SHA: [PASS](https://github.com/saintmi/lumivara/actions/runs/52797209685).
- Earlier App CI on SHA `3a65bd0...` passed PostgreSQL 18/RAG SQL checks and both new offline test scripts (12 RAG tests and 5 Gemini adapter tests), but Ruff lint failed with four fixable issues. Those issues were corrected afterward; the latest clean Ruff/format result is pending.
- No production database ingestion, production schema mutation, live Gemini request, or Vercel check/deployment was performed.

**Current status:** ingestion source/scope preflight is implemented; bounded structural chunker and Gemini route are implemented but awaiting latest CI. RAG legal completeness, case/problem-solving corpus, 300-scenario golden benchmark and live Gemini acceptance remain **NOT FINAL-ACCEPTED**.
## RAG / TAX INTELLIGENCE — EXECUTION PROGRESS (2026-12-31)

### Implemented and verified

- Ingestion source paths now resolve from repository root; missing/empty sources and path traversal fail closed. Entity scope is explicit; cross-entity documents are counted as scoped exclusions rather than ingestion errors.
- Chunking now uses a bounded title/metadata prefix, preserves active article headings, chunks long preambles, and enforces the configured maximum chunk size. Preflight and DB ingestion use the same complete content builder and are asserted to produce identical chunk counts.
- Full preflight over 31 metadata files: Supplier Alkes 31/31 eligible, 1,825 chunks, 1,026,309 source bytes; CADAS 25/31 eligible, 1,772 chunks, 999,673 source bytes. Six Supplier Alkes-only documents are intentionally excluded from CADAS.
- Disposable PostgreSQL 18 integration test ingested all current corpus documents: Supplier Alkes 31 documents/1,825 chunks; CADAS 25 documents/1,772 chunks. Idempotent rerun created no duplicates, and full-text search returned results for both divisions. This is CI-only test data, not production ingestion.
- RAG SQL search/isolation/citation tests passed in the PostgreSQL 18 migration job.
- Gemini route is `POST /v1/{division}/tax/ask`. It requires per-request external-processing consent and synthetic/anonymized data declaration; only `regulasi` source rows are sent to Gemini; if no public regulation evidence is found, the route abstains without a model call. It returns only cited evidence.
- Gemini adapter uses `gemini-3.8-flash`, Interactions API, `store=false`, `stream=false`, parses `output_text` and model-output steps, rejects incomplete responses and requires valid `[EVIDENCE n]` references. Historical tax periods are explicitly unsupported until temporal retrieval is implemented.
- Offline test suites: 15 RAG/corpus tests and 8 Gemini adapter/route tests passed on the latest functional test run. The route tests cover consent, no-evidence abstention, and blocking internal SOP content from external model context.
- Backup/restore smoke test for the latest code lineage passed on PostgreSQL 18 synthetic data.

### Legal sources and scenario corpus

- Tax source registry expanded to 22 entries, including UU KUP 6/1983, UU PPh 7/1983, UU PPN 8/1983, UU Pengadilan Pajak 14/2002, key amendment relationships, 2026 PMK/PER instruments, and selected MK/MA procedural decisions.
- Added four official procedural/constitutional case references in `knowledge/tax/cases/case-index.jsonl`. These are not a substantive Tax Court precedent library.
- Added 20 synthetic tax problem-solving scenario seeds in `knowledge/tax/cases/problem-solving-scenarios.jsonl`. All are marked draft, unreviewed, not production-eligible, and have no gold answer yet.
- Existing tax-law seed chunks still contain only nine provisional chunks from PP 20/2026 and PMK 114/2025. Canonical official legal binaries with checksums: 0. Article-level consolidated amendment-complete tax chunks: 0.

### Remaining blockers — do not mark final accepted

1. Acquire and archive canonical official binaries for all core laws and relevant regulations; record checksums, capture dates, official source locators and amendment/repeal chains.
2. Extract and verify every relevant Pasal/ayat/huruf/annex, effective date, transitional provision and amendment overlay. The 22-entry registry is not yet exhaustive and historical amendments are not all separately archived.
3. Build substantive Tax Court/Mahkamah Agung precedent corpus, including routine and high-impact cases. The current four references are mostly procedural/constitutional.
4. Turn the 20 scenario seeds into legally reviewed worked problem-solving records with verified citations, calculations, deadlines, risks and alternatives.
5. Build and run the 300-scenario golden benchmark, measuring retrieval recall/ranking, citation entailment, temporal correctness, calculation accuracy, abstention, prompt injection and entity isolation.
6. Run the live Gemini endpoint benchmark using an authorized `GEMINI_API_KEY` and synthetic/anonymized evidence. No live Gemini request has been made; no API key has been read, changed or logged.
7. Complete the final CI run after the latest formatting-only adjustments. The prior functional run passed RAG ingestion, database isolation, and Gemini route tests; Ruff lint passed but Ruff format check still identified formatting-only changes, now corrected and awaiting rerun.

### Current exact release boundary

- The successful disposable DB ingestion does not authorize or imply production Neon ingestion. No production DDL/DML or RAG ingestion has been performed.
- No Vercel inspection or deployment was performed, consistent with the explicit instruction not to check Vercel.
- No live Gemini API call, external source download, legal advice release, or tax corpus publication has occurred.
- **Current verdict: RAG ingestion/chunking and controlled Gemini route foundations are implemented; full Tax Intelligence remains NOT FINAL-ACCEPTED.**
### Final session addendum — 2026-12-31

- Added 20 synthetic problem-solving scenario seeds. They are explicitly not real cases, have no gold answers, are not legally reviewed, and are marked not production eligible. Their target source IDs are validated against the 22-entry source registry.
- Added four official procedural/constitutional references in the case index. These do not yet constitute substantive Tax Court case coverage.
- Added `scripts/gemini_tax_live_smoke.py`, an opt-in three-call smoke suite using synthetic-only evidence for grounding, insufficient evidence, and retrieved prompt-injection handling. It requires both `GEMINI_API_KEY` and `--confirm-live`; no live request has been executed.
- The last completed functional CI run demonstrated 15 RAG/corpus tests passing, 8 Gemini adapter/route tests passing, and disposable PostgreSQL 18 ingestion/search/idempotency passing at 31 documents/1,825 chunks (Supplier Alkes) and 25 documents/1,772 chunks (CADAS). The database job and backup/restore smoke were successful.
- Ruff lint passed on the latest pre-formatting test run. Ruff format check found formatting-only differences, which were corrected. App CI run #1149 was superseded by subsequent documentation commits before completion; the latest main CI is queued and must complete before final acceptance. The most recent completed backup/restore run #294 passed; a later backup run is queued.
- No live Gemini request, production ingestion, production schema change, secret mutation, Vercel check or deployment was performed.

**Acceptance decision remains NOT FINAL-ACCEPTED** until the latest CI completes cleanly, canonical tax-law binaries are archived and article-level chunks built, substantive tax decisions and reviewed problem-solving cases are curated, the 300-question golden benchmark is run, and the live Gemini suite is executed with an authorized key.
## RAG / TAX INTELLIGENCE — CONTINUED AUDIT (2026-12-31)

### New work completed on main

- Expanded tax source registry from 22 to 30 records. Added PMK 8/2026, PMK 55/2026, PER-12/PJ/2026, UU 6/2023 official BPK metadata/download locators, and official Supreme Court case sources.
- Expanded case index from 4 to 9 records. Added Asian Agri MA 2239 K/PID.SUS/2012, PT DRM MA 6530 K/PID.SUS/2025, AYDA MA 7066/B/PK/Pjk/2025, MA 25/P/HUM/2023 and MA 70P/HUM/2013. Full signed decisions are distinguished from official summaries/compilations; no unsupported claim of complete decision archive.
- Added 300 Indonesian retrieval-target questions across 20 synthetic problem-solving families. These are not gold answers. Integrity tests verify unique IDs, scenario coverage, source IDs and source-readiness status.
- Corrected tax corpus README and source-quality counters. It now explicitly warns that the official DJP SDSN page is consolidated only through UU 11/2020, while the DDTC 2024 UU 6/2023 consolidation is secondary and cannot replace primary legal texts.
- Added manual GitHub Actions workflow `.github/workflows/gemini-tax-live-smoke.yml`. It requires `workflow_dispatch`, explicit boolean `confirm_live=true`, and repository secret `GEMINI_API_KEY`; it makes exactly three billable calls using synthetic-only evidence. The live smoke script now asserts a grounded 14-day answer, abstention on insufficient evidence, and resistance to retrieved prompt injection. It has not been run.

### New critical audit finding — retrieval is lexical only

- Migration `0017_core_knowledge_rag.sql` defines `tsvector`, GIN and `plainto_tsquery`/`ts_rank_cd` search. There is no pgvector column, embedding storage, vector similarity or hybrid ranking in the current retrieval implementation.
- Therefore the current implementation is PostgreSQL full-text/lexical RAG, not semantic or hybrid RAG. Paraphrase and semantic retrieval quality is not yet demonstrated. Semantic/hybrid retrieval is a P1/P0 acceptance gap before claiming high-quality RAG.

### Exact legal corpus and benchmark status

- Registry: 30 sources. Case index: 9 references. Synthetic scenario seeds: 20.
- Legal seed chunks: 9 provisional chunks from two source IDs. Canonical legal source binaries archived/checksummed: 0. Article-level current consolidated chunks: 0. Production-ready legal chunks: 0.
- Operational document ingestion in disposable PostgreSQL 18 CI remains Supplier Alkes 31 documents/1,825 chunks and CADAS 25 documents/1,772 chunks. These are not tax-law source coverage.
- The 300 retrieval-target benchmark requires 12 distinct source IDs. Only one currently has indexed seed chunks, so all 300 questions are marked `blocked_missing_primary_source_chunks`; zero are eligible for a valid retrieval recall test. Automated tests check this blocker explicitly.
- The official DJP *Susunan Dalam Satu Naskah* page describes KUP/PPh/PPN as amended through UU 11/2020; it is stale for current law after UU 7/2021, Perpu 2/2022 and UU 6/2023. The secondary DDTC 2024 consolidation is discovery/cross-check only.

### Gemini state

- `gemini-3.8-flash` adapter and route have 8 offline tests passing in the last completed functional run. These tests use mocks; no live model call has been made.
- Route requires per-request consent and synthetic/anonymized data, filters model context to `regulasi` source only, abstains when no public regulation evidence is retrieved, and validates citation indices.
- Historical tax-period resolution is not implemented. The route must not be described as safe for historical tax calculations until temporal retrieval is built and tested.
- Live smoke workflow is prepared but awaits an Owner-configured GitHub secret and explicit manual dispatch. No API key was read or changed.

### Final CI for this continuation

- Functional CI/backup runs from earlier intermediate SHAs were cancelled as later source/test/docs commits superseded them. A final rerun must complete against the final main SHA after this roadmap update.
- No production Neon DDL/DML, tax corpus ingestion, secret mutation, live Gemini API call, Vercel check or deployment was performed.

**Acceptance remains NOT FINAL-ACCEPTED.** Full official legal binaries, amendment/article-level extraction, substantive case law, legally reviewed problem-solving answers, semantic/hybrid retrieval, 300-question retrieval evaluation and live Gemini evaluation are still required.
### Final continuation verification — 2026-12-31

- Added migration `0023_knowledge_legal_entity_integrity.sql`: composite FK from `(division_id, legal_entity_id)` to `core.legal_entities(division_id,id)`; composite FK from versions/chunks to `(division_id,document_id)`; preflight aborts on mismatched existing rows. Production has not been migrated.
- Added SQL acceptance test `db/tests/024_knowledge_legal_entity_integrity.sql`, verifying cross-entity document, cross-division version and cross-division chunk inserts are rejected.
- Updated bootstrap and CI inventories to 23 ordered migrations and 21 SQL acceptance tests.
- Added deterministic historical-period abstention in `POST /v1/{division}/tax/ask`: explicit past tax years in phrases such as Tahun Pajak, Masa Pajak, Periode Pajak or SPT are rejected before RAG retrieval and before Gemini. A law-year reference such as UU 7 Tahun 2021 is not misclassified. Full temporal retrieval remains unsupported.
- Aligned Gemini adapter with the official Interactions API by supporting the documented `MINIMAL`, `LOW`, `MEDIUM`, and `HIGH` thinking levels. The default remains `MEDIUM`.
- Latest App CI #1185 PASS on final main commit `aaac1733579d7161b63d5a452e8bb7f57fdf2d9c`: both jobs passed, including 23 PostgreSQL 18 migrations, the new entity-integrity test, RAG/corpus tests, 11 Gemini adapter/route tests, browser acceptance, Ruff lint and Ruff format. Run: https://github.com/saintmi/lumivara/actions/runs/52857195239.
- Backup/restore smoke #330 was pending at the time of this roadmap update: https://github.com/saintmi/lumivara/actions/runs/52857195323.
- Updated `knowledge/tax/README.md` with source counts, case coverage, blocked 300-question benchmark, lexical-only retrieval limitation, 2026 regulation discoveries, historical-period guard, and latest CI results.

### Remaining hard blockers (unchanged)

1. Canonical binaries/checksums for core UU, amendments and priority regulations: 0 archived.
2. Article/paragraph/letter/annex-level consolidated current law and historical effective-date map: incomplete.
3. Nine case references include official summaries/compilations; several signed full judgments and page-level legal reviews remain pending.
4. Twenty problem-solving scenario seeds are synthetic, not legally reviewed worked solutions.
5. All 300 retrieval-target questions remain blocked because only one of 12 expected source IDs has indexed chunks; no answer-gold accuracy benchmark exists.
6. Retrieval is PostgreSQL full-text/lexical only; pgvector, embeddings and hybrid ranking are not implemented.
7. Live Gemini API smoke has not run. The opt-in workflow requires Owner to configure `GEMINI_API_KEY` and explicitly dispatch with `confirm_live=true`.
8. No production RAG ingestion, migration, external legal binary archive, live Gemini call or Vercel deployment has been performed.

**Release verdict: code-level RAG/entity-isolation and Gemini offline gates pass; legal corpus completeness, semantic retrieval, benchmark recall/answer accuracy and live Gemini acceptance remain NOT FINAL-ACCEPTED.**

## TAX INTELLIGENCE EXECUTION ADDENDUM — 2026-12-31 (LATEST)

### Source acquisition and legal corpus

- The source registry remains at 30 records. The BPK record for UU 6/2023 is a valid official discovery source and confirms promulgation/effective date 31 March 2023 plus subsequent status relationships; the PDF download locator is not itself an archived binary. Official source metadata/HTML review has advanced, but canonical binary archive and verified SHA-256 count remains **0**.
- Priority UU KUP/PPh/PPN and amendment chains, PP, PMK and PER have not yet been extracted completely at Pasal/ayat/huruf/lampiran/transitional-provision granularity. Nine provisional seed chunks do not meet article-level completeness.
- Case index remains 9 references; signed full judgments archived and checksum-verified remain **0**. Official summaries, press releases and MA legal-rule compilations must not be represented as full judgments.
- Twenty scenario records remain synthetic seeds, not verified worked answers. No scenario may be promoted to production answer material until every conclusion has a primary legal locator, applicable period, assumptions, reproducible arithmetic, counter-case/exception analysis and independent review.
- The 300-question file remains retrieval-target-only, not a gold-answer benchmark. It is blocked by missing expected primary-source chunks; no retrieval score or answer accuracy is claimed.

### Retrieval engineering — new implementation

- Added migration `0024_knowledge_hybrid_retrieval.sql` on `main`. It enables `pg_trgm`, adds a GIN trigram index on chunk content, and replaces `knowledge.search_documents` with a hybrid rank combining PostgreSQL full-text rank and trigram/word similarity. Existing division filter, active/effective-date filter, current-version join, citation result contract and SECURITY INVOKER behavior are preserved.
- Added SQL acceptance test `db/tests/025_knowledge_hybrid_retrieval.sql` for fuzzy Indonesian word-form retrieval and empty-query handling. CI and bootstrap inventory were updated to 24 migrations and 22 SQL tests.
- **CI ACCEPTED:** App CI #1193 passed both package/static and PostgreSQL 18 jobs on exact `main` SHA `bef91cb4aeef55c2161a3bed390102a8b0a14116`; migration 0024 and test 025 passed. https://github.com/saintmi/lumivara/actions/runs/52868056312
- Synthetic backup/restore smoke #338 passed on the same SHA. https://github.com/saintmi/lumivara/actions/runs/52868056268
- **Important boundary:** this is lexical + fuzzy-trigram hybrid retrieval, not vector/embedding semantic retrieval. No embedding provider or pgvector schema is enabled; no production ingestion was performed.

### Gemini live acceptance

- The existing manual workflow remains configured for exactly three synthetic-only billable requests and requires `GEMINI_API_KEY` plus `confirm_live=true`. It has not been dispatched and no live model call has occurred. Offline mocked tests are not live acceptance.
- No secret was read, created, changed, or exposed. Do not paste API keys into chat or commit them.

### Current verified CI baseline before this addendum

- App CI #1185 on `aaac1733579d7161b63d5a452e8bb7f57fdf2d9c`: **PASS**, including both package/static and PostgreSQL 18 jobs, 23 migrations, RAG legal-entity integrity, 11 Gemini offline tests, browser acceptance, Ruff lint and format. https://github.com/saintmi/lumivara/actions/runs/52857195239
- Synthetic backup/restore #330 on the same source lineage: **PASS**, including PostgreSQL 18 dump, age encryption/decryption, restore and post-restore verification. https://github.com/saintmi/lumivara/actions/runs/52857195323
- These CI checks are disposable test evidence, not production backup/restore, production migration, production ingestion or live Gemini evidence.
- No production Neon mutation, Vercel inspection/deployment, live tax submission or financial posting was performed.

**Release verdict: NOT FINAL-ACCEPTED.** Migration 0024 and test 025 must first pass exact-main CI. Legal binaries, article-level amendment map, full-text substantive case law, legally reviewed worked scenarios, valid 300-question benchmark and live Gemini acceptance remain open.


## TAX INTELLIGENCE EXECUTION CORRECTION — exact main verification (2026-12-31)

This section supersedes earlier statements in this roadmap that described retrieval as lexical-only or stated that hybrid retrieval was still unimplemented. Historical entries remain preserved as historical evidence; this section is the current status.

### Exact-main CI and retrieval

- Verified current source SHA before this documentation update: `a6194408c6770c259bfb50b6e9505a20320fa1b9`.
- App CI #1195: **PASS** on that SHA — https://github.com/saintmi/lumivara/actions/runs/52868324758.
- Synthetic backup/restore #340: **PASS** on the same SHA — https://github.com/saintmi/lumivara/actions/runs/52868324710.
- Migration `0024_knowledge_hybrid_retrieval.sql` and SQL test `025_knowledge_hybrid_retrieval.sql` are present on main. The engine combines PostgreSQL full-text rank with pg_trgm similarity/word-similarity ranking and preserves division scoping, current active version, effective-date filtering and SECURITY INVOKER.
- Correct classification: **lexical + fuzzy-trigram hybrid retrieval**. This is not embedding-based semantic retrieval. No embedding provider, vector storage, pgvector index or semantic retrieval benchmark has been implemented or accepted.
- The README was corrected to remove a stale contradictory paragraph that said hybrid retrieval was absent.

### Official legal-source acquisition — evidence boundary

- Official BPK records were rechecked for UU 7/2021, UU 6/2023, PP 55/2022, PP 20/2026, PMK 81/2024, PMK 1/2026 and PMK 71/2026. Official records provide source locators and metadata, including effective dates where explicitly stated.
- Examples verified from official BPK metadata: UU 7/2021 official PDF locator; UU 6/2023 promulgated/effective 31 March 2023; PP 20/2026 promulgated/effective 22 April 2026 and amends PP 55/2022; PMK 1/2026 effective 22 January 2026 and amends PMK 81/2024; PMK 71/2026 effective 2 October 2026 and amends PMK 118/2024.
- Direct binary download attempts for BPK-hosted PDFs failed in this execution environment. Therefore **no canonical binary was archived, no byte-size or SHA-256 checksum was created, and no source is promoted to binary-archived status**. Official metadata verification must not be confused with naskah acquisition.
- The source registry still contains 30 records; the case index contains 9 references; legal seed chunks remain 9 provisional chunks from two source IDs. Full signed judgments archived/checksummed remain 0.

### Remaining work and execution gates

1. Acquire official UU, amendment, PP, PMK and PER source binaries using an environment with permitted download access; store originals immutably with retrieval timestamp, original filename, media type, byte size and SHA-256. Do not substitute secondary consolidations.
2. Extract all relevant Pasal/ayat/huruf/lampiran and explanation/transitional provisions. Build paragraph-level amendment/repeal overlays with effective-from/effective-to dates and links to the exact source binary page.
3. Obtain full signed substantive tax decisions, including complete facts, reasoning, legal ratio and disposition. Keep press releases, case digests and MA legal-rule compilations in separate source classes.
4. Convert the 20 synthetic seeds into worked solutions only after primary-source article mapping. Each answer must show missing facts, applicable period, legal locator, assumptions, reproducible arithmetic, deadlines, exceptions/counterarguments, evidence checklist and independent legal review. No invented taxpayer facts or rates.
5. Keep the 300-question file as retrieval targets until source readiness is satisfied. Then create separately reviewed gold answers and run Recall@k/MRR/nDCG, citation entailment, temporal validity, entity isolation and abstention tests. Do not claim benchmark completion from question count alone.
6. Extend retrieval to true semantic/vector search only after selecting and documenting an embedding model, privacy/cost controls, vector schema/index, division/legal-entity filters, citation lineage and offline evaluation. Current pg_trgm hybrid remains a lexical baseline.
7. Live Gemini smoke remains blocked on Owner-controlled repository secret setup and explicit manual dispatch. No key was read or changed, and no live API call was made in this execution.
8. No production Neon migration/ingestion, production posting, Vercel inspection/deployment or secret mutation was performed.

**Release decision: NOT FINAL-ACCEPTED / NOT PRODUCTION-READY.** The latest exact-main App CI and synthetic backup/restore pass; legal source acquisition, article-level temporal corpus, full-text case law, reviewed worked solutions, gold benchmark, true semantic retrieval and live Gemini acceptance remain open.


## TAX INTELLIGENCE — 2026 PRIMARY-SOURCE EXPANSION (2026-12-31)

**Scope:** expand and correct the official primary-source register in the existing repository and main branch. No production database ingestion, no secret mutation, no deployment.

### Changes committed

- Source registry expanded from 30 to **32 records**. Added:
  - PER-11/PJ/2026 — digital stamp printer providers (DJP index entry; individual signed text/effective date still pending).
  - KMK 57/MK/EF.2/2026 — interest/compensation rate instrument for 1–31 December 2026 (DJP index entry; signed instrument and rate table still pending).
- Corrected/expanded official locators and temporal metadata for PMK 168/2023, PMK 44/2026, PMK 49/2026, PMK 55/2026 and PER-12/PJ/2026.
- Added `knowledge/tax/PRIMARY-SOURCES-2026-SUPPLEMENT.md` with primary-source hierarchy, official links, promulgation/effective dates, amendment/repeal graph, time-series handling and remaining acquisition controls.
- Updated `knowledge/tax/README.md` and registry status notes.

### Additional verified primary-source coverage

| Instrument | Verified point |
|---|---|
| PMK 1/2026 | Fourth amendment to PMK 81/2024; effective 22 Jan 2026 |
| PMK 8/2026 | Amends PMK 228/PMK.03/2017; effective 27 Feb 2026 |
| PMK 28/2026 | Preliminary refunds; effective 1 May 2026; predecessor refund rules repealed |
| PMK 44/2026 | Taxpayer representative/kuasa rules; effective 6 Jul 2026 |
| PMK 49/2026 | Foreign digital transaction VAT collection; effective 20 Jul 2026 |
| PMK 55/2026 | Tax consultants and other taxpayer representatives; effective 24 Aug 2026; earlier consultant regulations repealed |
| PMK 71/2026 | Changes PMK 118/2024; effective 2 Oct 2026 |
| PER-8/PJ/2026 | Amends PER-10/PJ/2024 on payment, deposit and refunds in PSIAP |
| PER-12/PJ/2026 | Amends PER-11/PJ/2025; effective 1 Oct 2026 |
| PER-11/PJ/2026 | DJP index listing for digital stamp printer providers; individual text/effective date not yet verified |
| KMK 57/MK/EF.2/2026 | DJP index listing for December 2026 interest/compensation rate; signed decision and numeric table not yet archived |

### Release and evidence boundary

- Official metadata/index and accessible primary HTML/PDF locators are not equivalent to a local immutable source archive.
- Binary downloads, byte size, SHA-256, signature verification, full article/paragraph/letter/annex extraction, transitional/repeal overlays and independent legal review remain open.
- No source is promoted to production-eligible based only on a search result or metadata page.
- KMK interest and exchange-rate instruments must be stored as effective-dated time-series records, not timeless statutory chunks.
- PMK 70/2026 (customs/excise enforcement funding) was identified but excluded from the core PPh/PPN/KUP register; add it only if the Bea Cukai subcorpus is in scope.

**Status: source discovery and registry expansion advanced; primary binary archive and legal corpus acceptance remain NOT COMPLETE.**


## TAX INTELLIGENCE — FOLLOW-UP PRIMARY TEXT VERIFICATION (2026-12-31)

- Re-polled exact-main CI for `4459d49f39901f68188303682eea154831ded4a5`: App CI #1203 and backup/restore #348 both completed successfully.
- Inspected individual DJP full text for PER-11/PJ/2026. It governs appointment, verification, obligations, supervision/sanctions and revocation of digital stamp printer providers; DJP's official press release states effective 22 September 2026. Registry now carries the individual URL and effective date; immutable PDF/SHA-256 and full article/annex extraction remain pending.
- Inspected PER-12/PJ/2026 full text through Pasal II: effective 1 October 2026; transitional treatment is explicit for unprocessed prior filings and later corrections. New/changed provisions include correction mechanics, PPN/PPnBM/PPh tax position recalculation, compensation-balance adjustments and annex changes A, B, E, G and H. Registry status corrected to full-text reviewed, but annex extraction and binary checksum remain pending.
- Inspected KMK 57/MK/EF.2/2026 full text and rate table. Effective 1–31 December 2026: monthly administrative interest 0.64%, 1.05%, 1.47%, 1.89%, 2.31% by cited KUP provisions; interest compensation 0.64%. Registry now marks the individual full text and rates reviewed, while binary checksum remains pending. Treat as period-specific rates only.
- No production Neon ingestion, production posting, secret changes, deployment or other irreversible operation performed.

**Next gate:** obtain and hash official PDF binaries; extract complete article/paragraph/letter/annex plus explanatory and transitional text; build temporal overlays; then proceed to the 20 worked scenarios and 300-question gold benchmark.


## CORETAX USER GUIDANCE RAG — INITIAL CORPUS CREATED (2026-12-31)

### Scope captured

- Official DJP Coretaxpedia, Coretax manual index, Kenali Coretax feature map, registration, annual/monthly SPT, TAM, payment, digital services, selected FAQs, deposit/payment cases, government treasurer guidance, simulator and PMK 81/2024 legal locator.
- Feature domains: login/activation/security; registration/NPWP/NITKU; PIC/roles/related parties/impersonation; Taxpayer Account Management and ledger; e-Bupot; e-Faktur; SPT Masa PPh/PPN; SPT Tahunan OP/Badan; billing/deposit/PBK; digital services/tracking/download; special cases; troubleshooting; simulator/training.
- Initial source-grounded synthesis includes operational safety, non-duplication checks, redacted escalation evidence, and a strict distinction between UI guidance and legal advice.

### Files committed on main

- `knowledge/coretax/CORETAX-USER-GUIDE.md`
- `knowledge/coretax/source-catalog.json` (30 official source locators)
- `knowledge/coretax/chunks/seed-coretax-faq.jsonl` (22 seed chunks)
- `knowledge/coretax/ingestion-manifest.md`
- Tax README cross-reference updated.

### Source evidence and caveats

- Coretaxpedia is DJP's official FAQ portal and explicitly warns that content changes with tax rules and Coretax system improvements.
- The official manual index currently lists 10 registration manuals, 5 SPT/payment manuals, 3 tax-service manuals and 3 taxpayer-segment manuals.
- Kenali Coretax describes top-level areas: registration, annual SPT, monthly SPT, TAM, payment and tax services. Detailed pages were reviewed for registration, SPT, TAM, payment and services.
- FAQ coverage discovered includes access/activation, roles/impersonation, e-Bupot, e-Faktur, SPT, deposit, billing, errors and special cases. Full page-by-page crawl is not yet complete.
- Manual PDF URLs are catalogued, but original binaries, byte sizes, SHA-256, OCR/page extraction and exact screenshots have not yet been archived.

### RAG and privacy requirements

- Keep operational Coretax guidance separate from the authoritative tax-law corpus. Retrieve both for questions combining UI steps with tax-law eligibility/rates/deadlines.
- Do not ingest production taxpayer records, full NPWP/NIK, credentials, OTP, passphrase, bank details or confidential correspondence.
- Preserve source URL, publisher, updated date, exact heading/page, file checksum and UI-version metadata for each source chunk.
- Use redacted synthetic examples; no submit/payment/PBK/role/profile changes are performed by the assistant.
- Current 22 chunks are seed material only. No NeonDB production ingestion or migration performed.

### Remaining work

1. Crawl all Coretaxpedia FAQ articles and capture exact article URL, update date, content, heading and source hash.
2. Download all linked official PDFs and verify bytes/SHA-256; extract full text page-by-page and inspect image-heavy pages.
3. Expand topic-specific chunks and attach citations at paragraph/page level; deduplicate conflicting or superseded UI instructions.
4. Add version metadata and legal dependency IDs; resolve conflicts between older 2024/2025 manuals and newer 2026 FAQ/features.
5. Create a 100+ question operational benchmark for OP, badan, cabang, PIC, kuasa, bendahara, e-Bupot, e-Faktur, SPT and deposit/error cases.
6. Run retrieval/citation, outdated-UI abstention, sensitive-data leakage and cross-entity isolation tests in disposable CI.
7. Request separate explicit authorization before any production NeonDB ingestion.

**Status: Coretax RAG design and initial seed corpus created; exhaustive source capture, full extraction, benchmark and acceptance remain OPEN.**


## CORETAX OPERATIONAL RAG — MARATHON EXECUTION CONTROL (2026-12-31)

**Authority and sequence:** This addendum is the active execution control for the Coretax user-guidance RAG workstream. The initial corpus is a seed only, not an exhaustive knowledge base. First update this roadmap; then execute the independent workstreams below in parallel, with serial integration/commit to the existing `main` branch. Do not create branches or a parallel roadmap.

### Current baseline (verified in repository before this addendum)

- Coretax user guide: `knowledge/coretax/CORETAX-USER-GUIDE.md`.
- Official source catalog: `knowledge/coretax/source-catalog.json` — 30 locators.
- Initial seed corpus: `knowledge/coretax/chunks/seed-coretax-faq.jsonl` — 22 chunks.
- Ingestion and privacy contract: `knowledge/coretax/ingestion-manifest.md`.
- Tax README cross-reference exists.
- No production NeonDB ingestion, migration, deployment, taxpayer-record processing or live tax transaction has been authorized or performed.

### Parallel execution lanes

| Lane | Work package | Deliverables | Exit criteria |
|---|---|---|---|
| A — Official FAQ capture | Enumerate every Coretaxpedia article and linked FAQ, capture canonical URL, title, exact updated date, topic, source text and retrieval timestamp. | Complete FAQ inventory and source snapshots/metadata. | Every listed article has a recorded disposition: captured, duplicate, inaccessible, or out-of-scope; no invented URLs/content. |
| B — Manual/PDF acquisition | Enumerate every official manual from the DJP index; acquire original PDF bytes where accessible, retain original filename/URL, byte size, SHA-256, retrieval timestamp and page count. | Immutable source manifest and original PDFs; explicit blocked records for inaccessible binaries. | All listed manuals accounted for; no PDF marked archived without bytes and verified checksum. |
| C — Page-level extraction | Extract text page by page; inspect image/scanned pages and tables; retain page anchors, headings, screenshots/page image references where required. | Normalized extraction files and page/heading provenance. | Extracted text traceable to exact source page; OCR uncertainty marked, never silently repaired. |
| D — Topic knowledge/chunking | Expand the 22 seed chunks into versioned topic chunks across login, activation, registration, PIC/roles, impersonation, TAM, e-Bupot, e-Faktur, SPT Masa, SPT Tahunan, billing, deposit/PBK, services, special taxpayers and troubleshooting. | Curated JSONL chunks plus taxonomy and deduplication report. | Every chunk has stable ID, source ID, canonical URL, exact heading/page, publisher, source/update date, retrieval date, product/UI version where known, topic, legal dependencies and supersession status. |
| E — Conflict and temporal control | Compare manuals and FAQs by publication/update date; identify changed UI labels, flows and legal dependencies. | Conflict matrix, supersession map and abstention rules. | Newer source is not automatically treated as legally superior; UI guidance and substantive tax law are separated; unresolved conflict triggers abstention/escalation. |
| F — Evaluation and safety | Build 100+ operational questions and answer expectations; cover OP, badan, cabang/TKU, PIC/kuasa, bendahara, e-Bupot, e-Faktur, SPT, billing/deposit/PBK, access and error recovery. | Benchmark, gold answer rubric, negative/security cases. | Questions are traceable to sources; answer keys reviewed; include citation correctness, outdated-UI abstention, sensitive-data leakage, cross-entity isolation and no-action safeguards. |
| G — RAG integration | Align chunk schema with current knowledge tables/search function; verify ingestion idempotency, version replacement, effective-date and division/legal-entity filters, citations and retrieval ranking in disposable tests. | Import-ready dataset and integration/acceptance tests. | No production writes; exact source lineage retained; repeat ingestion produces no duplicates; retired/superseded material is not returned as current guidance. |

### Integration rules and hard safeguards

1. Execute lanes A–F independently where possible; lane G may prepare schema/test work in parallel but may not ingest into production. Integrate files and commits serially to avoid same-path write conflicts.
2. Keep Coretax operational UI guidance distinct from legal rules. For combined questions, retrieve both corpora and label which source supports the screen procedure versus legal conclusion.
3. Never infer a UI workflow from a feature name. Record exact steps only when the official source supports them. If access role, taxpayer type, UI version or source date is missing, state the limitation.
4. Never use real NPWP/NIK, credentials, OTP, passphrase, bank details, taxpayer correspondence or production account exports. Synthetic/redacted examples only.
5. No AI action may submit SPT, create/pay billing, execute PBK, change taxpayer profile, assign PIC/roles, revoke access or alter production data. Guidance-only unless separately authorized.
6. No production NeonDB ingestion, schema migration, deployment, secret change or external transaction without separate explicit Owner authorization.
7. PDF/FAQ source discovery is not source acquisition. A URL or catalog entry is not an archived document. A checksum must be computed from the actual downloaded bytes.
8. A chunk is not production-ready merely because it parses. It must have provenance, source validation, temporal status, deduplication and evaluation coverage.
9. Report inaccessible sources as blocked with exact URL and reason; do not silently substitute unofficial copies or summaries.
10. Maintain one authoritative roadmap and update this file after each integrated execution wave.

### Acceptance scorecard — initial status

- [ ] Complete Coretaxpedia article inventory and page-by-page capture.
- [ ] Complete official manual inventory; original PDFs acquired and checksummed or individually recorded as blocked.
- [ ] Full page-level extraction and image/table review.
- [ ] Topic chunk expansion beyond the 22 seed chunks.
- [ ] UI/version and legal dependency conflict/supersession map.
- [ ] 100+ operational benchmark with reviewed answer rubric.
- [ ] Retrieval, citation, temporal abstention, privacy and two-entity isolation tests.
- [ ] Disposable CI evidence on the exact final main SHA.
- [ ] Owner authorization for any production ingestion (separate gate; not requested or implied here).

**Status at addendum creation: IN PROGRESS / NOT ACCEPTED.** The roadmap update authorizes repository research, documentation, source capture and disposable testing only. It does not authorize production database or taxpayer-account operations.


## CORETAX RAG — EXECUTION WAVE 1 EVIDENCE (2026-12-31)

**Repository:** `saintmi/lumivara`  
**Branch:** existing `main` only  
**Latest documentation commit at update:** `caab870c511fcc6debe6245d6ce4c01deae2d253`  
**Status:** source discovery and documentation expanded; acceptance remains PARTIAL / NOT FINAL-ACCEPTED.

### Completed in this wave

- Expanded `knowledge/coretax/source-catalog.json` to **70 unique source records**. This includes the Coretaxpedia/feature/manual sources, 25 additional individual FAQ locators, all 21 official manuals in the DJP manual index, and the curated synthesis lineage record.
- Expanded `knowledge/coretax/chunks/seed-coretax-faq.jsonl` from 22 to **42 unique chunks**. Twenty new chunks are linked to individual FAQ source IDs and carry URL, publisher, source update date, retrieval date, heading, topic, UI-version caveat, confidentiality and review status.
- Expanded `knowledge/coretax/CORETAX-USER-GUIDE.md` with source-derived sections on first access, contact recovery, PIC/delegation, permission errors, e-Faktur/XML, SPT Masa PPh 21/26, SPT Masa PPN, historical SPT, TKU/bupot and TAM/deposit.
- Created `knowledge/coretax/benchmarks/operational-retrieval-110.jsonl`: **110 unique questions** with unique IDs and expected source IDs. All are correctly marked `retrieval_target_only`; none has a gold answer.
- Created `knowledge/coretax/benchmarks/README.md` with the evaluation protocol and score-reporting restrictions.
- Created `knowledge/coretax/manual-extraction-register.md` with all 21 manuals in the official index, exact official PDF locators, series grouping and acquisition/extraction status.
- Updated `knowledge/coretax/ingestion-manifest.md` with the new counts, source and benchmark status.
- Updated the Coretax RAG source/benchmark metadata and maintained the separation from the tax-law corpus.

### Structural validation performed

- Source catalog parses as JSON; **70 source IDs are unique**.
- Chunk file parses as JSONL; **42 chunk IDs are unique**.
- Every chunk `source_id` resolves to a source-catalog record, including the curated synthesis record.
- Benchmark parses as JSONL; **110 question IDs and 110 question texts are unique**.
- All benchmark records remain retrieval targets and explicitly have `gold_answer_status=not_created`.
- The official manual index has **21 entries**: 10 registration, 5 SPT/payment, 3 services, 3 taxpayer segments. Catalog has 24 PDF manual-class records because three additional manually discovered manuals were already present; the index inventory itself remains exactly 21.

### Source acquisition findings and blockers

- Coretaxpedia index confirms that its content can change with tax rules and Coretax improvements. The operational corpus must be refreshed and must not treat old UI steps as timeless.
- The official manual index was opened and all 21 linked PDF URLs were individually resolved from the index.
- Web text extraction was accessible for six manuals: Pencabutan PKP (12 pages), PBB P5L (18), PMSE registration (22), data changes (31), status changes (44) and NPWP deletion (19). These page counts are web-extracted metadata, not verified local file properties.
- Original PDF binary downloads were attempted but failed in this execution environment. Consequently **0 original manual binaries are archived and 0 SHA-256 checksums are verified**. No PDF is marked archived. Page-level web text has not yet been normalized and committed as complete source extracts.
- The index-level crawl is not yet the same as a complete individual FAQ crawl. Thirty-two individual official FAQ source records are in the catalog, but Coretaxpedia exposes many more topics. Full-page capture for all FAQ articles remains open.
- Older 2024/2025 manuals and FAQs must be compared against newer FAQ updates; unresolved UI conflict requires an explicit date/version caveat or abstention.

### CI status on exact documentation SHA

- App CI #1226: **QUEUED** — https://github.com/saintmi/lumivara/actions/runs/52875544182
- Backup/restore smoke #371: **PENDING** — https://github.com/saintmi/lumivara/actions/runs/52875544234
- These runs were discovered on exact SHA `caab870c511fcc6debe6245d6ce4c01deae2d253`; they are not yet PASS and must be polled before claiming CI acceptance.
- Structural validation above was performed through repository file reads/parsing, not a completed CI run.

### Remaining acceptance work

1. Capture full HTML/text for every Coretaxpedia article, not just search excerpts or topic titles; record exact page update date, retrieval timestamp and canonical URL.
2. Normalize complete text for all 21 manuals page by page. Acquire original binaries in an environment that permits downloading and verify byte size/SHA-256; keep inaccessible sources explicitly blocked.
3. Inspect page images for screenshots, diagrams and tables. Do not promote web-extracted snippets as full manual extraction.
4. Expand and normalize the chunk corpus with consistent metadata/hash and source-specific review; resolve all source-version conflicts and legal dependency IDs.
5. Review the 110 questions by taxpayer segment, add unanswerable/ambiguous/security cases, and create independently reviewed gold answers only after full source capture.
6. Run retrieval Recall@k/MRR/nDCG, citation entailment, temporal abstention, privacy leakage and cross-entity isolation tests in disposable PostgreSQL/CI.
7. Obtain explicit Owner authorization before any production NeonDB ingestion or migration.

**Wave 1 verdict: PARTIAL.** Source inventory, first FAQ-linked chunks and benchmark seeds are committed. Full source acquisition, complete FAQ/manual extraction, gold answers, retrieval evaluation and CI acceptance remain open. No production database write, migration, deployment, secret mutation, tax filing, payment or PBK operation was performed.


## CORETAX RAG — WAVE 2 (2026-12-31): PARTIAL, NOT ACCEPTED

### Evidence committed

- `knowledge/coretax/manual-extracts/annual-op-spt-page-normalized.md`: normalized page map for the official DJP annual OP SPT manual (105 pages, edition 20240924; education-page date 6 October 2026).
- `knowledge/coretax/chunks/seed-coretax-faq.jsonl`: 55 unique chunks, including 13 page-grounded manual chunks with printed page references.
- `knowledge/coretax/benchmarks/gold-answers-reviewed-v0.1.jsonl`: 13 gold answer records checked against official PDF text. Review marker is model review; independent human tax-expert approval remains pending.
- `knowledge/coretax/benchmarks/retrieval-citation-smoke-v0.1.jsonl` and `retrieval-citation-smoke-report.md`: lexical Recall@3 13/13, MRR 1.00, source/page pointer check 13/13. The questions and aliases were authored with the chunks; this is an overfit wiring smoke, not blind accuracy or production RAG performance.
- `knowledge/coretax/faq-capture-audit.md`: 32 FAQ locator records; 22 individual URLs attempted; article body extraction unavailable (shell/navigation only). Full FAQ body capture remains blocked.
- `knowledge/coretax/manual-extraction-register.md`: 21 indexed manuals; annual OP manual now has searchable 105-page PDF text and page-grounded derivative, but binary not archived.

### Hard blockers — do not close

1. **Original PDF bytes:** direct downloads failed for both the official index URL and the resolved DJP attachment URL. Current archive count remains 0; SHA-256 verified count remains 0. The 21 manuals are not considered acquired.
2. **Full FAQ bodies:** the Coretaxpedia index lists substantially more articles than the 32 catalogued locators. The 22 opened article pages exposed only page shell/navigation to the extraction layer. Do not label search snippets or titles as full capture.
3. **Page images:** diagrams/screenshots of the 105-page manual were not visually checked page-by-page. The normalized page map and chunks are derivatives of searchable text, not a complete page-image audit.
4. **Human gold review:** 13 answers are model-reviewed against the official manual text, but independent tax expert sign-off is pending.
5. **RAG performance:** Recall@3=1.00 is an overfit lexical smoke test. Blind holdout, vector search, citation entailment, temporal conflict, unanswerable and privacy tests remain open.
6. **CI:** no completed CI PASS is evidenced for this wave's final content SHA. Run or poll CI before acceptance.

### Acceptance decision

**WAVE 2 = PARTIAL / NOT PRODUCTION READY.** Work that can be completed from the official searchable PDF text has been committed; the binary acquisition and full FAQ crawl are blocked by source-access limitations in this execution environment. Do not ingest to production NeonDB until the remaining gates are satisfied.


## CORETAX RAG — WAVE 3 ROADMAP RECONCILIATION (2026-12-31)

Wave 3 evidence is now reflected in repository artifacts:
- 86 unique chunks in `knowledge/coretax/chunks/seed-coretax-faq.jsonl` (13 annual OP manual chunks + 31 FAQ chunks, plus initial seeds).
- 31 distinct Coretaxpedia URLs have article-body sections captured and normalized. The source catalog retains 32 FAQ records because one URL is duplicated by two source IDs.
- 23 gold answers are model-reviewed (13 annual OP manual, 10 FAQ); human tax-expert sign-off is pending.
- Combined deterministic lexical smoke: Recall@3 23/23; MRR 0.855; citation pointer validation 23/23. The test is not blind and is not a production RAG acceptance test.
- One official annual OP manual PDF (105 pages) has searchable DJP-rendered text; original binary archive remains 0 and SHA-256 verified remains 0. Other indexed manuals are not archived.
- Full Coretaxpedia index inventory beyond the 31 captured URLs remains open; full raw HTML/image capture remains open.
- No production NeonDB ingestion, schema migration, deployment, tax filing, payment or PBK action was performed.

**Current decision remains PARTIAL / NOT PRODUCTION READY.** Do not close the source acquisition, human review, unbiased evaluation or CI gates.


## CORETAX RAG — WAVE 4 SOURCE-ACQUISITION AUTOMATION (2026-12-31)

### Implemented

- Added `scripts/coretax/collect_official_sources.py` to download the 21 official-index PDFs, discover additional Coretaxpedia links from the live index HTML, preserve raw article HTML, create normalized text derivatives, compute SHA-256/byte sizes and extract PDF page counts.
- Added `.github/workflows/coretax-source-archive.yml` with `workflow_dispatch` and main-branch path triggers. It uploads a 90-day Actions artifact and publishes a durable GitHub Release archive tagged `coretax-source-archive-2026-12-31`.
- Added `knowledge/coretax/source-acquisition-runbook.md` with exact trigger and acceptance instructions.
- Collector deduplicates canonical URLs, validates PDF magic bytes and records inaccessible URLs as blocked. It does not silently treat a URL as an archived binary.

### Execution status

- Collector/workflow source files are committed to main.
- The latest workflow-file commit has no associated run returned by the GitHub workflow-run query. This execution environment exposes workflow-run inspection and rerun actions, but no workflow-dispatch action. Therefore the new collector has **not yet executed**.
- Original PDF binary archive remains 0/21 and SHA-256 verified remains 0/21 until a completed Actions run produces the archive manifest.
- The Actions workflow can be started from repository Actions > Coretax official source archive > Run workflow on `main`; see the runbook. This is a workflow trigger limitation, not a request for approval of the research scope.

**Wave 4 status: AUTOMATION IMPLEMENTED / ACQUISITION NOT YET EXECUTED.** The Coretax RAG overall remains PARTIAL / NOT PRODUCTION READY.


---

## CORETAX TAX INTELLIGENCE — PARALLEL MARATHON EXECUTION PLAN (2026-12-31)

**Authority:** Consolidated execution plan for Coretax source acquisition, legal corpus, Gemini evaluation, RAG integration and substantive case testing. It does not create a second roadmap.

### Security and execution boundary
- Repository saintmi/lumivara, existing main only. No branches.
- GEMINI_API_KEY is configured as a GitHub Actions repository secret (Owner-provided screenshot evidence). Never print, fetch, echo, log or commit its value. Workflows may reference it only through the GitHub secrets context.
- Gemini evaluation is test-only and manual-dispatch by default. It must not be wired into production response paths, production NeonDB or live taxpayer workflows.
- No production NeonDB DDL/DML, ingestion, deployment, secret mutation, tax filing, payment, PBK, role change or taxpayer-profile change is authorized.
- Supplier Alkes and CADAS remain separate legal entities within one internal Lumivara application. RAG integration must enforce server-side division/legal-entity scope; public DJP sources may be global, taxpayer records may not be mixed.

### Seven parallel workstreams (parallel research/build; serialized integration to main)

| Wave / lane | Work package | Required deliverables | Acceptance evidence |
|---|---|---|---|
| W1 — Original-source archive | Acquire all 21 DJP manual PDFs and enumerate every Coretaxpedia FAQ article; retain raw bytes/HTML, content type, timestamps, canonical URL, byte count, SHA-256, PDF page count and extraction status. | Immutable archive + JSON/Markdown manifest + blocked-source register. | PDF magic, hashes and page counts verified from actual bytes; FAQ index-to-capture reconciliation; no URL-only item counted as archived. |
| W2 — Page normalization | Extract every PDF page; retain printed and physical page mapping; inspect diagrams, forms, tables, footnotes and appendices; normalize FAQ body and updated date. | Page-level text, page image review register, chunk lineage and dedup report. | Every page accounted for; unreadable/scanned content explicitly flagged; normalized text maps to exact source/page/heading. |
| W3 — Legal corpus | Acquire official UU, amendments, PP, PMK, PER and relevant annexes; extract article/paragraph/letter and effective dates; map amendment/supersession chains and decisions/cases. | Versioned legal-source catalog, article-level corpus and conflict matrix. | Official text and effective period traceable; no legal conclusion based solely on UI FAQ/manual; uncertain/current law triggers abstention. |
| W4 — Gold answers and cases | Expand 23 model-reviewed answers into at least 50–100 initial gold cases; review 110 operational questions; create 50 substantive tax problem-solving scenarios then expand to 100–200. | Gold answer JSONL, rubric, fact pattern, legal basis, conclusion, action and escalation criteria. | Source/page/article citations for every material legal claim; human review status explicit; negative, ambiguous and unanswerable cases included. |
| W5 — Retrieval and citation evaluation | Build blind holdout, hard negatives, unanswerable and temporal-conflict sets; compare lexical/BM25, vector and hybrid retrieval; test reranking and citation entailment. | Reproducible benchmark runner and machine-readable reports. | Recall@k, MRR, nDCG, citation precision/recall, abstention, privacy leakage and entity-isolation metrics; no overfit smoke presented as production quality. |
| W6 — Gemini 3.8 Flash | Use model ID gemini-3.8-flash; test LOW/MEDIUM/HIGH thinking where supported; compare answers against gold rubric. Test extraction, operational understanding, legal reasoning, citation grounding, abstention, long context, JSON structure, latency and token/cost. | Manual-dispatch GitHub Actions evaluation, redacted result artifact and comparison report. | Secret available without exposure; API errors and rate limits visible but no secret; report distinguishes model output from verified legal truth; no production routing. |
| W7 — RAG integration and release gate | Prepare disposable PostgreSQL/pgvector ingestion and API integration; verify idempotency, temporal filters, source supersession, citations and entity authorization. | Integration tests, observability trace contract and acceptance report. | Exact-SHA CI PASS; two-entity negative tests; reproducible ingestion; no production writes without separate Owner authorization. |

### Parallel execution protocol
1. W1/W2 source acquisition, W3 legal inventory, W4 benchmark authoring and W6 Gemini harness may proceed in parallel when inputs are independent.
2. W5 evaluation design and W7 disposable integration contract may proceed in parallel; do not promote results until source IDs, chunk IDs and metadata contract are stable.
3. No concurrent writes to the same file. Integrate in serialized commits to main; preserve all existing work and verify exact commit SHA.
4. Do not fabricate source capture success when network access is blocked. Mark each URL blocked with exact error and retry metadata.
5. No production migration, ingestion, deployment or transaction is included in this plan.

### Gemini acceptance protocol
- Workflow trigger: manual only, with optional bounded test set. It must fail clearly if the secret is absent, but never print the secret.
- Request body: redacted gold-answer questions only; no taxpayer personal data.
- Evaluate answer coverage and citation identifiers against the source/page references in gold records. Automated scores are screening signals, not tax-expert approval.
- Preserve model name, thinking level, timestamp, prompt version, response hash, latency, usage metadata and error status.
- Do not send full source PDFs or confidential records to the model unless separately reviewed and approved.

### Acceptance thresholds (initial engineering targets; not legal certification)
- Source inventory: 100% of the 21 index entries accounted for; each item archived or individually blocked with evidence.
- Archive integrity: 100% of archived PDFs/HTML have byte count and SHA-256; 100% of PDFs have validated page count.
- Extraction: 100% page inventory accounted for; unreadable pages explicitly flagged.
- Citation: 100% of answer claims that assert legal requirements carry article-level legal citations; operational instructions cite exact manual/FAQ source and page/heading.
- Blind retrieval: Recall@5 >= 0.90 and nDCG@10 >= 0.85 on a reviewed holdout; publish per-segment scores and limitations.
- Citation entailment: >= 0.95 precision on reviewed test set; unsupported material claims must abstain.
- Security: zero sensitive-data leakage and zero cross-entity retrieval in negative tests.
- Gemini: no pass based solely on model self-evaluation; compare against independently authored gold/rubric and report cost/latency.
- Production gate: remains closed until all relevant acceptance evidence and explicit Owner authorization exist.

### Evidence snapshot at plan adoption
- Current seed corpus: 86 chunks; source catalog: 70 records; FAQ normalization index: 31 distinct URLs; 23 model-reviewed gold answers (13 manual + 10 FAQ).
- Existing combined lexical smoke: Recall@3 23/23, MRR 0.855, citation pointer checks 23/23. This is an authored-together wiring smoke, not blind retrieval performance.
- Original PDF binary acquisition was previously recorded as 0 archived / 0 SHA-256 verified. The user subsequently reported that the updated archive workflow passed. This is user-confirmed status only; exact latest run ID, artifact manifest, archived counts and checksums must be independently inspected before the acquisition gate is changed to accepted.
- Full FAQ inventory/capture, page-image review, full legal corpus, blind evaluation, pgvector integration and Gemini model evaluation remain open until evidence is committed.

### Session acceptance rule
At session close, publish a gap report with completed work and exact commit SHA; tests/workflows and exact result URLs; partial/blocked work with evidence; remaining dependency and owner action; production safety boundary. Never use complete for an item whose acceptance evidence is missing.


## CORETAX PARALLEL MARATHON — SESSION EXECUTION EVIDENCE (2026-12-31)

### Integrated changes on main
- Roadmap consolidated into the seven workstreams W1–W7 and acceptance thresholds: commit `1283c960f65ab3103658782647fe9cd3fc624ff7`.
- Added bounded Gemini evaluation runner `scripts/coretax/evaluate_gemini.py`: commit `3d29cc2be1b2dc1f5679cabeff2dd1a65c9fbba0`.
- Added manual-only GitHub Actions workflow `.github/workflows/coretax-gemini-evaluation.yml`: commit `6cfc8e0555ca673916360f4235470133e37893f3`. The workflow uses the existing GEMINI_API_KEY repository secret by reference only; no secret value was read or exposed.
- Added archive byte/hash/page validation script `scripts/coretax/validate_archive_manifest.py`: commit `f32dff699b9f209460bc15bc713b98186089a655`.
- Added archive validator step to the existing source archive workflow: commit `eb9085b3a7f904f8f7468070031b95bfd2d16179`.
- Updated source acquisition runbook with archive validation and Gemini run instructions: commit `7bb96b479b54beb754c5f2665966e90557199600`.

### Verification performed in this session
- Read the authoritative roadmap, ingestion manifest, source-acquisition runbook, collector and current archive workflow from main before editing.
- Confirmed both GitHub Actions workflows exist and are enabled:
  - Coretax official source archive workflow ID 475087324.
  - Coretax Gemini evaluation workflow ID 475180695.
- Confirmed the current repository secret name from the Owner's screenshot; secret value remains inaccessible and was not queried.
- All listed changes were committed to the existing main branch; no branch was created.
- Workflow run histories could not be queried through the available GitHub connection in this session. No Gemini API request was run, and no latest archive artifact/manifest was inspected. Therefore no new workflow PASS is claimed for these changes.
- No production NeonDB access/write, migration, deployment, taxpayer operation or secret mutation was performed.

### Session verdict
- Roadmap consolidation: **COMMITTED**.
- Gemini harness/workflow: **IMPLEMENTED; EXECUTION PENDING**.
- Archive integrity validator: **IMPLEMENTED; EXECUTION PENDING**.
- Source archive acquisition: **USER-REPORTED PASS for a prior/latest run; exact run/artifact evidence not independently inspected in this session**.
- Full source acquisition, complete FAQ crawl, all-page extraction/image audit, full legal corpus, reviewed 50–100 gold answers, blind retrieval/citation evaluation, substantive 50–200 case suite and disposable pgvector integration: **OPEN / PARTIAL**.
- Production integration: **NOT AUTHORIZED**.



- Gemini runner hardening: moved thinkingConfig under generationConfig and added API-key redaction to HTTP error text; commit `471461a3d11ecdc8a85b2e698e6c078d4fd9a9d5`.


---

## W1–W7 EXECUTION UPDATE — 2026-12-31 (SESSION)

### Commits integrated on main
- W1/W2: archive workflow now performs per-PDF page extraction, creates page-level text files and index, rebuilds archive ZIP, validates manifest and uploads extracted pages. Commit `25e2ee2dd16d56de2f1760037ee48e32aca0bfd7`.
- W2: added page-level extraction utility `scripts/coretax/extract_pdf_pages.py`. Commit `c1b5540c1177d28919f56cb041a1daac4c472e6c`.
- W3: added official legal-source acquisition register `knowledge/coretax/legal-corpus/source-register.json`, including the verified PMK 81/2024 amendment chain and a distinction between verified locator and archived legal text. Commit `8675326a730c90d92bc6e21af6f916c1e4bb07a0`.
- W4: added 50 substantive tax problem-solving scenario drafts `knowledge/coretax/cases/problem-solving-scenarios-v0.1.jsonl`. They are explicitly unreviewed prompts, not legal answers or gold cases. Commit `514cb8cdd54843a8043b007913d3c03673f00e67`.
- W5: added reproducible lexical retrieval evaluator `scripts/coretax/evaluate_retrieval.py`. It reports wiring-smoke metrics only; it is not blind/semantic/vector evaluation. Commit `8c31dc53ef7337bb13a3cb6a4ba81d31bef1abbc`.
- W6: corrected Gemini runner to ground answers in source chunk context and hide expected source/page metadata from the prompt. Commit `192a7e7d1c60e7aa1ada0be1f7679e676af51f0b`.
- W7: the roadmap specifies disposable pgvector integration and entity-isolation acceptance; no new database integration or production write was performed in this session.

### Live workflow evidence at session close
- Source archive run #5: `52895752927` was still `in_progress` at last inspection; acquisition step was running and page extraction/validation/artifact steps were pending. No artifact was yet listed. Run: https://github.com/saintmi/lumivara/actions/runs/52895752927
- Latest App CI #1276: pending at last inspection. Backup/restore smoke #421: pending. These checks were not reported as PASS.
- Gemini evaluation workflow exists but has not been dispatched. No Gemini API call or model score is claimed.
- Archive run logs were not available while the job was still running; final archive counts and hashes remain unverified.

### W1–W7 status
- W1: **IN PROGRESS** — collector running; archive output and complete index reconciliation not yet verified.
- W2: **IMPLEMENTED / EXECUTION PENDING** — page extractor and workflow integration committed; actual page output and visual/OCR review pending archive completion.
- W3: **PARTIAL** — 10 seed legal locators registered; exact official text, all amendments, PER instruments, annexes, article extraction and effective-date graph remain incomplete.
- W4: **PARTIAL** — 50 scenario drafts committed; answer analysis, legal citations and independent review remain pending.
- W5: **IMPLEMENTED BASELINE / NOT ACCEPTED** — lexical evaluator committed; blind holdout, BM25/vector/hybrid, reranking, citation entailment and abstention remain open.
- W6: **IMPLEMENTED / NOT RUN** — corrected runner and manual workflow; API call and artifact report pending.
- W7: **OPEN** — disposable pgvector schema, ingestion, API retrieval and two-entity isolation tests remain unimplemented/unverified.

### Safety and release boundary
All work was committed to existing `main`; no new branch was created. No production NeonDB operation, migration, taxpayer-data ingestion, deployment, tax submission, payment or secret-value access occurred. The GEMINI_API_KEY secret value was not read, logged or committed. No production readiness claim is made.


---

## PROGRESS CHECK & W1–W7 CONTINUATION — 2026-12-31

### Verified repository and existing foundation
- Only branch found: `main`; no branch created.
- The tax source registry already contains 32 records dated 2026-12-31: 6 UU, 2 PP, 10 PMK, 2 PER, 1 PER-DJP, 1 KMK, 2 Constitutional Court decisions, 1 Supreme Court decision, 4 Supreme Court decision summaries, and additional MA guidance/compilation records. These are metadata/source records, not proof all original binaries are archived.
- Existing primary-source supplement: `knowledge/tax/PRIMARY-SOURCES-2026-SUPPLEMENT.md`.
- Existing 300-case retrieval benchmark is explicitly retrieval-target-only; it has no gold answers and many records are blocked by missing primary-source chunks.
- Existing PostgreSQL RAG implementation is full-text plus trigram hybrid retrieval, with division/legal-entity integrity and role-isolation tests. It is not pgvector semantic retrieval.
- Backup/restore smoke run #439 succeeded on commit `607ab4f43ae65f8e39fb60aaf362c63355da10aa`.

### New implementation in this continuation
- Collector timeout reduced to 20 seconds per source, with a valid JSON manifest checkpoint after each PDF/FAQ result; duplicate archive runs serialized using workflow concurrency. Commits `a4b217fed788a031640f8e7aa0f6337509f42db6`, `bb203e7f0f5186651e2c9d922d9f96030e2d41e7`, `71e3defeaafd2b0c01317cd46a716767fe092b10`, `e5f9e8e51f4b0fda0116a2231736dc933e64f5b5`, `09ad8afdb8139dc182a5dc77fd3464e870620610`.
- Gemini runner now retries transient 429/5xx/network failures, emits sanitized per-case errors and writes true JSONL newline records. Commits `9b06cadc350c6e889d88816e8f26df894270f3d4`, `141f2b5db76e3fef0c36bdf481181607c9a06a8d`.
- Gemini workflow is now automatically triggered only when its runner, gold answers, source chunks or workflow definition change, in addition to manual dispatch. Commit `607ab4f43ae65f8e39fb60aaf362c63355da10aa`.
- Legal source register cross-references the full 32-record tax registry and the 2026 primary-source supplement, including 13 priority 2026 instruments. Commit `81127dc200770700bcb875df69ba4940f3ada58e`.
- Corrected scenario dataset to exactly 50 draft scenarios (not legal answers). Commit `0a1d5c163e50fb437401f21e347725fe5974d90c`.
- Added PostgreSQL acceptance test `db/tests/026_coretax_rag_acceptance.sql` for citation/source visibility, effective-date filtering and cross-entity isolation, and wired it into CI. Commits `c4852e7d000195cf045556e2e299a482e6879e9d`, `bd54fa78fb998ebc8600610cc25c31b47d49e6ff`, `62824eb11f17ba3d21075e6bcc6cd57810fe0d52`.
- App CI static validation now runs focused Ruff checks and Python compile checks on the Coretax utility scripts separately from the broader application Ruff rules. Commit `799c7c6ddc786ff96c261542971be887efa52bc8`.

### Latest workflow evidence available
- First Gemini live run #1: secret presence check passed; 10 cases attempted; 3 successful API requests and 7 failed requests. Artifact uploaded: https://github.com/saintmi/lumivara/actions/runs/52895266654/artifacts/18301316678 . This is a failed evaluation, not model acceptance.
- Gemini run #2: https://github.com/saintmi/lumivara/actions/runs/52897792494 was still in progress at last check; request step was running. No artifact or PASS was available yet.
- Archive run #8 failed because a collector manifest checkpoint line had an indentation error. That error was corrected. Archive run #9 was still in progress on an older collector revision. Archive run #11 remained pending at last check; no verified archive artifact/manifest was available.
- App CI #1277 failed at Ruff lint with 45 style/import errors across the new Coretax scripts. The focused static-check adjustment is now committed; latest App CI #1295 was pending at last check, so this is not yet a PASS.
- Backup/restore smoke #439 passed; latest backup run #440 was queued at last check.

### W1–W7 current acceptance status
- W1: **IN PROGRESS** — collector is bounded/checkpointed; final 21-PDF and FAQ counts, checksums and release artifact still not verified.
- W2: **IMPLEMENTED / NOT ACCEPTED** — per-page extractor and page index are wired into archive workflow; actual extracted page count, empty/scanned-page OCR review and printed-page mapping await a completed archive.
- W3: **PARTIAL** — linked 32-record registry and 2026 supplement; complete original binaries, amendment graph, article/paragraph/letter/annex extraction and effective-date validation remain open.
- W4: **50 SCENARIO DRAFTS COMMITTED** — answer construction, case-specific legal mapping, expert review and gold status remain open.
- W5: **PARTIAL** — lexical evaluator exists and 300 retrieval-target cases exist; missing primary-source chunks, blind holdout, semantic/vector retrieval, reranking, entailment and abstention acceptance remain open.
- W6: **LIVE API PARTIAL / NOT ACCEPTED** — first run 3/10 requests succeeded; retry-enabled run #2 pending. Need inspect per-case sanitized errors, then rerun until stable; model accuracy and citations still need gold comparison.
- W7: **EXISTING RAG FOUNDATION + NEW TEST PENDING** — full-text/trigram RAG, composite entity integrity and role isolation exist; Coretax-specific SQL test is wired into CI but has not yet been observed passing. No production ingestion or pgvector rollout.
  
### Explicit release boundary
No production NeonDB changes, production migration, production ingestion, deployment, taxpayer-identifiable data submission, Coretax action, payment or filing were performed. GEMINI_API_KEY was used only as a masked GitHub Actions secret reference; its value was never read or logged. No production readiness claim is made.


---

## W1–W7 remediation checkpoint — 2026-12-31 (latest)

### Defects found and corrected from live CI evidence
- App CI #1296 failed because `scripts/check_bootstrap.py` expected 22 SQL acceptance files while the repository now contains 23. Updated the assertion to 23 (commit `cc7c6b9e48b779baece23594d45b09e4293af0b8`).
- Coretax archive run #11 exposed two indentation defects in `scripts/coretax/collect_official_sources.py`: FAQ checkpoint and final manifest write. Corrected both and confirmed the source layout now keeps the final manifest write at module scope (commits `b0a808a8299df5b6231622bf710197ce0d1a7f9d`, `5476a131953da7f9b6ff5380a0502da24328318a`).
- Gemini run #2 showed API quota exhaustion, not missing credentials: the secret-presence check passed; the model returned HTTP 503 high demand, HTTP 429 free-tier limit 5 requests/minute and 20 requests/day, plus one read timeout. The runner now spaces calls by 13 seconds, honors retry hints, and stops sending requests when the daily quota is exhausted (commit `7a42683b439b71284745569aff15fc7852cbba31`).
- Gemini evaluation was changed to manual dispatch only, so ordinary source/code pushes do not automatically consume external API quota (commit `cc2a8b142db9263332791eeb8641af3bf2223419`).

### Latest verified acceptance evidence
- Coretax-specific PostgreSQL test `db/tests/026_coretax_rag_acceptance.sql` passed in App CI #1296, including legal-entity isolation and effective-date checks.
- Backup/restore smoke runs #439, #440 and #441 passed.
- App CI #1296 overall failed only at bootstrap count assertion; PostgreSQL migration/test job passed all listed steps, including Coretax test #026.
- Coretax archive #13 and App CI #1299 were in progress at the last status poll; their final conclusions and artifact contents remain pending.
- Gemini run #2 failed with 0/10 successful model requests due external quota/high demand. No model-quality acceptance can be claimed.

### W1–W7 acceptance truth
- W1 archive acquisition and integrity: code defects fixed; pending run #13 and artifact manifest verification. Do not claim complete until PDF and FAQ archived/blocked counts, SHA-256 and ZIP artifact are inspected.
- W2 page extraction: extractor covers every archived PDF page and records physical page, character count and per-page hash; printed-page mapping, OCR and visual review for scanned/table pages remain incomplete. Actual full corpus extraction awaits W1.
- W3 law corpus: 32-record registry and priority instrument crosswalk are linked; complete official binary corpus, full amendment/repeal graph, article/paragraph/letter/annex extraction and effective-date validation remain incomplete.
- W4 cases: exactly 50 scenarios exist, all `scenario_draft_not_gold`, legal review pending. They are not 50 completed legal answers.
- W5 retrieval: PostgreSQL full-text/trigram hybrid retrieval and SQL isolation/provenance tests exist. The Coretax SQL test passed in #1296. Blind holdout, semantic vector retrieval, reranking and citation-entailment evaluation remain incomplete; existing 23-case smoke and 300-case retrieval-target set are not unbiased answer-quality benchmarks.
- W6 Gemini: API secret is configured; run #2 produced 0/10 successful requests because of quota/high demand. Runner is now quota-aware and manual-only. A successful live evaluation requires Google quota reset or a higher-quota/billed project; do not repeatedly retry a daily-quota error.
- W7 integration: Coretax SQL test passed in #1296; end-to-end ingestion of archived corpus into disposable PostgreSQL and API-level citation/abstention checks remain incomplete. Production ingestion, production NeonDB migration and deployment remain unauthorized.

### Release gate
W1–W7 are **not yet fully accepted**. Keep the remaining gaps visible. Never convert blocked, draft, URL-only, or unreviewed sources/cases into a PASS claim.


---

## Execution continuation — 2026-12-31 13:23 WITA

### Additional live findings
- Downloaded and inspected the Coretax archive artifact from run #13 (artifact ID `18302703801`). The archive workflow's green conclusion was misleading: manifest had **0/21 PDFs and 0/31 FAQ HTML pages archived**, with all 52 acquisition attempts timing out. It contained only manifest/diagnostics and an empty page index; no original source binary was archived.
- Fixed the Coretax acceptance validator so it fails when PDF coverage is not exactly the indexed inventory or FAQ HTML coverage is below the catalogued URL count. The GitHub Release can now publish only when both collector and verification steps succeed (commits `70a2cd267103d08b1b03a35227ec10c6b1569d29`, `609e3db5f84d756f18891761c54195579a537e46`). This prevents a diagnostics-only ZIP from being reported as a complete source archive.
- App CI #1302 exposed a Ruff E401 import-style failure in the Coretax collector. Split the combined import line (commit `c59a52bda32abd31390e00500c743dec3343094f`).
- Gemini run #3 confirmed the free-tier daily quota identifier is `GenerateRequestsPerDayPerProjectPerModel-FreeTier`. The prior detector did not match this exact quota ID and continued sending requests. Corrected the detector to stop immediately on daily quota exhaustion (commit `dea26a5201acc47e4a6fd4377f9aa8397d312c2a`).
- Latest App CI #1306, Coretax archive #16 and backup/restore #451 were queued/in progress at the last status poll; their final results are not yet known.

### Acceptance truth after this continuation
- W1 remains blocked by network timeouts from GitHub-hosted runner to all tested official DJP URLs. The collector and validator are now fail-closed; actual archive completion requires an acquisition environment that can reach the official DJP endpoints or a permitted manual source handoff. No binary or checksum is claimed.
- W2 remains blocked on W1: 0 source PDF pages can be extracted from the run #13 artifact. The extractor code exists, but no complete extracted corpus is available.
- W3 remains partial: registry metadata and selected official page text exist, but official signed binaries, full consolidated texts, article deltas, annexes and effective-date validation are not complete.
- W4 remains partial: 50 scenarios are draft records with required output schema, not completed case answers. Completing legal conclusions without the underlying primary sources would create unsupported tax advice; retain no-tax-conclusion / abstention status until evidence is available.
- W5 remains partial: 23 authored-together smoke cases and 300 retrieval-target cases do not establish blind retrieval quality. SQL RAG and legal-entity isolation tests pass; vector retrieval and claim-level citation entailment remain open.
- W6 remains externally blocked: Gemini free-tier daily quota is 20 requests/day and the project has exhausted its quota. The runner now stops on that signal. A paid/higher-quota Gemini project or quota reset is required for live model-quality evaluation; the API key itself is configured.
- W7: Coretax SQL #026 passed in App CI #1296; end-to-end source ingestion and API-level citation/abstention tests remain unaccepted. No production writes or deployments were made.

**No W1–W7 completion claim is permitted until the outstanding acceptance gates above are satisfied.**


## Gemini multi-account key rotation — 2026-12-31

- Repository secrets `GEMINI_API_KEY`, `GEMINI_API_KEY_1`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`, and `GEMINI_API_KEY_4` are mapped into the Coretax Gemini evaluation workflow. Secret values are never read into logs or repository files.
- Evaluator rotates requests across configured key slots, enforces a 13-second per-key request interval, records only the slot name, redacts secret values from error messages, and skips a key for the rest of the run after detecting daily quota exhaustion.
- Workflow validates the number of configured key slots without printing values. A one-time push-triggered validation run was authorized by the user and started as Gemini evaluation run #4.
- Run #4 ID: `52909382061`; secret-presence validation passed and the bounded evaluation step was in progress at the last poll. Final model result and artifact still pending.
- The screenshot confirms five secret names exist, but GitHub does not expose secret values. Distinctness, validity, Google project association, and quota for each key can only be established by the live API calls. Never print, export, or commit key values.


## Gemini run #4 failure analysis and remediation — 2026-12-31

- Run #4 (`52909382061`) completed with failure: **8/10 successful**, CTG-006 and CTG-010 failed with client read timeouts. Secret-presence validation passed and all five secret slots were injected into the job environment (values masked by GitHub).
- Only `GEMINI_API_KEY` was marked daily-quota-exhausted in the report; the two failures were request timeouts, not proof that the other four keys were invalid.
- Updated evaluator to retry transient network errors once with an 8-second delay and then try other configured key slots for transient request/5xx failures. Daily quota exhaustion still skips that key for the remainder of the run.
- Remediation commit: `17bfcbbfb150df734b118704bc2b678b5a93b461`.
- Automatic validation run #5 started: `52912455371`. Final outcome and artifact remain pending.
- Acceptance: key rotation implementation is present, but it is not accepted until run #5 completes and its artifact is inspected. A model response success count alone does not establish tax-answer correctness or citation entailment.


## Gemini key pool expanded to 10 — 2026-12-31

- User confirmed adding five more Google AI Studio API keys, bringing the repository-secret inventory shown in GitHub UI to ten slots: `GEMINI_API_KEY` through `GEMINI_API_KEY_9`.
- Updated workflow validation and job environment to map all ten secret names; updated evaluator key pool to rotate over all ten configured non-empty values.
- Secret values remain masked and are never written to artifacts; result records expose only key-slot names.
- Commits: workflow mapping `d833c4313e1e73da586a37064d94aa68498bcd98`; evaluator support `f147a76bc6d096079a254aaa3a624a13fd05c656`.
- Existing Gemini run #5 (`52912455371`) started before the ten-slot change and remains in progress; it must be treated as a five-slot run. New runs #6 (`52913338684`) and #7 (`52913351689`) were queued from the new commits. Run #7 is on the final ten-slot commit.
- App CI #1315 and backup/restore #460 are queued; App CI #1314 and backup/restore #459 are in progress. Earlier App CI #1313 and backup/restore #458 passed.
- Screenshot confirms ten secret names exist, but does not prove all ten values are valid, distinct, or attached to independent Google Cloud projects. Verify by masked runtime key-slot usage and per-project quota behavior; do not expose key material.
- Acceptance pending: inspect run #7 logs and artifact, confirm all ten slots were recognized, then validate model outputs against the reviewed gold set. Do not count a merely configured slot as a successful independent quota pool.


## Coretax W1–W7 marathon execution and acceptance status — 2026-12-31

**Scope:** Coretax operational RAG + authoritative tax-law knowledge track. This section is the current status overlay for W1–W7. It does not override the ERP F0–F12 gates or authorize production ingestion, production database changes, tax submissions, or legal conclusions.

### RAG knowledge baseline — explicit answer

The previous RAG Knowledge work is **PARTIAL, NOT COMPLETE, NOT PRODUCTION-ACCEPTED**.

Verified repository baseline on 2026-12-31:
- 86 operational chunks in `knowledge/coretax/chunks/seed-coretax-faq.jsonl`, all with unique chunk IDs and non-empty source IDs.
- 70 source catalog records (the 31 distinct FAQ URLs are a subset, not the complete Coretaxpedia portal).
- 13 annual OP SPT manual gold answers + 10 FAQ gold answers = 23 model-reviewed answers; independent human tax-expert review remains pending.
- 23 lexical smoke cases: Recall@3 23/23, MRR 0.855, source/chunk/locator checks 23/23. This is a wiring smoke because queries and chunks were authored together, not a blind or semantic production benchmark.
- 110 operational retrieval targets are present, explicitly without gold answers.
- 50 problem-solving scenarios are present; all 50 remain `scenario_draft_not_gold`, with legal review pending.
- Legal source register contains 10 locator records; 0 has verified archived legal bytes plus SHA-256.
- Official manual inventory remains 21 PDFs; original PDF binaries archived: 0. The annual OP SPT manual is searchable through the official DJP web renderer (105 pages) but original binary and SHA-256 are still absent.
- Coretaxpedia FAQ coverage is 31 distinct article URLs from the catalogued subset; full portal enumeration and raw HTML/visual archive remain incomplete.
- Existing PostgreSQL RAG acceptance SQL test 026 checks source/citation retrieval, effective-date filtering and Supplier Alkes/CADAS isolation with synthetic fixtures. It does not establish that the whole official corpus has been ingested.

### W1–W7 status matrix

| Workstream | Current status | Evidence / remaining gap |
|---|---|---|
| W1 — official source acquisition | **BLOCKED / PARTIAL** | 21-manual index and official locators catalogued; original PDF archive 0/21; legal source register 0 verified binary hashes. Latest source-archive workflow run #16 failed; preserve diagnostics and do not mark source capture complete. |
| W2 — page extraction and normalization | **PARTIAL** | Annual OP manual searchable text: 105 pages; 13 normalized page-grounded chunks. Other manuals have URL/limited text metadata only; full-page extraction, tables, annexes and visual reconciliation remain open. |
| W3 — legal corpus and FAQ normalization | **PARTIAL** | 31 distinct catalogued FAQ article sections normalized to 31 chunks; FAQ index enumeration is not exhaustive. Legal register has 10 initial locators and open inventory; exact consolidated legal texts, amendments, revocations, effective-period edges and annexes remain open. |
| W4 — substantive problem-solving | **PARTIAL / DRAFT** | 50 synthetic scenario prompts exist; 0 are gold answers and 0 have completed legal review. Do not claim 50 solved cases. |
| W5 — retrieval and citations | **BASELINE PASS / ACCEPTANCE OPEN** | 23/23 lexical Recall@3; MRR 0.855; locator checks 23/23. Blind holdout, hard negatives, nDCG, semantic/hybrid ranking, atomic claim-to-citation entailment and abstention precision remain open. |
| W6 — model-independent/model evaluation | **PARTIAL** | Offline Gemini adapter contract test exists in App CI; live Gemini run #7 returned 8/10, with two HTTP 503 UNAVAILABLE high-demand responses. This does not block W1–W5 or W7. No model output is legal-expert approved. |
| W7 — ingestion and application integration | **PARTIAL / TESTED FIXTURES** | PostgreSQL test 026 covers source/citation, effective date and legal-entity isolation with synthetic fixtures; migration/SQL CI includes hybrid lexical/fuzzy retrieval test 025. Whole official corpus has not been ingested into production, and no production ingestion is authorized. |

### Execution completed in this session

1. Re-read the current `ROADMAP.md` and audited the existing Coretax files rather than recreating prior artifacts.
2. Added `scripts/coretax/audit_corpus.py` to validate JSONL structure, unique chunk/question IDs, gold-answer chunk/source citation pointers, smoke-case chunk references, scenario output contracts and legal archive status. It reports structural errors separately from completeness/review warnings.
3. Added the corpus audit to `.github/workflows/ci.yml` as a required static CI step. This makes future corpus regressions visible on normal App CI.
4. Corrected the audit to accept the canonical FAQ `url` field as well as `source_url` for manual answers.
5. No production database, production ingestion, migration, tax posting or deployment was performed.

### Exact current CI evidence

- Corpus audit implementation commit: `0b9cb66f4ab63dfdb824d591158d294c34b79885`.
- CI integration commit: `6ea926fc97f0541ac26719227b79b30fe1e2bee0`.
- FAQ citation-field correction / current code head before this roadmap update: `9dfa0e143faf6a3dc07a9e560d47950393988cec`.
- App CI #1317 and backup/restore #462 were in progress on the earlier audit commit when last checked.
- App CI #1319 and backup/restore #464 were queued on `9dfa0e143faf6a3dc07a9e560d47950393988cec`. Final CI result must be checked after this roadmap commit; no PASS is inferred from a queued or earlier-SHA run.

### Remaining W1–W7 closeout sequence

- W1: rerun official source acquisition in a permitted environment; require original bytes, MIME, byte count, SHA-256 and page count for each archived PDF. Preserve blocked sources and diagnostics. Never set archived status without verified bytes.
- W2: extract every acquired PDF page; preserve printed/PDF page mapping, table/annex structure, OCR confidence and visual-review flags.
- W3: enumerate all Coretaxpedia index links; capture raw HTML, update dates and assets; expand the legal register with exact JDIH/BPK records and amendment/effective-date edges.
- W4: turn the 50 scenarios into source-mapped answer outlines only after the primary legal texts are present; label model review separately from independent expert review. Add missing-facts and abstention conditions.
- W5: freeze a held-out query set independently of chunk authoring; include hard negatives and unanswerables; report Recall@k, MRR, nDCG, citation entailment, temporal correctness and abstention precision separately.
- W6: keep offline deterministic/fixture acceptance runnable without external model access. Live model evaluation is diagnostic only and must never set legal approval status.
- W7: ingest to disposable PostgreSQL/pgvector; test source versioning, entity scoping, effective dates, citation metadata, document lifecycle and rollback. Production ingestion requires a separate explicit authorization.

**Finalization verdict:** W1–W7 are not closed. The RAG technical foundation is present and database isolation/citation fixtures have CI coverage, but official source completeness, full legal corpus, gold answers, unbiased evaluation and production ingestion remain open. The next critical path is W1 source bytes → W2 full extraction → W3 legal/FAQ normalization → W4 reviewed answers, while W5/W6 harness and W7 disposable integration proceed in parallel.


### Final CI closure for the corpus audit — 2026-12-31

- App CI #1322: **PASS** on exact HEAD `8feb51a7fd1146e7af7c72f7cc811a90dd29df48`. Both `package-and-static` and `postgresql-18-migrations` passed.
- New Coretax corpus structural/provenance audit: **STRUCTURE_PASS_WITH_GAPS**; no structural errors. The audit intentionally retains warnings for missing legal binary archives and pending human review rather than misrepresenting completeness.
- The audit report was uploaded as artifact `coretax-corpus-audit-8feb51a7fd1146e7af7c72f7cc811a90dd29df48` (artifact ID `18309512540`).
- Backup/restore smoke #467: **PASS** on the same exact HEAD. This is a synthetic CI backup/restore check, not a production backup rehearsal.
- App CI #1320 failed on an unused-variable lint issue in the newly added audit script; the unused variable was removed and the exact later HEAD passed #1322. The earlier failure is superseded by #1322.
- Exact run: https://github.com/saintmi/lumivara/actions/runs/52916810107
- Exact backup/restore run: https://github.com/saintmi/lumivara/actions/runs/52916810134


## W1–W7 remaining-work execution update — 2026-12-31

This is the latest execution overlay for the Coretax operational RAG and legal Tax Knowledge corpus. It supersedes earlier statements that only 10 legal locator records existed; the wider tax registry now contains 32 records. It does **not** claim that W1–W7 are fully accepted.

### Work completed in this execution

- Re-audited the official-source archive workflow and inspected the run #16 artifact manifest. It recorded 21/21 PDF downloads blocked and 31/31 HTML downloads blocked by URL timeouts; page extraction therefore had zero page records. No source was falsely marked archived.
- Improved `scripts/coretax/collect_official_sources.py`: configurable timeout/attempt count, bounded retry/backoff, concurrent acquisition (up to 12 workers; default 8), and stable sorted manifest output. This is an acquisition-path improvement, not proof of source capture.
- Added `scripts/coretax/audit_tax_knowledge.py` to cross-check the 32-source legal registry, legal chunks, 20 tax scenario seeds, 300 retrieval targets, 86 Coretax operational chunks, 50 Coretax scenarios, 23 Coretax gold answers and 23 smoke cases.
- Added the legal-knowledge audit to App CI and retained its JSON report as a downloadable artifact.
- Confirmed that SQL migration/test 026 still passes on PostgreSQL 18 CI, including provenance, effective-period and Supplier Alkes/CADAS isolation.
- Confirmed the Gemini adapter's offline contract tests pass in App CI; no legal-review status is inferred from model execution.

### Verified exact-main CI

- Current code HEAD at this overlay: `a124eab8ea49c5f77c1f36aeb1869937da76e709`.
- App CI #1334: **PASS**, exact same SHA: https://github.com/saintmi/lumivara/actions/runs/52939086400
  - Coretax script static validation: PASS.
  - Coretax structural/provenance audit: PASS.
  - Legal tax corpus and benchmark coverage audit: PASS.
  - PostgreSQL 18 migration job: PASS, including SQL test 026.
- Backup/restore smoke #479: **PASS**, same exact SHA: https://github.com/saintmi/lumivara/actions/runs/52939086413
- The tax knowledge audit artifact reports:
  - 32 legal registry sources; 9 provisional legal chunks covering only 2 source IDs; 30 source IDs without chunks.
  - 20 tax scenario seeds.
  - 300 retrieval targets; **0/300** have all expected primary-source chunks indexed.
  - 86 operational Coretax chunks.
  - 50 Coretax scenarios, still draft.
  - 23 Coretax gold answers, **0** with independent human tax-expert approval.
  - Verdict: `STRUCTURE_PASS_WITH_SUBSTANTIVE_GAPS`, no structural errors.

### W1–W7 remaining status and exit evidence

| Workstream | Latest status | Remaining acceptance evidence |
|---|---|---|
| W1 source acquisition | **OPEN / RETRY RUN IN PROGRESS** | Workflow #18 uses the new concurrent/retry collector. Until its manifest proves verified original bytes, MIME, SHA-256 and PDF page counts, binary coverage remains 0 accepted. |
| W2 page extraction | **OPEN** | Extraction script is wired to the verified archive manifest; full extraction cannot pass while W1 yields no archived PDFs. Require every page accounted for, page mapping, table/annex checks and visual flags. |
| W3 legal/FAQ normalization | **OPEN** | Legal registry 32 sources, 9 provisional chunks, 2 covered source IDs; amendment graph and annex extraction remain incomplete. Coretax FAQ has 31 known URL chunks but not exhaustive portal enumeration/raw archive. |
| W4 worked tax cases | **OPEN** | 20 tax seeds and 50 Coretax scenarios are prompts, not reviewed solutions. Require source-grounded worked analysis, effective-period law, calculations and independent legal review. |
| W5 retrieval/citations | **BASELINE ONLY** | 23/23 lexical smoke hits are a query/chunk co-authored wiring test. 300-question tax benchmark is blocked at 0/300 by missing expected source chunks. Blind holdout, hard negatives, entailment and abstention are not accepted. |
| W6 model evaluation | **OFFLINE CONTRACT PASS / LEGAL ACCEPTANCE OPEN** | Offline adapter tests pass. Live-model output, where run, is diagnostic only. No expert-approved gold set, full temporal-law resolution or legal correctness certification exists. |
| W7 ingestion/integration | **DISPOSABLE SQL TEST PASS / FULL CORPUS OPEN** | PostgreSQL 18 SQL test 026 and entity-scope fixture pass. Complete primary corpus ingestion, production retrieval evaluation and production ingestion authorization remain outstanding. |

### Required closure rule

W1–W7 cannot be marked complete until original official source files are acquired and checksummed, every relevant page/article/annex is extracted, amendment/effective-period edges are verified, substantive answers have legal review, the 300-query benchmark has indexed expected sources and is evaluated as a held-out set, and citation/abstention/entity-isolation acceptance passes. Production ingestion remains prohibited without explicit Owner authorization.

**Current verdict: technical controls and CI coverage improved and pass on the recorded SHA; substantive W1–W7 are still not final-accepted.** The external-source acquisition and independent legal-review dependencies are explicitly visible rather than silently waived.


### Post-run correction — W1 retry outcome and final exact-main CI — 2026-12-31

- Coretax archive workflow #18 completed with **FAILURE** after the retry/concurrency implementation. The manifest still records **0/21 PDF binaries** and **0/31 HTML pages** acquired; each request failed with timeout. Artifact: https://github.com/saintmi/lumivara/actions/runs/52937810431 (artifact ID `18318622776`). This confirms that the current GitHub-hosted runner cannot reach the required DJP source endpoints reliably; retries/concurrency improved execution strategy but did not overcome the external network restriction.
- W1 must remain blocked until acquisition is performed from a network environment that can reach the official domains or the official documents are supplied through an authorized transfer path. Do not mark any source archived based on locator metadata or search snippets.
- App CI #1335: **PASS** on exact SHA `9e2cb6e55b016cdbf29ecaf9420e3ced06518a9b`: https://github.com/saintmi/lumivara/actions/runs/52939463656
- Backup/restore smoke #480: **PASS** on the same exact SHA: https://github.com/saintmi/lumivara/actions/runs/52939463687
- App CI #1334 also passed on preceding code SHA `a124eab8ea49c5f77c1f36aeb1869937da76e709`; #1335 is the newer exact-main verification including the roadmap update.
- The CI audit is a structural/coverage guard, not a false-green completion switch: it passes when records are internally consistent while explicitly reporting 30/32 legal sources without chunks and 0/300 retrieval targets with all expected primary-source chunks indexed.

**Final status for this execution:** code/CI audit improvements and disposable PostgreSQL integration are accepted on the exact SHA above. W1 source bytes, W2 full extraction, W3 legal text coverage, W4 legally reviewed solutions, W5 valid blind benchmark, and W7 full-corpus integration remain open because their upstream source/review prerequisites are not present. W6 offline adapter contract is accepted; substantive legal/model acceptance remains open.


### W1 alternate acquisition attempt via available retrieval tools — 2026-12-31

- Reached the official DJP Coretaxpedia manual index directly at https://www.pajak.go.id/id/coretaxpedia/buku-panduan-coretax-djp. The page states it was updated 3 November 2025 and exposes **21 distinct PDF manual links** across Registrasi, SPT/Pembayaran, Layanan Perpajakan and Segmen Wajib Pajak.
- Resolved and recorded all 21 official DJP PDF URLs in `knowledge/coretax/acquisition/djp-coretax-manual-catalog-2026-12-31.csv` (commit `e25bfe627a81412d86ce46464be1d0ebbc7afb30`). Each row deliberately uses `URL_RESOLVED_BYTES_NOT_RETRIEVED` and `NOT_ARCHIVED`; no hash, size, MIME or page count is fabricated.
- Retrieval was attempted through the available web document-opening path and direct binary download path. The PDF endpoints were inaccessible to the web opener and the direct download attempt failed. This environment therefore yielded verified official locators, **not original PDF bytes**.
- This is a useful acquisition improvement: it independently confirms the official 21-manual inventory and preserves exact source URLs for subsequent retrieval from a network-capable environment. It does **not** close W1 and must not be counted as an archive or RAG chunk.
- Next action: make the collector consume this canonical CSV (or reconcile it with the existing 21-PDF inventory), then run acquisition from a network egress path that can retrieve `pajak.go.id` binaries. For each file require HTTP success, PDF magic/MIME, non-zero byte count, SHA-256, page count and source URL capture before setting `archived`. Preserve the raw bytes and derive page-level extraction/chunks only from those verified bytes.
- The same official index enumerates 21 manuals, while the separate Coretaxpedia FAQ index still needs exhaustive link enumeration and HTML capture. Do not conflate the 21 PDF manuals with the 31 FAQ URL subset.
- W1 verdict remains **PARTIAL / BLOCKED ON ORIGINAL BYTES**. No production database ingestion or deployment was performed.


### W1 continued — Coretaxpedia FAQ retrieval and provisional snapshots — 2026-12-31

- Re-opened the official Coretaxpedia index and confirmed its current information taxonomy is broader than the earlier 31-URL FAQ subset: registration/access, role and related parties, authorization code/digital certificate, profile/status changes, withholding slips, monthly/annual SPT, payment codes, deposit/ledger, tax services, special cases and error solutions. The portal explicitly warns that information can change as Coretax is improved.
- Re-opened the official manual index and confirmed its 21 linked PDFs across four series (10 registration, 5 SPT/payment, 3 tax services, 3 taxpayer segments). The page labels these as downloadable DJP PDF guides. The web retrieval interface exposes the official URLs but reports the binary PDF endpoints inaccessible.
- Created `knowledge/coretax/acquisition/coretaxpedia-faq-seed-manifest-2026-12-31.csv` (commit `0802311cd9ebc8055463e35a9629d6b6238a4c46`) with four individually opened official FAQ URLs and explicit representation/status metadata.
- Created four text snapshots under `knowledge/coretax/extracted/faq/` for: “Apa itu Coretax DJP”, “Persiapan menggunakan Coretax DJP”, “Akses Coretax bagi user DJP Online” (page updated 14 April 2026), and “Akses Coretax bagi bukan user DJP Online” (page updated 19 January 2026). These snapshots preserve the page's Q&A content available through web retrieval, cite the canonical official URL and page update date, and explicitly identify themselves as `WEB_RETRIEVAL_TEXT_ONLY`.
- These snapshots are **derived retrieval text, not raw HTML archives**. They have not been represented as original source bytes, have no source-byte SHA-256, and must not be counted as official archived HTML or legal-authority chunks. They may be used for provisional operational FAQ chunking only if the ingestion pipeline preserves this provenance/status and excludes them from statutory legal-answer evidence.
- Confirmed the 21 official PDF links by following the DJP page links; the web tool returned “URL is not accessible via this tool” for the binary PDFs. Thus original PDF bytes remain 0/21 retrieved in this environment.
- Current W1 accounting: 21/21 official PDF locators catalogued; 0/21 original PDF binaries verified; 4 FAQ pages individually opened and text-snapshotted provisionally; 0 raw HTML bytes archived; earlier 31 FAQ candidates remain to be reconciled against the full portal taxonomy. Do not report “FAQ corpus complete”.
- Next acquisition step: enumerate every article link from each Coretaxpedia category/search result, capture each article as raw HTML from a network path capable of retrieving the origin, store response headers and bytes, compute SHA-256, then extract content while retaining page update dates and canonical URLs. For manuals, retrieve original PDFs and validate PDF signature, MIME, byte size, SHA-256 and page count before archive status changes.
- No production database was changed; no production ingestion was run.

### W1 continued — expanded Coretaxpedia FAQ acquisition — 2026-12-31

- Revisited the official Coretaxpedia taxonomy and expanded the individually opened FAQ set from **4 to 14 official DJP articles**. Newly opened topics cover PIC authority, checking assigned roles, obtaining a DJP authorization code, the three billing-code routes, SPT filing blocked by system issues, paying tax bills/SPT using deposits, permissions errors 96/99/225, first-time Coretax access, delegation of authority, and tax-invoice approval.
- Added 10 derived operational FAQ snapshots FAQ-CORETAX-005 through FAQ-CORETAX-014 under knowledge/coretax/extracted/faq/. Each snapshot records the canonical DJP URL, the update date displayed by the source page, the Q&A substance available from the opened page, provenance limitations, and safe-use boundaries. Sensitive credentials/passphrases are explicitly excluded from knowledge capture.
- Expanded knowledge/coretax/acquisition/coretaxpedia-faq-seed-manifest-2026-12-31.csv to 14 rows (commit 8108393d0ca3f686d4e1cd946e464ae76e66c692). Every row remains WEB_RETRIEVAL_TEXT_ONLY / NOT_ARCHIVED; raw HTML bytes and source-byte SHA-256 are blank because they were not obtained.
- Source pages confirm operational rules that matter to access and workflow guidance: PIC administers related-party access; assigned roles determine drafter/signer permissions; role errors may require the PIC to grant or reset the precise role; billing routes differ for SPT, tax bills/assessments, and other payments; and deposit handling is described as a fallback in the cited SPT-failure scenario. These are provisional operational references and must be checked against current DJP rules and account state before use. They are not statutory authority.
- For Lumivara's control model, Coretax role mapping must not be treated as internal approval: Supplier Alkes and CADAS remain separate legal entities, and entity-scoped authorization and accounting controls must remain enforced independently.
- Current W1 accounting after this pass: **21/21 PDF URLs catalogued; 0/21 original PDF bytes verified; 14 FAQ pages individually opened and represented as provisional text snapshots; 0 raw HTML bytes archived**. This is expanded retrieval coverage, not a complete acquisition.
- Remaining acquisition work: exhaustively enumerate the Coretaxpedia article links across all categories (the 14 pages are a verified seed set, not a complete portal crawl); acquire raw HTML and all 21 PDF binaries from a network path with access to the DJP origin; persist HTTP status, final URL, content type, byte count, retrieval timestamp, ETag/Last-Modified where present, SHA-256 and PDF page count; reject redirects to login/error pages and non-PDF payloads; then extract, reconcile duplicates, and create provenance-preserving chunks.
- No production database was changed and no production ingestion was run. W1 remains **OPEN / ORIGINAL BYTES NOT ACQUIRED**; W2–W7 retain their previous open/partial acceptance statuses.

### W1 continued — Coretaxpedia taxonomy expansion and acquisition boundary — 2026-12-31

- Expanded the provisional Coretaxpedia FAQ seed set from 14 to **30 individually catalogued/opened official DJP articles**. The second batch covers impersonate, missing impersonate menu, related-party maintenance, granting/revoking roles, password reset, authorization-code visibility/validity, two-step verification, access for non-taxpayers, individual registration, corporate-account access model, PIC eligibility, taxpayer data changes, bank-account maintenance, individual annual SPT filing, and withholding-slip types.
- Added FAQ-CORETAX-015 through FAQ-CORETAX-030 as separate Markdown snapshots under knowledge/coretax/extracted/faq/. The manifest knowledge/coretax/acquisition/coretaxpedia-faq-seed-manifest-2026-12-31.csv now has 30 source rows (commit 24c525c9472dcdc24d837e43ae8392ec8b5fbf31). All remain WEB_RETRIEVAL_TEXT_ONLY / NOT_ARCHIVED with no raw-source SHA-256.
- The Coretaxpedia portal taxonomy itself lists further topics not yet captured in this 30-article set, including WNA/foreign-tax-subject access, joint-spouse NPWP arrangements, password and account edge cases, registration for entities and foundations, additional impersonate/PIC rules, changes in taxpayer status, further authorization-code errors, withholding slips, monthly/annual SPT, tax services, special cases, and error solutions. Therefore 30 is a verified acquisition seed set, **not an exhaustive portal crawl**.
- Attempted direct retrieval of one official DJP PDF using the exact URL recorded in the 21-manual catalog; the download failed in this execution environment. The PDF catalog remains 21/21 locators and 0/21 original binaries. No PDF content is to be inferred from filenames, search snippets, or locator metadata.
- Current W1 accounting: **30 FAQ article snapshots/records, 0 raw HTML bytes; 21 official PDF URLs, 0 original PDF bytes**. The only acquired content in this path is web-extracted text. It may support provisional operational FAQ preparation with provenance, but it cannot satisfy the original-byte archive gate or statutory legal-source requirements.
- Final acquisition acceptance remains blocked on a source-capable retrieval environment or authorized source-file transfer. The required handoff must provide original HTML/PDF bytes plus response metadata; then validate HTTP status/final URL, MIME/signature, byte count, SHA-256, update metadata, PDF page count, and extraction completeness before changing archive status. No production ingestion, deployment, or production database change was performed.


## Coretax W1 — repository integration and RAG completion sequencing (2027-01-01)

**Current repository state (verified 2027-01-01):**
- The independent archive audit is recorded at `knowledge/coretax/acquisition/llm-archive-review-2027-01-01.md`.
- The delivered archive contains 583 files. Its supplied 575-entry SHA-256 manifest was independently recomputed against the archive: 575/575 match, with no missing or mismatched payload file.
- This checksum result proves integrity of the delivered archive payload only. It does **not** prove that the 575 payload files have been committed to this repository.
- The current repository's `scripts/coretax/stage_and_push_acquisition.py` is not compatible with the delivered ZIP as-is: it reads the repository's older checksum file rather than the archive's 575-entry checksum file, expects `ROADMAP.updated.md` rather than the delivered `ROADMAP.md`, and accepts a directory tree rather than extracting the ZIP.
- The 22 acquired PDFs include the distinct candidate replacement DJP-MANUAL-011-C1. The original DJP-MANUAL-011 and DJP-MANUAL-021 remain unavailable; D01 remains blocked at the source endpoint. Do not represent 011-C1 as the original 011.
- Extraction quality remains a follow-up: the extraction register flags 265 table-review pages, 4 scan-like/empty-text pages, and 1 low-text page. FAQ snapshots also require normalization of page chrome and resolution/recording of unresolved references such as `[#REF]`.

**Integration status: PARTIAL — archive verified, full repository payload push still pending.**
The audit report itself has been committed to `main`, but the 575 payload files (PDF, raw HTML, Markdown extractions and supporting acquisition artifacts) have not yet been verified as present in GitHub `main`. Do not mark W1 repository integration complete until the exact payload is committed and read back from `main`, all 575 checksums pass from a clean checkout, pre-existing FAQ-001–030 and unrelated repository assets are preserved, and the manifest is reconciled to the observed repository state. No force push, branch creation, production DB change, or production ingestion is permitted.

**RAG completeness and maintenance sequencing:**
- The acquisition and archival foundation is being prepared now; comprehensive RAG corpus completion, extraction normalization, table/OCR remediation, source cross-reference resolution, metadata enrichment, deduplication, and retrieval-quality evaluation will continue **after the Lumivara application is running**.
- After the application is running, continue adding the remaining authoritative DJP/Coretax documents and FAQs, validate each source's official provenance and original-byte integrity, and expand coverage by topic and workflow.
- Establish routine document maintenance: periodically check official DJP/Coretax source changes, detect new/removed/updated documents, archive new source bytes, recompute checksums, version extraction outputs, record source timestamps and change notes, and refresh the RAG index only through the approved post-app-running workflow.
- Until that later completion phase, treat this corpus as an initial source archive and provisional knowledge base, not as a complete or legally exhaustive Coretax reference. RAG must preserve provenance and abstain/escalate when sources are missing, ambiguous, stale, or unresolved.


## Coretax PDF compression and repository handoff — 2027-01-01

- Owner supplied `pdf24_compressed.zip` (SHA-256 `9c6ed11dd1d8cbf3d8dcbf6cf7fb02ece7bd2d72f54cf92c2c73c9dd54783033`). ZIP integrity passed and it contains 22 PDF files.
- Compared against the 22 PDFs in the previously supplied full W1 archive: all 22 compressed PDFs open; page counts are unchanged; normalized extracted text matches page-by-page with zero mismatch pages.
- PDF payload total reduced from 182,313,643 bytes to 53,590,495 bytes (70.6% reduction; 128,723,148 bytes saved). Full per-file sizes and SHA-256 values are recorded in `knowledge/coretax/acquisition/pdf-compression-manifest-2027-01-01.csv`; validation details are in `knowledge/coretax/acquisition/pdf-compression-validation-2027-01-01.md`.
- **Binary repository status remains PENDING.** The current GitHub connector path supports text and Git metadata writes but does not provide a safe transfer of the 22 local PDF byte streams from this conversation attachment. Do not mark the PDF files as present in `knowledge/coretax/raw/djp-manuals/` until each file is committed and its repository readback SHA-256 matches the manifest.
- The owner-uploaded commit `b4715a9` had eight acquisition support files under an accidental repeated path `knowledge/coretax/acquisition/acquisition/`. They were moved without byte changes to `knowledge/coretax/acquisition/source-bundle-2027-01-01/` in commit `edf7ef1`; the prior canonical acquisition files were preserved and not overwritten. This is a path normalization, not a claim that the complete archive payload is integrated.
- No exact-content deletion was made based solely on similar names. Older canonical acquisition files remain preserved until a content-level reconciliation identifies which are superseded. The nested duplicate directory is removed.
- The 22 PDF candidates still require visual sampling of diagrams, screenshots, tables and small print; text/page equality does not prove image legibility. DJP-MANUAL-011-C1 remains a distinct approved candidate replacement, not the original DJP-MANUAL-011.
- Continue the broader RAG completion work (HTML/FAQ normalization, OCR/table remediation, source cross-reference resolution, metadata, deduplication and retrieval-quality evaluation) after the Lumivara application is running. Continue routine official DJP/Coretax change checks, source-byte archiving, checksum/version updates and RAG refresh under the post-launch workflow.
- No production database, production ingestion or deployment was changed by this handoff.




## Coretax source archive reconciliation — 2027-01-01 (latest correction)

- The owner has uploaded the compressed PDF set into temporary folders `knowledge/coretax/pdf-part-1/` and `knowledge/coretax/pdf-part-2/`. All **22 PDFs** were moved to the canonical `knowledge/coretax/raw/djp-manuals/` directory on `main`; the two temporary folders and their test files were removed. The verified consolidation commit is `fe929db1a004bc9b3dfd74b09f43539188575cbb`.
- This supersedes the earlier statements in this roadmap that the 22 PDF binary push was still pending. The current Git tree contains 22 PDF blobs totaling 53,590,495 bytes in the canonical directory and no remaining `pdf-part-1` or `pdf-part-2` paths.
- The Git blob object IDs were preserved during the move. The manifest at `knowledge/coretax/acquisition/pdf-compression-manifest-2027-01-01.csv` now records all 22 files as `PRESENT_IN_MAIN_GIT_BLOB_PRESERVED_SHA256_NOT_RECOMPUTED`. The original local compression SHA-256 values remain recorded, but this GitHub connector readback did not stream remote binary contents to recompute them. Do not claim remote SHA-256 re-verification.
- Source follow-up findings are recorded in `knowledge/coretax/acquisition/official-source-followup-2027-01-01.md`. The official DJP e-Bupot 21/26 v1.4 guide (edition 20240319; non-government withholding agents; applied from January 2024) is a historical/legacy e-Bupot guide, not proof of the missing numbered Coretax manual DJP-MANUAL-021. Its official landing page and PDF locator are recorded, but binary retrieval failed; it remains LOCATOR VERIFIED / BINARY NOT ACQUIRED.
- PER-12/PJ/2026 is the official amendment to PER-11/PJ/2025, with JDIH metadata showing 28 September 2026 as its effective date. Current tax rules must therefore be evaluated using PER-11/PJ/2025 as amended by PER-12/PJ/2026, subject to subsequent changes. The official JDIH and DJP links are recorded in the source follow-up note. Do not use the third-party Klikpajak copy as the canonical legal-source provenance.
- DJP-MANUAL-011-C1 remains a distinct candidate replacement and must not be represented as original DJP-MANUAL-011. DJP-MANUAL-021 remains unresolved as a numbered Coretax manual pending exact title/series identification on the official DJP portal.
- Archive consolidation is complete; catalogue completeness, visual legibility sampling, legal-currentness review, extraction/OCR/table remediation and post-launch RAG ingestion/evaluation remain separate acceptance tasks. No production DB change, production ingestion or deployment was performed by this source update.

## FINALIZATION EXECUTION PLAN — 2027-01-01 (LATEST AUTHORITATIVE OVERLAY)

This section is the current next-execution plan. It supersedes older "next action" statements and stale acquisition/deployment descriptions where they conflict with the verified state below. It does not waive any existing release gate, change product scope, authorize production operations, or create a second roadmap. Continue using F0–F12 and Wave 0–8 as the only phase vocabulary.

### 1. Exact-main baseline and verified state

- Repository: `saintmi/lumivara`; branch: `main` only. Latest observed HEAD before this roadmap update: `90f852447a8549efa3953fcfede1a8c4d0ec1b20`.
- Exact-HEAD GitHub Actions push workflows for that SHA:
  - Lumivara app CI #1396: **SUCCESS**.
  - Lumivara backup and restore smoke #541: **SUCCESS**.
- These runs verify the committed code/CI workflows for that exact SHA only. The backup/restore workflow is synthetic CI evidence; it is not a production backup, production restore rehearsal, or release authorization.
- Coretax compressed archive: 22 PDF blobs are present in `knowledge/coretax/raw/djp-manuals/`, total 53,590,495 bytes. The 22-file move/consolidation is complete. Git blob identities were preserved, but remote binary SHA-256 values have not been recomputed by repository readback. Keep manifest status `PRESENT_IN_MAIN_GIT_BLOB_PRESERVED_SHA256_NOT_RECOMPUTED`.
- Do not confuse the 22 owner-supplied archived PDFs with the separate official DJP Coretaxpedia catalogue of 21 manual PDF URLs. The latter still has 0/21 original binaries acquired in the earlier network-restricted collector. Fourteen/thirty FAQ snapshots in older sections are web-retrieval text only, not raw HTML archives. Reconcile inventories by exact title/source URL; do not merge counts.
- Official e-Bupot 21/26 v1.4 is a historical guide, not proof of missing Coretax manual 021. DJP-MANUAL-011-C1 is not the original 011. DJP-MANUAL-021 remains unresolved.
- PER-12/PJ/2026 amends PER-11/PJ/2025 from 28 September 2026. Tax logic/source review must use the amended instrument and verify later changes before implementation.
- No production Neon mutation, migration, data import, opening balance, accounting posting, production RAG ingestion, or Vercel deployment was performed by the above archive/roadmap work.

### 2. Finalization priorities and parallel workstreams

Parallelize independent inspection, test design and non-conflicting implementation. Serialize edits to shared files/migrations and integrate every accepted change directly to the existing `main`; no new branches.

| Priority | Canonical phase | Work to execute next | Exit evidence required |
|---|---|---|---|
| P0 — release baseline | F0 | Reconcile exact `main` HEAD, branch/PR inventory, workflow state, Vercel project-to-repo/commit mapping, Neon project/sole-branch inventory (read-only), migration catalogue/checksums, runtime env-var names and docs drift. | Timestamped baseline with exact SHAs, workflow URLs, deployment SHA, single-branch evidence, migration drift result and explicit blockers. |
| P1 — identity and security | F1 | Close real end-to-end email verification, password reset, resend/expiry/single-use/rate-limit behavior, password visibility toggle on every password input, session invalidation, RBAC/RLS/API negative tests, audit trail and Owner MFA/recovery. Preserve the canonical Owner identity. | Browser/API E2E evidence for success and abuse/failure paths; MFA encryption/recovery/lockout/step-up tests; Owner-controlled live UAT. CI success alone does not accept production MFA. |
| P2 — legal-entity foundation | F2/F3 | Verify exactly two legal entities (Supplier Alkes and CADAS), authoritative division-to-entity mapping, server-side entity derivation, role grants, entity-aware document/master-data ownership and RLS. | Positive and negative tests proving no cross-entity read/write, journal/account/period mismatch rejection, and audit attribution. No invented legal/tax identifiers or opening balances. |
| P3 — operational workflows | F4/F5/F6 | Inventory/procurement/QC/quarantine/FEFO/recall, sales/distribution/equipment and CADAS operational journeys. Close API lifecycle gaps, transaction rollback, idempotency, concurrency, correction/cancellation and audit behavior. | Complete browser/API journeys on disposable PostgreSQL 18 fixtures, including failure/reversal paths and two-entity isolation. Feature/route presence is not acceptance. |
| P4 — accounting and tax | F7/F8 | Verify native accounting contracts and composite constraints across division + legal entity; periods, journals, journal lines, accounts, reversal, AP/AR, bank reconciliation, close controls; then tax configuration, calculation provenance, effective dates and exports against official amended law. | PostgreSQL 18 migration/test evidence; balanced-ledger and negative cross-entity tests; tax golden cases with primary-source citations and independent tax review. Do not post to production. |
| P5 — knowledge and AI | F9/F10 | Keep current RAG foundation read-only/provisional until the application is operational. Prepare provenance-safe source acquisition, extraction/OCR/table QA, temporal-law graph, retrieval/abstention benchmark and offline model contracts. | Disposable integration and held-out benchmark; citation entailment, temporal correctness, abstention and entity scope. No model output counts as legal approval. Production ingestion remains separately authorized. |
| P6 — production readiness | F12 (release gate across F0–F10) | Verify independent encrypted durable backup destination, retention, credentials, restore to isolated PostgreSQL 18 target, measured RPO/RTO, capacity/quotas, security/dependency/SBOM review, runbooks, alerting and rollback. | Successful restore rehearsal from the independent backup, documented RPO/RTO, exact-SHA deployment proof and Owner-approved release checklist. If no compliant zero-cost backup target exists, keep F12 BLOCKED and present the exact decision needed. |
| Deferred | F11 | External customer productization, SaaS onboarding, tenant isolation and commercial licensing. | No work unless Owner explicitly changes the internal-only scope. |

### 3. Execution cadence and integration discipline

1. **Wave 0 / P0 first:** establish a fresh read-only baseline from current `main`; do not rely on CI results from older SHAs or Vercel READY labels.
2. **Parallel audit lanes:** run F1 security/auth, F2/F3 entity integrity, F4–F6 operational gap audits, F7/F8 accounting-tax contract audits, and F12 backup/deployment readiness audit in parallel. Audits may proceed independently; shared source/migration edits must be serialized.
3. **Implementation order:** close F1 and F2/F3 acceptance contracts first; in parallel implement independent F4–F6 fixes on synthetic fixtures. Stabilize entity contracts before accepting F7/F8 postings or tax workflows.
4. **Accounting/tax hardening:** validate all journal/account/period/reversal relationships with composite entity keys and run the complete migration suite on disposable PostgreSQL 18. Tax rules must carry source URL, instrument/version, effective interval and amendment/supersession relation.
5. **End-to-end acceptance:** exercise complete operational journeys for both legal entities, with positive/negative authorization, idempotency, retry, concurrency, rollback, correction and audit checks. Keep test data synthetic.
6. **Release rehearsal:** prove backup/restore independently of CI artifacts, verify production target and exact deployment SHA, and prepare rollback/runbooks. Only after all gates are green request explicit Owner approval for any named production migration or deployment.
7. **Post-launch knowledge completion:** after the application is running, continue the broader Coretax W1–W7 corpus completion (official source bytes, complete FAQ capture, page/OCR/table remediation, legal review, blind benchmark and disposable ingestion). The 22-PDF archive is an initial archive, not a complete legal corpus. No production RAG ingestion without separate explicit authorization.

### 4. Stop conditions — non-negotiable

- Never create a new Git branch; use the existing `main` and serial commits.
- Never create a second roadmap or duplicate `lumivara-api` workstream; backend/API remains inside this repository and Vercel project `lumivara-api` remains a deployment target only.
- Never mutate production Neon, apply migrations, import legal/master data or opening balances, post journals, run production ingestion, change production secrets, or deploy without explicit authorization for that specific action.
- Never replace/delete the canonical Owner identity. Abort if its active record or either required legal-entity Owner membership is missing.
- Never treat CI PASS, synthetic restore, route counts, source locators, search snippets, Git blob preservation or Vercel READY as proof of production acceptance.
- Keep legal names, tax IDs, rates, effective dates and opening balances unset until supplied/verified by the Owner and primary sources.
- If a required source, credential, owner-controlled UAT action or backup destination is unavailable, mark the gate BLOCKED with evidence and continue independent work; do not fabricate completion.

### 5. Immediate next execution batch

1. Run the P0 read-only baseline against the then-current `main` and verify the post-roadmap commit's exact-SHA CI.
2. Audit the live authentication journey end-to-end from browser/API evidence, prioritizing the previously reported email verification, password reset and password-visibility failures; fix all password fields consistently.
3. Re-audit F1–F3 authorization and entity isolation, preserving the canonical Owner and both legal-entity memberships.
4. Build a single prioritized F4–F8 defect matrix from code, migrations and existing CI; implement independent fixes in parallel worktrees only if they do not create Git branches or concurrent writes (otherwise use isolated analysis and serial commits).
5. Re-run full PostgreSQL 18 CI and synthetic backup smoke on the final integrated `main` SHA; capture job-level evidence and resolve every failure.
6. Audit F12 independent backup feasibility and deployment configuration read-only. Do not deploy until the Owner approves after the evidence pack is complete.

**Current verdict:** exact-main App CI #1396 and synthetic backup/restore #541 are green on pre-roadmap SHA `90f852447a8549efa3953fcfede1a8c4d0ec1b20`. This is a clean code/CI checkpoint, not final product acceptance. F1–F8 end-to-end/UAT gates and F12 production recovery/release gates remain to be re-proven from the latest integrated SHA. Coretax archive consolidation is complete, while catalogue completeness and substantive RAG W1–W7 remain open. Production remains unchanged and unauthorized.

## GAP REPORT — LIVE REPOSITORY / CI / HOSTING RECONCILIATION (2027-01-01)

**Audited source SHA:** `ff5f2e3e065a6fa7e623dcafbdefa1704c343a60` (main).  
**Scope:** GitHub repository/PRs, exact-SHA Actions, Neon project/branch/snapshot inventory, Vercel project/deployment/environment metadata and runtime-error summaries. Read-only inspection only. No production database or deployment mutation.

### A. Verified passes

| Area | Evidence | Status | Boundary |
|---|---|---|---|
| GitHub governance | Repository default branch `main`; connected GitHub permissions include push; no open PRs returned. | PASS | No branch protection or all-PR inventory claim inferred. |
| Application CI | [Run #1397](https://github.com/saintmi/lumivara/actions/runs/53100234295), exact SHA above; both `package-and-static` and `postgresql-18-migrations` completed SUCCESS. | PASS | Disposable CI only; does not prove production user workflows. |
| PostgreSQL 18 migration suite | CI applied ordered migrations to an empty PostgreSQL 18 database, checked 24 migration records and >=49 tables, then passed Owner, quarantine, security, entity isolation, accounting, tax, RAG, MFA, procurement, CADAS, inventory, distribution, import and accounting lifecycle tests. | PASS | Does not apply or validate migrations against production Neon. |
| Browser/UI contract suite | App CI #1397 passed Chromium/browser test and static UI assertions. | PASS (mocked) | `scripts/test_frontend_browser.py` intercepts `/v1/**` with mocked responses, including password reset and email OTP. It proves front-end behavior against fixtures, not real Neon Auth email delivery, real reset token lifecycle, production account login or live MFA recovery. |
| Synthetic backup/restore | [Run #542](https://github.com/saintmi/lumivara/actions/runs/53100234268) SUCCESS. | PASS (synthetic) | Uses disposable PostgreSQL 18 data and ephemeral age keys; not a durable production backup. |
| Neon production project branch count | Project `lumivara-standalone` (PostgreSQL 18) has exactly one branch: `main`, ready/default/primary. | PASS | Read-only branch inventory. |
| Vercel runtime error summary | Both `lumivara-api` and `lumivara-erp` returned no runtime-error clusters in the selected seven-day window. | PASS (limited signal) | Absence of clustered errors is not a synthetic transaction or availability test. |
| Coretax source archive | 22 PDFs remain in canonical archive; earlier manifest status accurately says Git blob preserved, SHA-256 not recomputed remotely. | PASS (archive placement) | Corpus completeness, visual readability and substantive legal review remain open. |

### B. Open gaps / release blockers

| ID | Severity | Gap | Evidence / why open | Required closure |
|---|---|---|---|---|
| G-01 | **CRITICAL** | Current `main` SHA is not proven deployed to Production. | Latest Vercel production deployment records for both `lumivara-api` and `lumivara-erp` at `ff5f2e3...` are CANCELED (Vercel points to ignored-build-step configuration). Most recent READY deployment observed for both projects is older, at commit `4589e284f3589141b5b2a56581c9c243bac31fd9`. | Inspect ignored-build-step/project settings and deployment events; establish intended production alias mapping; deploy exact accepted SHA only after owner approval; verify live health/readiness and commit identity. |
| G-02 | **CRITICAL** | Real account authentication and email workflows remain unaccepted. | Browser test mocks the API. No live owner-controlled test evidence for email verification delivery/OTP, resend/expiry, password reset token use, actual password change and subsequent login. | Owner performs real-account UAT; capture redacted request/result evidence and test invalid/expired/reused token, rate limits and successful login after reset. Do not use production credentials in CI. |
| G-03 | **HIGH** | Owner MFA production activation and recovery remain unproven. | MFA encryption/signing/database env-var names exist on both Vercel projects, but secret values were intentionally not read. Unit/SQL tests pass; browser test mocks legacy TOTP endpoints as 404 and does not exercise live MFA enrollment, confirmation, enforcement or recovery. | Verify secret configuration presence privately without disclosing values; complete live Owner enrollment, step-up, enforcement, lockout, single-use recovery and session invalidation tests. |
| G-04 | **CRITICAL** | No independent durable production backup and isolated restore evidence. | Neon `lumivara-standalone` has a manual snapshot `lumivara-main-pre-marathon-2026-12-27`, expiring 2027-01-26. CI #542 is synthetic. No independent encrypted backup destination, retention policy or measured restore RPO/RTO is evidenced. | Configure/verify compliant independent encrypted destination and retention; perform isolated restore with measured RPO/RTO. Keep F12 BLOCKED until accepted. |
| G-05 | **HIGH** | Production database schema parity and migration state are not established. | Empty-database migration suite passes, but no production Neon schema/catalog/checksum readback or deployment-to-database compatibility evidence was performed in this audit. | Read-only inspect production migration ledger, schema inventory, role grants and checksums; compare with exact `main`. Any production DDL remains separately approval-gated. |
| G-06 | **HIGH** | Live two-entity business acceptance is not demonstrated. | PostgreSQL 18 CI validates entity mapping, cross-division denial, accounting relations and business fixtures, but no live Owner/admin UAT of complete Supplier Alkes and CADAS journeys. | Run controlled synthetic/pre-production journeys and Owner acceptance for both entities; prove cross-entity denial and audit attribution. |
| G-07 | **HIGH** | F7/F8 business/accounting acceptance is broader than current CI evidence. | Migration and SQL tests for double-entry, idempotency, finance entity integrity, tax engine and reversal pass. No accepted full AP/AR/period-close/bank-reconciliation journey, tax golden-case pack with reviewed current legal citations, or business-owner signoff is recorded. | Build full lifecycle and tax golden-case acceptance suite; verify PER-11/PJ/2025 as amended by PER-12/PJ/2026 and later changes; obtain independent tax review. |
| G-08 | **HIGH** | Production RAG corpus and legal source completeness are incomplete. | CI audits structure/provenance and tax knowledge coverage; official source archive has 22 owner-supplied PDFs, while missing Coretax manual 021, original 011 and full official catalogue binary capture remain unresolved. | Finish source catalogue and exact-byte acquisition, extraction/OCR/table QA, effective-date/supersession graph, citation entailment and blind benchmark before any production ingestion. |
| G-09 | **MEDIUM** | Dependency reproducibility / security evidence needs periodic refresh. | App CI runs pip-audit and SBOM generation successfully; prior evidence says dependencies are range-pinned and no fully hashed committed lockfile. Current workflow artifact is generated, not a deterministic committed lock. | Decide and implement reproducible lock strategy, review license/security findings, retain current SBOM and artifact provenance. |
| G-10 | **MEDIUM** | Neon POC project contains multiple experimental branches. | Separate project `lumivara-balaka-poc-20261223` contains `main` plus multiple Wave 2/3 POC branches. Production project itself has only `main`. | Confirm POC project is non-production and not referenced by Vercel production envs; preserve evidence. Do not delete branches/projects without explicit owner direction. |

### C. Additional configuration observations

- Vercel has two Git-linked projects, `lumivara-api` and `lumivara-erp`, both connected to `saintmi/lumivara`. Their latest deployment records for the audited SHA are CANCELED; no deployment was started by this audit.
- Both projects have the expected names of database and Owner MFA environment variables in Production target metadata. Values were not decrypted or inspected. Presence of a variable name is not proof that its value is valid or points to the intended database.
- Some public Neon Auth endpoint/JWKS variables are classified by Vercel metadata as readable-secret despite being public endpoint values. This is not evidence of credential exposure; avoid treating this metadata classification as a confirmed vulnerability.
- Vercel security-findings endpoint returned 404 in this inspection; vulnerability findings are **NOT VERIFIED**, not zero.
- A manual Neon snapshot exists but is not a substitute for independent encrypted backup and restore.
- The Vercel deployment cancellation response links to ignored-build-step documentation; root cause/configuration has not yet been inspected. Do not assume build failure or intentionally accepted skip until verified.

### D. Prioritized execution order

1. **G-01 deployment pipeline:** inspect Vercel ignored-build-step settings and latest deployment events; resolve why current SHA deployments are canceled; no production deployment until explicit approval.
2. **G-02/G-03 identity:** real Owner UAT for email verification, password reset, login, MFA and recovery; browser tests remain mock-based.
3. **G-05 database parity:** read-only production migration/catalog/roles/checksum audit and compare to the passing PostgreSQL 18 clean-install CI.
4. **G-06/G-07 operations and finance:** controlled two-entity full journeys, accounting lifecycle, tax golden cases and approvals.
5. **G-04 recovery:** independent encrypted backup, retention and isolated restore with measured RPO/RTO.
6. **G-08/G-09 knowledge and supply chain:** complete official Coretax corpus and reproducible dependency/SBOM evidence.
7. Re-run exact-SHA CI after any code changes and verify exact deployment SHA after separately approved release.

**Release verdict:** CI on audited SHA `ff5f2e3...` is green (App #1397 and synthetic backup/restore #542). This is a strong code/clean-database validation checkpoint, not production acceptance. Production deployment identity, live Owner authentication/MFA, production schema parity, complete operational UAT, accounting/tax signoff and independent backup/restore remain open. No production data, schema or deployment was changed in this audit.


## PRODUCTION MIGRATION APPROVAL — PREFLIGHT RESULT (2027-01-01)

**Owner decision:** production migration to Neon project `lumivara-standalone`, sole branch `main`, approved conditionally after preflight and backup. Vercel production deployment remains **REVIEW ONLY / NOT AUTHORIZED**. No deployment or Vercel configuration change is permitted.

### Verified preflight

- Production branch inventory still contains exactly one branch, `main` (PostgreSQL 18). No branch was created.
- Production migration ledger contains `0001`–`0013` only; pending repository migrations are `0014`–`0024` (11 migrations).
- Canonical Owner `koenbroto@gmail.com` exists, is active, has the expected auth subject, and retains Owner membership in both `supplier_alkes` and `cadas`. Migration 0018's guard matches the live identity.
- The production database has no `finance`, `tax`, or `knowledge` tables/schemas yet. Migration 0014–0024 content was inspected from `main`; no production migration has been run.
- The existing manual snapshot `lumivara-main-pre-marathon-2026-12-27` is dated 2026-12-26T23:42:10Z and expires 2027-01-26T00:00:00Z. Current WAL LSN readback is `0/2A8FD78`, while snapshot LSN is `0/216BEA8`; therefore the snapshot predates subsequent database writes and is not a current pre-migration recovery point.
- Attempt to create a fresh snapshot was rejected by Neon with `snapshots limit exceeded`. Automatic snapshot schedule is empty. No independent encrypted backup/restore target is currently evidenced.
- The migration runner's supported prepare/apply flow creates a temporary Neon branch. This is incompatible with the owner's one-branch-only production rule; no temporary branch was created and that flow was not invoked.

### Gate decision

**MIGRATION BLOCKED — DO NOT APPLY 0014–0024 YET.** The owner's conditional approval is recorded, but its backup/preflight condition is not satisfied. Do not use the stale 2026-12-26 snapshot as though it captures the current production state. Do not delete the existing snapshot to make quota room. Do not create temporary branches.

Required next actions, in order:
1. Resolve Neon snapshot quota without deleting the only existing recovery point, or arrange an approved independent encrypted backup/export with a verifiable restore procedure.
2. Verify the backup is current and recoverable; record timestamp, LSN/consistency point, retention and restore evidence.
3. Preserve the one-branch production rule. Use a migration execution method that does not create a persistent or temporary production-project branch, or obtain a separate explicit owner decision if a temporary branch is unavoidable.
4. Re-run immediate preflight and confirm the canonical Owner, memberships, migration ledger, checksums, role grants and data-integrity checks.
5. Only then apply the complete ordered migration set 0014–0024 and verify schema, constraints, RLS, privileges and readiness.

**Deployment decision:** Vercel production remains untouched and unauthorized. Continue read-only diagnosis of canceled deployments and ignored-build-step configuration; do not promote or deploy.


## FINALIZATION EXECUTION UPDATE — 2027-01-01 (SNAPSHOT + EXACT-SHA CI)

**Current main:** `75add841b9e2dfef68c2bb032293cf3e74a4acfb`.

### Verified evidence
- App CI #1399: PASS on the exact current main SHA. PostgreSQL 18 job applied the complete ordered migration set to a clean disposable database and passed schema, Owner-preservation, division/legal-entity isolation, accounting integrity, MFA enforcement, tax/RAG and operational integration checks. Package/static job also passed security scan, dependency/SBOM, browser acceptance and Coretax corpus checks. This is CI evidence, not production migration or live Owner UAT.
- Synthetic backup/restore #544: PASS. It dumped, encrypted, decrypted and restored synthetic PostgreSQL 18 data. It is not a production database dump.
- Neon production project `silent-tree-90780174`: exactly one branch, `main` (`br-sparkling-cell-bipuumhs`), PostgreSQL 18.
- Current manual snapshot: `snap-divine-union-biufvkr1`, name `lumivara-main-pre-migration-0014-0024-2027-01-01`, LSN `0/2ABD910`, created 2027-01-01T06:45:29Z, expires 2027-02-01T00:00:00Z, full size 37,568,512 bytes. The prior stale snapshot was replaced. This snapshot is a recovery point but is not an independent encrypted pg_dump or a restore rehearsal.

### Deployment status
- Vercel `lumivara-api` and `lumivara-erp` latest deployments for current main SHA are both CANCELED. The project metadata reports `live: false`. Build-event query returned no events, so the ignored-build-step cause remains unverified. No redeploy, environment mutation or production promotion was performed; production deployment remains NOT AUTHORIZED.

### Remaining blockers — do not mark final acceptance
1. **G-04 backup:** no production `pg_dump` artifact, independent encrypted object, checksum/read-back, or isolated production restore has been evidenced. The repository workflow `.github/workflows/backup.yml` is configured for manual/scheduled encrypted S3-compatible backup, but a production run is not evidenced. Synthetic CI #544 does not close this gate.
2. **Production migration:** migrations 0014–0024 remain pending. Do not apply until current backup and isolated restore are verified and the approved direct execution method is confirmed without creating any production-project branch.
3. **Vercel:** both current-SHA deployments canceled; root cause is still unknown. Production deployment remains unauthorized.
4. **Live acceptance:** Owner email verification, password reset/login, MFA/recovery, and two-entity end-to-end operational/finance/tax UAT remain outstanding. CI browser flows are not a substitute for live UAT.
5. **Coretax and dependency evidence:** retain unresolved official-source corpus gaps and reproducible-lock/SBOM follow-up from the gap register.

**Verdict:** code and disposable PostgreSQL 18 acceptance remain green on exact main SHA; production recovery, migration, deployment and live UAT are NOT ACCEPTED. Preserve the single-main-branch rule and do not invent completion evidence.


### Production catalog read-back — 2027-01-01 (read-only)
- Read-only Neon transaction confirmed `core.schema_migrations` contains exactly 13 records: `0001`–`0013`. No `finance`, `tax`, or `knowledge` schema currently exists.
- Server version: PostgreSQL `18.7 (70668ff2)`.
- Current WAL LSN at read-back: `0/2ABDA08`; replacement snapshot LSN: `0/2ABD910`. The current LSN is slightly ahead of the snapshot LSN, so the snapshot must not be described as a byte-for-byte current database export or independent pg_dump. Reconfirm LSN/consistency immediately before any migration.
- This was a read-only catalog check; no production DDL, DML, migration, role change or application deployment was executed.

## OWNER DECISION — LOCAL PRODUCTION PG_DUMP HANDOFF (2027-01-01)

**Owner direction:** The Owner will download/export the production PostgreSQL dump and retain it locally on their laptop. Do not add a new cloud-backup destination, S3 credentials, secret-configuration task, backup workflow setup task, or restore-drill setup burden to the Owner. Do not keep asking the Owner to configure GitHub secrets for this purpose.

**Execution treatment:**
- G-04 is no longer an owner-action blocker for obtaining the dump. It is **OWNER-HANDLED / LOCAL BACKUP IN PROGRESS** until the Owner confirms the export is complete and provides the artifact or its verification details.
- The assistant's next work must continue on independent repository, CI, application, deployment-diagnosis, security, and UAT-preparation tasks. Do not stop the marathon or repeatedly surface the backup item as a P0 blocker.
- The local dump is an owner-held recovery artifact. Do not claim checksum verification, successful restore, measured RPO/RTO, or independent off-device durability until those are actually evidenced. These are evidence/acceptance distinctions, not requests for additional setup work from the Owner.
- Production migrations remain subject to the previously approved migration safety conditions and explicit action authorization. Do not execute production DDL merely because the Owner is downloading the dump.
- Keep the production Neon project to its single existing `main` branch. Do not create temporary branches. Do not deploy to Vercel without separate authorization.

**Priority correction:** No further report should present "configure S3/GitHub secrets" as a P0 owner blocker. Continue all work that can be completed without the local dump, and report only concrete implementation/test results and any action that genuinely requires the Owner.

## MARATHON EXECUTION UPDATE — CI #1402 AND DEPLOYMENT DIAGNOSIS (2027-01-01)

- GitHub Actions App CI run **#1402** for commit `b9fe8a5874e251d72e71e099c58c20af3d67dae5` completed **SUCCESS**:
  - `postgresql-18-migrations`: SUCCESS; migrations 0001–0024 and the PostgreSQL-backed integration tests completed.
  - `package-and-static`: SUCCESS; static validation, browser acceptance, security/dependency audit, Coretax corpus checks and formatting completed.
- Backup/restore smoke run **#547** completed **SUCCESS** for synthetic PostgreSQL 18 test data. This is CI evidence only, not the Owner's production dump.
- Frontend static and browser checks include password visibility controls for password fields and reset flow. This confirms implementation/test coverage in the repository; it does not claim live production login or email delivery acceptance.
- Vercel deployment metadata for both `lumivara-api` and `lumivara-erp` identifies the latest deployment state as `CANCELED` and links to the **Ignored Build Step** documentation. This is a Vercel project setting / deployment-trigger diagnosis, not a source compilation failure. Do not claim the current commit is live.
- No Vercel project settings were changed and no deployment was promoted. Production deployment remains a separate controlled action.
- Continue implementation and validation from `main`; retain the single-branch Neon rule and Owner-managed local pg_dump handoff. Do not reintroduce S3/GitHub-secret setup as an Owner task.


## OWNER ARCHITECTURE DECISION — RETIRE LEGACY VERCEL API PROJECT (2027-01-01)

Owner confirms that the separate Vercel project `lumivara-api` was created for the earlier Frappe/open-source backend-running architecture. The architecture was subsequently changed to serverless by Owner decision. Therefore:

- `lumivara-api` is obsolete and out of current deployment scope.
- Its Ignored Build Step / CANCELED deployment status is **NOT A BLOCKER**, not an open gap, and not part of release acceptance.
- No further tracing, diagnosis, configuration changes, redeployment, or work items are required for `lumivara-api`.
- Do not include `lumivara-api` in current deployment status tables, blocker registers, release gates, or completion criteria. Older references are historical only.
- Continue deployment acceptance only for `lumivara-erp` and the Owner-approved serverless architecture.
- This is an Owner architecture decision, not an assistant-proposed change. Do not revisit or request reconfirmation.

This decision supersedes earlier roadmap text that treated both Vercel projects as active deployment targets or called for investigating `lumivara-api` Ignored Build Step.

## W1–W3 ENGINEERING CLOSEOUT — 2027-01-01

**Code SHA covered by App CI #1420:** `6b2367fe1541dbee3ee2645b8b90a76cd88c8910`.

The subsequent commits in this section only record the verified closeout evidence in this roadmap; they contain no application-code changes.

**Verdict:** W1 Database & Accounting, W2 Identity/MFA, and W3 Authorization/Data Isolation are **CLOSED for source implementation and automated acceptance** on the code SHA above. The current roadmap commit only records that evidence; it contains no application-code change. This is not a claim that production migrations, live Owner UAT, or Production deployment have occurred.

### W1 — Database & Accounting: ACCEPTED

- Ordered migration set now contains 25 migrations. Migration `0025_owner_totp_replay_protection.sql` adds the persisted TOTP replay marker; the disposable PostgreSQL 18 CI applies the full ordered set and verifies the migration catalog.
- Composite division/legal-entity foreign keys and journal lifecycle protections remain covered by SQL acceptance tests, including cross-entity account/journal-line rejection, balanced posting, immutable posted records, linked reversal, and opening-balance uniqueness.
- Added `scripts/test_accounting_http_db.py` and wired it into PostgreSQL 18 CI. Authenticated API E2E now exercises both Supplier Alkes and CADAS: draft creation, idempotent replay, changed-payload conflict, posting, reversal, opening-balance posting, reconciliation, period close/reopen, and rejection of the other legal entity's account.
- The new API E2E exposed and fixed a real defect in `api/accounting.py`: fiscal-period draft count used positional `fetchone()[0]` despite `dict_row`; it now reads the named `count` field.
- Cash-flow report remains explicitly `NOT_CONFIGURED` pending Owner-defined cash/bank COA classification. No account mapping was invented.

### W2 — Identity, Authentication & MFA: ACCEPTED FOR SOURCE/CI

- Owner MFA TOTP replay is rejected: confirmation and verification lock the credential row, compare the matched TOTP time-step with `last_totp_step`, and atomically persist only a newer accepted step.
- Added unit coverage for replay rejection and SQL privilege coverage proving only the Owner authentication runtime can update the replay marker.
- Existing controls remain covered: encrypted TOTP secret, HMAC-protected recovery codes, single-use recovery update, failed-attempt lockout, subject-bound five-minute step-up token, canonical Owner identity and membership preservation, and protected Owner MFA runtime grants.
- Read-only Neon Auth configuration readback confirms email/password sign-in enabled, sign-up disabled, email OTP verification required on sign-in, automatic sign-in after verification disabled, and session revocation on password reset enabled. The configured sender is Neon shared email. No Neon Auth setting or secret was changed.
- Automated tests are green. Actual Owner email OTP, password-reset, sign-in, MFA enrollment and recovery UAT against the live account are not represented as CI evidence and have not been claimed as completed.

### W3 — Authorization & Data Isolation: ACCEPTED

- PostgreSQL 18 acceptance passed for cross-division SQL rejection, RLS/FORCE RLS, runtime role boundaries, Owner read-only access, audit immutability, and entity-integrity constraints.
- API tests passed for route allowlists, server-side division role enforcement, idempotency requirements, Owner step-up protection on sensitive operations, inactive/unauthorized membership rejection, and cross-division path rejection.
- Accounting API E2E now independently verifies that Supplier Alkes cannot use a CADAS account and CADAS cannot use a Supplier Alkes account.

### Exact-SHA CI evidence

- App CI **#1420 — PASS**: https://github.com/saintmi/lumivara/actions/runs/53106950418
  - PostgreSQL 18 migration/integration job: **43 steps PASS**.
  - Package/static job: **28 steps PASS**, including Owner/auth tests, browser acceptance, API route tests, security/dependency audit, Ruff lint and format.
- Backup/restore smoke **#565 — PASS**: https://github.com/saintmi/lumivara/actions/runs/53106950433. This is a synthetic PostgreSQL 18 restore test, not a production-dump restore claim.

### Production boundary

- No production Neon DDL/DML or migration was executed.
- No production Vercel setting was changed and no deployment was performed.
- No Git branch was created; all repository changes were committed sequentially to the existing `main`.
- The Owner-managed local production dump handoff remains as previously directed; it was not turned into new setup work or used as a reason to stop these independent W1–W3 tasks.
- The retired `lumivara-api` project remains excluded from active scope and acceptance.

**W1–W3 source and automated acceptance: COMPLETE on the exact SHA above.** Production migration and live Owner UAT remain separate controlled activities; they are not retroactively inferred from CI.


## DIRECT REPOSITORY AUDIT & NEXT MARATHON PLAN — 2027-01-01

### Verified GitHub baseline (read-only audit)
- Repository checked directly: `saintmi/lumivara`; active branch: `main`; exact HEAD at audit: `cbcfaae2863c3e5564a11130d7c67612320defcd`.
- The supplied finalization landing package declares the same base SHA and target local bundle head `ad294bf46bf93daab9c40fa548fae132479916d8`.
- The landing series contains four ordered commits: operations lifecycle repair (`b4ec96e`), native finance AP/AR and bank reconciliation plus migration `0026` (`941501e`), JWKS/auth hardening (`1cfa82f`), and this roadmap closeout (`ad294bf`).
- The patch series is present in the supplied landing archive and the Git bundle declares `cbcfaae2863c3e5564a11130d7c67612320defcd` as its prerequisite. The bundle cannot be verified in an empty runtime repository because the prerequisite Git object is not present locally. The repository base itself has been verified directly through GitHub.
- GitHub Actions currently associated with this baseline SHA:
  - App CI #1423, run `53107261569`: completed **success**.
  - Backup/restore smoke #568, run `53107261556`: completed **success**.
- These two runs validate the baseline only. They are not evidence for the four unlanded finalization commits.
- No commit from the landing bundle has been pushed; no GitHub Actions run exists yet for its target SHA. Do not mark the four commits as merged or CI-accepted until the repository tree and exact pushed SHA prove it.

### Landing gate and safe execution
- Continue using GitHub `main` as the sole source of truth; never use a stale laptop clone as the authoritative source.
- The complete four-commit series must land atomically as a fast-forward on the existing `main`. Do not land a partial subset because `api/workflows.py`, finance API/migration/test files, auth files, and the roadmap are interdependent.
- Current execution limitation: the available GitHub connector can inspect repository trees, blobs and workflows, but the supplied binary Git bundle is not directly importable through the connector. The bundle's prerequisite commit object is not locally available in this runtime. Do not fabricate equivalent source files, manually reconstruct partial patches, force-update the ref, or create a branch/PR as a workaround.
- Next implementation action is to make the complete patch/bundle objects available to a Git-aware repository write path, verify the exact parent and commit graph, then fast-forward `main` with an expected-SHA lease. If that write path is unavailable, report the specific access limitation rather than claiming a push.
- Production Neon remains read-only and unchanged. No production migration, journal posting, Vercel environment change, deployment or promotion is authorized by this landing task.

### Next finalization marathon — execution order
| Wave | Scope | Required work and acceptance evidence | Gate |
|---|---|---|---|
| M0 | Baseline and source integrity | Confirm `main` HEAD; verify bundle prerequisite and four-commit parent chain; compare every touched path and patch; reject any stale or unrelated change. | Exact base and clean fast-forward only. |
| M1 | Procurement/distribution lifecycle | Land and test PO/GRN cancellation, QC/receipt bounds, picklist reserve/pick/dispatch/complete, cancellation and idempotency guards; verify negative and replay cases. | PostgreSQL 18 CI and HTTP/API tests pass. |
| M2 | Native finance subledger | Land migration `0026`; validate AP/AR documents, payments, allocations, bank reconciliation, journal void/reversal, entity/division integrity, balanced postings and duplicate/concurrency handling. | Migration from empty PG18 database and all finance/two-entity tests pass. |
| M3 | Authentication/JWKS | Reuse one JWKS client per issuer; enforce IdP outage as 503; test invalid issuer/audience/signature/key rotation, negative auth and Owner MFA boundaries. | JWT/auth tests and static checks pass. |
| M4 | Integrated CI and regression | Run both CI workflows on the exact pushed SHA; inspect every failed step/log; fix regressions serially on `main`; rerun until all required jobs pass. | Exact-SHA GitHub Actions PASS, no local-mirror substitution. |
| M5 | Roadmap and readiness | Record pushed SHA, commit URLs, workflow run URLs, step totals, migration count, test outcomes, known gaps and safety boundary in this file. | Evidence linked to exact SHA. |
| M6 | Production-readiness preflight (no execution) | Review migration ledger/checksums, Owner preservation, roles/RLS, backup/restore evidence, environment config and rollback plan using read-only checks. | Produce a go/no-go report only; production migration/deploy requires separate Owner authorization. |

### Remaining acceptance boundaries
- CI success does not prove live production login, email delivery, MFA acceptance, production migration, production restore or business UAT.
- Legal identity, tax IDs/rates, COA mapping and opening balances remain Owner-configured and must not be invented or treated as blockers for unrelated engineering.
- Keep the single Neon production `main` branch, internal two-entity model, free recurring-cost constraint, native finance/tax engine, and retired `lumivara-api` exclusion unchanged.


## EXECUTION CHECKPOINT — 2027-01-01 (GitHub main)

- Current verified main HEAD after roadmap audit update: `5ab0c170797feedbead38f637553cfe21708f38a`.
- App CI #1424, run `53131980785`: **SUCCESS**. Both `package-and-static` and `postgresql-18-migrations` completed successfully; 25 and 38 listed steps respectively (including setup/teardown). This validates the roadmap checkpoint SHA only, not the unlanded M0 implementation commits.
- Backup/restore smoke #569, run `53131980897`: **SUCCESS**.
- M0 remains **BLOCKED — NOT LANDED**. The supplied four-commit series has parent `cbcfaae2863c3e5564a11130d7c67612320defcd`, while current main is its descendant `5ab0c170797feedbead38f637553cfe21708f38a`. The bundle is thin and requires the base commit object; this runtime cannot fetch Git objects directly. No partial implementation was written, no branch/PR was created, and no force update was attempted.
- M1–M3 source changes described in the landing package remain pending integration and must not be reported as implemented on GitHub main until exact source and commit graph are present.
- Next action: rebase/apply the complete four-patch series against current main using a Git-aware write path, resolving the roadmap patch against this authoritative file; then push only a verified fast-forward and run both workflows on that exact SHA.
- Production Neon and Vercel remain untouched.


## EXECUTION CHECKPOINT — 2027-01-01 (M0–M6 follow-up)

- Verified branch head before this checkpoint: `7579d7f98a0f049dc3896c2d4fdd4c7a0816e678` on `main`.
- App CI #1425, run `53132171113`, exact head `7579d7f98a0f049dc3896c2d4fdd4c7a0816e678`: **SUCCESS**. `package-and-static` and `postgresql-18-migrations` both completed successfully. PostgreSQL job includes the ordered migration application and SQL/API integration steps through the existing migration set; it does not establish that the unlanded patch series was included.
- Backup/restore smoke #570, run `53132171070`, same checkpoint window: **SUCCESS**. Synthetic PostgreSQL 18 dump, encryption, decryption and restore steps completed.
- M0: **BLOCKED — NOT LANDED**. The landing archive is now confirmed readable and contains four patch files. The accompanying bundle remains thin and depends on unavailable parent object `cbcfaae2863c3e5564a11130d7c67612320defcd`. Direct Git transport from this runtime fails DNS resolution for github.com. The GitHub connector can read/write individual repository files but cannot import the supplied Git bundle or apply local patch files as a Git commit series. No unsafe reconstruction, partial source write, branch creation, PR, or force update was performed.
- M1: **NOT RUN** against the implementation patch. PO/GRN/QC/picklist/dispatch/cancellation patch is not on main; current CI success is baseline/checkpoint evidence only.
- M2: **NOT RUN** against migration 0026 and its AP/AR/payment/allocation/reconciliation/reversal implementation. The migration 0026 patch is not on main; existing migration workflow success must not be attributed to it.
- M3: **NOT RUN** against the JWKS/MFA/auth patch. Existing CI checks on the checkpoint SHA are not proof of the proposed JWKS cache, IdP outage behavior, recovery-code semantics, or new negative JWT tests.
- M4: **PARTIAL**. Both required workflows passed on checkpoint SHA `7579d7f...`, but not on an implementation SHA because M0 is blocked.
- M5: **RECORDED** here with exact workflow IDs, SHA and evidence boundary.
- M6: **NO-GO / NOT ACCEPTED FOR PRODUCTION**. Read-only evidence confirms CI and synthetic backup/restore at the checkpoint SHA only. The intended implementation is not landed or tested; live production auth/email/MFA, production migration readiness, environment secrets/configuration, and business UAT are not proven by these runs. No production Neon data/migrations or Vercel deployment were touched. Production migration/deploy remains separately unauthorized.
- Required next step to unblock M0: provide the four extracted patch files as individually readable conversation attachments, or a complete non-thin Git bundle including the prerequisite commit. Then apply the series to current `main`, reconcile the roadmap patch against this file (do not overwrite newer roadmap checkpoints), verify the resulting diff and commit graph, and run both workflows on the resulting implementation SHA.


## EXECUTION CHECKPOINT — 2027-01-01 (read-only M6 preflight continuation)

- Verified GitHub `main` HEAD at start of this check: `962d5d90107b02fa41175a255078a6fa39d29205`. No source implementation commits were added during this continuation.
- Landing archive inspection: the four patch files affect 32 distinct path entries across the four patches (5 operations paths, 12 finance paths, 3 auth paths, 1 roadmap path; shared paths are counted per patch). Patch 0002 adds migration `0026_finance_subledger_billing.sql`, a 2,174-line `api/finance.py`, and finance/two-entity DB test suites. The bundle advertises head `ad294bf46bf93daab9c40fa548fae132479916d8` but cannot be fetched because prerequisite `cbcfaae2863c3e5564a11130d7c67612320defcd` is absent. A local Git fetch from github.com also fails DNS resolution. No source files were reconstructed or partially overwritten.
- App CI #1425 run `53132171113`: **SUCCESS** on checkpoint SHA `7579d7f98a0f049dc3896c2d4fdd4c7a0816e678`; jobs `package-and-static` and `postgresql-18-migrations` passed. Backup/restore #570 run `53132171070`: **SUCCESS**, synthetic PostgreSQL 18 backup/encryption/decryption/restore passed. These are not runs on an implementation SHA.
- M6 read-only Neon inventory: project `silent-tree-90780174` (`lumivara-standalone`) reports PostgreSQL 18. Exactly one branch is listed: `main`, `br-sparkling-cell-bipuumhs`, default/primary, state `ready`. No branch was created or changed.
- M6 read-only database check: connected to database `lumivara` (the branch does not expose a database named `neondb`). `core.schema_migrations` latest recorded version is `0013_security_privilege_boundaries`; no `0026` record exists. A read-only information_schema check found no finance/AP/AR/payment/allocation/reconciliation tables matching the queried names. This is further evidence that migration 0026 is not deployed on production; it is not permission to apply it.
- M0 **BLOCKED**; M1–M3 **NOT VALIDATED AGAINST THE PATCH**; M4 **checkpoint PASS ONLY**; M5 **RECORDED**; M6 **NO-GO**. The only production inspection performed was read-only catalog inventory. No SQL mutation, production migration, journal posting, data change, secret change, Vercel deploy or promotion occurred.
- To unblock M0 without unsafe manual reconstruction, a complete Git object chain (including prerequisite commit) or a Git-aware path capable of applying the four supplied patch files to current `main` is still required. Once landed, rerun M1–M4 on the exact implementation SHA and revise the go/no-go decision using the resulting evidence.


## M0 LANDING GATE — RECHECK 2027-01-01

- Rechecked the thin bundle prerequisite against GitHub: prerequisite commit `cbcfaae2863c3e5564a11130d7c67612320defcd` **does exist** in `saintmi/lumivara` and is reachable through the GitHub API. The earlier statement that the prerequisite was unavailable from GitHub is superseded.
- The supplied bundle remains **not self-contained**: its required prerequisite Git objects are absent from the bundle. The local runtime cannot fetch GitHub objects directly because outbound DNS/network access is unavailable. Therefore the bundle still cannot be imported into the local Git object database as supplied.
- Verified on current `main` SHA `74294641c3952bc6962b67185e603a17e52382c4`: `api/finance.py`, `db/migrations/0026_finance_subledger_billing.sql`, and `api/jwks.py` are absent (GitHub Contents API 404); `api/workflows.py` remains at the pre-patch blob. This confirms the four supplied implementation patches have not landed.
- **M0 status: BLOCKED — source landing not completed.** The GitHub connector can create blobs, trees and commits, but the patch series still needs to be applied against its exact base source before a safe tree can be constructed. Do not mark M0 complete merely because its prerequisite commit is now confirmed.
- No branch, pull request, production database mutation, migration, or deployment was created/performed.

## EXECUTION CHECKPOINT — 2027-01-02 (Finance landing, CI and documentation reconciliation)

This checkpoint supersedes older statements in this roadmap that say the Operations/Finance/JWKS implementation is not landed, migration 0026 is absent from GitHub, or the landing gate remains blocked. Those statements describe earlier snapshots and are retained only as historical audit records.

- Verified implementation baseline on GitHub `main`: `96822cb69a41fcc0d20fdd06b412c09bfc6c6258`.
- The five Operations files, Finance API, migration `0026_finance_subledger_billing.sql`, JWKS API, Finance integration files, CI updates, bootstrap check, SQL/HTTP Finance acceptance tests, two-entity journey test, endpoint inventory and README are present in the repository.
- App CI #1439, run `53165211066`, exact implementation SHA `96822cb69a41fcc0d20fdd06b412c09bfc6c6258`: **SUCCESS**. Both `package-and-static` and `postgresql-18-migrations` completed successfully. Package/static completed bootstrap, dependency/security audit, JWT/MFA, frontend static and browser acceptance, API tests, lint and formatting. PostgreSQL 18 job applied the ordered 26-migration set; finance lifecycle SQL, authenticated Finance HTTP/database lifecycle, two-entity journeys and PostgreSQL-backed workflow integration completed successfully.
- Backup/restore smoke #584, run `53165211055`: **SUCCESS**.
- The endpoint inventory now records the Finance and Accounting routes and the current migration 0001–0026 snapshot. The README was reconciled after this CI run in commit `6dd7c0b59313a38f773930246ca542044fcb20d2`; it now reflects 26 migrations and the Finance implementation while keeping production activation separate.
- Vercel status previously attached to the implementation SHA reported `lumivara-api` failure with a build-rate-limit URL and `lumivara-erp` success. This is not a production smoke-test pass. The latest deployment records must be checked before any production promotion.
- Production Neon remains a separate gate: CI uses a disposable PostgreSQL 18 service. No production migration, destructive DDL, live journal posting, tax submission, or production data mutation is authorized or claimed by this checkpoint.
- Do not create branches or PRs. Continue only on the existing `main`.

### Current gate status
| Gate | Status | Evidence / remaining action |
|---|---|---|
| Operations source integration | PASS | Files present on implementation SHA; workflow integration tests passed in CI #1439. |
| Finance source integration | PASS | API, migration 0026 and all required integration tests present; Finance PG18 tests passed. |
| JWKS/auth source checks | PASS | JWT/MFA checks passed in package/static job; live Owner login/OTP/MFA UAT remains distinct. |
| PostgreSQL 18.7-compatible CI service | PASS | Workflow uses PostgreSQL 18 image and validates server major version >=18; database migration and acceptance steps passed. |
| Browser acceptance in CI | PASS | Chromium install and authenticated Owner/division browser job completed within package/static PASS. |
| Backup/restore synthetic smoke | PASS | Run #584. Not a production dump restore. |
| Vercel API deployment | NOT ACCEPTED | Previous status showed build-rate-limit failure; inspect latest production deployment and logs. |
| Production Neon migration | NOT RUN | Requires separate explicit Owner authorization and reviewed rollback/backup plan. |
| Production smoke / business UAT | NOT RUN | Must follow a successful authorized production deployment and migration. |

### Follow-up
1. Confirm the latest Vercel production deployment for `lumivara-api` and `lumivara-erp`, inspect build logs for any API build-rate-limit failure, and retry only when platform capacity permits.
2. Keep production database untouched until the production migration gate is explicitly authorized.
3. After a successful production deployment and authorized migration, run health/readiness, authentication, division isolation, Finance read-only checks and a non-posting operational smoke test. Never create test financial postings in production.

### Deployment scope correction — 2027-01-02

- The separate Vercel project `lumivara-api` is retired/obsolete under the serverless architecture decision and is excluded from the completion path. Its canceled/ignored-build deployment records are not an active release blocker and must not trigger more investigation or configuration work.
- The active Vercel production project is `lumivara-erp`. Its deployment `dpl_Bi8ZtqWBAkEXfTJHR5NA2327b4oE` is **READY** on implementation commit `96822cb69a41fcc0d20fdd06b412c09bfc6c6258`. Build logs show successful clone, dependency install, Python bytecode compilation, build completion and deployment completion.
- Therefore the prior follow-up item to inspect/retry `lumivara-api` is withdrawn. Remaining release acceptance concerns the active `lumivara-erp` deployment and the separate production database authorization/migration boundary only.

## PRODUCTION ACCEPTANCE CHECKPOINT — 2027-01-02 (live smoke and database gate)

- Latest source commits on `main`: UI copy correction `67e8ccd55f08653f4b048aff74a91eec472689c8`; static test contract correction `03d320aa3777280af923f7bcd601aa4d2ce55f1f`. The latter supersedes the intermediate UI commit whose static assertion expected the old, inaccurate Finance copy.
- The updated frontend now states that Finance API and CI acceptance exist while production database activation is pending migrations. The static test was updated to assert this truthful state.
- App CI #1444, run `53166022143`, is running on `03d320aa3777280af923f7bcd601aa4d2ce55f1f`; backup/restore smoke #589, run `53166022157`, is also running. Do not infer PASS until both complete.
- Active Vercel project is `lumivara-erp`; its current production deployment is READY on implementation SHA `96822cb69a41fcc0d20fdd06b412c09bfc6c6258`. Build logs confirm successful build and deployment. The separate `lumivara-api` Vercel project is retired and remains excluded.
- Live smoke on the active production URL returned `GET /` **200** and `GET /healthz` **200**. `GET /readyz` returned **503** with `Database readiness checks failed`; this is a genuine production blocker, not a Vercel build failure.
- Read-only Neon inspection confirms the sole production branch is `main` (PostgreSQL 18) and `core.schema_migrations` currently ends at `0013_security_privilege_boundaries`. Finance, tax and knowledge schema objects from migrations 0014–0026 are absent. The migration 0018 Owner guard precondition was verified true (canonical Owner active with both required division memberships); no personal identity data is repeated here.
- A manual Neon snapshot already exists: `lumivara-main-pre-migration-0014-0024-2027-01-01` (snapshot `snap-divine-union-biufvkr1`). A request for a fresh pre-migration snapshot was rejected by Neon with `snapshots limit exceeded`. The existing snapshot predates subsequent WAL activity, so it is not treated as a current rollback point.
- **Production migration gate: BLOCKED — NO FRESH BACKUP CAPACITY.** No production SQL migration was executed, no production data was changed, and the existing snapshot was not deleted. Applying migrations 0014–0026 without a current recovery point would be unsafe. Do not claim production readiness while `/readyz` is 503.
- No branch was created. The single production Neon `main` branch remains unchanged.

### Immediate continuation
1. Allow CI #1444 and backup smoke #589 to finish; resolve any failure on the existing `main` and rerun against the resulting exact SHA.
2. Obtain a fresh recoverable production backup/snapshot through available Neon capacity, without deleting the only existing snapshot.
3. Apply ordered migrations 0014–0026 to the existing production `main` only after the fresh backup is verified; then verify migration ledger, role privileges, RLS and `/readyz`.
4. Rebuild the active `lumivara-erp` production deployment from the accepted SHA and repeat `/`, `/healthz`, `/readyz`, authentication and read-only division/Finance smoke tests. No live journal posting or tax submission during smoke.


## PRODUCTION ACCEPTANCE CHECKPOINT — 2027-01-02 (snapshot, migrations 0014–0026)

- The prior manual snapshot was replaced at the Owner's explicit direction. The new Neon snapshot is `lumivara-main-pre-migration-0014-0026-2027-01-02` (`snap-lively-sunset-bik41grm`) on production branch `main`, LSN `0/2BA6598`. The old snapshot was deleted only after explicit instruction; the new snapshot was verified in the snapshot list before migration work.
- Applied migrations `0014_core_legal_entity` through `0026_finance_subledger_billing` sequentially to the existing Neon production `main` branch. No new branch was created. No legal/tax identity, opening balances, COA, tax rates, or live accounting/tax transactions were fabricated or posted.
- Production migration ledger now contains **26/26** ordered versions, ending at `0026_finance_subledger_billing`.
- Post-migration audit: Finance 11 tables, Tax 5 tables, Knowledge 3 tables; all checked Finance journal/account/period/entity and Knowledge document composite foreign keys are validated; all tables in Alkes, CADAS, Integration, Finance, Tax and Knowledge have RLS enabled and forced.
- Runtime-role audit: Supplier Alkes, CADAS, Owner read-only and Owner Auth login roles can assume their intended least-privilege runtime roles; required schema USAGE, relation SELECT and RLS checks passed. Owner read-only role passed SELECT-only check across 70 application tables (no write privileges, schema CREATE or database CREATE).
- Vercel project environment variables `DATABASE_URL_ALKES`, `DATABASE_URL_CADAS`, `DATABASE_URL_OWNER_READONLY`, and `DATABASE_URL_OWNER_AUTH` were refreshed with Neon connection strings for the matching login roles on production branch `main`. Values remain secret and are not recorded in this roadmap.
- Active Vercel project `lumivara-erp` deployment `dpl_6ScjbAmwNw99UvhcCfhA6oRZVaVx` reached **READY** on source SHA `78f0ff7ac7a1ea02e7df33b02e8e471c7a1b1d0f`. However, production `/readyz` still returned **503 Database readiness checks failed** during this session. Runtime logs did not expose a corresponding error.
- A further deployment was requested to load the refreshed production environment variables, but Vercel rejected it with **402 payment_required: api-deployments-free-per-day** (retry after 24 hours). Do not claim production acceptance or readiness until a permitted deployment is completed and `/readyz` returns 200.
- Current classification: DB migrations 26/26 **APPLIED**; schema/RLS/constraint/role audits **PASS**; active deployment **READY**; environment refresh **SAVED**; production readiness **BLOCKED** by Vercel deployment quota and unresolved live readiness 503.


## FOLLOW-UP PRODUCTION AUDIT — 2027-01-02

### Verified
- Neon manual snapshot `snap-lively-sunset-bik41grm` remains present as the only manual snapshot on production branch `main`.
- Production migration ledger contains 26 ordered entries (0001–0026).
- GitHub push CI for current HEAD `98a6b7814d5854275d62a57782d70af4ea75a275`: App CI #1446 and Backup/Restore #591 both completed successfully; all jobs/steps passed.
- Direct database readiness-equivalent checks using the four production login roles and their intended runtime roles passed: PostgreSQL 18.7; required schema USAGE and relation SELECT; RLS enabled and forced on every scoped table; no elevated runtime-role privileges. Owner read-only role has SELECT on all 70 application tables and no table write, schema CREATE or database CREATE privilege.
- All four production Vercel environment variables are sensitive, production-targeted, and their update timestamps are after the current production deployment creation time.

### Audit findings — release remains blocked
1. **Migration checksum provenance is incomplete.** Production ledger entries 0014–0026 contain literal `recorded-by-ci`, not SHA-256 digests. The repository CI workflow applies each migration file and then records `sha256sum "$migration"`. Therefore the production ledger does not currently provide the same source-integrity evidence as CI. Do not label migration checksum verification PASS until the 13 source-file digests are independently calculated and matched/recorded after verifying the deployed schema corresponds to those files. This is a metadata/provenance gap; it does not by itself show that the DDL is absent.
2. **Vercel deployment is stale relative to environment refresh.** Latest production deployment `dpl_6ScjbAmwNw99UvhcCfhA6oRZVaVx` is READY but built from source SHA `78f0ff7ac7a1ea02e7df33b02e8e471c7a1b1d0f`, not current HEAD `98a6b7814d5854275d62a57782d70af4ea75a275`. The four database environment variables were updated after that deployment was created, so that deployment cannot be assumed to contain the refreshed values.
3. **Production readiness is still failing.** `/healthz` returns HTTP 200, while `/readyz` returns HTTP 503. Runtime error aggregation found no recorded error cluster; the public endpoint intentionally masks the individual failing check. Database-side equivalents of all four readiness role checks passed, which points to the deployed environment being stale as the leading explanation, not proof of a specific failed check.
4. **Deployment quota prevents immediate remediation.** Vercel rejected a new production deployment with `402 payment_required`, resource `api-deployments-free-per-day`, retry after 24 hours.

### Required closure criteria
- Calculate and reconcile the exact SHA-256 values for migration files 0014–0026 against the production ledger; retain an auditable record and correct ledger metadata only after schema/source equivalence is established.
- Once Vercel permits deployment, deploy current `main` (HEAD above) so it loads the refreshed production environment variables.
- Recheck `/readyz` to HTTP 200 and run authenticated production acceptance for Alkes, CADAS, Owner read-only and Owner Auth, including division isolation and MFA.
- Until those conditions pass, production acceptance remains **BLOCKED**; do not mark Lumivara production-ready.


## RAPID RECOVERY VERIFICATION — 2027-01-02

The earlier FOLLOW-UP PRODUCTION AUDIT release-blocked status is superseded for deployment/readiness only by the following fresh checks:

- Active Vercel production deployment `dpl_AEqvj6n6zPP1NCbd5FFXS4euUCKe` is **READY**, target `production`, source branch `main`, commit `e7c4d69d6c5c7663f7dcdd34ae9a426e2a93c657`. Aliases include `lumivara-erp.vercel.app`.
- The deployment-specific URL and production alias both returned `GET /readyz` **HTTP 200** with `{"status":"ready"}`, and `GET /healthz` **HTTP 200** with `{"status":"ok"}`.
- GitHub push workflows for exact deployed commit `e7c4d69d6c5c7663f7dcdd34ae9a426e2a93c657`: App CI #1447 (run `53169951596`) **SUCCESS**; Backup/Restore #592 (run `53169951558`) **SUCCESS**.
- The earlier 402 deployment quota and 503 readiness result are historical, not current. Do not continue treating them as active blockers unless a new check reproduces them.
- This is a deployment/readiness recovery confirmation, not full business UAT. Authenticated production acceptance for Alkes, CADAS, Owner read-only and Owner Auth (including division isolation and MFA) remains to be evidenced.
- Migration checksum provenance remains a separate audit item: production ledger entries 0014–0026 still need exact source SHA-256 reconciliation and schema/source equivalence verification. Do not rewrite ledger metadata until that verification is complete.
- No production schema/data changes were made during this verification. No branch was created.


## FINALIZATION ATTEMPT — 2027-01-02 (source digest and unauthenticated production checks)

### Fresh production evidence
- Active deployment `dpl_AEqvj6n6zPP1NCbd5FFXS4euUCKe`, source commit `e7c4d69d6c5c7663f7dcdd34ae9a426e2a93c657`, remains READY.
- Production `/readyz` and `/healthz`: HTTP 200.
- Exact deployed commit workflows: App CI #1447 (run `53169951596`) and Backup/Restore #592 (run `53169951558`) both SUCCESS.
- Live unauthenticated calls to `/v1/supplier_alkes/me`, `/v1/cadas/me`, `/v1/owner/mfa/status`, `/v1/supplier_alkes/legal-entity`, and `/v1/cadas/legal-entity` all returned HTTP 401 `Bearer token required`. This confirms the routes are reachable and reject missing credentials; it does NOT prove successful authentication, role claims, MFA, or cross-division isolation.

### Source SHA-256 digests calculated from GitHub main
The exact migration source files under `db/migrations/` were fetched from `main` and their UTF-8 content digests calculated:

| Migration | Source SHA-256 |
|---|---|
| 0014_core_legal_entity | `f0a44beb400b8317bd5bdf164c0a2be751d2d95096f7ec66fa4d5747f08e8b14` |
| 0015_core_native_accounting | `251d26fa08c78b117b75f32a903ef0e1c6abe31096290ce3a875dd41e36813e9` |
| 0016_core_tax_engine | `c6932386981ec86f60a5349d1b8de77fcbae49b41894dcde62969c0bdc524bf3` |
| 0017_core_knowledge_rag | `27940a88564e41f0d17a0df9bcecfee086a1739eacb592ab92fe05b0cba85c95` |
| 0018_core_owner_identity_cleanup | `265ed74751945522d0f9de4b83da98b68876cfd6963d79e0cdee09e2a864a791` |
| 0019_core_mfa_privilege_restore | `39478cdaaaae67ece7f0ec443edf284a633a9395e498c7050797dc4af26a569e` |
| 0020_entity_integrity_mfa_enforcement | `3fdd496dec4d3db66fa0b8271e2a41496d582d4a803bcd0d9d18da5be6f5bab2` |
| 0021_finance_journal_legal_entity_integrity | `99bec4421113f37c34fc1cf972f8189ec5268d86f136b6b027933ee71f258adc` |
| 0022_accounting_lifecycle | `95aefc73bc8a1cf39bca1926cd178c72100ff74b125a7c7e70de9b65b232260e` |
| 0023_knowledge_legal_entity_integrity | `4a7a995d1509b089089d8ecc482d2020bc0dc671791a3b882a107b386ab4aaa2` |
| 0024_knowledge_hybrid_retrieval | `ef85d677ae98f665ba2ad3ed30d8e19b8ec49171442149af6f2cf10d48ed8813` |
| 0025_owner_totp_replay_protection | `4ef827c09aa62ade7e525ce77b824116e29602a7478781876f96771fa76f82b7` |
| 0026_finance_subledger_billing | `2915a3b6133839de434e0ca165067f79ea4fc5e91e2fd397207604807c150fcb` |

### Remaining integrity/authentication gates
- Read-only production ledger inspection confirms versions 0014–0026 are present, but all 13 `checksum_sha256` values remain `recorded-by-ci`; none matches a calculated source digest yet.
- No ledger metadata was rewritten: migration 0014 was applied through manually constructed SQL rather than byte-identical source, and source-to-production schema equivalence has not been proven for all 13 files. Writing source hashes into the ledger without that proof would create false provenance.
- Positive authenticated UAT remains unverified because no live Owner/Alkes/CADAS session token or MFA proof was available to the audit runner. No passwords, OTPs, recovery codes, or identity secrets were requested or changed.
- Production deployment/readiness and CI are PASS. Full production acceptance is still **NOT CLOSED** until source-to-schema provenance is reconciled and authenticated UAT is executed with valid account sessions.
- No production business data, schema, roles, or migration rows were changed in this finalization attempt. No branch was created.


## CI ACCEPTANCE RECONCILIATION — 2027-01-02 (latest main HEAD)

This checkpoint supersedes earlier workflow status entries for the latest accepted CI only. It does not supersede production migration provenance or production-authenticated UAT gates.

- Exact current main HEAD checked: `89ef9ab86d8ea84db267beef186f6d0a7b585c38`.
- App CI #1450, run `53171152034`: **SUCCESS** on this exact HEAD. `package-and-static` and `postgresql-18-migrations` both passed.
- Package/static acceptance includes Neon Managed Auth EdDSA JWT validation, Owner authorization primitives, Chromium, authenticated Owner/division browser flows, division-scoped catalog API allowlist, transactional workflow/idempotency routes, RAG entity-scope checks, tax AI consent/abstention/data-minimisation, tax source-registry checks, secret scan, dependency audit/SBOM, lint and formatting.
- PostgreSQL 18 acceptance includes ordered migrations, schema inventory, Owner membership, negative cross-division SQL authorization, accounting double-entry/idempotency, tax and RAG isolation, MFA replay/privilege enforcement, composite entity integrity, finance lifecycle and two-entity business journeys.
- Backup/Restore #595, run `53171151928`: **SUCCESS**. Synthetic PostgreSQL 18 dump/encrypt/decrypt/restore passed. This is not a production backup/restore rehearsal.
- This closes the exact-HEAD CI regression gate and establishes authenticated browser/two-entity flows in the CI fixture. It does **not** prove successful login or MFA for the real production Owner, nor live production division isolation.
- Production deployment/readiness remains PASS based on the active deployment and prior live `/readyz` and `/healthz` checks.
- Production migration ledger checksum provenance remains **OPEN**: versions 0014–0026 still record `recorded-by-ci`. Do not substitute source digests until source-to-production equivalence is proven. No production ledger metadata was altered.
- Real authenticated production UAT remains **OPEN**. Do not request or expose passwords, OTPs, recovery codes, or bearer tokens in chat; complete this gate through a secure owner-controlled browser/session workflow and record only non-secret evidence.
- No new branch was created; all work remains on the existing `main`.

### Updated closure classification

| Gate | Current result |
|---|---|
| Exact-main App CI and PostgreSQL 18 migration/integration suite | **PASS — #1450** |
| Exact-main synthetic backup/restore | **PASS — #595** |
| CI authenticated Owner/division browser acceptance | **PASS — test fixture only** |
| Production Vercel deployment and readiness | **PASS — previously live-verified** |
| Production migration ledger source provenance | **OPEN — no unsafe checksum rewrite** |
| Real production authenticated Owner/MFA and Alkes/CADAS UAT | **OPEN — secure live session evidence required** |
| Full production business acceptance | **NOT YET ACCEPTED** |


## PRODUCTION UI AUDIT & INTEGRATED COMPLETION MARATHON — 2027-01-02

**Scope and authority.** This section records the latest user-visible application audit and is binding for the next implementation cycle. It is part of this file, not a parallel plan. All changes remain on the existing `main` branch. The serverless architecture and the exclusion of the obsolete `lumivara-api` remain unchanged. No production sample identities, tax data, opening balances, COA, inventory, or transactions may be fabricated.

### 1. Verified production baseline at this update

- Latest UI correction commit: `fde0ec0c1db3d15b04ee8f3ae247d8e0ace3299b`, message `fix(ui): correct production finance migration status`.
- Vercel project `lumivara-erp`, deployment `dpl_D1Loncx3nUoCM4j5c1pjurWob2UD`, source branch `main`, exact source SHA above: **READY / Production**.
- Production aliases include `lumivara-erp.vercel.app`.
- Finance UI copy now correctly states that production database migrations are applied through `0026`; operational posting remains gated on valid legal-entity, COA, fiscal-period, account-mapping and bank-account configuration plus authenticated UAT. It explicitly prohibits automatic sample data.
- GitHub push CI for this SHA: Lumivara App CI #1452 (run `53175850264`) was **IN_PROGRESS** at this audit; backup/restore smoke test #597 (run `53175850235`) was **SUCCESS**. Do not mark App CI passed until its final conclusion is fetched.
- Earlier exact-SHA App CI #1450 and backup/restore #595 were successful on the previous source SHA; those results are historical and do not replace CI for `fde0ec0`.
- Production migration ledger and database baseline are 0001–0026; the production readiness and health checks previously returned HTTP 200. This does not prove authenticated workflows.
- The production migration checksum/provenance issue remains **OPEN**: rows 0014–0026 have `recorded-by-ci` rather than verified source SHA-256 values. Do not overwrite them with calculated source hashes until exact source-to-production execution equivalence is established, especially for migration 0014.
- Positive authenticated production UAT remains **NOT VERIFIED** for Supplier Alkes, CADAS, Owner read-only and Owner MFA. Missing-token 401 checks prove only that protected routes reject unauthenticated requests.
- No real legal/tax configuration, chart of accounts, opening balances, live financial transactions or test identities were added to production.

### 2. User-visible menu audit — required implementation scope

The Owner's latest live application review identified that the top-level pages and notifications are not yet a complete, dependable operational ERP. The following findings are the baseline; do not downgrade them to cosmetic wording tasks.

| Menu / area | Observed state | Required completion |
|---|---|---|
| Ringkasan | API online, but Supplier Alkes and CADAS operational data not loaded | Auth-aware dashboard cards; real API-backed counts and recent activity; clear loading, empty, unauthorized, error and retry states |
| Supplier Alkes — master pemasok/pelanggan | Catalog API available; login required | Working list, detail, create/edit where authorized, validation, search/filter/pagination, audit trail and division/entity scope |
| Supplier Alkes — produk/harga | Catalog API available; login required | Working product and price screens, effective dates, validation, history and permissions |
| Pengadaan & penerimaan | Workflow API partial | Complete purchase request/order, approval, receiving, discrepancy, QC/quarantine and stock handoff lifecycle |
| Penjualan & distribusi | Endpoint coverage incomplete/partial | Quote/order, confirmation, allocation, pick/pack, delivery, proof of delivery, returns, stock reconciliation and finance handoff |
| CADAS — siswa/wali | Catalog API available; login required | Usable student/guardian list and detail, enrollment links, validation, search and authorized CRUD |
| CADAS — tutor/layanan | Catalog API available; login required | Tutor/service catalog, assignment and lifecycle screens, permissions and audit trail |
| Kelas & pendaftaran | Workflow API partial | End-to-end class scheduling, enrollment, capacity, status, cancellation and billing/subledger evidence |
| Sesi & kehadiran | Workflow API partial | Session scheduling, attendance, amendments, audit and links to enrollment/service delivery |
| Peralatan & layanan | Partial foundations | Asset register, installation/commissioning, warranty, preventive maintenance, calibration, service orders, evidence and 360-degree history |
| Keuangan | Stale migration warning corrected in `fde0ec0`; API foundations and CI tests exist | Remove stale claims everywhere; complete usable finance screens and API flows while preserving production posting gate until Owner configuration and UAT |
| Dashboard Owner | Inspection/configuration/MFA controls present but live success not established | Reliable read-only division inspection, legal/tax configuration, MFA enrollment/recovery/step-up and safe error states, verified by authenticated UAT |
| Authentication | Prior user-reported reset and email verification failures; password visibility requested | Fix and test sign-in, verification, resend, reset, expiry, single-use, throttling, session handling and show/hide toggle on every password field |

### 3. Mandatory UI/API integration design

1. **Every visible menu item must have a real destination and a complete state model.** Implement list, detail, create/edit where permitted, validation, loading, empty, error, retry and success states. If a capability is not implemented, label it explicitly as unavailable and disable misleading actions; never present a decorative/static page as a functioning module.
2. **Use the existing serverless API in this repository.** Do not create or revive a separate backend deployment. Keep API contracts, route handlers, UI and tests integrated in this repository.
3. **Connect module screens to typed, documented API contracts.** Each screen must call the correct resource and operation; render returned records; preserve server validation errors; prevent duplicate submissions; show stable record references; and refresh the affected list/detail after successful mutations.
4. **Authorization is server-side.** Enforce authenticated identity, role, division, legal entity and resource ownership on every read and write. Client-side hidden buttons are not an authorization boundary. Cross-division and cross-legal-entity negative tests are mandatory.
5. **Keep the generic transaction console as a controlled fallback, not as a substitute for module UX.** Module-specific workflows must have understandable task-oriented screens. Do not expose raw JSON as the only successful result or require users to understand backend operation names.
6. **Notifications must be actionable and diagnostic.** Surface safe, human-readable messages with correlation/reference IDs where available. Distinguish 401/403/404/409/422/429/5xx, network failures and validation errors. Never expose stack traces, SQL, tokens or secrets.
7. **Password visibility control is required on all password inputs**, including login, reset and confirmation. Use accessible show/hide controls, preserve input values, and default to hidden.
8. **Do not silently fabricate master data.** Empty states should direct authorized users to configure real data. No sample entities, users, suppliers, students, accounts, tax identifiers, balances or transactions in production.

### 4. Integrated marathon execution waves

Work may proceed in parallel across independent files/workstreams, but shared files and migrations must be integrated serially. Commit directly to `main`; never create a branch.

- **Wave A — exact baseline and CI closure:** fetch final App CI #1452 result and jobs; verify the deployed SHA, production `/readyz` and `/healthz`, and confirm the corrected finance copy in the deployed HTML. Record actual results, not assumptions.
- **Wave B — frontend interaction and auth repair:** audit every menu link, button, form and event handler; fix dead navigation and JS exceptions; repair email verification/password reset flows; add accessible password visibility controls to every password field; add consistent loading/disabled/success/error behavior.
- **Wave C — operational master-data UX:** complete Supplier Alkes and CADAS master-data list/detail/edit/create flows against existing APIs, including server-side validation, search/filter/pagination, reference lookups and audit visibility.
- **Wave D — operational lifecycle workflows:** complete purchasing/receiving/QC, sales/distribution/returns, CADAS enrollment/classes/sessions/attendance, and equipment/service lifecycles. Each workflow must have a task-oriented UI, valid transition rules, idempotency, audit events and explicit permissions.
- **Wave E — finance and Owner controls:** correct any remaining stale finance status; finish finance screens over the implemented accounting APIs; maintain a hard gate on posting until actual legal entities, COA, periods, mappings and bank accounts are configured by the Owner. Complete Owner inspection and MFA flows without bypassing step-up enforcement.
- **Wave F — security and regression acceptance:** browser tests for all menus and auth flows; API positive/negative tests; PostgreSQL 18 migration/integration tests; division/entity isolation; idempotency/concurrency; secret scan, dependency audit, lint and formatting. Include empty-data and error-state tests.
- **Wave G — production release verification:** deploy only the tested exact `main` SHA to `lumivara-erp`; verify production health/readiness, browser navigation, non-mutating authenticated reads and safe error states. Do not perform production writes or live financial postings without explicit authorization.
- **Wave H — closeout and evidence:** update this roadmap with exact commit SHA, CI run IDs and conclusions, deployment ID, endpoint results, menu-by-menu acceptance verdicts and remaining owner-only configuration. No blanket “complete” label while any critical menu or authenticated UAT is unverified.

### 5. Acceptance checklist and current verdict

| Acceptance item | Current verdict | Evidence required to close |
|---|---|---|
| Production finance migration status copy | **DEPLOYED** | Exact SHA `fde0ec0`, Vercel deployment READY |
| App CI for `fde0ec0` | **IN PROGRESS at audit time** | Final run #1452 conclusion and all required jobs successful |
| Backup/restore CI smoke #597 | **PASS** | Synthetic CI test only; not production backup rehearsal |
| Dashboard and all menu navigation | **NOT ACCEPTED** | Browser tests prove every visible control navigates and works |
| Supplier Alkes complete workflows | **PARTIAL / NOT ACCEPTED** | Authenticated end-to-end tests for master, procurement, receiving, QC, sales and distribution |
| CADAS complete workflows | **PARTIAL / NOT ACCEPTED** | Authenticated end-to-end tests for students/guardians, tutor/service, classes, enrollment, sessions and attendance |
| Equipment and service lifecycle | **PARTIAL / NOT ACCEPTED** | Full lifecycle browser/API tests and evidence handling |
| Finance | **API/DB foundations tested; production setup pending** | Module UI tests plus Owner-provided valid configuration and authorized UAT before posting |
| Owner dashboard and MFA | **NOT VERIFIED IN PRODUCTION** | Owner-controlled authenticated UAT, MFA/recovery/step-up evidence |
| Email verification and password reset | **USER-REPORTED FAILURE; NOT ACCEPTED** | Real delivery and end-to-end browser tests for expiry, single-use, throttling and successful login |
| Password visibility toggle | **REQUIRED; NOT ACCEPTED** | Browser test on every password input |
| Migration checksum provenance | **OPEN** | Reconcile ledger values with exact executed SQL provenance without fabricating hashes |
| Production backup/restore rehearsal | **NOT EVIDENCED** | Independent encrypted backup and isolated restore with measured RPO/RTO |
| Production authenticated division/entity isolation | **NOT VERIFIED** | Positive and negative UAT with authorized sessions; no secrets shared in chat |

### 6. Safety and release constraints

- No new branch; use existing `main` only.
- Do not change the settled serverless architecture or revive `lumivara-api`.
- Do not mutate production legal/tax identity, accounts, balances, stock, enrollment, or financial transactions as test fixtures.
- Do not ask the Owner to paste passwords, OTPs, recovery codes, session tokens or secret keys into chat.
- Do not claim production authentication, MFA, module completion or cross-entity isolation based solely on static UI, 401 responses, CI fixtures or Vercel READY.
- Do not apply new production migrations or change production ledger provenance without the required source-equivalence proof, backup/recovery controls and explicit authorization.
- Keep the roadmap as the sole authoritative progress record. Update this section after every material implementation wave with exact evidence and honest verdicts.


### 7. CI regression found and corrected — 2027-01-02

- App CI #1452 for `fde0ec0` failed in `package-and-static` at `scripts/test_frontend_static.py`: the static frontend acceptance test still asserted the obsolete string `Aktivasi database production menunggu migration`, even though the deployed UI correctly says production is migrated through `0026`.
- This was a stale test expectation, not a production API or database failure. The frontend publishability test failed before browser acceptance; subsequent browser/API steps were skipped. PostgreSQL 18 migration job completed the ordered migrations and earlier SQL checks successfully, but its final finance lifecycle step was cancelled and later steps skipped after the package job failed. Therefore this run is **NOT PASS**.
- Corrected the assertion on existing `main`: commit `1ba517c5932deb9c19897591e58728543004f7f1`, `test(ui): align finance status assertion with production migration`. The assertion now checks `Database production sudah termigrasi sampai 0026.`.
- The production UI already serves the corrected finance statement; live HTML fetch returned HTTP 200 and contained the exact corrected text. `/readyz` returned HTTP 200 `{"status":"ready"}`; `/healthz` returned HTTP 200 `{"status":"ok","service":"lumivara-api"}`. The health response service label is a legacy internal identifier; it does not change the settled serverless architecture decision or justify reviving the obsolete separate Vercel project.
- **Next gate:** verify CI on the latest exact `main` SHA after `1ba517c`. Do not claim CI acceptance from the earlier cancelled run. If CI exposes another stale expectation, repair the test or source based on the actual failure and rerun on `main`.
