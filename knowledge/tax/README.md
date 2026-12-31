# Lumivara Tax Knowledge Corpus

Status date: 2026-12-31  
Corpus stage: **Expanded legal-source and case registry; article-level acquisition incomplete**  
Production retrieval status: **NOT READY**

This directory is the version-controlled source corpus for Lumivara Tax Intelligence. All database ingestion and model tests to date use disposable CI resources. No tax-law corpus has been ingested into production NeonDB.

## Corpus assets

- `registry/source-registry.json`: 32 source records covering base tax laws, amendments, 2026 regulations, official court decisions and case summaries.
- `chunks/seed-official-chunks.jsonl`: 9 provisional legal chunks from two source IDs only.
- `cases/case-index.jsonl`: 9 real official case/decision references, with source class and review status.
- `cases/problem-solving-scenarios.jsonl`: 20 synthetic scenario seeds across common tax and dispute workflows.
- `cases/retrieval-benchmark-300.jsonl`: 300 Indonesian retrieval-target questions across the 20 synthetic scenario families.

## Critical legal-version warning

The DJP page for its official *Susunan Dalam Satu Naskah* describes KUP, PPh and PPN consolidated only through UU 11/2020. That publication is stale for current-period legal retrieval after UU 7/2021, Perpu 2/2022 and UU 6/2023. A DDTC 2024 consolidation based on UU 6/2023 was discovered as a useful secondary cross-check, but it is not primary law and cannot replace the official enactments or a paragraph-level amendment map.

The official BPK record for UU 6/2023 confirms its promulgation and status. Its canonical PDF download was attempted but could not be acquired into the repository; no binary checksum is claimed. The KUP/PPh/PPN amendment relationships are recorded, but the complete article/paragraph/letter and transitional-provision overlays remain unfinished.

PP 55/2022 is amended by PP 20/2026 (effective 22 April 2026). PMK 114/2025 repeals PMK 245/2008, PMK 254/2010, PMK 76/2011 and PMK 90/2020. Current and historical versions must never be mixed.

## Newly catalogued 2026 instruments

The registry includes PMK 1/2026, 5/2026, 8/2026, 28/2026, 44/2026, 49/2026, 55/2026, 71/2026, PER-8/PJ/2026, PER-11/PJ/2026, PER-12/PJ/2026, and KMK 57/MK/EF.2/2026, among other core laws and case sources. See PRIMARY-SOURCES-2026-SUPPLEMENT.md for official locators, effective dates, amendment relationships and acquisition evidence boundaries. These cover PSIAP/Coretax, payments/refunds, preliminary refunds, taxpayer representation, tax data exchange, overseas digital VAT, administrative objections and SPT/BUPOT corrections. Most canonical binaries are not yet archived, checksummed or article-chunked. PER-12/PJ/2026 is effective 1 October 2026. Periodic KMK exchange rates and interest rates must be treated as date-effective time-series data, not timeless law chunks.

## Case-law and problem-solving coverage

The nine case references now include:
- Asian Agri, MA 2239 K/PID.SUS/2012 — historical false corporate SPT and criminal tax enforcement.
- PT DRM, MA 6530 K/PID.SUS/2025 — intentional repeated failure to submit SPT.
- AYDA, MA 7066/B/PK/Pjk/2025 — VAT treatment of bank foreclosed collateral as part of financial services.
- MA 25/P/HUM/2023 — judicial review of PMK 177/2022 on preliminary evidence examination.
- MA 70P/HUM/2013 — judicial review of VAT treatment for agricultural products.
- MK decisions and official MA procedural/administrative references concerning Tax Court governance and appeals/PK.

Some records point to signed official decisions; others are official summaries or legal-rule compilations. Each record marks this distinction. Signed decision binaries and page-level legal review remain pending for several cases. The case index is not yet a complete Tax Court precedent library.

The 20 scenario seeds cover PPh 21/23/4(2)/26, PPN, donations/grants, inter-entity transfers, inventory write-offs, bad debts, transfer pricing, refunds, audits, objections, appeals/PK, Coretax and cross-border digital services. They are synthetic, have no gold answers, are not legally reviewed and are not production eligible.

