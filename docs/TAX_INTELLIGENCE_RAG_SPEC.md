> **ACTIVE RAG/AI RUNTIME CONTRACT — 2026-12-29:** This specification is retrieval-first and serverless. Lumivara's native Finance & Accounting and deterministic tax engines are the intended system of record; Odoo is not an active ledger dependency. Runtime is Vercel serverless + the existing Neon PostgreSQL 18 project for the owner's installation. No always-on worker, VPS, paid AI/embedding API, or external AI processing of customer-confidential data is mandatory. PostgreSQL full-text search is the baseline; pgvector is optional only after actual Neon extension/plan compatibility is verified. Ingestion must be bounded/resumable or owner-operated locally. AI generation is optional, provider-neutral, read-only by default, and must never post journals, mutate stock, approve payments or file taxes. See [ROADMAP.md](../ROADMAP.md), ACTIVE PRODUCT ROADMAP v3, phases F9–F10.

> **ARCHITECTURE OVERRIDE — 2026-12-29:** Any statement below assigning the official accounting/tax ledger to Odoo is superseded. Lumivara's active target is a native finance and deterministic tax engine under the strict-free serverless architecture in [ROADMAP.md](../ROADMAP.md). This document remains a specification for tax-source provenance, effective-date retrieval, citations and RAG safety; it does not authorize Odoo integration, paid model/API usage, automatic Coretax submission or external processing of identifiable taxpayer data.

# Lumivara Tax Intelligence — RAG & Knowledge Base Specification

Status: **Architecture specification — implementation not yet verified**  
Owner: Lumivara project owner  
Repository authority: `saintmi/lumivara`, branch `main`  
Related control document: [ROADMAP.md](../ROADMAP.md), section 14.11 onward

## 1. Purpose and boundaries

This document defines the regulatory RAG, tax-case knowledge base, and analysis-memory contract for Lumivara Tax Intelligence. It supports both the dedicated customer deployment model and local owner-operated ingestion where required by serverless limits.

Tax Intelligence is an advisory, research, simulation, compliance-support and document-preparation system. Lumivara's native Finance & Accounting and deterministic tax engines are the intended system of record. RAG must not post journals, mutate invoices, submit tax returns, or automate Coretax actions.

Model generation is optional and provider-neutral; no specific model vendor is the architecture default. Local/open-source or customer-controlled inference may be evaluated, but no model service is required for baseline retrieval. Never send identifiable/confidential taxpayer data to an external model; use synthetic or anonymized benchmark data unless the customer explicitly authorizes the provider and a data-protection assessment is approved. Paid API and automatic paid fallback remain disabled unless the owner explicitly approves them.

## 1A. Selected model for controlled acceptance

For the Owner-requested model acceptance workstream, the selected model identifier is `gemini-3.8-flash` (Google Gemini Interactions API). This selection is for controlled evaluation and does not by itself authorize sending customer or taxpayer data to an external provider.

- Use `thinking_level` LOW/MEDIUM/HIGH; the adapter defaults to MEDIUM.
- Keep model calls disabled unless `GEMINI_API_KEY` is explicitly configured in the approved execution environment.
- Use synthetic or anonymized golden cases for benchmark runs. Do not transmit NPWP, NIK, names, addresses, bank details, confidential contracts, tax returns, or other identifiable taxpayer data unless a separate explicit data-processing approval is recorded.
- The adapter is evidence-grounded and read-only. It must not post journals, mutate master data, submit returns, or perform Coretax actions.
- Each result must record exact model ID, thinking level, prompt version, retrieved document/chunk IDs, source versions, response ID, usage metadata, and run timestamp. Never log the API key.
- Do not claim model acceptance from an offline unit test. A live Gemini acceptance run requires a successful API call against the configured account and a reviewed benchmark scorecard.
## 2. Source-of-truth hierarchy

Ingest sources with explicit authority classes. Do not treat an LLM answer, blog, forum, vendor benchmark, or synthetic case as law.

