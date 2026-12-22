# Lumivara ERP — Master Roadmap

Last updated: 2026-12-21 (final PR65 reconciliation; awaiting exact-head CI)
Status: **Authoritative project control document**  
Repository: `saintmi/lumivara` (sole authoritative roadmap; `saintmi/lumivara-erp` retains historical supporting documents, architecture/fit-gap/ADR records, issue tracking and P1/P2-era CI evidence only; it is not a parallel roadmap and receives no further status updates.)  
Product: Self-hosted ERP for an Indonesian medical-equipment and medical-consumables distributor

> **Document authority:** This file is the single source of truth for product scope, delivery phases, priorities, architecture decisions, UX direction, dependencies, acceptance gates and project status. Supporting documents provide detailed specifications and evidence; if they conflict with this roadmap, this roadmap governs until an explicit decision is recorded here and the supporting documents are reconciled.

---

## 1. Executive direction

Build Lumivara on mature Frappe/ERPNext capabilities, extending them through separately versioned Lumivara applications. Do not build a general ERP from scratch and do not fork ERPNext unless a proven blocker makes it unavoidable.

The product must serve two related but distinct product lifecycles:

- **Medical equipment:** high-value, serialised assets sold to hospitals/clinics/labs, requiring supplier-to-customer traceability, installation, commissioning, acceptance, warranty, preventive maintenance, calibration and service history.
- **Medical consumables:** batch/lot-managed stock with manufacturing/expiry dates, FEFO allocation, quarantine/release, returns and rapid recall traceability.

Finance/accounting and Indonesian tax are core product workspaces, not later add-ons. ERPNext remains the operational ERP and system of record for commercial and inventory execution; Odoo is the selected accounting and tax platform and the sole accounting General Ledger/AR/AP system of record. The integration boundary must prevent duplicate accounting postings and reconcile operational source documents to Odoo. UX and frontend are product architecture and must be designed and tested before broad module implementation.

### Product success principles

1. A user can complete daily work without hunting through unrelated menus or duplicate data entry.
2. Every stock movement preserves the identity and status of the relevant batch or serial.
3. A recall can identify affected stock and customers from traceable records.
4. Commercial documents, stock movements, tax documents and ledger postings reconcile.
5. Operational and finance users see role-appropriate workspaces, actions and exceptions.
6. The system remains upgradeable, testable, auditable and recoverable.

## 2. Non-negotiable constraints

- Keep upstream Frappe/ERPNext close to upstream; custom behavior belongs in Lumivara app(s).
- Pin exact compatible versions before any reproducible build or production deployment; do not follow moving branches in production.
- Treat all release/version claims as candidates until verified in an installable POC and CI.
- Use Odoo as the sole accounting and tax ledger/platform; ERPNext remains the operational/commercial/inventory system. Do not maintain parallel GL or AR/AP ledgers. Define and test a one-way, idempotent operational-event/accounting integration before enabling financial posting in either system.
- Isolate Indonesian tax rules and Coretax exchange from ERPNext core. Treat EIL as an optional, independently audited code reference/adapter—not a required dependency. Coretax exchange is workflow-specific and may require official XML, Excel workbooks, converter output or other DJP-prescribed files. Determine the exact format per document/report from current official specifications; never assume Excel is universal. Authorized users perform final manual import/upload and submission in Coretax. Do not build or assume a DJP/Coretax API.
- Separate physical receipt, quality/administrative release and commercial availability where the risk profile requires it.
- Never let expired, quarantined, recalled or otherwise blocked stock be picked by a normal workflow.
- Every approval, override, stock movement, tax change and cancellation must be attributable and auditable.
- No production deployment, production migration or destructive data action is authorized by this roadmap.
- XML/file generation is not proof of Coretax submission or acceptance.
- Do not claim CDAKB, AKL/AKD/NIE or other regulatory compliance without current official requirement mapping and evidence.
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
- Odoo owns the sole General Ledger, AR/AP, accounting periods, bank reconciliation and statutory accounting/tax workflows. ERPNext remains the source of operational commercial and inventory events; it must not create a second live accounting ledger.
- Indonesian chart of accounts, accounting policies, fiscal periods, dimensions, branches, cost/profit centers and project accounting.
- AR/AP, aging, collections, payment allocation, supplier payments and credit controls.
- Cash/bank, bank statement import, matching and reconciliation.
- Journal entries, accruals/deferrals where applicable, period close, fixed assets and depreciation.
- Budget controls, financial statements, cash-flow and management reporting.
- Stock valuation, landed cost, revenue/expense recognition and tax-account mapping.
- Reconciliation between commercial documents, stock valuation, tax subledgers/registers and the General Ledger.
- Odoo configuration/localization owns accounting policy, posting, AR/AP and tax execution. Lumivara owns the integration contract, operational-to-accounting mapping, validation, reconciliation, exception UX and audit evidence across ERPNext and Odoo.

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

## 6. Unified delivery phases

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


### 13.56 Integrasi ulang P3/P6 dan penguatan CI — 2026-12-21

- PR #63 (serialisasi CI clean-site) telah digabung ke `main` dengan merge commit `b6170aad63b23d5665ac5057632ebf383aedac42`. Tujuannya mencegah clean-site job panjang dibatalkan oleh run PR berikutnya. Perubahan ini hanya menyentuh orkestrasi CI; bukan perubahan runtime ERP.
- Exact-head CI PR #61, #62, #63 dan #64 masing-masing telah menyelesaikan kedua job `package-and-static` dan `clean-site-install` dengan PASS: runs #50645046240, #50645150561, #50645131936 dan #50645474273. Bukti ini melekat pada head PR masing-masing, bukan pada main setelah merge.
- Push CI untuk merge commit #59 (`8476dad855acb72f007954e774668f1de402162b`) sebelumnya berakhir CANCELLED pada clean-site-install; jangan menyebutnya sebagai PASS. Run tersebut mendahului PR #63. Verifikasi ulang mainline diperlukan setelah integrasi berikutnya.
- PR #62 dan #64 sempat memiliki kedua job exact-head CI PASS, tetapi setelah PR #63 merge, keduanya diverged dari main dan GitHub melaporkan `mergeable=false`. PR #61 juga diverged dan tidak mergeable. Karena itu perubahan P6 dan kontrak P3 sedang dipindahkan ulang ke branch integrasi baru yang berbasis main terbaru; jangan memaksa merge branch lama.
- P6 hardening yang dipertahankan: matriks 12 kombinasi role/field unik, preflight sebelum HTTP request, validasi URL ketat, larangan mengikuti redirect agar cookie autentikasi tidak diteruskan, serta kewajiban `Cache-Control: private, no-store`. Unit test/harness tidak menggantikan live disposable HTTPS run dan lima skenario trial owner.
- P3 zero-GL contract yang dipertahankan: Purchase Receipt native wajib menghasilkan efek stok/SLE dan Batch/Serial lineage yang benar, tetapi tidak boleh menghasilkan ERPNext GL Entry karena Odoo adalah satu-satunya ledger. Konfigurasi perpetual inventory, provisional non-stock accounting dan fixed-asset rows harus diuji; kondisi yang dapat menghasilkan GL harus gagal tertutup dan rollback. Ini masih kontrak/persyaratan, bukan implementasi posting GRN.
- Status fase tidak berubah: P3 CRITICAL/OPEN; P2 OPEN untuk browser role-flow dan permission-negative acceptance; P4 OPEN untuk versi/edisi Odoo dan uji disposable; P5 OPEN untuk official golden fixtures, exporter round-trip dan review praktisi; P6 OPEN untuk live HTTPS matrix dan trial; P7 OPEN untuk backup/restore, monitoring, rollback dan UAT.
- Tidak ada produksi deployment/migrasi, posting stok/akuntansi, aktivasi QC global, atau submission Coretax yang dilakukan. Main tetap satu-satunya jalur integrasi; setiap PR baru harus lulus kedua job exact-head dan diikuti verifikasi mainline.


### 13.57 Eksekusi maraton paralel dan checkpoint CI terbaru — 2026-12-21

**Checkpoint terverifikasi pada sesi ini**
- PR #65 masih OPEN, base `main`, head `integration/p3-p6-hardening-2026-12-21`, head SHA `16580e6a527a732d09a177f575c9a860ae91fe1a`, mergeable=true pada saat diperiksa. Perubahan yang diperiksa mencakup kontrak zero-GL P3, harness HTTP P6, unit test dan roadmap. Ini belum merupakan implementasi native GRN/Purchase Receipt.
- PR #65 exact-head workflow belum selesai: `package-and-static` PASS; `clean-site-install` masih berjalan dan sedang pada tahap `Create clean site and install ERPNext`. Jangan merge sampai kedua job selesai PASS pada head yang sama.
- Mainline push run #50677263405 pada merge commit PR #63 `b6170aad63b23d5665ac5057632ebf383aedac42` juga masih berjalan pada pemeriksaan terakhir; static PASS dan clean-site-install masih berjalan. Ini bukan bukti mainline PASS penuh.
- Tidak ditemukan hasil baru yang membuktikan P3 posting native, P2 browser acceptance, P4 Odoo live reconciliation, P5 official fixture round-trip, P6 live HTTPS role matrix, atau P7 restore rehearsal. Semua status tersebut tetap OPEN.

**Eksekusi paralel — batas kepemilikan dan deliverable**
- Integrator tunggal: menjaga branch integrasi PR #65, memantau exact-head CI, menyerialkan perubahan ROADMAP dan menggabungkan hanya setelah acceptance CI. Jangan membuat branch integrasi tandingan.
- P3 (CRITICAL): pemilik lane GRN staging/conversion, native Purchase Receipt stock-only, quarantine/released warehouse configuration, Batch/Serial lineage, QC release/reject, FEFO, recall/disposal, idempotency dan concurrency. Deliverable: MariaDB-backed disposable-site proof dengan SLE/Bin/Batch/Serial nyata dan nol ERPNext GL Entry; negative tests perpetual inventory, provisional non-stock dan fixed asset harus rollback.
- P2: pemilik lane browser task-flow per role untuk enam workspace, DocType permission-negative matrix dan bukti UI; workspace merged/clean install tidak dihitung sebagai browser acceptance.
- P4: pemilik lane discovery versi/edisi/hosting Odoo dan adapter version-pinned. Uji disposable harus membuktikan idempotent write/read-back dan rekonsiliasi; tidak ada posting finansial sebelum target dan skenario disahkan.
- P5: pemilik lane per-workflow official Coretax template/converter/schema acquisition, checksum/version pin, exporter XML spesifik workflow dan golden round-trip. Registry saja bukan bukti exporter; tidak ada klaim Excel sebagai format final universal.
- P6: pemilik lane konfigurasi disposable HTTPS endpoint dan empat role session untuk 12 kombinasi role/field; jalankan harness yang sudah ada, arsipkan response/cache headers, lalu lima skenario trial maintenance. Jangan mengarang URL atau cookie.
- P7: pemilik lane exact release manifest, image/commit pinning, disposable backup/restore, migration rehearsal, monitoring, rollback drill dan UAT checklist.

