#!/usr/bin/env python3
"""Structural acceptance audit for the Coretax operational and legal RAG corpus.

This audit deliberately separates repository integrity from substantive legal approval.
It never upgrades model-reviewed material to human-reviewed or production-eligible.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "knowledge" / "coretax"


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{number}: invalid JSON: {exc}") from exc
    return rows


def main() -> int:
    chunks = read_jsonl(BASE / "chunks/seed-coretax-faq.jsonl")
    manual_gold = read_jsonl(BASE / "benchmarks/gold-answers-reviewed-v0.1.jsonl")
    faq_gold = read_jsonl(BASE / "benchmarks/faq-gold-answers-reviewed-v0.1.jsonl")
    smoke = read_jsonl(BASE / "benchmarks/retrieval-citation-smoke-v0.1.jsonl")
    faq_smoke = read_jsonl(BASE / "benchmarks/faq-retrieval-citation-smoke-v0.1.jsonl")
    operational = read_jsonl(BASE / "benchmarks/operational-retrieval-110.jsonl")
    scenarios = read_jsonl(BASE / "cases/problem-solving-scenarios-v0.1.jsonl")
    source_catalog = json.loads((BASE / "source-catalog.json").read_text(encoding="utf-8"))
    legal_register = json.loads((BASE / "legal-corpus/source-register.json").read_text(encoding="utf-8"))

    errors: list[str] = []
    warnings: list[str] = []
    chunk_ids = [x.get("chunk_id") for x in chunks]
    source_ids = {x.get("source_id") for x in source_catalog.get("sources", [])}
    legal_ids = {x.get("source_id") for x in legal_register.get("sources", [])}
    chunk_by_id = {x.get("chunk_id"): x for x in chunks}

    if len(chunk_ids) != len(set(chunk_ids)):
        errors.append("duplicate chunk_id values")
    if any(not x.get("content", "").strip() for x in chunks):
        errors.append("one or more chunks have empty content")
    for chunk in chunks:
        if not chunk.get("source_id"):
            errors.append(f"{chunk.get('chunk_id')}: missing source_id")
        if not chunk.get("topic"):
            warnings.append(f"{chunk.get('chunk_id')}: missing topic")
    if not source_ids:
        errors.append("source catalog is empty")

    gold = manual_gold + faq_gold
    gold_ids = [x.get("question_id") for x in gold]
    if len(gold_ids) != len(set(gold_ids)):
        errors.append("duplicate gold question_id values")
    for item in gold:
        if item.get("chunk_id") not in chunk_by_id:
            errors.append(f"{item.get('question_id')}: missing cited chunk {item.get('chunk_id')}")
        if not item.get("source_id") or not (item.get("source_url") or item.get("url")):
            errors.append(f"{item.get('question_id')}: missing source citation")
        if item.get("human_tax_expert_review") != "approved":
            warnings.append(f"{item.get('question_id')}: human tax-expert review pending")

    for item in smoke + faq_smoke:
        if not set(item.get("expected_chunk_ids", [])).issubset(chunk_by_id):
            errors.append(f"{item.get('test_id')}: expected chunk does not exist")

    scenario_ids = [x.get("case_id") for x in scenarios]
    if len(scenario_ids) != len(set(scenario_ids)):
        errors.append("duplicate scenario case_id values")
    required = {"issue_spotting", "facts_needed", "applicable_law_ids", "effective_period",
                "analysis", "conclusion", "operational_steps", "citations", "abstention_or_escalation"}
    scenario_status = Counter(x.get("status", "missing") for x in scenarios)
    if any(not required.issubset(set(x.get("required_outputs", []))) for x in scenarios):
        errors.append("one or more scenarios omit required problem-solving outputs")
    if any(x.get("status") != "scenario_draft_not_gold" for x in scenarios):
        warnings.append("scenario status differs from the expected draft state")
    if any(x.get("legal_review") != "pending" for x in scenarios):
        warnings.append("scenario legal-review status requires reconciliation")

    legal_status = Counter(x.get("status", "missing") for x in legal_register.get("sources", []))
    archived_legal = sum(1 for x in legal_register.get("sources", [])
                         if x.get("status") == "archived" and x.get("archive_sha256"))
    if archived_legal == 0:
        warnings.append("no legal instrument has verified archived bytes and SHA-256")
    if not legal_register.get("open_inventory"):
        warnings.append("legal corpus open inventory is missing")

    report = {
        "audit_version": "0.1.0",
        "scope": "Coretax corpus structural/provenance audit; not legal or answer-quality certification",
        "chunks": len(chunks),
        "unique_chunk_ids": len(set(chunk_ids)),
        "source_catalog_records": len(source_ids),
        "manual_gold_answers": len(manual_gold),
        "faq_gold_answers": len(faq_gold),
        "gold_answers_total": len(gold),
        "gold_human_expert_approved": sum(1 for x in gold if x.get("human_tax_expert_review") == "approved"),
        "smoke_cases": len(smoke) + len(faq_smoke),
        "operational_retrieval_targets": len(operational),
        "problem_solving_scenarios": len(scenarios),
        "scenario_status_counts": dict(scenario_status),
        "legal_register_records": len(legal_register.get("sources", [])),
        "legal_status_counts": dict(legal_status),
        "verified_archived_legal_instruments": archived_legal,
        "errors": errors,
        "warnings": warnings,
        "verdict": "STRUCTURE_PASS_WITH_GAPS" if not errors else "FAIL",
        "non_claims": [
            "No claim of exhaustive official PDF/FAQ capture.",
            "No claim that lexical smoke is blind or production RAG accuracy.",
            "No claim of human tax-expert approval.",
            "No claim that draft scenarios are gold answers.",
            "No production ingestion or migration is performed by this audit.",
        ],
    }
    out = ROOT / "build" / "coretax-corpus-audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("non_claims",)}, ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
