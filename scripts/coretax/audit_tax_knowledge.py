#!/usr/bin/env python3
"""Cross-check the legal-tax and Coretax RAG workstreams without overstating readiness."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{n}: {exc}") from exc
    return rows


def main() -> int:
    tax = ROOT / "knowledge/tax"
    core = ROOT / "knowledge/coretax"
    registry = json.loads((tax / "registry/source-registry.json").read_text(encoding="utf-8"))
    legal_chunks = jsonl(tax / "chunks/seed-official-chunks.jsonl")
    tax_scenarios = jsonl(tax / "cases/problem-solving-scenarios.jsonl")
    tax_benchmark = jsonl(tax / "cases/retrieval-benchmark-300.jsonl")
    operational_chunks = jsonl(core / "chunks/seed-coretax-faq.jsonl")
    core_scenarios = jsonl(core / "cases/problem-solving-scenarios-v0.1.jsonl")
    core_gold = jsonl(core / "benchmarks/gold-answers-reviewed-v0.1.jsonl") + jsonl(
        core / "benchmarks/faq-gold-answers-reviewed-v0.1.jsonl"
    )
    smoke = jsonl(core / "benchmarks/retrieval-citation-smoke-v0.1.jsonl") + jsonl(
        core / "benchmarks/faq-retrieval-citation-smoke-v0.1.jsonl"
    )

    source_ids = {x.get("source_id") for x in registry.get("sources", [])}
    legal_chunk_ids = {x.get("chunk_id") for x in legal_chunks}
    legal_source_ids = {x.get("source_id") for x in legal_chunks}
    core_chunk_ids = {x.get("chunk_id") for x in operational_chunks}
    errors: list[str] = []
    warnings: list[str] = []

    if len(legal_chunk_ids) != len(legal_chunks) or None in legal_chunk_ids:\n        errors.append("duplicate or missing legal chunk_id")\n    if len(source_ids) != len(registry.get("sources", [])):
        errors.append("duplicate or missing legal registry source_id")
    if len(legal_source_ids) != len(legal_chunks):
        errors.append("duplicate or missing legal chunk source_id")
    if any(x.get("source_id") not in source_ids for x in legal_chunks):
        errors.append("legal chunk references source absent from legal registry")
    if any(not x.get("text", "").strip() for x in legal_chunks):
        errors.append("empty legal chunk text")
    if len(core_chunk_ids) != len(operational_chunks):
        errors.append("duplicate or missing operational chunk_id")
    if any(not x.get("content", "").strip() for x in operational_chunks):
        errors.append("empty operational chunk content")
    if any(not set(x.get("expected_chunk_ids", [])).issubset(core_chunk_ids) for x in smoke):
        errors.append("Coretax smoke case references missing chunk")
    if any(x.get("source_id") not in source_ids for x in legal_chunks):
        errors.append("unresolved legal source reference")

    missing_benchmark_sources = Counter()
    for item in tax_benchmark:
        expected = set(item.get("expected_source_ids", []))
        missing = expected - legal_source_ids
        for source_id in missing:
            missing_benchmark_sources[source_id] += 1
    if any(x.get("status") != "scenario_draft_not_gold" for x in core_scenarios):
        warnings.append("Coretax scenario status needs reconciliation")
    if any(x.get("legal_review_status") != "draft_not_reviewed" for x in tax_scenarios):
        warnings.append("tax scenario legal-review status needs reconciliation")
    if any(x.get("human_tax_expert_review") == "approved" for x in core_gold) is False:
        warnings.append("no gold answer has independent human tax-expert approval")

    report = {
        "audit_version": "1.0.0",
        "scope": "repository structure, source mapping and benchmark readiness; not legal correctness certification",
        "legal_registry_sources": len(source_ids),
        "legal_chunks": len(legal_chunks),
        "legal_sources_with_chunks": len(legal_source_ids),
        "legal_sources_without_chunks": len(source_ids - legal_source_ids),
        "tax_scenario_seeds": len(tax_scenarios),
        "tax_retrieval_targets": len(tax_benchmark),
        "tax_retrieval_targets_with_all_expected_sources_indexed": sum(
            1 for x in tax_benchmark if set(x.get("expected_source_ids", [])).issubset(legal_source_ids)
        ),
        "tax_missing_expected_source_frequency": dict(missing_benchmark_sources),
        "coretax_operational_chunks": len(operational_chunks),
        "coretax_scenarios": len(core_scenarios),
        "coretax_gold_answers": len(core_gold),
        "coretax_smoke_cases": len(smoke),
        "human_expert_approved_gold_answers": sum(
            1 for x in core_gold if x.get("human_tax_expert_review") == "approved"
        ),
        "errors": errors,
        "warnings": warnings,
        "verdict": "STRUCTURE_PASS_WITH_SUBSTANTIVE_GAPS" if not errors else "FAIL",
        "release_blockers": [
            "official source binary acquisition and SHA-256 verification",
            "complete article/paragraph/letter/annex extraction and legal-version graph",
            "legally reviewed worked answers and blind 300-question benchmark",
            "citation entailment, abstention and temporal correctness evaluation",
            "production ingestion remains unauthorized until explicit Owner approval",
        ],
    }
    out = ROOT / "build/tax-knowledge-coverage-audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "release_blockers"}, ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