**Dependensi eksternal yang harus dibuka sebagai blocker, bukan diasumsikan**
- P3 membutuhkan disposable MariaDB ERPNext v16 yang dapat menjalankan transaksi native; konfigurasi company/warehouse/item dan fixture batch/serial.
- P4 membutuhkan keputusan eksplisit Odoo edition, versi, hosting dan kredensial disposable yang aman.
- P5 membutuhkan file template/converter resmi per workflow beserta tanggal rilis/checksum dan reviewer pajak.
- P6 membutuhkan base URL staging HTTPS non-produksi dan cookie sesi per role yang disimpan sebagai secret environment, bukan di issue/PR/log.
- P7 membutuhkan target backup storage dan lingkungan restore terisolasi.

**Aturan gate dan larangan**
- Setiap code PR: kedua job exact-head PASS; sesudah merge, push CI mainline pada merge SHA harus PASS keduanya. Jangan gunakan status dari SHA lain.
- Jalankan lane secara paralel hanya jika file/DocType/controller ownership tidak tumpang tindih. Perubahan shared hooks, metadata, integration contract dan ROADMAP diserialkan oleh integrator.
- Tidak ada production migration/deployment, posting stok/akuntansi, aktivasi QC global atau submission Coretax. Acceptance akhir dilakukan pada aplikasi siap pakai melalui trial langsung, minimal dua siklus teacher/user sesuai protokol, bukan mock.
- Status fase: P3 CRITICAL/OPEN; P2 OPEN; P4 OPEN; P5 OPEN; P6 OPEN; P7 OPEN. Kode/kontrak yang merged tidak otomatis menutup acceptance operasional.


### 13.58 Audit kode lintas fase dan checkpoint eksekusi terbaru — 2026-12-21

**Pembaruan bukti CI (menggantikan status sementara §13.57 bila berbeda)**
- PR #65 head terbaru sebelum checkpoint ini: `24eef8122d0a4ec41f593db620507aca993fd51d`; compare terhadap main `b6170aad63b23d5665ac5057632ebf383aedac42` adalah `ahead` 5, `behind` 0. PR tetap OPEN dan belum boleh merge.
- Run #50677366014 (run #417, head awal PR #65 `16580e6a527a732d09a177f575c9a860ae91fe1a`): `package-and-static` PASS; `clean-site-install` sudah melewati instalasi OS, service health, Bench, Frappe, ERPNext, site creation, install/migrate Lumivara dan sedang menjalankan Lumivara app tests pada pemeriksaan terakhir. Karena head berubah sesudahnya, hasil run ini bukan exact-head acceptance untuk SHA terbaru.
- Run #50677865674 (run #418, exact head terbaru `24eef8122d0a4ec41f593db620507aca993fd51d`) masih `pending`/menunggu concurrency queue; belum ada job result. Tunggu kedua job selesai PASS pada SHA ini.
- Mainline run #50677263405 pada merge SHA PR #63 `b6170aad63b23d5665ac5057632ebf383aedac42`: `package-and-static` PASS; `clean-site-install` sudah menyelesaikan install/migrate dan sedang menjalankan Lumivara app tests. Mainline belum PASS penuh.

**P3 — hasil audit kode dan sumber ERPNext v16.63.0**
- Controller `LumivaraGRNStaging.on_submit()` di main masih sengaja non-posting (`pass`); test `test_submit_hook_does_not_post_stock_or_finance` menegaskan tidak ada Purchase Receipt/SLE/GL/Odoo yang dibuat. P3 conversion masih belum diimplementasikan.
- Validasi kuantitas saat ini menghitung `Purchase Order Item.received_qty` dan seluruh GRN staging submitted sebagai reservasi. Kontrak konversi harus mengecualikan staging berstatus Converted setelah native Purchase Receipt disubmit; jika tidak, kuantitas yang sama dihitung dua kali. Implementasi juga harus mengunci PO dan staging serta membaca ulang kuantitas di dalam transaksi untuk mencegah dua GRN bersamaan melampaui PO.
- Pemeriksaan sumber upstream ERPNext tag `v16.63.0`: native `PurchaseReceipt.on_submit()` menjalankan `update_stock_ledger()` lalu `make_gl_entries()` dalam lifecycle submit. Jadi Purchase Receipt tidak otomatis “zero GL” hanya karena dokumen dibuat native. P3 harus membuktikan konfigurasi dan kondisi dokumen yang benar-benar menghasilkan nol ERPNext GL Entry, termasuk perpetual inventory, provisional non-stock accounting, tax rows dan fixed-asset/CWIP; kondisi berisiko wajib gagal dan rollback. Jangan override/skip GL secara spekulatif.
- QC controller saat ini memvalidasi Batch, otorisasi dan alasan/status, tetapi belum membuat transfer stok native dari quarantine ke released warehouse. Status QC Released sendiri tidak membuktikan kuantitas sudah berada di gudang released. FEFO/outbound harus memeriksa warehouse dan QC state.
- Berikutnya: implementasi lifecycle state/link/idempotency dan locking; resolver warehouse scoped company; Purchase Receipt native; Batch/Serial Bundle melalui API v16; QC release melalui Stock Entry native; kemudian 12 kelompok bukti MariaDB dari kontrak P3. Tidak ada posting produksi.

**P2/P4/P5/P6/P7 — audit implementasi dan batas penerimaan**
- P2: workspace definitions tersedia; penerimaan browser role-task-flow dan permission-negative masih belum dibuktikan pada run ini. Tetap OPEN.
- P4: yang tersedia adalah handoff DocType/transport contract (canonical idempotency key, payload hash, retry state, acknowledgement); belum ada client transport version-pinned, read-back Odoo atau disposable ledger reconciliation. Versi/edisi/hosting Odoo masih perlu keputusan. Tetap OPEN.
- P5: registry official-format memverifikasi host pajak resmi, versi, path privat, SHA-256 dan practitioner approval. Belum ada fixture resmi yang terpasang, exporter XML workflow-specific, golden round-trip atau review praktisi aktual. Registry unit test tidak menutup fase. Tetap OPEN.
- P6: harness 12 role/field matrix dan hardening redirect/cache telah disiapkan di PR #65. Belum ada URL HTTPS disposable dan sesi role untuk live run. Equipment PM/SLA controller tersedia, tetapi trial lima skenario belum dilakukan. Tetap OPEN.
- P7: release manifest/runbook tersedia; belum ada bukti backup/restore disposable, migration rehearsal, monitoring/rollback drill dan UAT. Tetap OPEN.

**Kontrol eksekusi selanjutnya**
- Jangan membuat PR tandingan atau branch integrasi kedua. Pertahankan satu integrator pada PR #65 sampai exact-head CI selesai; setelah merge, verifikasi push CI pada merge SHA main.
- P3 tetap jalur kritis dan menjadi workstream implementasi pertama setelah PR #65. P2, P4, P5, P6 dan P7 dapat berjalan paralel hanya dengan kepemilikan file/DocType terpisah. ROADMAP dan shared hooks diserialkan.
- Tidak ada produksi migration/deployment, stok/GL posting, aktivasi QC global, Odoo financial posting atau Coretax submission. Trial akhir dilakukan pada disposable/staging, minimal dua siklus teacher/user sesuai acceptance plan.



### 13.59 P6 redirect regression evidence consolidated — 2026-12-21

- Consolidated the unique P6 regression note previously isolated on the superseded roadmap branch: the HTTP harness must construct its opener with `_NoRedirectHandler`, receive a redirect response without following it, and issue only one HTTP request. This is the client-side proof that an authenticated Cookie header is not forwarded to a redirect destination.
- The current integration PR includes the implementation and unit regression test in `scripts/p6_private_file_http_matrix.py` and `lumivara/tests/test_p6_private_file_http_matrix.py`. The test harness is not a substitute for the live 12-case disposable HTTPS matrix.
- PR #62 (P6-only duplicate) and PR #64 (P3-contract-only duplicate) were closed as superseded by the single integration PR #65. No changes were merged from those duplicate PRs; their content is represented in PR #65.
- PR #61 remains open only until its remaining roadmap note is consolidated here; do not merge it separately.

### 13.60 Marathon execution checkpoint and current gates — 2026-12-21

**Verified CI state**
- Mainline push run #50677263405 for merge SHA `b6170aad63b23d5665ac5057632ebf383aedac42` completed both `package-and-static` and `clean-site-install` with SUCCESS. The clean-site job completed Lumivara app tests and installed-app boundary verification. This is a green mainline checkpoint for that merge SHA.
- PR #65 head before this roadmap consolidation was `6129d235d9170e452a5f489a3fd767d916bc77f2`. Exact-head run #50678002030 had `package-and-static` PASS while `clean-site-install` was still initializing the pinned Frappe bench. This run is superseded by the roadmap commit that follows; it is not acceptance evidence for the new head.
- The roadmap commit creates a new PR #65 head. Fetch its new exact-head workflow and require both jobs PASS. Do not merge based on the preceding SHA's partial result.

**Single integration lane**
- PR #65 remains the only integration lane for P3 zero-GL contract, P6 HTTP hardening and the consolidated roadmap. Keep PR #61 open only until the consolidation commit is verified; then close it as superseded. Do not create a competing integration branch.
- PR #62 and #64 are closed as superseded; their source changes are included in PR #65.
- Mainline is green on the recorded merge SHA, but PR #65 remains OPEN until its own exact-head CI is fully green. After merge, run and verify both mainline jobs on the new merge SHA.