1. Official legislation and regulations published by competent Indonesian authorities (including DJP and Ministry of Finance/JDIH).
2. Official DJP/Coretax guidance and published technical instructions, with publication/effective dates.
3. Official court decisions and other authoritative adjudicative materials, identified by court, case number, date and status.
4. Verified professional/internal case files, clearly labeled as non-binding practical evidence.
5. Secondary commentary, used only as discovery/context and never as sole legal authority.
6. Synthetic test fixtures and unverified AI analyses, isolated from real precedents.

Candidate official portals:
- DJP regulations: https://www.pajak.go.id/id/peraturan
- Ministry of Finance JDIH: https://www.jdih.kemenkeu.go.id/
- DJP Coretax guidance: https://www.pajak.go.id/id/coretaxpedia/buku-panduan-coretax-djp

At ingestion time, verify the exact canonical URL, document identity, issuing authority, publication date, legal status and any amendments/replacements. If an official source is inaccessible or metadata cannot be verified, mark the record pending verification; do not silently promote it to authoritative/current.

## 3. Regulation and document metadata

Every source document must preserve at least:

- stable internal source ID and canonical source URL;
- issuing authority, document type, regulation number, title and language;
- publication/issuance date, promulgation date where relevant, effective-from and effective-to dates;
- applicable tax year/period and any transitional provisions;
- status: draft, active, amended, partially revoked, revoked, superseded, expired, or pending verification;
- amendment, replacement, implementing-rule and related-document links;
- retrieval timestamp, content checksum (SHA-256), MIME type, file size and ingestion tool/version;
- verification status, verifier and verification timestamp;
- source authority class and provenance notes.

Store the original source file or a durable, access-controlled source snapshot where licensing and source terms permit. Preserve the exact retrieved version and checksum. Never overwrite a prior version when a source changes; create a new version and link the change.

## 4. Article-level extraction and chunking

- Preserve document hierarchy: chapters, parts, articles, paragraphs, letters, tables, annexes and explanatory notes.
- Assign stable article/paragraph identifiers tied to the source version.
- Chunk at legal-structure boundaries. Do not split a paragraph from its qualifying proviso, exception, table or referenced annex where that would change meaning.
- Store page/section locators and exact source text for citation rendering.
- Preserve tables as structured rows/cells where possible; retain the source page locator.
- Store extracted text separately from original bytes and record parser/OCR version, extraction timestamp and quality flags.
- OCR uncertainty, missing pages, malformed tables and extraction failures must be visible to retrieval and answer generation.

## 5. Effective-date-aware retrieval

Every tax question should resolve or request:
- entity (PT Lumivara, Yayasan CADAS, or explicitly authorized cross-entity analysis);
- tax type and transaction/document type;
- tax year and tax period or relevant transaction date;
- relevant facts, assumptions and jurisdictional context.

Retrieval must filter and rank by legal applicability to the requested date/period, not simply by semantic similarity or newest upload date. Historical queries may retrieve superseded provisions if they were applicable during that historical period. Current-law answers must not cite a revoked/superseded provision as current.

When multiple rules overlap, retrieve amendment chains, implementing rules, transitional provisions and relevant authoritative decisions. If the corpus lacks a verified current rule or sources conflict, abstain from a definitive legal conclusion and identify the missing evidence.

## 6. Citation contract

Every material legal proposition must carry a citation object with:
- source ID and exact document version;
- regulation/case title and number;
- article, paragraph, letter, annex or case paragraph as applicable;
- effective-date interval and the question's applicable tax period;
- canonical URL and page/section locator;
- quoted supporting span or stable text anchor;
- verification status and source checksum.

The answer renderer must not invent article numbers, quotations, URLs, dates or source identities. A citation is valid only if the retrieved source version and supporting text exist. Run automated citation-resolution tests. If no exact supporting passage is found, downgrade the claim or abstain.

## 7. Tax Case Knowledge Base

Case records must distinguish these immutable case classes:
- `official_decision`: published official court/authority decision, with verified identifier and source;
- `verified_professional_case`: professional/internal case with documented verification and permission to store;
- `synthetic_test_case`: deliberately fabricated test fixture;
- `ai_generated_unverified`: model-generated analysis not independently verified.