## Chunking and ingestion evidence

- Tax-law seed corpus: 9 provisional chunks from two source IDs; canonical official binaries archived and checksummed: 0; complete amendment chains: 0; production-ready legal chunks: 0.
- Separate operational knowledge ingestion in disposable PostgreSQL 18 CI: Supplier Alkes 31 documents / 1,825 chunks; CADAS 25 documents / 1,772 chunks. Six Supplier Alkes-only documents are excluded from CADAS. These operational documents are not tax-law coverage and must not be counted as legal chunks.
- Chunk construction preserves article headings, bounded metadata/title prefixes and maximum chunk size. Preflight and DB ingestion use the same content builder; idempotency and full-text search were tested.

## Retrieval engine limitation

The current `knowledge.search_documents` implementation combines PostgreSQL full-text ranking (`tsvector`, GIN, `plainto_tsquery`, `ts_rank_cd`) with PostgreSQL `pg_trgm` similarity and word-similarity ranking. Migration `0024_knowledge_hybrid_retrieval.sql` adds the trigram GIN index and preserves the division filter, active/current-version constraints, effective-date filter, SECURITY INVOKER behavior and citation result contract. This is **lexical + fuzzy-trigram hybrid retrieval**, not embedding-based semantic retrieval. There is still no embedding model, vector column, pgvector index or semantic recall evaluation. Queries that paraphrase legal concepts without meaningful lexical overlap may still be missed.

## 300-question retrieval target benchmark

The 300 questions have expected source IDs and are explicitly marked `retrieval_target_only`. They have no gold legal answers and are not an accuracy benchmark. Audit found 12 distinct source IDs required by these questions, but only one currently has indexed chunks. Therefore all 300 are marked `blocked_missing_primary_source_chunks`; zero are ready for a valid recall/ranking evaluation. Automated tests verify uniqueness, scenario coverage, expected-source validity and explicit blocked status. Do not report 300 questions as successfully answered.

## Gemini 3.8 Flash

The adapter uses model ID `gemini-3.8-flash` and the Gemini Interactions API, with `store=false`, `stream=false`, evidence-only prompting and citation-index validation. The route requires per-request consent and synthetic/anonymized data, filters external model context to public regulatory sources, and abstains when retrieval returns no public regulation evidence. A deterministic guard now abstains on explicit historical tax-period years before knowledge retrieval/Gemini; full temporal law-version resolution is still not implemented, so historical-period questions remain unsupported.

Eleven offline adapter/route tests passed in App CI #1183. No live Gemini API request has yet been made. An opt-in three-call smoke script checks grounded deadline extraction, insufficient-evidence abstention and retrieved prompt-injection resistance. A manual workflow is available at `.github/workflows/gemini-tax-live-smoke.yml`; it requires the repository secret `GEMINI_API_KEY` and explicit `confirm_live=true`, and makes up to three billable calls using synthetic-only evidence.

## Data integrity and legal-review rules

1. Prefer official original law/regulation/decision text. Secondary consolidation is discovery/cross-check only.
2. Preserve original text and exact chapter/article/paragraph/letter/annex locators.
3. Record original file name, media type, byte size, SHA-256, retrieval time, parser/OCR version and legal status.
4. Preserve amendment, repeal, transitional and effective-date relationships at paragraph level.
5. Separate legislation, official guidance, court decisions, professional commentary and synthetic tests.
6. Do not ingest identifiable taxpayer records or confidential client documents into the public-law corpus.
7. Do not publish legal advice or production answers until primary-source extraction, legal review, temporal resolution and benchmark acceptance are complete.

## Release gates — all remain open