**Execution order and parallel ownership**
1. P3 CRITICAL: implement GRN conversion lifecycle, PO/staging row locking, deterministic idempotency, company-scoped quarantine/released warehouse resolution, native Purchase Receipt/Batch/Serial Bundle creation, native QC Stock Entry transfer, and FEFO/outbound warehouse identity checks. Prove actual SLE/Bin/Batch/Serial records and exactly zero ERPNext GL Entries on disposable MariaDB; negative accounting configurations must fail and roll back. No speculative GL suppression.
2. P2: browser task-flow and permission-negative acceptance for the six workspaces, using separate browser/staging ownership.
3. P4: confirm Odoo edition/version/hosting, then implement a version-pinned adapter and disposable write/read-back/reconciliation tests. Odoo remains sole ledger.
4. P5: acquire official workflow-specific Coretax fixtures and checksums, implement XML exporters and golden round-trip, and obtain practitioner review. No portal submission.
5. P6: run the existing 12 role/field cases against disposable HTTPS with four real role sessions; archive response and cache headers; execute the five maintenance SLA/PM trial scenarios.
6. P7: complete exact release manifest, isolated backup/restore, migration rehearsal, monitoring/rollback drill, and UAT evidence.

**External blockers — still required**
- P3: disposable MariaDB ERPNext v16 site, configured test Company and quarantine/released warehouses, and synthetic PO/Item/Batch/Serial fixtures.
- P2/P6: non-production HTTPS staging URL, browser access and role sessions held as secrets; no credentials in chat, source, PR, or logs.
- P4: approved Odoo edition, version, hosting and disposable credentials.
- P5: official Coretax templates/converters per workflow with release/checksum evidence and tax-practitioner reviewer.
- P7: isolated restore target and backup storage with measured RPO/RTO.

**Phase status**
- P3 CRITICAL/OPEN; P2 OPEN; P4 OPEN; P5 OPEN; P6 OPEN; P7 OPEN.
- No production migration/deployment, stock or financial posting, global QC activation, Odoo financial posting, or Coretax submission is authorized by this checkpoint.
- Operational completion still requires at least two direct teacher/user trial cycles on the ready application, plus the phase-specific evidence above.


### 13.61 Reconciliation roadmap and integration state — 2026-12-21

**Correction and current repository facts**
- PR #61 is now CLOSED (not merged), superseded by PR #65. PR #62 and #64 are also CLOSED as superseded. PR #63 is merged to main. PR #65 is the only active integration PR.
- PR #65 current head is `c32bc5ebb19e82884ccb54f720c33c88b78a08d2`, base main SHA `b6170aad63b23d5665ac5057632ebf383aedac42`, state OPEN and mergeable=true at the latest repository read.
- Exact-head workflow run #50678367705 (run #420) for the current PR #65 SHA is PENDING in the CI concurrency queue; GitHub has not published job results yet. Earlier run #50678002030 belongs to the previous head and must not be used as exact-head evidence.
- Mainline push run #50677263405 for main SHA `b6170aad63b23d5665ac5057632ebf383aedac42` completed both `package-and-static` and `clean-site-install` successfully, including Lumivara app tests and installed-app boundary verification.

**Current integration gate**
- Do not merge PR #65 until both required jobs PASS on exact head `c32bc5ebb19e82884ccb54f720c33c88b78a08d2`. If this roadmap update creates a new head, repeat the exact-head check for that new SHA.
- After merge, verify both push jobs on the resulting main merge SHA. A green mainline run from an earlier commit does not prove the later merge.
- The PR contains the P3 zero-GL contract, P6 HTTP hardening and regression tests, and roadmap consolidation. It does not implement native GRN conversion or live role/attachment acceptance.

**Parallel workstream plan — controlled ownership**
- P3 CRITICAL: implement the native GRN conversion lifecycle, linked Purchase Receipt, idempotency, PO/staging locking, company-scoped quarantine/released warehouse resolution, Batch/Serial lineage, QC native stock transfer, and FEFO/outbound checks. Acceptance requires disposable MariaDB native records (SLE/Bin/Batch/Serial), exactly zero ERPNext GL Entries, negative configuration rollback, cancellation/retry and concurrency tests.
- P2: browser-based end-to-end task flows and DocType permission-negative acceptance for the six workspaces.
- P4: decide Odoo edition/version/hosting, then build a pinned adapter with disposable write/read-back, idempotent retry and reconciliation. Odoo remains sole accounting ledger.
- P5: acquire current official Coretax fixtures/converters per workflow, pin version/checksum, implement workflow-specific exporters, golden round-trip and practitioner review.
- P6: execute the 12-case role/field HTTP matrix against disposable HTTPS using four real role sessions; retain response/cache evidence and complete five PM/SLA trial scenarios.
- P7: complete pinned release manifest, isolated backup/restore, migration rehearsal, monitoring, rollback drill and UAT.

**External dependencies — do not replace with mocks**
- P3: disposable MariaDB ERPNext v16 site, test Company and approved quarantine/released warehouse setup, synthetic PO/item/batch/serial fixtures.
- P2/P6: non-production HTTPS staging URL, browser access and role sessions held in secrets.
- P4: approved Odoo edition/version/hosting and disposable credentials.
- P5: official workflow-specific Coretax template/converter/schema files and a tax-practitioner reviewer.
- P7: isolated restore target, backup storage and agreed RPO/RTO.

**Phase status and release boundary**
- P3 CRITICAL/OPEN; P2 OPEN; P4 OPEN; P5 OPEN; P6 OPEN; P7 OPEN. Documentation, contracts, unit tests and clean installation do not close operational acceptance.
- Final app acceptance still requires at least two direct user/role trial cycles after the application is ready.
- No production migration/deployment, production stock or financial posting, global QC activation, Odoo financial posting, or Coretax submission is authorized.


### 13.62 Final exact-head reconciliation before CI acceptance — 2026-12-21

- The previous §13.61 recorded PR #65 head `c32bc5ebb19e82884ccb54f720c33c88b78a08d2`; this was superseded by the roadmap reconciliation commit `a923ab0e7e1cd45ebbbd26e47375200036ccb8f7`. Treat §13.61's head/run pairing as historical only.
- Current PR #65 head at this checkpoint: `a923ab0e7e1cd45ebbbd26e47375200036ccb8f7`; base main `b6170aad63b23d5665ac5057632ebf383aedac42`; compare is ahead 8 / behind 0. PR is OPEN and mergeable.
- Exact-head run #50678513288 (run #421) is PENDING for SHA `a923ab0e7e1cd45ebbbd26e47375200036ccb8f7`. It has not yet published jobs. Do not merge until both required jobs pass on the final exact head.
- The PR body has been reconciled to §§13.55–13.61 and the current head/run facts. PR #61, #62 and #64 are closed superseded; PR #63 is merged; PR #65 is the sole active integration lane.
- This roadmap commit itself will create a new PR head and require a new exact-head CI run. Verify that new run and do not use #50678513288 as acceptance evidence for the new SHA.
- Phase status is unchanged: P3 CRITICAL/OPEN; P2/P4/P5/P6/P7 OPEN. Native GRN conversion, browser/live role acceptance, Odoo live reconciliation, official Coretax exporter round-trip, live HTTPS matrix, and backup/restore rehearsal remain outstanding.
- No production migration/deployment, stock/GL or Odoo financial posting, global QC activation, or Coretax submission is authorized.


### 13.63 Marathon audit, parallel execution lanes, and exact-head checkpoint — 2026-12-21

**Repository/CI facts revalidated for this checkpoint**
- PR #65 is the sole active integration lane, OPEN and mergeable, branch `integration/p3-p6-hardening-2026-12-21`, base `main` at `b6170aad63b23d5665ac5057632ebf383aedac42`.
- Current PR head at audit time: `5e25c8004f36b0d5ab30f7ed8675d67c671a7221`; compare is ahead 9 / behind 0. Do not cite prior heads `a923ab0e...`, `c32bc5eb...` or their runs as evidence for this head.
- Exact-head pull_request workflow run #50678563970 (run #422) points to SHA `5e25c8004f36b0d5ab30f7ed8675d67c671a7221`, status PENDING, conclusion null. Jobs endpoint returned zero jobs at the audit timestamp. Therefore neither required job has a published result; exact-head CI is NOT PASS and PR must not merge.
- Mainline baseline run #50677263405 for merge SHA `b6170aad63b23d5665ac5057632ebf383aedac42` was independently rechecked: `package-and-static` SUCCESS and `clean-site-install` SUCCESS. The clean-site job completed Lumivara app tests and installed-app boundary verification. This is valid evidence for that baseline SHA only, not for PR #65's head.
- The prior PR #65 exact-head monitoring task must continue to require both job conclusions SUCCESS on the latest fetched head SHA; if head changes, restart the evidence check on that new SHA. No merge or repository mutation is authorized by a pending workflow.

**Fresh code audit — verified on main**
- P3 GRN staging controller still has a deliberately non-posting `on_submit()`; it creates no Purchase Receipt, SLE, Batch, Serial No, Purchase Invoice, GL Entry or Odoo document. The GRN DocType currently has no converted-receipt link/state or native conversion action. P3 implementation is therefore still OPEN.
- GRN validation reserves quantities from all submitted staging docs and Purchase Order Item.received_qty, but there is no converted-state exclusion, PO/staging row lock, transactional re-read, deterministic conversion idempotency or concurrent conversion proof. These are required before conversion is safe.
- Batch QC controller validates role, reason and review note, but it only changes QC status. It does not perform the required native quarantine-to-released Stock Entry. QC Released cannot be treated as proof that stock physically exists in the released warehouse.
- FEFO helper uses ERPNext batch availability/reservations, warehouse matching, expiry, disabled flag and Released QC status. It does not itself prove the candidate warehouse is the company's configured released warehouse; outbound guard is feature-flagged and checks QC state but does not prove quarantine-to-release transfer. Keep feature flag disabled until legacy stock disposition and full trial are approved.
- P4 currently has a version-neutral transport contract and handoff DocType/tests, not an approved version-specific Odoo client or live write/read-back/reconciliation. Transport remains fail-closed until edition/version/hosting and disposable endpoint are approved.
- P5 official format registry verifies official source provenance, schema version, private fixture path, SHA-256 and practitioner approval. It intentionally contains no workflow exporter or real official fixture/golden round-trip. No export workflow is enabled by registry-only evidence.
- P6 contains private attachment field permission tests and the HTTP matrix harness/trial instructions. The twelve-case live HTTPS run still requires disposable base URL, synthetic files and four real role sessions; five maintenance SLA/PM scenarios and owner sign-off remain open.
- P2 has six private role-scoped workspaces present (Sales Operations, Purchasing, Warehouse & Quality, Maintenance, Finance & Collections, Tax Operations). Workspace metadata is not browser acceptance: role-by-role task flows and direct URL/DocType permission-negative tests remain open.
- P7 release readiness runbook is preparation-only. No disposable database+file backup/restore, migration rehearsal, measured RPO/RTO, monitoring alert test, rollback drill or signed UAT evidence was supplied in this audit.