Never represent synthetic or unverified AI content as a real precedent. Each case should store:
- entity scope and authorization classification;
- facts, transaction type, parties/related-party relationship and relevant dates;
- tax year/period, assumptions, missing facts and evidence links;
- applicable source regulation versions and exact citations;
- deterministic calculation inputs, rule version and outputs;
- analysis, alternatives, risk assessment and conclusion;
- verification/review status, reviewer identity/role where applicable, decision and later outcome;
- provenance, creation/update timestamps and content checksum.

Case similarity is not legal applicability. The system must compare material facts, tax period, entity type and rule version before reusing a case.

## 8. Analysis memory

Persist conversations, analyses, assumptions, retrieved sources, recommendations, scenarios, owner decisions and audit events as structured records. Memory is a historical aid, not legal authority. Before reuse, revalidate:
1. current facts and entity scope;
2. applicable law for the requested tax period;
3. source status and amendment chain;
4. calculation-rule version;
5. prior verification status and subsequent outcomes.

Record why an earlier conclusion is reused, revised or rejected. Keep a clear distinction between model output, deterministic calculation, verified legal source and owner/professional decision.

## 9. Entity isolation and access control

PT Lumivara and Yayasan CADAS require separate entity profiles, source documents, case facts, tax periods, calculations, obligations and recommendations. No cross-entity visibility by default.

Cross-entity analysis is a separate, explicitly authorized operation. Require a purpose, actor, minimum required dataset, access decision and immutable audit event. Enforce tenant/entity scope in PostgreSQL RLS and server-side authorization; never trust a client-provided entity ID as authorization.

Do not assume Yayasan CADAS has been legally established or qualifies for exemptions. Verify its legal status, activities and statutory conditions. Analyze payer and recipient separately for transfers, grants, donations, scholarships, services, licensing, procurement and other related-party dealings. Never recommend fictitious transactions, concealed relationships, artificial profit shifting or unsupported deductions.

## 10. Storage and retrieval architecture

Target platform: existing Neon PostgreSQL project, existing branch `main` only. Do not create another Neon project or branch. PostgreSQL full-text search and pgvector may be combined; use hybrid retrieval and reranking only when benchmark evidence supports it.

Logical domains (names are proposals, not existing tables):
- sources and regulations: `tax_sources`, `tax_regulations`, `tax_regulation_versions`, `tax_articles`, `tax_rule_versions`, `regulation_relationships`;
- cases: `tax_cases`, `tax_case_facts`, `tax_case_documents`, `tax_case_analysis`, `tax_case_outcomes`, `tax_case_validation`;
- memory and decisions: `tax_conversations`, `tax_analysis_memory`, `tax_recommendations`, `tax_scenarios`, `tax_decisions`, `tax_audit_trail`;
- calculations and compliance: `tax_calculations`, `tax_calculation_rules`, `tax_compliance_tasks`, `tax_validation_results`.

Before any DDL, prepare a reviewed schema/ERD, migration sequence, RLS matrix, role/grant plan, retention policy, encryption/secrets design, backup/restore plan and rollback procedure. No live Neon DDL, migrations, ingestion writes or data imports are authorized by this specification alone.

## 11. Deterministic calculation boundary

All numeric tax calculations must use versioned deterministic rules and decimal arithmetic (e.g. Python Decimal), with explicit rounding, thresholds, effective dates, inputs and outputs. The LLM may explain a calculation but must not invent rates, thresholds, formulas or arithmetic. Store rule version, test fixture ID and calculation trace for every result.

## 12. Local implementation agent contract

The laptop LLM/VS Code agent must:

1. Read `ROADMAP.md`, this specification and all linked ADR/security/test contracts from the latest `origin/main` before implementation.
2. Confirm the repository is on `main`; never create, checkout, merge or use another branch.
3. Never overwrite `ROADMAP.md` from a local stale copy. Roadmap changes are made directly on GitHub `main` by the designated roadmap maintainer.
4. Implement only bounded tasks whose acceptance criteria are documented. If a contract is missing or conflicting, stop that task and report the gap rather than inventing architecture.
5. Keep Tax Intelligence isolated from existing ERP hardening and production runtime paths until separately accepted.
6. Use synthetic/anonymized data for external free-tier model tests. Never expose secrets in logs, prompts, test fixtures, commits or reports.
7. Do not enable billing, paid model fallback, production deployment, live Neon DDL/data writes, Odoo write access or Coretax automation.
8. Add tests alongside each implementation slice. Report exact commit SHA, changed files, commands, test counts/results, unresolved blockers and any manual owner action.
9. Do not claim a gate passed if it was skipped, environment-blocked or only route-presence checked.
10. Keep generated `dist/`, caches, local environment files and credentials out of Git.

