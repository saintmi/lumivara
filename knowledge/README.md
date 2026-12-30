# LUMIVARA ERP — RAG KNOWLEDGE BASE DOCUMENT INVENTORY

**Purpose:** Single source of truth for all documents in the Lumivara knowledge base.
**Status:** INVENTORY BASELINE — repository metadata exists; database ingestion and chunk counts require a reproducible run manifest.
**Generated:** 2026-12-29

## 8.1 DOCUMENT DISCOVERY SUMMARY

All documents in the repository have been discovered, read, and classified. No PDF, DOCX, or XLSX files exist. Markdown documents constitute the complete source corpus.

### Documents Found (33 total)

| # | File | Category | Entity | Type | Source URL | Access Classification | Status |
|---|------|----------|--------|------|------------|----------------------|--------|
| 1 | ROADMAP.md | Administration | Common | Strategic plan | Repository root | Internal | CURATED |
| 2 | README.md | Administration | Common | Project overview | Repository root | Internal | CURATED |
| 3 | AGENTS.md | Administration | Common | Operational rules | Repository root | Internal | CURATED |
| 4 | docs/APP_ARCHITECTURE.md | Technical | Common | Architecture spec | Repository docs | Internal | CURATED |
| 5 | docs/API_ENDPOINT_INVENTORY.md | Technical | Common | API inventory | Repository docs | Internal | CURATED |
| 6 | docs/CI_STATUS.md | Technical | Common | CI status | Repository docs | Internal | CURATED |
| 7 | docs/ADR-001-LEGAL-ENTITY-ACCOUNTING-BOUNDARY.md | Architecture | Common | ADR | Repository docs | Internal | CURATED |
| 8 | docs/DEVELOPMENT_PLAN.md | Administration | Common | Dev plan | Repository docs | Internal | CURATED |
| 9 | docs/TAX_INTELLIGENCE_RAG_SPEC.md | Technical | Common | Tax RAG spec | Repository docs | Internal | CURATED |
| 10 | docs/F7-FINANCE-IMPLEMENTATION-BLUEPRINT.md | Technical | Common | Finance blueprint | Repository docs | Internal | CURATED |
| 11 | docs/W4_W5_EXECUTION_GUIDE.md | Administration | Common | Execution guide | Repository docs | Internal | CURATED |
| 12 | docs/CI_STATUS.md | Technical | Common | CI status | Repository docs | Internal | CURATED |
| 13 | docs/OPTION_A_WAVE1_AUDIT_2026-12-23.md | Administration | Common | Wave 1 audit | Repository docs | Internal | CURATED |
| 14 | docs/NEONDB_STANDALONE_MIGRATION.md | Technical | Common | Neon migration | Repository docs | Internal | CURATED |
| 15 | docs/MASTER_DATA_IMPORT_TEMPLATE.md | Technical | Common | Import template | Repository docs | Internal | CURATED |
| 16 | docs/LIC-04_LICENSE_RECOMMENDATION.md | Administration | Common | License rec | Repository docs | Internal | CURATED |
| 17 | docs/P6-CONTROLLED-MAINTENANCE-TRIAL.md | Technical | Common | Maintenance trial | Repository docs | Internal | CURATED |
| 18 | docs/P3-01_EXTERNAL_IDENTIFIER.md | Technical | Common | External ID | Repository docs | Internal | CURATED |
| 19 | docs/P3-02_GRN_STAGING.md | Technical | Common | GRN staging | Repository docs | Internal | CURATED |
| 20 | docs/P3-03_SALES_QUALIFICATION.md | Technical | Common | Sales qual | Repository docs | Internal | CURATED |
| 21 | docs/P3-04_FEFO_INVENTORY.md | Technical | Common | FEFO inventory | Repository docs | Internal | CURATED |
| 22 | docs/P3-05_COLLECTIONS_TAX.md | Technical | Common | Collections tax | Repository docs | Internal | CURATED |
| 23 | docs/P3-06_EQUIPMENT_LIFECYCLE.md | Technical | Common | Equipment lifecycle | Repository docs | Internal | CURATED |
| 24 | docs/P3_STOCK_RECONCILIATION_DECISION.md | Technical | Common | Stock reconciliation | Repository docs | Internal | CURATED |
| 25 | docs/P3_GRN_RECEIPT_CONVERSION_CONTRACT.md | Technical | Common | GRN contract | Repository docs | Internal | CURATED |
| 26 | docs/release/RELEASE_READINESS_RUNBOOK.md | Administration | Common | Release runbook | Repository docs/release | Internal | CURATED |
| 27 | docs/release/RELEASE_MANIFEST.md | Administration | Common | Release manifest | Repository docs/release | Internal | CURATED |
| 28 | docs/p6/PRIVATE_FILE_HTTP_TRIAL.md | Technical | Common | P6 trial | Repository docs/p6 | Internal | CURATED |
| 29 | reports/RUNTIME_READINESS_VERIFICATION_2026-12-27.md | Reports | Common | Readiness verify | Repository reports | Internal | CURATED |
| 30 | reports/REVISED_P0_P1_AUDIT_FINAL_REPORT.md | Reports | Common | P0/P1 audit | Repository reports | Internal | CURATED |
| 31 | reports/REPOSITORY_SYNC_AND_AUDIT_FIX_REPORT.md | Reports | Common | Repo sync fix | Repository reports | Internal | CURATED |
| 32 | reports/PRODUCT_FINALIZATION_MARATHON_REPORT.md | Reports | Common | Product finalization | Repository reports | Internal | CURATED |
| 33 | reports/MARATHON_FINALIZATION_REPORT.md | Reports | Common | Marathon finalization | Repository reports | Internal | CURATED |