**Parallel workstream ownership and deliverables**
- Integrator (single lane): own PR #65 and exact-head CI; serialize ROADMAP, shared hooks, shared DocType metadata and cross-module contracts. No second integration branch or duplicate PR.
- P3 critical lane: exclusively own GRN staging/conversion controller, conversion service, GRN/receipt metadata, QC transfer service, FEFO/outbound integration and P3 integration tests. Deliver native Purchase Receipt, transactional locks/re-read, idempotent linked receipt, company-scoped quarantine/released warehouse, Batch/Serial lineage, native QC Stock Entry, cancellation/retry/concurrency tests, and disposable MariaDB proof of real SLE/Bin/Batch/Serial with exactly zero ERPNext GL Entry. Negative GL-producing configurations must fail closed and rollback; never suppress ERPNext GL hooks speculatively.
- P2 lane: own browser automation/fixtures for the six existing workspaces and role/permission matrix; do not edit shared workspace metadata without integrator review. Deliver screenshot/log evidence for allowed task completion and denied direct URL/API actions.
- P4 lane: own Odoo transport adapter and isolated adapter tests only after owner supplies approved edition/version/hosting and disposable credentials. Deliver idempotent write, external ID/payload-hash read-back, retry/dead-letter and reconciliation; Odoo remains the sole accounting/tax ledger.
- P5 lane: own workflow-specific exporter and fixture tests only after official template/converter/schema files are supplied. Pin official source/version/checksum; deliver golden round-trip and practitioner sign-off. Do not invent Coretax formats or submit to the portal.
- P6 lane: own disposable HTTPS setup and trial evidence only; run all 12 role/field cases through the supported reverse proxy, archive redacted response/cache headers and test five maintenance SLA/PM scenarios. Keep secrets outside chat, source, PR and logs.
- P7 lane: own release manifest, pinned images/dependencies, disposable backup+file restore, migration rehearsal, monitoring/alert checks, rollback drill and UAT evidence. Do not schedule production deployment.

**Execution gates / blockers / release order**
1. Keep PR #65 in CI wait state until both required exact-head jobs are SUCCESS on the same latest SHA. After merge (only when authorized), verify both push jobs on the new merge SHA.
2. Start P3 immediately in a disposable ERPNext v16 MariaDB site; block business posting acceptance until native stock/Batch/Serial and zero-GL evidence plus negative rollback cases pass.
3. Run P2 browser acceptance independently using separate browser fixtures/users while P3 work proceeds.
4. Resolve the Odoo target decision and Coretax official fixture acquisition in parallel; these are external input blockers, not tasks to fake with mocks.
5. Run P6 live HTTPS and five maintenance trials when the disposable staging endpoint and four role sessions exist.
6. Run P7 restore/migration/monitoring/rollback rehearsals after a pinned release candidate is available; finish with at least two direct teacher/user trial cycles on the ready app.
- External blockers remain: disposable ERPNext v16 MariaDB site and synthetic stock fixtures; non-production HTTPS staging and four role sessions; approved Odoo edition/version/hosting and disposable credentials; official Coretax workflow fixtures/converters plus practitioner reviewer; isolated backup/restore target and owner-approved RPO/RTO.
- Phase status remains P3 CRITICAL/OPEN; P2 OPEN; P4 OPEN; P5 OPEN; P6 OPEN; P7 OPEN. No production migration/deployment, stock or financial posting, global QC activation, Odoo financial posting, or Coretax submission is authorized.


### 13.64 Exact-head CI PASS dan koreksi status PR #65 — 2026-12-21

**Bukti CI terbaru**
- PR #65 pada pemeriksaan sebelum pembaruan bagian ini berstatus OPEN, base `main`, head `8505b42e3cfbf64a5cfeb6ce943c7865eec24333`, mergeable=true, 10 commits ahead dan 0 behind.
- Workflow pull_request #50678667421 (run #423) terikat pada head SHA tersebut dan selesai dengan conclusion SUCCESS.
- Kedua job wajib pada run #423 berhasil pada SHA yang sama: `package-and-static` SUCCESS; `clean-site-install` SUCCESS. Job clean-site menyelesaikan pembuatan clean site, instalasi ERPNext, instalasi dan migrasi Lumivara, seluruh app tests, serta installed-app boundary verification.
- Ini menggantikan status pending/zero-job pada §13.63 untuk SHA yang sama. Run #423 tidak berlaku untuk commit baru yang dibuat setelah pembaruan roadmap ini; fetch dan verifikasi ulang exact-head CI setelah commit ini.
- Tidak ada review submission atau inline review thread yang tercatat saat pemeriksaan. PR tetap OPEN; status CI hijau tidak dengan sendirinya mengizinkan merge atau menutup acceptance operasional P3–P7.

**Keputusan gate**
- Exact-head CI gate untuk SHA `8505b42e3cfbf64a5cfeb6ce943c7865eec24333` = PASS.
- Mainline post-merge gate belum berlaku karena PR #65 belum merged. Setelah merge yang sah, kedua job push wajib PASS pada merge SHA baru.
- Status fase tidak berubah: P3 CRITICAL/OPEN; P2/P4/P5/P6/P7 OPEN. P3 native MariaDB proof, P2 browser acceptance, P4 Odoo disposable reconciliation, P5 official fixture/exporter round-trip, P6 live HTTPS 12-case run, P7 backup/restore rehearsal dan dua siklus trial langsung masih wajib.
- Tidak ada produksi migration/deployment, posting stok/akuntansi, aktivasi QC global, Odoo financial posting, atau Coretax submission yang dilakukan/diizinkan.



### 13.65 Re-audit maraton paralel dan checkpoint exact-head terbaru — 2026-12-21

**Status integrasi PR #65 pada checkpoint ini**
- PR #65 tetap OPEN, mergeable=true, base `main` pada `b6170aad63b23d5665ac5057632ebf383aedac42`, head branch `integration/p3-p6-hardening-2026-12-21`, head SHA `102c4188b48cc30e982a507611fd62a06a352d6d`, 11 commits ahead dan 0 behind.
- Exact-head workflow #50687766648 (run #424) terikat pada SHA `102c4188b48cc30e982a507611fd62a06a352d6d`. Pada pemeriksaan terakhir `package-and-static` = SUCCESS dan `clean-site-install` masih IN_PROGRESS. Karena itu exact-head CI belum PASS penuh; jangan merge.
- Mainline baseline run #50677263405 (run #416) pada SHA `b6170aad63b23d5665ac5057632ebf383aedac42` sudah menyelesaikan kedua job dengan SUCCESS. Ini hanya bukti baseline mainline, bukan acceptance untuk head PR #65.
- PR #65 mengubah empat file: `ROADMAP.md`, `docs/P3_GRN_RECEIPT_CONVERSION_CONTRACT.md`, `lumivara/tests/test_p6_private_file_http_matrix.py`, dan `scripts/p6_private_file_http_matrix.py`. Tidak ada review atau inline review thread yang terdaftar pada pemeriksaan ini.
- Pembaruan §13.65 ini akan membuat head PR baru. Run #424 tidak boleh dianggap sebagai exact-head evidence untuk commit pembaruan ini; tunggu workflow baru dan verifikasi kedua job pada SHA terbaru.

**Re-audit runtime P3 pada main**
- `LumivaraGRNStaging.validate()` membaca Purchase Order tanpa row lock dan menghitung seluruh submitted GRN staging rows sebagai reservasi. Belum ada status/receipt-link untuk mengecualikan staging yang sudah dikonversi, sehingga konversi masa depan berisiko double-count tanpa desain state yang eksplisit.
- `LumivaraGRNStaging.on_submit()` masih sengaja `pass`; tidak membuat Purchase Receipt, SLE, Batch, Serial No, atau GL Entry. DocType belum memiliki linked Purchase Receipt / conversion state / action. P3 native conversion belum diimplementasikan.
- Validasi PO saat ini belum melakukan transactional re-read di bawah lock. Dua penerimaan bersamaan dapat membaca remaining quantity yang sama. Konversi harus mengunci PO dan GRN secara konsisten, menghitung ulang posted receipt + staged reservations di dalam transaksi, dan menyimpan idempotency/link sebelum commit.
- `LumivaraBatchQualityControl.validate()` memvalidasi role, reason, review note dan audit reviewer, tetapi tidak membuat native Stock Entry untuk memindahkan batch dari quarantine ke released warehouse. Status QC Released tidak membuktikan perpindahan fisik stok.
- `select_fefo_batches()` membatasi kandidat ke warehouse yang diberikan dan status QC Released; `get_fefo_batches()` mengambil warehouse dari pemanggil. Belum ada pemeriksaan bahwa warehouse itu adalah released warehouse yang dikonfigurasi untuk Company/item. Outbound guard memeriksa status QC pada bundle/batch, tetapi belum membuktikan batch berada di released warehouse. Pertahankan feature flag outbound guard OFF sampai legacy stock disposition dan full trial disetujui.
- P3 implementasi harus stock-item-only pada jalur receipt ini, reject provisional non-stock/fixed-asset rows dan fail closed bila perpetual inventory atau konfigurasi lain berpotensi menghasilkan ERPNext GL. Tidak boleh mengubah Company accounting settings atau bypass ERPNext GL hooks untuk memaksa zero-GL.
- Acceptance P3 tetap membutuhkan disposable MariaDB ERPNext v16 dengan transaksi native: SLE/Bin/Batch/Serial nyata, tepat nol ERPNext GL Entry untuk receipt yang disetujui, negative GL-producing configuration rollback, cancel/retry dan concurrency proof. Clean-site CI dan mock tidak menggantikan bukti ini.

