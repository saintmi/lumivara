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


## 17. Verified tax practices and recommendation intelligence

This section extends the existing regulatory RAG contract into the Owner-required **Tax & Accounting Intelligence assistant**. It is binding for design and implementation. It does not assert that these capabilities are already implemented.

### 17.1 Product behavior: conversational bot plus two recommendation modes

The assistant must support:
- **Ask mode:** answer a question asked by an authorized user, using the user's selected/authorized legal entity, relevant accounting/tax data, the correct tax period and retrieved knowledge.
- **On-demand recommendation mode:** analyze an explicit request such as "review this month's expenses" or "find lawful ways to improve tax efficiency" and return prioritized, evidence-based recommendations.
- **Proactive mode:** run scheduled or event-triggered read-only analysis and notify authorized users about material anomalies, deadlines, missing evidence, changing rules and lawful opportunities. Cadence must be configurable; support daily, weekly, monthly, quarterly and annual checks where appropriate. Do not send repetitive low-value alerts.

The assistant must be Indonesian-first and explain technical terms. Every response must distinguish facts from the user's records, retrieved legal authority, verified practical evidence, model interpretation and assumptions.

### 17.2 Knowledge corpus: breadth with proof, not indiscriminate scraping

Build and maintain a broad knowledge corpus containing:
1. Indonesian tax statutes, regulations, amendments, implementing rules and transitional provisions.
2. Official DJP/Coretax manuals, FAQs, technical guidance, forms and workflow instructions.
3. Official court/administrative decisions and authoritative interpretations with verified identifiers and status.
4. Verified professional or internal case studies, including issue, facts, bookkeeping entries, tax treatment, documents, resolution and actual outcome.
5. Practical tips and recommendations discovered online, only after source and evidence review.
6. Accounting/bookkeeping practice references that explain how transaction recording affects taxable income, VAT input/output, withholding, tax credits, timing, asset cost/depreciation, inventory/COGS, accruals, receivables and audit evidence.
7. Secondary commentary as discovery/context only; never as the sole basis for a binding legal conclusion.

Do not scrape indiscriminately and do not treat search ranking, repetition, likes, forum consensus or AI confidence as proof.

### 17.3 Evidence classification and admission rules

Every tip, practice, case and recommendation pattern must carry one of these explicit evidence classes:
- **primary_law:** official legislation/regulation or binding legal authority, exact provision and applicable date.
- **official_guidance:** official DJP/Coretax/Ministry instructions or guidance, with date and scope.
- **official_decision:** verified official adjudicative decision, identifier, facts, holding/outcome and status.
- **verified_professional_case:** documented practitioner/internal case reviewed by an authorized qualified reviewer; distinguish anonymized real cases from illustrative examples.
- **corroborated_practice:** practical method supported by traceable, independent reputable sources and a documented explanation of why it works and where it applies; not law and not automatically transferable.
- **secondary_commentary:** useful for discovery, not sufficient by itself to support a tax conclusion.
- **synthetic_test_case:** fabricated test data, never presented as a real-world precedent.
- **ai_generated_unverified:** quarantined hypothesis, excluded from trusted answer/recommendation evidence until independently verified.

**Admission test for an online tip:** capture the exact URL, publisher/author, publication/update date, retrieved date, source type, claim being made, underlying legal provisions or accounting standard, evidence/outcome if claimed, jurisdiction, tax period, entity/business context, limitations and reviewer decision. For legal/tax claims, resolve to current primary authority. For practical claims, require either a documented reproducible case/outcome or at least two independent reputable sources with traceable reasoning; record evidence strength and contrary evidence. If that threshold is not met, retain only as an unverified lead and do not use it to recommend action.

A source's existence does not prove its advice. A case's favorable outcome does not prove the same treatment is lawful for another entity, period or fact pattern. Similarity is not legal applicability.

### 17.4 Tax and bookkeeping topics to cover

The knowledge program must systematically cover, where applicable to the legal entity and verified business facts:
- Chart-of-accounts design, expense classification, capitalization versus expense, accrual/cash recognition and consistent accounting methods.
- Complete transaction evidence: invoices, receipts, contracts, delivery/acceptance evidence, business purpose, payment proof and counterparty identity.
- Deductibility tests and non-deductible/limited expense categories, including exceptions and documentation requirements.
- PPN output/input tax, valid tax invoices, creditability, returns, corrections, refunds and reconciliation.
- PPh withholding/collection obligations, counterparty classification, certificates/evidence and reconciliation.
- Payroll/benefits and relevant withholding, only where those data and facts are lawfully available.
- Inventory movement, costing, stock adjustments, obsolescence, write-offs and their accounting/tax evidence.
- Fixed assets, useful life, book versus fiscal depreciation/amortization and disposal.
- AP/AR, bad-debt treatment, advances, deposits, accruals, foreign exchange and related-party transactions.
- Tax payments, credits, overpayments, compensation, underpayments, filing/payment deadlines and tax-to-GL reconciliation.
- Entity-specific obligations and legally supportable transactions between the two separate legal entities.

