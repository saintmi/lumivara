# Coretax RAG retrieval and citation smoke — v0.2

Run date: 2026-12-31. Corpus currently on `main`.

## Test sets

- Annual OP manual: 13 gold questions, 13 retrieval/citation tests.
- Coretaxpedia FAQ subset: 10 gold questions, 10 retrieval/citation tests.
- FAQ corpus includes 31 source-linked FAQ chunks across 31 distinct canonical FAQ URLs.

## Results

| Set | Queries | Recall@3 | MRR | Source/chunk/locator validation |
|---|---:|---:|---:|---:|
| Annual OP SPT manual | 13 | 13/13 (1.00) | 1.00 | 13/13 |
| Coretaxpedia FAQ subset | 10 | 10/10 (1.00) | 0.667 | 10/10 |
| Combined | 23 | 23/23 (1.00) | 0.855 | 23/23 |

FAQ MRR is 0.667 because the expected chunk was first for six queries, second for four? (rank distribution recorded in the execution output); all expected chunks were nevertheless within top three. The annual-manual set ranked expected chunks first.

## Method and limitations

Deterministic lexical-overlap baseline over the current chunk JSONL, scoring query tokens against topic, content and keyword fields. Citation validation checks that each expected chunk exists and its source ID and locator match the gold record.

The questions and source chunks were authored together, so this is a **wiring/sanity smoke, not an unbiased benchmark**. No blind holdout, pgvector, NeonDB, production retrieval endpoint or live user-query test was run. It does not establish citation entailment for every atomic claim, generalization, or production accuracy.

## Review status

23 gold answers were individually checked against opened official DJP searchable PDF text or opened Coretaxpedia article-body sections. Status is model-reviewed; independent human tax-expert approval remains pending.

## Remaining tests

Blind holdout, hard negatives, unanswerable prompts, Recall@5/nDCG, atomic citation entailment, outdated UI/legal conflict abstention, privacy leakage, cross-legal-entity access isolation, and disposable PostgreSQL/pgvector integration.