**Re-audit P6**
- PR #65 menambahkan unit test untuk policy role/status, cookie environment, HTTPS URL validation, no-redirect behavior, cross-origin redirect rejection, private+no-store cache policy dan matrix preflight.
- Harness menolak matriks selain 12 kombinasi unik dari empat role × tiga private fields sebelum request pertama, menolak role policy yang dilonggarkan, tidak mengikuti redirect, dan tidak mencetak cookie.
- Ini merupakan bukti hardening test harness, bukan live HTTP acceptance. Masih perlu staging HTTPS non-produksi, empat role session asli, file fixture synthetic, hasil 12-case, response/cache header evidence dan lima maintenance SLA/PM trial.

**Rancangan eksekusi paralel yang dipertahankan**
1. Integrator tunggal: menyelesaikan exact-head CI PR #65, menjaga satu jalur integrasi, mengelola perubahan ROADMAP/shared metadata/hooks secara serial, lalu memeriksa push CI pada merge SHA jika merge telah diotorisasi.
2. P3 critical lane: implementasi conversion service + linked receipt/state, PO/GRN locking dan idempotency, Company-scoped quarantine/released warehouse, native Batch/Serial lineage, QC Stock Entry transfer, FEFO/outbound warehouse identity, serta disposable MariaDB native proof. Jangan aktifkan production posting.
3. P2 lane: browser automation untuk enam workspace dan permission-negative tests memakai role fixtures terpisah; hasil wajib menyertakan bukti task completion dan denied direct URL/API.
4. P4 lane: setelah owner menetapkan Odoo edition/version/hosting, implement adapter yang dipin ke versi tersebut dan disposable write/read-back/idempotency/reconciliation. Odoo tetap sole ledger.
5. P5 lane: setelah official workflow-specific Coretax template/converter/schema tersedia, pin version/checksum, buat exporter terpisah per workflow, golden round-trip dan practitioner sign-off. Tidak ada portal submission.
6. P6 lane: jalankan harness pada disposable HTTPS dengan empat role session dan synthetic private files; arsipkan redacted response/cache evidence serta lima maintenance trial.
7. P7 lane: siapkan pinned release manifest; jalankan backup database+files, restore ke target terisolasi, migration rehearsal, monitoring/alert test, rollback drill dan UAT.
8. Sesudah semua phase-specific gates terpenuhi, lakukan minimal dua siklus trial langsung teacher/user sebelum final release.

**Blocker eksternal yang masih nyata**
- P3: disposable ERPNext v16/MariaDB, test Company, approved warehouse mapping dan synthetic PO/item/batch/serial fixtures.
- P2/P6: HTTPS staging non-produksi, browser access, empat role sessions dan synthetic attachments; semua credentials hanya di secret environment.
- P4: keputusan Odoo edition/version/hosting dan disposable endpoint credentials.
- P5: official current template/converter/schema files per workflow, release/checksum evidence dan tax-practitioner reviewer.
- P7: isolated restore target, backup storage dan owner-approved RPO/RTO.

**Status release**
- P3 CRITICAL/OPEN; P2 OPEN; P4 OPEN; P5 OPEN; P6 OPEN; P7 OPEN.
- Tidak ada production migration/deployment, stock/financial posting, global QC activation, Odoo financial posting atau Coretax submission yang dilakukan atau diotorisasi.

### 13.66 Keputusan pemindahan lingkungan kerja ke laptop Windows + Docker Desktop — 2026-12-21

**Keputusan owner**
- Lingkungan kerja dan integration lab Lumivara dipindahkan ke laptop Windows milik owner dengan Docker Desktop sebagai runtime container lokal.
- Tidak perlu membuat database pada framework lain atau mengganti ERPNext/Frappe. P3 wajib diuji pada ERPNext v16 dengan MariaDB yang sesuai; PostgreSQL/Neon tidak menggantikan bukti native ERPNext.
- GitHub tetap menjadi sumber kode dan jalur integrasi. PR #65 tetap satu-satunya integration lane sampai ditutup secara sah.
- Integration lab harus disposable dan terisolasi dari produksi. Tidak boleh memakai kredensial, database, file, atau endpoint produksi.

**Baseline repository yang harus dipertahankan**
- README menetapkan Frappe v16.66.0, ERPNext v16.63.0, Python 3.14.x, dan Node.js 24.x sebagai baseline kompatibilitas CI yang telah diverifikasi. Pin image/dependency Docker harus konsisten dengan baseline ini; jangan mengambil tag `latest`.
- Stack lokal harus menyediakan ERPNext/Frappe, MariaDB, Redis/Valkey, worker/scheduler dan site disposable melalui Docker Compose atau konfigurasi upstream Frappe Docker yang dipin.
- Data uji hanya synthetic fixtures: Company, warehouse, item, supplier, PO, GRN, batch, serial, QC dan user-role.

**Urutan implementasi lokal**
1. Verifikasi Docker Desktop aktif, backend WSL2, kapasitas disk/RAM dan Git working tree laptop.
2. Siapkan/pin konfigurasi Docker untuk baseline v16 di atas, volume database terpisah, health checks, named network dan port lokal yang tidak bentrok.
3. Buat site disposable dan install ERPNext serta Lumivara; jalankan migrate dan seluruh app tests.
4. Jalankan P3 native MariaDB proof: receipt, SLE/Bin, Batch/Serial lineage, quarantine/release, FEFO, cancellation/retry, concurrency dan pemeriksaan zero ERPNext GL untuk konfigurasi yang disetujui.
5. Simpan log dan hasil tes yang telah disanitasi sebagai evidence; commit perubahan konfigurasi/test ke integration lane dan verifikasi ulang exact-head CI.
6. Pertahankan P2/P4/P5/P6/P7 pada gate masing-masing; Docker lokal tidak menggantikan HTTPS staging, Odoo disposable, fixture Coretax resmi, backup/restore terisolasi atau dua siklus trial.

**Batas kemampuan eksekusi**
- Persetujuan pemindahan lingkungan telah diberikan, tetapi Docker Desktop dan filesystem laptop tidak dapat dikendalikan langsung dari sesi GitHub connector. Instalasi/start container harus dijalankan pada laptop melalui terminal lokal atau sesi desktop yang memiliki akses eksplisit.
- Sampai stack benar-benar hidup dan tes native berhasil, P3 tetap CRITICAL/OPEN. Tidak ada production migration, posting stok/akuntansi, aktivasi global QC atau Coretax submission yang diizinkan oleh keputusan ini.

### 13.67 Checkpoint eksekusi paralel dan status CI exact-head — 2026-12-21

**Snapshot GitHub terverifikasi**
- PR #65 masih OPEN, belum merged, mergeable=true; base `main` pada `b6170aad63b23d5665ac5057632ebf383aedac42`; branch integrasi tunggal `integration/p3-p6-hardening-2026-12-21`; head saat audit `4e2d5fe8e2abde3e1f7feb0d87ffd85afe754807`; 13 commits ahead dan 0 behind.
- Workflow PR run #425 / ID `50687949227` untuk SHA sebelumnya `b8c088a4df21f9add1884f673903855d6db3254b` berakhir `cancelled`, tanpa job yang dapat dijadikan bukti PASS.
- Workflow PR run #426 / ID `50688227389` terikat pada head `4e2d5fe8e2abde3e1f7feb0d87ffd85afe754807`; status terakhir `pending` dan jobs belum tersedia. Exact-head CI tetap NOT PASS/WAIT. Jangan menggunakan run #423/#424/#425 sebagai bukti untuk SHA ini.
- Perbandingan branch menunjukkan 13 commits ahead, 0 behind, empat file berubah: ROADMAP, kontrak P3, test harness P6, dan script harness P6. Tidak ada implementasi P3 native receipt baru yang dapat dibuktikan dari file-file ini.

**Konfirmasi ulang source P3 pada branch integrasi**
- `LumivaraGRNStaging.on_submit()` masih no-op; tidak ada native Purchase Receipt conversion atau receipt-link/state dalam implementation yang diaudit.
- Validasi reservasi PO masih membaca submitted staging records tanpa lock transaksi dan belum mengecualikan record yang telah dikonversi melalui lifecycle state.
- QC DocType memvalidasi role/reason/review note dan reviewer metadata, tetapi belum mengeksekusi native Stock Entry transfer quarantine → released warehouse.
- FEFO helper menerima warehouse dari caller; belum memverifikasi identitas warehouse released yang terkonfigurasi untuk Company. Outbound guard memeriksa QC status, bukan bukti lokasi stock di released warehouse.
- Kesimpulan: P3 tetap CRITICAL/OPEN. Kontrak desain tidak sama dengan implementasi. Jangan menambah bypass GL; perlu disposable ERPNext v16/MariaDB native proof.

**Konfirmasi ulang P6**
- Harness mengunci cakupan 12 kasus (4 roles × 3 private fields), validasi policy status, HTTPS URL, authenticated cookie env, no-redirect, origin, dan private/no-store cache directives.
- Harness belum dijalankan pada staging HTTPS dengan empat sesi role nyata. Unit test dan preflight bukan live acceptance. Lima maintenance SLA/PM trial juga belum dibuktikan.

**Rencana maraton/paralel — batasan dan urutan**
1. **Integrator / GitHub:** menunggu #426; setelah status terminal, ambil jobs dan logs pada SHA yang sama. Jika gagal, isolasi kegagalan dan perbaiki pada branch integrasi tunggal; setiap commit baru wajib CI exact-head baru. Jangan merge tanpa otorisasi dan seluruh required checks.
2. **P3 / local Docker lab:** jalankan di laptop owner (Docker Desktop + WSL2) karena sesi GitHub tidak memiliki akses filesystem/runtime laptop. Pin Frappe 16.66.0, ERPNext 16.63.0, Python 3.14.x, Node 24.x; buat site disposable MariaDB; implementasikan controller/service conversion, PO+GRN locks, idempotency, QC native transfer, released warehouse identity dan integration tests. Buktikan SLE/Bin/Batch/Serial nyata, zero ERPNext GL pada konfigurasi yang disetujui, negative rollback, retry/cancel/concurrency. Jangan memakai production credentials/data.
3. **P2:** siapkan browser-role fixtures dan automated task + denied direct URL/API evidence secara terpisah dari P3.
4. **P4:** lanjut setelah owner menetapkan Odoo edition/version/hosting dan menyediakan disposable endpoint; tes write/read-back, idempotency, retry/dead-letter dan reconciliation. Odoo tetap sole accounting ledger.
5. **P5:** lanjut setelah file template/converter/schema resmi per workflow tersedia; pin versi/checksum, golden round-trip dan practitioner review. Jangan mengarang format atau submit Coretax.
6. **P6:** siapkan HTTPS staging, empat sesi role dan synthetic attachments; jalankan 12-case harness dan simpan redacted evidence; lanjutkan lima maintenance trial.
7. **P7:** siapkan isolated restore target dan RPO/RTO yang disetujui; lakukan backup DB+files, restore, migration rehearsal, monitoring/alert dan rollback drill.
8. **Final UAT:** setelah phase gates lulus dan aplikasi siap, lakukan minimal dua siklus trial langsung dengan role pengguna/teacher sebelum release.

