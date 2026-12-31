# Coretax operational retrieval benchmark — seed v0.1

- Dataset: `operational-retrieval-110.jsonl`
- Questions: 110 unique prompts (deduplicated and rechecked)
- Language: Indonesian
- Purpose: retrieval-target coverage, not answer-accuracy measurement.
- Gold answers: none. Every record is explicitly `retrieval_target_only` and `gold_answer_status=not_created`.
- Expected source IDs are retrieval hints to be checked against the full source text; they are not proof that a final answer is correct.

## Coverage

Akses/aktivasi; pemulihan kontak; NIK/NPWP preparation; PIC and delegation; impersonation; permissions; profile changes; e-Faktur key-in/XML/PJAP; SPT PPh 21/26; SPT PPN; historical SPT access; bupot/TKU; TAM ledger; deposit/FIFO/PBK; services; source freshness and legal/UI boundary.

## Evaluation protocol before reporting scores

1. Freeze source snapshot and dataset version.
2. Create independently reviewed gold answer outlines with exact source URL, updated date, heading/page and quote/paraphrase support.
3. Add unanswerable/ambiguous questions and counterfactual questions that should trigger clarification or abstention.
4. Measure Recall@k, MRR and nDCG for retrieval; separately measure citation entailment, temporal correctness, answer completeness and abstention precision.
5. Test cross-entity access boundaries and ensure public guidance never leaks taxpayer-specific documents.
6. Report per-topic results and failure examples; never present question count as accuracy.

**Current verdict: dataset is a retrieval seed only; no score or gold-answer accuracy is claimed.**