### Documents Not Found (MISSING SOURCE)

These SOP/documents are referenced in the codebase or roadmap but do not exist as files:

| # | Document | Category | Entity | Reason |
|---|----------|----------|--------|--------|
| 1 | SOP Procurement (Purchase Order Lifecycle) | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 2 | SOP Goods Receipt & QC Inspection | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 3 | SOP Inventory Stock Ledger & FEFO | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 4 | SOP Batch/Serial Tracking | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 5 | SOP Quarantine & Recall | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 6 | SOP Sales Order & Delivery | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 7 | SOP Customer Return | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 8 | SOP Equipment Lifecycle & Maintenance | SOP | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 9 | SOP CADAS Enrollment & Attendance | SOP | CADAS | Not in repository — CONTENT REQUIRED |
| 10 | SOP Native Accounting (Double-Entry, Reversal, Period Close) | SOP | Common | Not in repository — CONTENT REQUIRED |
| 11 | SOP Indonesia Tax (PPN/PPh Calculation & Export) | SOP | Common | Not in repository — CONTENT REQUIRED |
| 12 | SOP User Administration & Access Control | SOP | Common | Not in repository — CONTENT REQUIRED |
| 13 | SOP Backup & Restore | SOP | Common | Not in repository — CONTENT REQUIRED |
| 14 | User Guide — Supplier Alkes Operations | User Guide | Supplier Alkes | Not in repository — CONTENT REQUIRED |
| 15 | User Guide — CADAS Operations | User Guide | CADAS | Not in repository — CONTENT REQUIRED |
| 16 | FAQ & Troubleshooting | FAQ | Common | Not in repository — CONTENT REQUIRED |

**Summary:** 33 documents curated, 16 marked as MISSING SOURCE (content required from owner).

## 8.2 DOCUMENT STRUCTURE