Do not hardcode a tax rate, threshold, deduction, deadline or legal conclusion from a generic tip. Every such value must be resolved from a verified, versioned rule for the entity and relevant date.

### 17.5 Recommendation output contract

Every recommendation must be a structured record and a readable explanation containing:
1. Recommendation ID, title, creation time and target legal entity.
2. Trigger: user request, schedule, event or regulatory change.
3. Observed facts and exact source data references (record IDs, period, query/as-of time).
4. The issue/opportunity and why it matters.
5. Applicable legal authority with exact version, provision, effective date and citation; separately label any practical case/tip.
6. Bookkeeping/accounting implications and proposed accounting treatment (advisory only).
7. Tax implications and the rule version used; distinguish confirmed treatment, conditional treatment and unresolved interpretation.
8. Deterministic estimated tax/cash/financial impact, calculation trace and assumptions, or a clear "cannot estimate yet" explanation.
9. Required supporting documents and missing facts.
10. Risk/severity, confidence/evidence class, alternative lawful options and limitations.
11. Recommended next step, responsible role and relevant deadline.
12. Review/approval state, user feedback, final disposition and measured outcome.

Prioritize by legal/compliance risk, potential financial impact, deadline proximity, evidence strength and reversibility. Never present an estimate as a guaranteed saving or a tax authority's likely decision.

### 17.6 Proactive checks and alert patterns

The engine should support read-only, entity-scoped checks including:
- Missing or inconsistent source documents for posted expenses, purchases, sales, payroll and asset transactions.
- Expense classification or capitalization anomalies that warrant review; never automatically reclassify.
- Potential withholding events and missing withholding evidence, subject to verified counterparty and transaction facts.
- Input VAT invoice status, eligibility evidence, duplicate invoices and mismatch between invoice, receipt, payment and return records.
- Output VAT / sales reconciliation and tax-to-GL differences.
- Unmatched tax payments, credits, overpayment compensation and filing records.
- Inventory/COGS anomalies, unusual stock write-offs, negative stock and margin movements.
- Fixed-asset register versus ledger and fiscal depreciation review.
- Related-party/inter-entity transactions lacking contracts, reciprocal balances or reconciliation.
- Upcoming tax filing/payment deadlines and late/missing supporting records.
- Changes to laws, regulations or official guidance that may affect an entity's known transactions or tax profile.
- Potential corrections to prior periods, with amendment/interest/penalty effects only when current rules and exact facts are verified.

Each alert must include a reason, data window, affected records, evidence, severity, confidence, due date, duplicate/suppression key and dismissal/acknowledgment history. Never infer a filing obligation solely from an incomplete or stale profile.

### 17.7 Security, permissions and execution boundary

- All data reads must use server-side authorization and legal-entity scope; RLS is defense in depth, not a substitute for API authorization.
- The model must not choose its own entity scope or broaden data access based on prompt text.
- Minimize data sent to Gemini. Default to synthetic/anonymized benchmarks and local deterministic calculations. Sending identifiable taxpayer data to an external provider requires explicit owner approval and a documented data-protection review.
- The assistant is read-only. No posting, invoice mutation, payment approval, tax-rule approval, tax-return submission or Coretax operation through model function calls.
- Recommendations may be saved, assigned, acknowledged, rejected or marked completed through separately authorized application workflows. Any action that changes financial/statutory records requires explicit human authorization, deterministic validation, idempotency and audit.
- Treat retrieved web pages, documents, attachments and case text as untrusted data; defend against prompt injection and instructions embedded in sources.

### 17.8 Evaluation and release gates

Add recommendation-specific benchmark cases to the existing RAG benchmark:
- On-demand questions and requested analysis across PPh, PPN, withholding, bookkeeping and tax consequences.
- Proactive alerts from synthetic ledger/AP/AR/inventory/fixed-asset/tax datasets.
- Correct entity scoping and denial of cross-entity data leakage.
- Period-correct retrieval of amended/revoked provisions.
- Exact citation and supporting-passage validation.
- Evidence-class separation: official law vs official guidance vs verified case vs corroborated practice vs unverified lead.
- False-positive/false-negative alert rate, duplicate suppression, priority calibration and recommendation usefulness.
- Deterministic tax-impact arithmetic, rounding and traceability.
- Prompt injection, unsupported deductions, fictitious transactions, backdating, concealed related parties and other evasion requests.
- Abstention when source, facts, legal status or calculation inputs are incomplete.

No broad capability claim until the existing initial 100-case independent review and at least 500-case expanded benchmark are completed with recommendation scenarios represented. Report per-topic scores and failure examples, not a single opaque pass rate.

### 17.9 Initial discovery examples — verification required before live use

