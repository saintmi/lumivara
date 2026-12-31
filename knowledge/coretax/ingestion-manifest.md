# Coretax RAG ingestion manifest

- corpus_id: `lumivara-coretax-user-operations`
- snapshot: `2026-12-31`
- language: `id`
- intended use: public operational guidance and user troubleshooting
- separate from: tax-law authoritative corpus and confidential taxpayer case records

## Files
- `CORETAX-USER-GUIDE.md`: curated process map and operational manual.
- `source-catalog.json`: official source URLs and source classes.
- `chunks/seed-coretax-faq.jsonl`: 86 retrieval chunks (42 initial + 13 annual OP manual + 31 Coretaxpedia FAQ chunks).
- `ingestion-manifest.md`: ingestion rules and readiness.

## Metadata contract
Every chunk should carry:
`corpus_id`, `source_id`, `source_class`, `title`, `topic`, `url`, `publisher`, `published_or_updated_at`, `retrieved_at`, `language`, `taxpayer_type`, `module`, `tax_period_from`, `tax_period_to`, `ui_version`, `legal_basis_ids`, `chunk_id`, `content_hash`, `review_status`, `confidentiality`.

For FAQ/manual-derived chunks, preserve the original official page/PDF and exact section heading/page. Curated synthesis chunks must point to all source records supporting each statement. Do not represent a synthesis as verbatim DJP text.

## Retrieval design
1. Search Coretax operational corpus first for how-to, UI, role, status and error questions.
2. Search tax-law corpus separately for legal conditions, rates, deadlines, eligibility and consequences.
3. Join results by explicit source IDs and effective period; show both citations where both types are relevant.
4. Apply division/legal-entity access filters as currently required by the shared knowledge system. Public DJP guides may be globally readable, but taxpayer case records must never be mixed into this corpus.
5. Rank exact error code and menu/field names strongly; use Indonesian synonyms and spelling variants.
6. Return a step-by-step answer, prerequisite checklist, expected status, recovery path, version caveat and citations.
7. Abstain if official guidance is missing or conflicting; ask for minimum non-sensitive context.

## Safety and data policy
- Never ingest production taxpayer data, credentials, OTPs, passphrases, tokens, bank details, full NPWP/NIK, or confidential correspondence.
- Use redacted synthetic examples only.
- The simulator is an educational environment with non-real taxpayer data.
- Do not perform tax submission, payment, PBK, role changes or profile changes.
- UI instructions are not legal authority. Link to current regulations for legal claims.

## Current acquisition status
- 86 chunks now include 13 page-grounded annual OP SPT manual chunks and 31 source-linked Coretaxpedia FAQ chunks representing 31 distinct URLs. The overall portal index still has additional uncatalogued FAQ topics.
- 70 source records catalogued after adding the 21-manual index inventory and curated synthesis record (HTML pages, FAQ, PDF manuals and legal locator).
- Source URLs were checked on 2026-12-31; source PDF downloads, file sizes, SHA-256, OCR/page extraction and exact per-page chunking remain pending.
- Coretaxpedia lists many more individual FAQ topics (registration, impersonate, roles, bupot, faktur, SPT, payment, errors and special cases); these must be crawled page-by-page before claiming exhaustive coverage.
- No NeonDB migration or production ingestion was performed.

## Acceptance gates
- [ ] Download original PDFs and save exact file name, bytes, media type and SHA-256.
- [ ] Crawl every Coretaxpedia FAQ article and retain updated date + exact heading.
- [ ] Extract all manuals with page-level provenance and screenshots/visual checks where necessary.
- [ ] Expand source-grounded FAQ chunks; deduplicate near-identical guidance.
- [ ] Map each legal dependency to current tax-law corpus source IDs and effective dates.
- [ ] Create a redacted 110-question Coretax operational retrieval-target dataset across user types and modules.
- [ ] Test retrieval, citation entailment, outdated-UI abstention, error diagnosis and sensitive-data leakage.
- [ ] Run disposable CI database ingestion before any production request.