**Blocker yang tidak dapat diselesaikan hanya dengan GitHub connector**
- Runtime Docker Desktop/WSL2 dan filesystem laptop owner.
- Disposable ERPNext/MariaDB fixtures serta akses shell/site untuk native posting proof.
- HTTPS staging + empat role sessions untuk P6; Odoo disposable target untuk P4; official Coretax workflow files + reviewer untuk P5; isolated backup/restore target + RPO/RTO untuk P7.
- Tidak ada perubahan produksi, posting stok/keuangan, migrasi produksi, aktivasi QC global, Odoo financial posting, atau Coretax submission yang dilakukan/diotorisasi.

**Status:** PR #65 OPEN; exact-head CI WAIT; P3 CRITICAL/OPEN; P2/P4/P5/P6/P7 OPEN. Roadmap ini menjadi checkpoint baru; setelah commit, CI pada SHA commit roadmap baru wajib diperiksa lagi.

### 13.68 Keputusan arsitektur dan rencana executable isolasi dua divisi — 2026-12-22

**Tujuan dan batas keputusan**
- Menyiapkan satu Company legal PT LUMIVARA BERKATAMA AUREA dengan dua business division operasional: SUPPLIER_ALKES dan CADAS. Ini pemisahan akses/workflow internal, bukan dua Company ERPNext dan bukan pemisahan NPWP.
- Company tetap menjadi batas legal/akuntansi ERPNext. Division menjadi batas operasional internal untuk data, menu, antrean kerja, laporan dan otorisasi.
- Odoo tetap satu-satunya GL/AR/AP dan platform akuntansi/pajak. Tidak ada perubahan konfigurasi akuntansi, default accounts, tax templates, opening balances, bank, transaksi, atau posting.
- Tidak membuat akun operasional divisi, tidak menetapkan role final, dan tidak mengisi data bisnis sampai enforcement server-side dan negative tests lulus.
- Implementasi dilakukan di branch integrasi tunggal dan disposable local Docker site. Tidak ada produksi migration/deployment.

**Evidence snapshot dari source branch dan local site (2026-12-22)**
- Working tree laptop dilaporkan bersih; branch integration/p3-p6-hardening-2026-12-21, commit 1fa25b4.
- Local Docker site telah ter-bootstrap; runtime image memuat Frappe 16.66.0, ERPNext 16.63.0 dan Lumivara 0.1.0. Seluruh 246 app tests lulus pada image tersebut. Ini bukti regresi lokal, bukan bukti multi-division isolation.
- Terdapat tujuh module Lumivara dan 26 DocType terpasang. Registrasi module/DocType tidak membuktikan kelengkapan workflow atau pembatasan data.
- lumivara/patches.py::ensure_company_scope_is_complete() hanya menolak record tanpa Company pada empat DocType: Odoo Ledger Reference, Odoo Handoff, Collection Followup dan Tax Artifact Queue. Fungsi tersebut bukan permission filter.
- lumivara/tests/test_company_scope.py menguji User Permission Company pada Odoo Ledger Reference, Collection Followup dan Tax Artifact Queue, termasuk penolakan perubahan Company ke nilai yang tidak diizinkan. Odoo Handoff tidak termasuk tiga DocType yang diuji dalam loop isolasi tersebut.
- Audit definisi DocType mengonfirmasi contoh gap: Collection Followup dan Odoo Handoff memiliki field Company tetapi tidak Division; GRN Staging, Equipment Registry dan Batch Quality Control tidak memiliki Company maupun Division. Hak akses metadata pada DocType tidak dengan sendirinya membatasi baris data lintas divisi.
- Pencarian source pada branch tidak menemukan implementasi withActor, actor_scope, division atau business_unit sebagai mekanisme akses. Karena itu, status division isolation = NOT IMPLEMENTED / NOT PROVEN.
- Beberapa internal controller memakai ignore_permissions=True. Setiap pemakaian harus diklasifikasikan: system-owned operation dengan validasi otorisasi eksplisit, atau celah bypass. Jangan menghapusnya massal dan jangan menganggapnya aman hanya karena berasal dari controller.

**Target architecture (implementasi wajib)**
1. Tambahkan master DocType Lumivara Business Division dengan key immutable division_code (unique; nilai awal SUPPLIER_ALKES, CADAS), nama, enabled, deskripsi dan urutan. Jangan memakai nama bebas sebagai security key.
2. Tambahkan DocType Lumivara User Division Access berisi user, division, enabled, valid_from/valid_until opsional, granted_by dan audit metadata. Terapkan unique constraint pada pasangan user+division; hanya Owner/System Manager yang berwenang mengelola grant. Tidak boleh ada implicit access hanya karena user memiliki role.
3. Definisikan helper server-side tunggal untuk resolve actor, allowed divisions, owner override, validasi record division dan deny-by-default. Helper wajib menghindari trust pada division yang dikirim client.
4. Semua DocType operasional yang masuk scope harus memiliki Link ke Lumivara Business Division atau mewarisi scope secara deterministik dari parent yang immutable. Record baru harus mendapat division dari server-validated context/parent. Client tidak dapat memindahkan record ke divisi lain tanpa hak eksplisit.
5. Terapkan permission query conditions dan document-level has_permission/controller validation sesuai pola Frappe v16 yang diverifikasi terhadap source dependency aktual. Tutup akses melalui list, get_doc/direct URL, report, search, export, dashboard, whitelisted API, background jobs dan child-table/attachment traversal. UI hiding bukan kontrol keamanan.
6. Untuk child DocType, validasi parent-child division equality saat insert/update dan saat parent link berubah. Jangan hanya menambahkan field division yang dapat berbeda dari parent.
7. Owner mempunyai akses lintas dua divisi melalui grant/role owner yang eksplisit dan dapat diaudit. System Manager teknis tidak otomatis menjadi Owner bisnis. Hindari menjadikan semua admin sebagai System Manager.
8. Company User Permission tetap dipertahankan untuk batas legal Company. Division scope tidak boleh menggantikan Company permission atau mengubah Company legal.

**Division assignment matrix — wajib diselesaikan sebelum migration**
- Supplier Alkes: Procurement (GRN Staging, GRN Staging Item, Supplier Authorization Evidence), Inventory Control (Batch Quality Control, Recall Case, Recall Affected Party, Expiry Alert, Batch Disposal), Distribution (Odoo Handoff dan integrasi), Sales Operations (Sales Document Intake, Customer Qualification Evidence), Equipment Service (Equipment Registry, Calibration Record, PM Schedule, Service Contract, Service Visit, Warranty Registration/Claim, Installation Handover, Commissioning Checklist Item, Service Part Consumption, Equipment Due Alert), Collections dan Tax Operations sesuai keputusan pemilik proses.
- CADAS: tidak boleh otomatis diberi akses ke DocType Supplier Alkes. Kebutuhan CADAS untuk siswa, wali, kelas, tutor, jadwal, pembayaran dan materi harus dimodelkan sebagai domain/DocType CADAS tersendiri dengan division CADAS; jangan memaksa data pendidikan masuk ke DocType medis.
- Shared platform records (misalnya User, Company, Currency, Item/metadata tertentu, integration configuration) harus diberi klasifikasi eksplisit: global read-only, owner-only, atau division-scoped. Jangan mengasumsikan semua master ERPNext boleh dibagi.
- Sebelum menambahkan field ke seluruh 26 DocType, buat inventory field/parent/child/workflow dan tetapkan apakah setiap DocType scoped, inherited, shared atau excluded. Setiap pengecualian harus memiliki alasan dan test.

**Implementation work packages (parallelizable, serialized integration)**
- WP-A — schema & migration: master division, user access, unique constraints, indexes, safe patch/backfill strategy, fixtures. Implementer boleh bekerja terpisah; schema merge/migrate dilakukan satu integrator secara serial.
- WP-B — access kernel: actor resolution, division grants, deny-by-default, owner cross-division, cache invalidation and audit. Tidak boleh bergantung pada client-supplied role/division.
- WP-C — DocType enforcement: field mapping, parent-child consistency, query conditions, document-level permissions, report/search/API/attachment coverage. Prioritaskan GRN, QC, Recall, Equipment Registry, Sales Intake, Collection Followup dan Odoo Handoff.
- WP-D — privilege/bypass audit: inventarisasi seluruh ignore_permissions=True, frappe.db.get_all/get_value/set_value, raw SQL, whitelisted methods, scheduler dan integration endpoints. Setiap jalur diberi actor/purpose/authorization test; ganti dengan permission-aware API bila memungkinkan.
- WP-E — automated tests: dua user divisi, owner, user tanpa grant, expired/disabled grant, record tanpa division, tampered client division, parent-child mismatch, cross-division read/write/delete/submit/cancel, direct URL/API, list/search/report/export, attachment download, background jobs dan cache invalidation.
- WP-F — operational UX: workspace/module visibility dan dashboard berdasarkan grant; ini dikerjakan setelah server enforcement dan tidak boleh dianggap sebagai enforcement.
- WP-G — local release proof: backup, migrate disposable site, full 246+ test suite, division tests, HTTP/API tests, image rebuild, exact source verification, smoke test dan rollback rehearsal.