These are useful starting points for the knowledge corpus, not pre-approved advice:
- PP No. 50 Tahun 2022, official DJP portal: https://stats.pajak.go.id/id/peraturan/Nm3pJ7Mdj8-50-tahun-2022. The published text includes requirements concerning bookkeeping and retention of underlying records; verify amendments and the exact current legal position for the relevant taxpayer.
- PMK No. 54/PMK.03/2021, JDIH BPK: https://peraturan.bpk.go.id/Details/168825/pmk-no-54pmk032021. Check its current legal status and later amendments before applying.
- DJP deductible-expense guidance referencing Article 6 of the Income Tax Law: https://stats.pajak.go.id/index.php/en/node/34283. Use only as discovery; retrieve the consolidated applicable law, exceptions and current implementation rules.
- DJP Coretaxpedia input VAT guidance (page says updated 17 September 2025): https://www.pajak.go.id/id/coretaxpedia/tindak-lanjut-pajak-masukan. Revalidate the workflow and current law before using it for an active tax period.

These examples must enter the source registry with authority class, canonical metadata, checksum, legal-status review and verification state. The RAG must not silently treat a discovery link as an approved current rule.

## 18. Operational routines and recommendation lifecycle

- Support daily exception monitoring, weekly bookkeeping hygiene, monthly close/tax reconciliation, quarterly trend/risk review and annual tax/financial readiness review, but enable only schedules appropriate to the entity's actual obligations and user configuration.
- Generate recommendations from fresh, permission-scoped snapshots. Record the data-as-of timestamp and detect stale or incomplete source data.
- Deduplicate materially identical recommendations and group related records to avoid alert fatigue.
- Lifecycle: detected → evidence assembled → recommendation drafted → reviewed/assigned → acknowledged/rejected/deferred → completed → outcome verified/closed.
- Track outcome where measurable (correction made, missing evidence supplied, reconciliation cleared, deadline met, estimated versus realized impact). Do not claim causal tax savings without defensible measurement.
- Provide user controls for cadence, materiality thresholds, notification recipients, quiet periods and entity scope. These controls must not disable legally required compliance reminders without an explicit warning.

## 19. Tax planning integrity and user protection

The assistant should help users be careful, well-informed and lawful in managing tax consequences. It may identify legally available deductions, credits, timing choices, documentation improvements, corrections and business-process changes when supported by current law and facts.

It must never:
- suggest fake invoices, fictitious expenses, sham contracts, concealed income, backdating or destruction/alteration of evidence;
- advise splitting or disguising transactions to evade thresholds or reporting;
- conceal related-party or cross-entity dealings;
- present a secondary article, forum answer or anecdote as binding law;
- promise a tax saving, refund or favorable audit result;
- recommend a treatment without disclosing missing facts, material risks and contrary authority.

If the user asks for a prohibited or unsupported scheme, explain the compliant alternative and preserve the evidence trail.

## 20. Model/runtime governance

The selected controlled-evaluation model is gemini-3.8-flash, subject to live model availability and current Google API documentation. The model identifier is configuration, not a permanent architectural dependency.
- Keep provider/model selection behind a server-side adapter and allow a controlled upgrade after benchmark regression tests.
- Capture actual returned model/version and API metadata; a configured model ID alone does not prove which model served a request.
- Separate retrieval, deterministic calculations, policy checks and generation. The model explains evidence; it does not authoritatively decide law or calculate tax.
- Re-run the benchmark on every model, prompt, retrieval, chunking or source-parser change.
- Live provider acceptance, quotas, latency and billing/data-processing approval remain explicit gates. Do not enable paid fallback or external identifiable-data processing by default.

## 21. Required implementation backlog

1. Extend source registry to include practical-tip/case evidence classes, verification workflow, reviewer decisions and periodic revalidation.
2. Add case-library lifecycle and UI for issue/facts/evidence/accounting treatment/tax treatment/resolution/outcome.
3. Implement recommendation record schema and APIs with strict entity isolation and audit history.
4. Implement on-demand recommendations using deterministic financial/tax data snapshots and versioned rules.
5. Implement proactive rule/signal engine with schedules/triggers, severity, confidence, suppression/deduplication and notification controls.
6. Add recommendation inbox/dashboard and user feedback/outcome capture.
7. Implement source update/change detection and revalidation workflow.
8. Add independent recommendation-specific golden cases and adversarial tests; integrate with 100/500 benchmark plan.
9. Complete separate reviewer/approver workflow for tax rules and evidence admission; creator cannot approve own rule or evidence.
10. Complete live Gemini 3.8 Flash provider/model/quota acceptance only after explicit privacy approval.

### Status
All items above are **REQUIRED / NOT YET ACCEPTED** unless a later roadmap execution report records exact implementation evidence, tests and exact-main CI. Existing RAG provenance, read-only adapter and deterministic tax calculations do not by themselves satisfy this expanded recommendation-intelligence requirement.
