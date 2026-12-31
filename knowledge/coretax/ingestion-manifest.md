# Coretax RAG ingestion manifest

- corpus_id: `lumivara-coretax-user-operations`
- snapshot: `2026-12-31`
- language: `id`
- intended use: public operational guidance and user troubleshooting
- separate from: tax-law authoritative corpus and confidential taxpayer case records

## Files
- `CORETAX-USER-GUIDE.md`: curated process map and operational manual.
- `source-catalog.json`: official source URLs and source classes.
- `chunks/seed-coretax-faq.jsonl`: 22 initial retrieval chunks.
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
- 22 curated seed chunks created; these are not the exhaustive DJP Coretaxpedia corpus.
- 27 official source records catalogued (HTML pages, FAQ, PDF manuals and legal locator).
- Source URLs were checked on 2026-12-31; source PDF downloads, file sizes, SHA-256, OCR/page extraction and exact per-page chunking remain pending.
- Coretaxpedia lists many more individual FAQ topics (registration, impersonate, roles, bupot, faktur, SPT, payment, errors and special cases); these must be crawled page-by-page before claiming exhaustive coverage.
- No NeonDB migration or production ingestion was performed.

## Acceptance gates
- [ ] Download original PDFs and save exact file name, bytes, media type and SHA-256.
- [ ] Crawl every Coretaxpedia FAQ article and retain updated date + exact heading.
- [ ] Extract all manuals with page-level provenance and screenshots/visual checks where necessary.
- [ ] Expand source-grounded FAQ chunks; deduplicate near-identical guidance.
- [ ] Map each legal dependency to current tax-law corpus source IDs and effective dates.
- [ ] Create a redacted 100+ question Coretax operational benchmark across user types and modules.
- [ ] Test retrieval, citation entailment, outdated-UI abstention, error diagnosis and sensitive-data leakage.
- [ ] Run disposable CI database ingestion before any production request.
