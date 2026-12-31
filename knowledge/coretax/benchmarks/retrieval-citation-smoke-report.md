# Coretax RAG retrieval and citation smoke — v0.1

Run date: 2026-12-31  
Corpus snapshot: current `main` at test execution  
Gold set: `gold-answers-reviewed-v0.1.jsonl` (13 records)  
Smoke set: `retrieval-citation-smoke-v0.1.jsonl` (13 records)

## Test method

A deterministic lexical-overlap baseline was run in-session over the 55 current chunks. Tokens were matched against chunk topic, content and keyword aliases. Expected chunk IDs were taken from the smoke set. Citation validation required exact match of `chunk_id`, `source_id` and `page_reference` against the chunk file.

## Results

- Recall@3: **13/13 (1.00)**.
- MRR: **1.00** (all expected chunks ranked first).
- Citation provenance/page check: **13/13 valid** after correcting the dynamic-attachment page reference.
- Expected source IDs exist: **13/13**.
- Gold answer IDs unique: **13/13**.

## Critical interpretation

This is a smoke test, **not** a production retrieval evaluation. The 13 questions were written alongside the manual-specific chunks and matching aliases were added; the result is therefore an overfit sanity check for chunk presence and citation wiring. It does not establish generalization, vector-search performance, user-query accuracy, citation entailment across the complete answer, or performance in Neon/Postgres. No production database was queried or modified.

## Review status

Gold answers were individually checked against the searchable text of the official DJP PDF and its printed page references. They are marked `reviewed_by_model_against_official_web_pdf_text`; independent human tax-expert approval remains pending. This is not a claim of external human review.

## Required next tests

1. Blind holdout questions not used to create chunk keywords.
2. Recall@5, MRR and nDCG on separate user-intent set with hard negatives and unanswerable prompts.
3. Citation entailment review per atomic claim, not only source/page pointer existence.
4. Version-conflict tests between current Coretaxpedia pages, older manuals and current regulations.
5. Cross-legal-entity authorization tests and sensitive-data leakage tests.
6. PostgreSQL/pgvector disposable integration test and CI execution before any production ingestion.