1. Acquire and checksum canonical official binaries for all core laws, amendments and priority regulations.
2. Complete KUP/PPh/PPN consolidated article/paragraph/letter/annex mapping and historical validity.
3. Acquire signed full decisions for priority tax cases and curate routine/high-impact case law.
4. Convert 20 scenario seeds into legally reviewed worked solutions with source citations and verified calculations.
5. Populate missing legal source chunks, then run 300-question retrieval recall/ranking/citation tests.
6. Implement and evaluate semantic/hybrid retrieval; keep division/legal-entity isolation and citation lineage.
7. Run the live Gemini workflow with an authorized secret, manually review outputs, and benchmark hallucination/abstention/citation behavior.
8. Complete production access-control review and obtain explicit Owner authorization before any production ingestion or migration.

**Current verdict: foundational chunking, disposable-DB ingestion, lexical retrieval and Gemini route tests are implemented; Tax Intelligence is NOT final-accepted and NOT production-ready.**

## RAG entity-integrity migration and latest CI

- Migration `0023_knowledge_legal_entity_integrity.sql` adds composite foreign keys tying each RAG document to the legal entity of its division, and tying every version/chunk to the same division as its parent document. It fails closed if pre-existing mismatches are found.
- `db/tests/024_knowledge_legal_entity_integrity.sql` verifies invalid cross-entity documents, versions and chunks are rejected. PostgreSQL 18 CI applied all 23 migrations and this negative test passed.
- App CI #1195 passed on exact `main` SHA `a6194408c6770c259bfb50b6e9505a20320fa1b9`; synthetic backup/restore #340 also passed on the same SHA. These are disposable CI checks, not production migration or restore evidence.
- No production migration, NeonDB ingestion, Gemini live request or Vercel inspection/deployment was performed.

## Retrieval update — 2026-12-31

- Migration `0024_knowledge_hybrid_retrieval.sql` adds PostgreSQL `pg_trgm` word-similarity ranking alongside the existing full-text rank. It is designed to recover Indonesian queries with spelling/word-form variation while preserving division and legal-entity isolation, effective-date filters, citations, and the existing function contract.
- This is **lexical + fuzzy-trigram hybrid retrieval**, not embedding-based semantic retrieval. No embedding model, vector column, pgvector index, or semantic recall claim is present.
- SQL test 025 covers an Indonesian word-form query and empty-query behavior. App CI #1193 on `bef91cb4aeef55c2161a3bed390102a8b0a14116` passed both jobs, including PostgreSQL 18 migration 0024 and the hybrid retrieval test. https://github.com/saintmi/lumivara/actions/runs/52868056312
- Synthetic backup/restore smoke #338 on the same SHA passed. https://github.com/saintmi/lumivara/actions/runs/52868056268

## Acquisition and legal-review status — 2026-12-31

- Registry: 30 records; canonical official binary files archived in this repository: **0**; verified binary SHA-256 checksums: **0**. A primary PDF locator exists for PMK 49/2026 and an official BPK download locator exists for UU 6/2023, but a locator or HTML text review is not equivalent to an archived binary plus checksum.
- BPK's current UU 6/2023 record confirms promulgation/effective date 31 March 2023 and records subsequent amendment/status relationships. This is important discovery metadata, not a complete tax-law consolidation; each relevant KUP/PPh/PPN amendment still requires article-level mapping and a separate original official text.
- Article/paragraph/letter/annex extraction across the priority UU, amendments, PP, PMK and PER: **incomplete**. Nine provisional chunks are not a complete article-level corpus.
- Case index: 9 references. Signed full-text judgments archived and checksum-verified: **0**. Official summaries and legal-rule compilations remain leads, not substitutes for complete judgments and ratio decidendi extraction.
- Problem-solving corpus: 20 synthetic seeds, not legally reviewed worked solutions. Gold calculations, primary citations, assumptions, alternatives, and independent tax review remain outstanding.
- Benchmark: 300 retrieval-target questions exist, but they are not answer-gold records. All remain blocked until their expected primary-source article chunks are indexed; do not report benchmark accuracy or recall before that prerequisite is met.
- Live Gemini: the three-call synthetic-only workflow is prepared, but no live call has been made. The repository secret `GEMINI_API_KEY` must be configured and the manual workflow must be explicitly dispatched with `confirm_live=true`. Do not place the key in chat or source control.