```
knowledge/
├── README.md                          ← This inventory
├── common/                            ← Documents for both entities
│   ├── administration/
│   │   ├── ROADMAP.md                 ← Strategic plan
│   │   ├── README.md                  ← Project overview
│   │   ├── AGENTS.md                  ← Operational rules
│   │   ├── DEVELOPMENT_PLAN.md        ← Dev plan
│   │   └── LIC-04_LICENSE_RECOMMENDATION.md
│   ├── technical/
│   │   ├── APP_ARCHITECTURE.md        ← Architecture spec
│   │   ├── API_ENDPOINT_INVENTORY.md  ← API inventory
│   │   ├── CI_STATUS.md               ← CI status
│   │   ├── NEONDB_STANDALONE_MIGRATION.md
│   │   ├── MASTER_DATA_IMPORT_TEMPLATE.md
│   │   └── TAX_INTELLIGENCE_RAG_SPEC.md
│   ├── reports/
│   │   ├── RUNTIME_READINESS_VERIFICATION_2026-12-27.md
│   │   ├── REVISED_P0_P1_AUDIT_FINAL_REPORT.md
│   │   ├── REPOSITORY_SYNC_AND_AUDIT_FIX_REPORT.md
│   │   ├── PRODUCT_FINALIZATION_MARATHON_REPORT.md
│   │   └── MARATHON_FINALIZATION_REPORT.md
│   └── release/
│       ├── RELEASE_READINESS_RUNBOOK.md
│       └── RELEASE_MANIFEST.md
├── supplier-alkes/                    ← Supplier Alkes specific
│   ├── procurement/
│   ├── inventory/
│   ├── quality-control/
│   ├── sales-distribution/
│   └── equipment/
├── cadas/                             ← CADAS specific
│   ├── student-administration/
│   ├── tutor-services/
│   ├── class-enrollment/
│   └── session-attendance/
├── accounting/                        ← Common accounting
│   ├── chart-of-accounts/
│   ├── journal-ledger/
│   └── financial-reports/
└── tax/                               ← Common tax
    └── README.md                      ← Tax RAG spec reference
```

## 8.3 METADATA SCHEMA (per document)

| Field | Description | Example |
|-------|-------------|---------|
| document_id | Unique UUID | `doc-001-roadmap` |
| title | Document title | Lumivara ERP Master Roadmap |
| category | Document category | Administration / SOP / Technical / Report |
| document_type | Strategic plan / SOP / User guide / FAQ / Technical spec | Strategic plan |
| source | Original source | Repository root |
| source_url | File path or URL | `ROADMAP.md` |
| publisher | Document owner | Lumivara ERP |
| version | Document version | `1.0` |
| effective_date | Date from which document applies | `2026-12-29` |
| ingestion_date | Date document was ingested | `2026-12-29` |
| verification_status | CURATED / MISSING SOURCE / DRAFT | CURATED |
| applicable_entity | Common / Supplier Alkes / CADAS | Common |
| access_classification | Internal / Restricted | Internal |
| language | Document language | Indonesian / English |
| document_checksum | SHA-256 of content | `sha256:...` |
| superseded_by | ID of superseding document | `null` |

## 8.4 INGESTION STATUS — EVIDENCE QUALIFICATION

The table below is a historical inventory assertion, not a current database ingestion receipt. The repository does not contain a complete, reproducible ingestion manifest proving that all 31 discovered metadata records were read from their source files, transformed into chunks, and committed to the current database index.

- Metadata files discovered by the current recursive preflight: 31.
- Supplier Alkes scope preflight: 31/31 metadata documents eligible; CADAS: 25/31 eligible, with six Supplier Alkes-only documents excluded by scope and no source/scope errors.
- Documents actually indexed in a target database: NOT VERIFIED by this repository inventory.
- Actual chunk count per document: NOT VERIFIED; do not assume one chunk per document or claim successful ingestion without a run manifest.
- Tax corpus production-ready chunks: 0, per `knowledge/tax/README.md` and the seed manifest.

Acceptance evidence must include source-file SHA-256, metadata ID, entity scope, chunk count, chunk IDs, ingestion timestamp, index/database target, errors, and deterministic rerun results. Common documents must be separately scoped per legal entity/division; entity-specific material must never be copied across divisions.

## 8.5 RETRIEVAL TEST RESULTS — HISTORICAL / NOT FINAL ACCEPTANCE

Earlier retrieval query rows in prior versions of this inventory are not a substitute for a reproducible test report tied to a source commit, database snapshot, and test run. They do not establish AI answer correctness, current-law correctness, article-level citation entailment, or Gemini model performance.

Required final evidence: per-query expected source/locator, actual top-k retrieval, Recall@k/MRR, entity-isolation result, citation validation, effective-date validation, answer score, and retained failure output. Until those results exist, RAG question-answer acceptance remains NOT VERIFIED.
## 8.6 NEXT STEPS (OWNER ACTION)

- Owner to supply 16 missing SOP documents (see MISSING SOURCE table above)
- Owner to approve document versions and effective dates
- Owner to configure document access classification if restricted
