# Lumivara Tax Knowledge Corpus

Status date: 2026-12-31  
Corpus stage: **Expanded official-source registry + provisional article extraction**  
Production retrieval status: **NOT READY**

This directory is the version-controlled knowledge corpus for the future local RAG pipeline. It is data-first: no NeonDB writes, schema changes, agent/API integration, or deployment are performed by this corpus package.

## Current contents

- `registry/source-registry.json`: official source inventory, legal relationships, capture state, and review flags. Registry now contains 25 sources, including core KUP/PPh/PPN statutes and seven additional 2026 instruments; most new sources are catalogued but not yet extracted/chunked.
- `chunks/seed-official-chunks.jsonl`: initial article-oriented seed chunks from official DJP regulation pages.
- `manifests/`: reserved for immutable source checksums, extraction runs, and corpus snapshots.
- `raw/`: reserved for legally distributable source binaries or Git LFS pointers; do not commit large binaries without size/licence review.

## Important legal-data caveat

The seed chunks are a mixture of provisional summaries and visible-text captures from official DJP HTML pages. They are not yet a complete, normalized, production-grade legal corpus. The records explicitly carry extraction quality and locator metadata. Never represent a summary chunk as verbatim legislation.

A major amendment was found during source discovery: PP 55 Tahun 2022 is amended by PP 20 Tahun 2026, effective from 22 April 2026. The PP 55 text must therefore be versioned with amendment overlays and must not be retrieved as an unchanged current rule. PMK 114 Tahun 2025 expressly revokes PMK 245/2008, PMK 254/2010, PMK 76/2011, and PMK 90/2020. Superseded texts may be retained for historical-period retrieval only.

## Required ingestion record

Every acquired source must eventually include:
- official canonical URL and issuing authority;
- document number, title, date set (issued, promulgated, effective);
- legal-status and amendment/repeal relationships;
- exact original file name, media type, byte size, and SHA-256;
- retrieval timestamp and acquisition method;
- parser/OCR name and version;
- page-level and article/paragraph locators;
- extraction quality and human/legal verification status;
- corpus commit and index-build identifiers.

## Source hierarchy

1. Official regulation text from competent authority (DJP, Ministry of Finance JDIH, BPK legal database, State Gazette/State Bulletin).
2. Official explanatory material and technical guidance, clearly labelled as guidance rather than legislation.
3. Official court/administrative decisions, with decision status and binding scope.
4. Verified professional cases, clearly separated from law.
5. Secondary commentary for discovery only.
6. Synthetic cases for testing only.

## Data integrity rules

- Keep original text; never silently normalize legal wording.
- Preserve headings, chapters, articles, paragraphs, letters, tables, and annexes.
- Split long articles into chunks without breaking paragraph identity.
- Do not merge different legal instruments into a single untraceable chunk.
- Record amendment overlays at paragraph/letter level; keep original and amended text separately.
- Keep current and historical period applicability explicit.
- Never infer a foundation's tax exemption from its label or legal form alone.
- Do not ingest identifiable taxpayer records or confidential client documents into this public-law corpus.
- Keep embeddings and local vector indexes out of Git; build them from committed source data and manifests.

## Next data-processing gates

1. Acquire canonical official PDFs/HTML exports for the seven registry entries.
2. Verify source binary and SHA-256; capture all date/status/related-regulation fields.
3. Complete amendment chains for KUP, PPh, and PPN.
4. Extract exact article/paragraph/letter/annex units and compare against visible official text.
5. Build duplicate detection, structural validation, and citation-locator validation.
6. Expand the corpus by tax topic only after source-status review.
7. Produce a corpus inventory and storage report before any index build.

## Current quality counters

| Metric | Current |
|---|---:|
| Registry entries | 22 |
| Official primary/landing/case-law sources reviewed | 22 (mixed source completeness; see per-record capture status) |
| Seed chunks | 9 |
| Verbatim/provisional visible-text chunks | 7 |
| Provisional summary chunks | 2 |
| Canonical source binaries archived and checksummed | 0 |
| Complete amendment chains | 0 |
| Production-ready chunks | 0 |

## 2026-12-31 tax dispute and precedent sources