**Release rule:** Tax Intelligence remains NOT FINAL-ACCEPTED until official binaries and checksums, effective-date/article overlays, substantive full-text case coverage, reviewed worked scenarios, a valid 300-question benchmark run, and live Gemini acceptance are evidenced on the repository's exact `main` SHA.


## Exact-main verification update — 2026-12-31

- Current verified `main` SHA: `a6194408c6770c259bfb50b6e9505a20320fa1b9`.
- App CI #1195: **PASS** — https://github.com/saintmi/lumivara/actions/runs/52868324758
- Synthetic backup/restore #340: **PASS** — https://github.com/saintmi/lumivara/actions/runs/52868324710
- Both runs are on the same SHA. An earlier intermediate App CI #1193 also passed migration 0024 and SQL test 025, but #1195 is the newer exact-main acceptance evidence.
- The 300-question set remains blocked and is not an accuracy benchmark. The current retrieval engine is lexical/fuzzy-trigram hybrid, not embedding-semantic.
- Official-source research reconfirmed official BPK records for UU 7/2021, UU 6/2023, PP 55/2022, PP 20/2026, PMK 81/2024, PMK 1/2026 and PMK 71/2026. These records establish useful official locators and selected promulgation/effective dates; they do not constitute archived source binaries, checksums, full extraction or legal review.
- A direct binary download attempt for official BPK PDFs was unsuccessful in this execution environment. No binary file or checksum was fabricated and no registry record is marked archived as a result.
- Live Gemini remains pending: the workflow requires a repository secret `GEMINI_API_KEY` and explicit `confirm_live=true`. No live call or secret access was performed.

**Current verdict remains NOT FINAL-ACCEPTED / NOT PRODUCTION-READY.**


## Primary-source expansion — 2026-12-31

- Registry expanded from 30 to 32 records with PER-11/PJ/2026 (digital stamp printer provider) and KMK 57/MK/EF.2/2026 (December 2026 interest-rate instrument).
- Corrected/expanded official metadata and locators for PMK 168/2023, PMK 44/2026, PMK 49/2026, PMK 55/2026 and PER-12/PJ/2026.
- Added a curated source supplement at `PRIMARY-SOURCES-2026-SUPPLEMENT.md`, covering primary-source hierarchy, effective dates, repeal/amendment edges and period-limited rate instruments.
- Latest DJP index records PER-11/PJ/2026 and KMK 57/MK/EF.2/2026. The latter applies only to 1–31 December 2026; the index entry is not the signed decision/rate table.
- These are official-source locator and metadata improvements. Canonical source binary archive/checksum verification and article-level extraction remain incomplete. Do not treat the new records as production-eligible.


## Coretax operational guidance RAG

A separate operational guidance corpus has been started at `knowledge/coretax/`. It covers access/activation, registration/NPWP/NITKU, PIC/roles/impersonation, TAM, e-Bupot, e-Faktur, SPT Masa, SPT Tahunan, billing/deposit/PBK, digital services, special cases, simulator and troubleshooting. It is intentionally separate from the authoritative tax-law corpus: interface manuals/FAQ explain how to use the system, while legal eligibility, rates, deadlines and consequences must be retrieved from the law corpus.

- `knowledge/coretax/CORETAX-USER-GUIDE.md`: curated Indonesian operating guide.
- `knowledge/coretax/source-catalog.json`: 30 official DJP/JDIH source locators (HTML FAQ/feature pages and PDF manual locators).
- `knowledge/coretax/chunks/seed-coretax-faq.jsonl`: 22 initial retrieval seed chunks.
- `knowledge/coretax/ingestion-manifest.md`: metadata, retrieval, privacy and acceptance contract.

This is an initial curated seed, not exhaustive acquisition. Original PDF files, SHA-256, per-page/manual extraction and full Coretaxpedia FAQ crawl remain pending. No production NeonDB ingestion was performed.