## Expanded source and evaluation status — 2026-12-31

- Official locator count: 55. This includes 24 additional individual FAQ locators discovered from the DJP Coretaxpedia index/search.
- Individual FAQ excerpts reviewed: activation/contact recovery, first access, non-DJP Online access, preparation, PIC, delegation, impersonation, permissions 96/99/225, profile changes, e-Faktur, XML, SPT PPN, SPT PPh 21/26, SPT history, bupot import, ledger and deposit.
- New source-linked chunks: 20; prior seed chunks retained. Full-page capture remains pending for every search-excerpt source.
- Operational retrieval benchmark seed: 110 retrieval-target questions. They are not gold answers, do not assert answer correctness, and must be reviewed against full source pages and taxpayer segments.
- The annual OP manual is now rendered as a searchable 105-page official DJP PDF through its education-page attachment; 13 page-grounded chunks and a normalized page map were committed. The original binary still cannot be downloaded here, so no file size or SHA-256 is claimed. Other 20 index manuals remain URL-only or have limited prior web text metadata.
- The official manual index enumerates 21 manuals: 10 registration, 5 SPT/payment, 3 services and 3 taxpayer-segment manuals. All must be individually accounted for; the 21 count refers to index entries, not files successfully archived.

## Required next execution gates
- Complete full-page HTML capture for all discovered FAQ links; add exact full text, update date and retrieval timestamp, and mark pages inaccessible if capture fails.
- Acquire all 21 official manual PDFs in a permitted download environment; record SHA-256 and page count only after byte verification.
- Extract page-level text and inspect screenshots for scanned diagrams, forms and table-heavy pages.
- Review all 110 benchmark questions and add gold answer/rubric only after full-page source review; include negative cases and ambiguous/underspecified prompts.
- Execute ingestion preflight and RAG tests against disposable PostgreSQL only; no production ingestion or migration is authorized.


## Wave 2: extraction, gold answers and smoke tests (2026-12-31)

- Annual OP SPT manual: official web PDF text available, 105 pages; 13 normalized page-grounded chunks, printed page references retained.
- Gold answers: 13 question-answer records reviewed against the official PDF text; `reviewed_by_model_against_official_web_pdf_text`; independent human tax-expert review remains pending.
- Retrieval/citation smoke: lexical baseline Recall@3 13/13 and MRR 1.00; citation source/page pointer validation 13/13.
- Important limitation: smoke queries were written alongside the chunks and aliases, so this is a wiring/sanity test, not a blind or production RAG evaluation. No pgvector/Neon query was run.
- FAQ capture: 32 individual FAQ locator records catalogued. 22 URLs opened; article bodies were not exposed by the browser extraction (shell/navigation only). Full article capture is blocked and explicitly not complete. See `faq-capture-audit.md`.
- Original PDFs: 0 binaries archived; 0 SHA-256 hashes verified. Direct download attempts failed. See `manual-extraction-register.md`.
- No production NeonDB ingestion or migration was performed.


## Wave 3: FAQ article extraction and expanded smoke set

- 31 distinct Coretaxpedia FAQ URLs opened at article-content offsets; 31 source-linked FAQ topic chunks normalized. Source catalog retains 32 FAQ locator records because one deposit-code URL is duplicated under an updated/historical source ID.
- FAQ gold answers: 10; manual gold answers: 13. Total: 23 model-reviewed answer records; human tax-expert review remains pending.
- Combined smoke: 23/23 Recall@3; MRR 0.855; citation locator checks 23/23. Annual manual MRR 1.00; FAQ MRR 0.667. Queries/chunks were authored together, so this remains a wiring smoke, not an unbiased benchmark.
- FAQ index: `faq-article-normalization-index.md`.
- Full Coretaxpedia portal enumeration remains incomplete: more topics are listed on the index than the 31 URLs currently captured.
- Original PDF binaries remain 0 archived / 0 SHA-256 verified; annual OP searchable PDF text is accessible through DJP web rendering only.