The registry also now includes UU 14/2002 on the Tax Court, MK decisions 26/PUU-XXI/2023 and 33/PUU-XXII/2024, the official MA compilation of SEMA 2/2019 tax-dispute formulation, the MA announcement about SK Panitera 1467A/2025 for electronic PK filing, and the MA 2025 annual report statistics. These are different source classes and must not be treated as equivalent:

- UU 14/2002 is binding legislation, but selected provisions have been conditionally interpreted by MK decisions 6/PUU-XIV/2016, 10/PUU-XVIII/2020 and 26/PUU-XXI/2023.
- MK decision 26/PUU-XXI/2023 sets 31 December 2026 as the latest staged-transfer deadline for Tax Court organizational, administrative and financial supervision to the Supreme Court. Because the deadline is reached on this registry date, the actual implementation status must be checked with official MA/Ministry sources; do not infer that the transfer is complete.
- MK decision 33/PUU-XXII/2024 is recorded as rejecting a petition challenging UU 14/2002; obtain the signed decision and identify the exact provisions before using it as a precedent.
- The MA compilation of SEMA 2/2019 records a chamber formulation about tax assessments after a final criminal tax judgment. Archive the original SEMA and the full cited case record before relying on the summary.
- SK Panitera 1467A/2025 is currently represented by an official MA announcement; the signed SK binary remains pending.
- MA annual report statistics are aggregate context for case-library prioritization, not legal authority and not a substitute for individual tax-court decisions.
## 2026-12-31 source-coverage expansion

The registry was expanded after reviewing official DJP, JDIH Kementerian Keuangan, and JDIH BPK materials. It now explicitly includes the three core base acts — UU KUP 6/1983, UU PPh 7/1983, and UU PPN 8/1983 — with amendment chains recorded for KUP, PPh, and PPN. The amendment lists include UU 9/1994, UU 16/2000, UU 28/2007, UU 16/2009, UU 7/1991, UU 10/1994, UU 17/2000, UU 36/2008, UU 11/1994, UU 18/2000, UU 42/2009, UU 11/2020, UU 7/2021, Perpu 2/2022, and UU 6/2023 as applicable to each base act. These instruments are mapped as relationships but not all have separate archived source records yet. Newly catalogued 2026 instruments include:

- PMK 71/2026 — amendment to PMK 118/2024 for corrections, objections, reductions, cancellations and administrative sanctions; BPK metadata records it effective 2 October 2026.
- PMK 28/2026 — preliminary refund procedures; BPK metadata records it effective 1 May 2026 and identifies repeal of the previous PMK 39/2018 chain.
- PMK 1/2026 — fourth amendment to PMK 81/2024 (PSIAP/Coretax), effective 22 January 2026.
- PMK 49/2026 — SPP-TDLN; official DJP-hosted PDF reviewed. Its Article 24 makes commencement depend on promulgation, so the effective date remains unverified in the captured text and must not be inferred from operational go-live.
- PMK 44/2026 — tax representative/authorized proxy requirements; primary DJP text page reviewed, promulgation/effective-date validation pending.
- PER-8/PJ/2026 — amendment to PER-10/PJ/2024 for tax payments, deposits and refunds under PSIAP; primary DJP page reviewed, effective-date validation pending.
- PMK 5/2026 — narrowly scoped VAT-borne-by-government treatment for specified Sumatra disaster donations; not a general donation exemption.

These entries are source-discovery progress only. They do not mean the full regulation binaries have been archived, checksummed, structurally extracted, article-mapped, or legally reviewed. The KUP, PPh, and PPN consolidated amendment chains remain incomplete. The registry must continue to include the base laws, each amendment instrument, transitional clauses, repeals, and the tax-period applicability graph.

## Current case and problem-solving corpus status (2026-12-31)