**Executable sequence**
1. Freeze current baseline: capture git status, branch and HEAD; verify local Docker site and backup. Jangan jalankan docker compose down -v, reset volume, atau menghapus test fixtures.
2. Inventory 26 DocType JSON + controllers/hooks/reports/APIs. Hasilkan CSV/Markdown matrix: DocType, parent, Company, Division, owner field, child tables, read/write endpoints, roles, attachments, scoped/shared/excluded decision.
3. Ratifikasi mapping divisi dan klasifikasi shared data melalui keputusan owner sebelum schema migration.
4. Implement WP-A/WP-B dengan tests terlebih dahulu. Jalankan static/type/lint checks dan focused unit tests tanpa mengubah site database.
5. Implement WP-C/WP-D bertahap; satu PR integrasi dan satu migrator. Tambahkan tests untuk setiap DocType sebelum menandai scoped.
6. Jalankan disposable migration rehearsal. Backfill hanya data synthetic; record existing yang tidak dapat dipetakan harus membuat migration fail closed dengan daftar record, bukan diberi division tebakan.
7. Jalankan dua arah negative tests: user Supplier Alkes tidak dapat membaca/mengubah CADAS; user CADAS tidak dapat membaca/mengubah Supplier Alkes. Tambahkan positive tests untuk akses sendiri dan Owner lintas divisi.
8. Rebuild image dari exact branch SHA, force-recreate hanya app services (backend/frontend/workers/scheduler/websocket sesuai compose), jangan menyentuh DB/Redis volumes; jalankan migrate lalu seluruh test suite. Jika migration gagal, restore disposable backup.
9. Verifikasi role/workspace/UI hanya setelah server tests lulus. Buat akun operasional baru hanya pada gate UAT setelah role matrix disetujui.
10. Update roadmap dengan commit SHA, test counts, migration evidence, source/image parity dan CI exact-head. Tidak ada status PASS tanpa evidence yang dapat direproduksi.

**Acceptance criteria — division isolation**
- User tanpa grant: tidak dapat membaca, membuat, mengubah, menghapus atau menjalankan action pada record scoped.
- Supplier Alkes user: hanya dapat mengakses record dengan division Supplier Alkes, kecuali shared data yang eksplisit.
- CADAS user: hanya dapat mengakses record dengan division CADAS, kecuali shared data yang eksplisit.
- Owner: dapat membaca kedua divisi dan melakukan tindakan sesuai role owner yang disetujui; semua tindakan sensitif tetap tercatat.
- Manipulasi division di payload, URL, report filters, API parameters atau child rows tidak dapat memperluas akses.
- List count, search, export, dashboard, report, file/attachment dan background jobs tidak membocorkan data lintas divisi.
- Record tanpa division pada DocType scoped ditolak atau dikarantina untuk backfill; tidak boleh tampil ke semua user.
- Permission changes/grant revoke segera membersihkan cache dan berlaku pada request berikutnya.
- Automated tests membuktikan positive dan negative cases; seluruh existing regression tests tetap PASS.
- No production accounts, transactions, accounting defaults, financial postings or live deployment are part of this gate.

**Dependencies, risks and controls**
- Frappe v16 hooks/permission query semantics must be checked against the pinned 16.66.0 source and tested on actual HTTP/API paths; do not invent hook behavior from memory.
- ERPNext native doctypes and global masters may be shared by design. Add division restrictions only where business ownership is clear; avoid breaking standard stock/accounting flows.
- Existing local site contains test users/fixtures. Do not convert them into production users or delete them as cleanup.
- Existing Company scope tests are not a substitute for division tests. Existing 246/246 pass is baseline regression only.
- Do not add division to every DocType blindly. Parent inheritance, global/shared master data and cross-domain records need explicit treatment.
- Secret rotation for previously exposed local DB credential remains a separate controlled task; do not print passwords or rotate until a coordinated compose/env/site-config procedure and recovery backup are prepared.

**Current status after this checkpoint**
- Company scope: PARTIAL / TESTED for three accounting-related DocTypes; migration completeness guard covers four DocTypes.
- Division scope: NOT IMPLEMENTED / NOT PROVEN.
- 26 DocType inventory: installed and partially inspected; full field/endpoint/permission matrix remains OPEN.
- Role and user provisioning: DEFERRED.
- Next execution gate: finish the full 26-DocType inventory and owner-approved division/shared-data mapping, then implement WP-A/WP-B before creating operational division users.
- Phase status: cross-cutting P0/security foundation OPEN; P3 remains CRITICAL/OPEN; P2/P4/P5/P6/P7 statuses unchanged. Local technical baseline remains 246/246 PASS, but no division-isolation acceptance is claimed.



### 13.69 Keputusan pemisahan ruang lingkup internal Supplier Alkes dan CADAS — 2026-12-22

**Keputusan owner dan koreksi batas produk**

Lumivara adalah aplikasi ERP internal PT LUMIVARA BERKATAMA AUREA. Di dalam satu aplikasi internal ini terdapat dua divisi operasional yang masing-masing membutuhkan internal reporting, kontrol akses, dan internal audit:
1. **Supplier Alkes** — domain operasional distribusi alat kesehatan dengan kebutuhan detail dan kompleksitas tinggi.
2. **CADAS** — domain keuangan internal bimbingan belajar; pada Lumivara, CADAS bukan sistem akademik/LMS dan tidak menjadi aplikasi publik.

Keputusan ini memperjelas dan membatasi target CADAS yang sebelumnya masih terlalu luas pada §13.68. Rancangan CADAS di Lumivara harus dibaca sebagai **CADAS Financial Management**, bukan pembangunan sistem pendidikan lengkap. Rujukan umum di §13.68 mengenai kemungkinan DocType siswa/wali/kelas/tutor/jadwal/materi tidak menjadi scope implementasi Lumivara saat ini; domain tersebut tetap berada di aplikasi dan repositori CADAS-Cara-Cerdas yang terpisah.

**Batas tanggung jawab aplikasi**

- Lumivara tetap satu aplikasi internal perusahaan dengan satu Company legal PT LUMIVARA BERKATAMA AUREA. Supplier Alkes dan CADAS adalah dua divisi internal, bukan dua badan hukum atau dua Company ERPNext.
- Lumivara bukan portal publik siswa/wali dan bukan aplikasi pembelajaran.
- Aplikasi CADAS-Cara-Cerdas beserta repositori CADAS lain tetap berada pada jalur pengembangan terpisah. Jangan memindahkan, menggabungkan, atau mengganti scope repositori tersebut melalui pekerjaan Lumivara.
- Aplikasi LLM/AI, generator materi, evaluasi jawaban, dan otomasi pembelajaran dapat dikembangkan sebagai aplikasi/layanan terpisah di jalur CADAS. Integrasi data dengan Lumivara hanya dirancang setelah fondasi kedua sisi final dan melalui kontrak API/integrasi yang disetujui.
- Sinkronisasi CADAS-Cara-Cerdas ke Lumivara merupakan fase lanjutan; bukan dependency untuk menyelesaikan laporan keuangan CADAS saat ini.

**Scope Supplier Alkes di Lumivara**

Supplier Alkes mempertahankan kebutuhan operasional dan audit rinci, termasuk:
- procurement, supplier/principal, penerimaan dan pemeriksaan barang;
- item, batch/lot, serial, gudang, bin, pergerakan stok, stock opname dan traceability;
- QC, quarantine/release, expiry/FEFO, disposal dan recall;
- distribusi, dokumen penjualan/pengiriman, retur dan collection;
- beragam metode/syarat/skema pembayaran serta rekonsiliasi;
- audit trail per barang, batch/serial, pergerakan, dokumen, pembayaran dan perubahan status;
- kemungkinan pengembangan berikutnya untuk konfigurasi fee/komisi berbeda per barang atau kategori/transaksi. Fee per barang adalah future scope dan tidak boleh dianggap sudah diimplementasikan.

**Scope CADAS Financial Management di Lumivara**

CADAS hanya membutuhkan pencatatan, laporan manajemen keuangan dan audit internal keuangan bimbingan belajar. Rancangan modul konseptual:
1. Revenue Management — pendapatan program/paket belajar.
2. Billing & Receivables — tagihan, piutang, jatuh tempo dan aging.
3. Payment Recording — penerimaan pembayaran, metode, bukti dan alokasi.
4. Scholarship & Discount — promo, potongan, subsidi/beasiswa dan otorisasi.
5. Tutor Compensation — honor tutor dan kewajiban pembayaran.
6. Operational Expenses — biaya operasional CADAS.
7. Cash/Bank Reconciliation — rekonsiliasi penerimaan dengan kas/rekening.
8. Financial Reporting — pendapatan, biaya, surplus/defisit atau laba rugi manajerial, arus kas, piutang dan analisis program.
9. Internal Audit — audit trail, approval, void/refund/adjustment, exception dan drill-through ke bukti transaksi.

Tidak termasuk dalam scope CADAS Lumivara saat ini: profil akademik siswa yang lengkap, wali, kurikulum, LMS, materi, tugas, video, kuis, nilai, progres belajar, portal siswa/wali, penjadwalan kelas sebagai sistem akademik, atau AI learning workflow. Referensi siswa/paket/kelas boleh dipakai hanya sebatas dimensi atau referensi transaksi keuangan yang benar-benar dibutuhkan, dengan data minimum dan tanpa mengambil alih master akademik CADAS-Cara-Cerdas.

**Prinsip keuangan dan integrasi Odoo**

- Odoo tetap satu-satunya system of record untuk General Ledger, AR/AP dan pembukuan/pelaporan akuntansi resmi PT. Lumivara mencatat/mengendalikan transaksi operasional dan menyediakan internal financial reporting CADAS.
- Laporan manajemen CADAS dapat dipisahkan menurut divisi/program/periode tanpa membuat ledger resmi kedua.
- Setiap transaksi yang akan disinkronkan harus memiliki ID unik, status validasi, tanggal, jenis transaksi, nilai bruto, diskon/beasiswa, nilai bersih, metode pembayaran, bukti/referensi, status rekonsiliasi dan referensi posting Odoo bila relevan.
- Pembayaran yang dicatat tidak otomatis dianggap telah diterima di bank/kas; rekonsiliasi menjadi kontrol wajib.
- Integrasi Odoo harus idempotent, dapat di-retry dengan aman, dapat direkonsiliasi dan mencegah posting ganda.
- Jangan mengaktifkan posting finansial, mengubah default akun, membuka saldo awal atau membuat transaksi produksi pada tahap desain ini.