## 13. RAG acceptance gates

- Source provenance and checksum are present for every ingested source.
- Regulation version and effective dates are resolved correctly for historical and current tax periods.
- Amendment/revocation relationships are traversable and reflected in retrieval.
- Every legal claim citation resolves to an exact article/paragraph and supporting span.
- OCR/extraction quality failures are surfaced rather than silently trusted.
- Entity isolation and cross-entity authorization tests pass under least-privilege roles.
- Synthetic, unverified AI and verified/official cases remain distinguishable in retrieval and UI.
- Missing/conflicting law triggers explicit uncertainty/abstention.
- Regression tests cover source updates, parser changes, embeddings, chunking, retrieval and prompt/model changes.

## 14. Benchmark and release evidence

Start with 100 independently curated/verified cases; expand to at least 500 before any broad-capability claim. Cover PPh, PPN, withholding, foundation/education, PT–foundation dealings, related parties, amended/revoked provisions, compliance and audit. Measure retrieval recall, citation precision/validity, effective-date accuracy, deterministic calculation exactness, unsupported-claim rate, abstention quality, latency and free-tier quota/cost. Keep expected answers and fixtures versioned. A vendor's small self-reported benchmark is not production evidence.

## 15. Work split and synchronization protocol

**Documentation/architecture maintainer (ChatGPT via GitHub connector):**
- maintain roadmap and authoritative design/contract documents directly on GitHub `main`;
- author regulatory RAG source registry, ingestion/versioning, case schema, API contracts and acceptance criteria;
- audit implementation evidence and reconcile documentation after each completed batch;
- never claim local laptop execution or tests that were not observed.

**Implementation agent (local LLM on owner's laptop):**
- pull/read latest `origin/main` before each work batch;
- implement the application and tests strictly against the approved contracts;
- keep local-only state and credentials out of Git;
- return a concise batch report with commit SHA, diff summary, tests and blockers.

**Batch handshake:**
1. Documentation maintainer publishes a bounded task with prerequisites, file boundaries, acceptance tests and prohibited actions.
2. Local agent confirms the exact roadmap/spec commit SHA it read and the current branch/HEAD.
3. Local agent implements and tests; it does not rewrite the roadmap.
4. Local agent reports commit SHA and evidence.
5. Documentation maintainer audits the diff/CI, updates roadmap status directly on `main`, and issues the next task.

If the laptop working tree is dirty, preserve it; do not reset, stash, rebase or overwrite unrelated changes without explicit instruction. Coordinate commits carefully because both agents must use the single `main` branch; serialize pushes and fetch latest `origin/main` before committing.

## 16. Explicit non-goals

- No model fine-tuning as a substitute for a traceable regulatory corpus.
- No automatic tax filing, Coretax submission, journal posting or invoice mutation.
- No second accounting/tax ledger or model-generated accounting record.
- No production reliance on unverified model output or unverified secondary sources.
- No new Neon project/branch, no MariaDB/Frappe/ERPNext runtime, and no automatic paid API usage.


## Legal-entity tax isolation — owner-confirmed 2026-12-29

Supplier Alkes and CADAS are two separate legal entities. Every tax profile, registration, effective-dated tax rule application, tax document, withholding/collection record, return, export run and tax-to-GL reconciliation must be bound to exactly one verified `legal_entity_id`. Tax identity is not inferred from operational `division_id` or division name. Each entity requires its own verified registration facts, tax status and document sequences. Cross-entity tax records, combined statutory filing, shared tax numbers or consolidated tax exports are prohibited unless a separately verified legal basis and explicit owner decision are documented. Tax calculations remain deterministic and date-effective; AI cannot calculate statutory values or submit filings. See [ADR-001](ADR-001-LEGAL-ENTITY-ACCOUNTING-BOUNDARY.md).