- `cases/case-index.jsonl`: four official procedural/constitutional references (two MK decisions, one MA chamber-formulation summary, one MA PK/e-Tax Court administrative guidance). This is not yet a broad corpus of substantive Tax Court decisions.
- `cases/problem-solving-scenarios.jsonl`: 20 synthetic problem-solving scenario seeds spanning PPh 21/23/4(2)/26, PPN, donations/grants, inter-entity transfers, inventory write-offs, bad debts, transfer pricing, refunds, audits, objections, appeals/PK, Coretax and cross-border digital services. They are explicitly draft-only: no gold answers, not legally reviewed, not production eligible, and not yet run as a 300-question benchmark.
- The 20 scenarios require primary-source article mapping and reviewed calculations before they can be promoted into authoritative RAG context.
- Existing knowledge corpus preflight/ingestion on disposable PostgreSQL 18 covers 31 metadata documents for Supplier Alkes (1,825 chunks) and 25 for CADAS (1,772 chunks). Six Supplier Alkes-only documents are excluded from CADAS. These operational/general knowledge documents are not a substitute for ingesting the 22 tax-law/case source-registry entries.
- Current tax-law seed chunks remain limited to 9 provisional chunks from PP 20/2026 and PMK 114/2025. Canonical legal binaries archived and checksummed: 0. Article-level consolidated/amendment-complete tax-law chunks: 0.
- Do not claim full legal coverage, substantive case-law coverage, completed problem-solving knowledge, or production tax intelligence until source binaries, article-level chunks, legal review, and answer benchmarks are complete.
- Opt-in live Gemini smoke: `GEMINI_API_KEY=... python scripts/gemini_tax_live_smoke.py --confirm-live`. It performs three billable requests using synthetic-only evidence (grounded answer, insufficient evidence, and retrieved prompt injection). It has not been executed; `--confirm-live` is required to prevent accidental spend.

## Audit findings — authoritative text and benchmark readiness (2026-12-31)

### Consolidated law version warning

- The DJP publication page for its official *Susunan Dalam Satu Naskah* currently describes KUP, PPh, and PPN texts last amended by UU 11/2020. It is therefore stale for current-period legal retrieval after UU 7/2021, Perpu 2/2022, and UU 6/2023; do not label it a current consolidated law text.
- A DDTC-published 2024 *Susunan Dalam Satu Naskah* based on UU 6/2023 was discovered as a useful secondary cross-check. It is not an official primary legal source and cannot replace the original UU/Perpu texts or article-by-article amendment mapping.
- The official BPK record for UU 6/2023 confirms that the law was promulgated on 31 March 2023 and that it amends the tax statutes. The registry entry must retain the BPK metadata locator as an additional official locator; the canonical binary has not yet been acquired and checksummed.

### Newly discovered 2026 instruments

- PMK 8/2026: changes the rules for tax-related data and information provision under PMK 228/PMK.03/2017; official JDIH metadata reviewed, binary/chunks pending.
- PMK 55/2026: regulates tax consultants and other taxpayer representatives, repealing PMK 111/PMK.03/2014 and PMK 175/PMK.01/2022; official JDIH metadata reviewed, binary/chunks pending. Map its interaction with PMK 44/2026 before using it for representation advice.
- PER-12/PJ/2026: changes PER-11/PJ/2025 for PPh, PPN, PPnBM and stamp-duty reporting under Coretax; effective 1 October 2026. The official DJP text was reviewed; its complete attachment and checksum still need archival and article/rule extraction.
- Periodic KMK currency rates and interest rates (for example the current weekly rate/FX decisions) must be stored as date-effective time-series data with validity windows, not as timeless legal chunks. The tax answer service must retrieve the rate for the transaction/payment period.

### 300-question retrieval target benchmark

- `cases/retrieval-benchmark-300.jsonl` now contains 300 distinct Indonesian retrieval questions across 20 synthetic scenario families, with expected source IDs.
- This is a retrieval-target benchmark only. It has no gold legal answers, has not been legally reviewed, and is not an accuracy score or production acceptance.
- Audit found only 9 provisional tax-law chunks from two source IDs in the seed corpus. Of the 12 distinct source IDs required by the 300 questions, only one (`ID-TAX-PMK-114-2025`) currently has indexed chunks. Consequently **all 300 questions are marked `blocked_missing_primary_source_chunks`**; zero are ready for an honest retrieval recall test.
- The new test `test_300_question_retrieval_benchmark_integrity` checks question uniqueness, scenario coverage, expected-source existence and explicit blocked/ready status against indexed sources. It does not falsely treat the generated question list as a successful retrieval benchmark.
- The broader operational knowledge ingestion totals (31 Supplier Alkes documents/1,825+ chunks and 25 CADAS documents/1,772+ chunks in disposable CI) are separate from the tax-law corpus and must not be counted as legal source coverage.