**Data boundary, akses dan audit**

- Pertahankan satu Company legal dan terapkan division scope server-side untuk memisahkan data Supplier Alkes dan CADAS.
- CADAS user hanya dapat mengakses data keuangan CADAS yang diizinkan; Supplier Alkes user hanya data Supplier Alkes; Owner memiliki akses lintas divisi secara eksplisit dan diaudit.
- Shared master dan konfigurasi integrasi harus diklasifikasikan secara eksplisit. Jangan menganggap data pelanggan/supplier/item/warehouse otomatis relevan atau boleh dibuka ke CADAS.
- Hak akses tidak boleh hanya mengandalkan workspace/menu tersembunyi; list, direct URL, API, report, export, attachment, background job dan controller harus terlindungi.
- Audit keuangan CADAS harus bisa menelusuri angka laporan ke transaksi asal dan bukti yang relevan, serta mencatat actor, waktu, nilai sebelum/sesudah, alasan koreksi dan approval.

**Rencana eksekusi**

1. Bekukan keputusan scope ini sebagai dasar desain; jangan membuat perubahan database atau migrasi sebelum desain dan test disetujui.
2. Inventarisasi DocType, field, report, controller, API dan workflow Lumivara yang sudah ada. Klasifikasikan setiap komponen sebagai Supplier Alkes, CADAS Financial, shared, atau out-of-scope.
3. Buat CADAS Financial Requirements Matrix: sumber transaksi, aktor, lifecycle, status, bukti, kontrol, laporan, dimensi, dan mapping Odoo.
4. Audit komponen yang sudah ada (Collections, Tax Operations, Odoo Handoff, External Identifier, Odoo Ledger Reference, dan komponen relevan lainnya) untuk menentukan reuse vs perubahan. Jangan menganggap modul yang sudah terpasang otomatis memenuhi workflow CADAS.
5. Susun data model dan lifecycle keuangan CADAS dengan prinsip minimum data; tetapkan apakah referensi program/paket cukup sebagai dimensi atau perlu DocType finansial khusus.
6. Rancang role/permission matrix CADAS Finance dan negative tests lintas divisi sebagai bagian dari division access kernel.
7. Rancang laporan dan rekonsiliasi dengan drill-through ke transaksi/bukti; tetapkan aturan pembatalan, refund, koreksi, beasiswa dan tutup periode.
8. Implementasi dilakukan setelah requirements, mapping, dan acceptance criteria disetujui; migrasi hanya pada disposable local site dengan backup dan regression test.
9. Integrasi CADAS-Cara-Cerdas baru dibahas setelah fondasi Lumivara CADAS Financial dan aplikasi CADAS-Cara-Cerdas final. Gunakan API/kontrak sinkronisasi yang eksplisit, bukan akses langsung lintas database.
10. Setiap checkpoint roadmap berikutnya wajib menyebutkan file/commit, test, evidence, dan status CI exact-head. Dokumen ini tidak menyatakan fitur CADAS Financial telah diimplementasikan.

**Acceptance criteria untuk rancangan CADAS Financial**

- Scope CADAS di Lumivara terbatas pada keuangan internal bimbingan belajar dan auditnya.
- Supplier Alkes dan CADAS memiliki pemisahan akses/data server-side yang terbukti melalui positive dan negative tests.
- Semua angka laporan dapat ditelusuri ke transaksi dan bukti; koreksi/refund/void memerlukan alasan dan audit trail.
- Tagihan, pembayaran, piutang, diskon/beasiswa, honor tutor dan biaya operasional mempunyai lifecycle/status yang jelas.
- Rekonsiliasi kas/bank dibedakan dari sekadar pencatatan pembayaran.
- Laporan CADAS dapat dipisahkan sebagai unit/divisi, sementara pembukuan resmi tetap berada di Odoo.
- Tidak ada posting ganda ke Odoo dan tidak ada ketergantungan pada aplikasi CADAS-Cara-Cerdas untuk operasi keuangan tahap awal.
- Tidak ada klaim selesai sebelum implementasi, test, dan evidence benar-benar tersedia.

**Status setelah keputusan ini**

- Batas produk: DIKONFIRMASI — Lumivara adalah aplikasi internal dengan Supplier Alkes dan CADAS.
- Supplier Alkes: scope operasional dan audit rinci tetap berjalan; fee per barang = FUTURE SCOPE.
- CADAS di Lumivara: CADAS Financial Management only; requirements/design belum diimplementasikan.
- CADAS-Cara-Cerdas dan repo CADAS lain: OUTSIDE LUMIVARA IMPLEMENTATION SCOPE; sinkronisasi = FUTURE INTEGRATION.
- Odoo: tetap sole official accounting GL/AR/AP system of record.
- Division isolation: tetap NOT IMPLEMENTED / NOT PROVEN sampai enforcement dan negative tests lulus.
- Tidak ada perubahan schema, database, transaksi, default akuntansi atau posting keuangan yang dilakukan oleh keputusan roadmap ini.


> **NOTIFIKASI PENTING — ATURAN FINALISASI DAN SUMBER KEBENARAN ROADMAP (WAJIB DIPATUHI)**
>
> **A. Tahap 6 / sinkronisasi CADAS-Cara-Cerdas BUKAN BLOCKER FINALISASI LUMIVARA.**
>
> - Tahap 6 pada §13.69 adalah **rancangan/integrasi masa depan saja**. Pada fase finalisasi produk Lumivara sekarang, pekerjaan ini dibatasi pada pencatatan keputusan arsitektur dan gambaran kontrak integrasi tingkat tinggi.
> - DILARANG menjadikan penyelesaian, implementasi, pengujian, kesiapan, atau persetujuan integrasi CADAS-Cara-Cerdas sebagai syarat, gate, dependency, atau blocker untuk menyatakan Lumivara final/production-ready.
> - DILARANG menunda merge, release, deployment, UAT, atau penutupan milestone Lumivara karena integrasi CADAS-Cara-Cerdas belum tersedia.
> - Finalisasi Lumivara dinilai hanya berdasarkan scope Lumivara sendiri: fondasi internal perusahaan, pemisahan akses divisi, proses Supplier Alkes, CADAS Financial Management, audit internal, integrasi akuntansi Odoo yang termasuk scope, serta pengujian dan kriteria penerimaan Lumivara.
> - Integrasi CADAS-Cara-Cerdas hanya boleh dibuka sebagai proyek/fase terpisah setelah Lumivara selesai; tidak boleh mengubah status finalisasi Lumivara secara retroaktif.
> - Penegasan ini mengesampingkan setiap interpretasi berbeda pada daftar langkah atau dependency sebelumnya, termasuk butir 9 §13.69. Butir 9 §13.69 harus dibaca sebagai **future design note, non-blocking**, bukan pekerjaan wajib sebelum finalisasi.
>
> **B. ROADMAP.md DIUBAH LANGSUNG DI REPOSITORY — JANGAN DISINKRONKAN DARI LAPTOP.**
>
> - Sumber kebenaran resmi ROADMAP.md adalah file pada repository GitHub `saintmi/lumivara`, bukan salinan lokal di laptop.
> - Seluruh update roadmap wajib dilakukan langsung pada repository GitHub melalui commit ke branch/review flow yang ditetapkan.
> - **DILARANG melakukan sinkronisasi/copy/overwrite ROADMAP.md dari laptop lokal ketika menjalankan git sync, pull, push, rebase, merge, checkout, atau prosedur sinkronisasi repository lainnya.**
> - Jangan menambahkan, meng-commit, memulihkan, atau mendorong salinan ROADMAP.md lokal sebagai bagian dari sinkronisasi source code. Jangan menyelesaikan konflik ROADMAP.md dengan memilih versi laptop.
> - Saat sinkronisasi Git dari laptop, pertahankan file roadmap versi repository dan keluarkan ROADMAP.md dari operasi copy/sync lokal. Jika working tree menunjukkan ROADMAP.md berubah akibat salinan lokal, hentikan operasi khusus file itu dan pulihkan/ambil versi dari remote repository sebelum melanjutkan; jangan menimpa update remote.
> - Perubahan roadmap hanya dilakukan melalui workflow repository langsung, lalu diverifikasi dengan membaca ulang file/commit remote. Perubahan source code tetap dapat disinkronkan sesuai workflow Git normal, dengan pengecualian mutlak ROADMAP.md di atas.
> - Setiap instruksi kerja dan checklist sinkronisasi Git berikutnya wajib mengulang peringatan ini bila prosedurnya berpotensi menyentuh ROADMAP.md.
>
> **Status aturan:** WAJIB / PERMANEN sampai owner mengubah keputusan ini secara eksplisit.
>
> ### 13.70 Penegasan non-blocking integrasi CADAS-Cara-Cerdas dan tata kelola ROADMAP.md — 2026-12-22
>
> Bagian ini adalah koreksi normatif atas kemungkinan salah tafsir §13.69. Jika ada konflik interpretasi, §13.70 yang berlaku.
>
> 1. Integrasi CADAS-Cara-Cerdas ↔ Lumivara CADAS Financial hanya merupakan rancangan masa depan. Tidak ada implementasi integrasi yang diwajibkan untuk menyelesaikan Lumivara.
> 2. Integrasi tersebut tidak masuk critical path, release gate, acceptance gate, deployment gate, UAT gate, maupun blocker finalisasi Lumivara.
> 3. Tim harus menyelesaikan dan memfinalisasi Lumivara berdasarkan ruang lingkup internal Lumivara. Setelah produk final, integrasi dapat direncanakan sebagai pekerjaan terpisah tanpa membuka kembali status finalisasi Lumivara.
> 4. Roadmap resmi dikelola langsung di repository GitHub. Salinan laptop bukan sumber kebenaran dan tidak boleh disinkronkan/di-commit untuk menggantikan ROADMAP.md remote saat git sync.
> 5. Prosedur Git lokal wajib mengecualikan ROADMAP.md dari copy/sync/overwrite. Jika terjadi konflik atau perubahan lokal pada file tersebut, hentikan penanganan file roadmap dan gunakan versi repository sebagai sumber kebenaran.
> 6. Setiap update roadmap berikutnya harus dibuat langsung pada repository dan diverifikasi dengan fetch/read ulang remote commit.
