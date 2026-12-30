#!/usr/bin/env python3
"""Unit tests for safe, entity-aware RAG ingestion."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from rag_ingest import (
    REPOSITORY_ROOT,
    chunk_text,
    classify_source,
    preflight_corpus,
    resolve_document_scope,
    resolve_source_path,
    stable_document_uuid,
)


class RAGIngestionTests(unittest.TestCase):
    def test_problem_solving_scenarios_are_synthetic_and_not_production_eligible(self):
        root = Path(__file__).resolve().parent.parent
        registry = json.loads(
            (root / "knowledge/tax/registry/source-registry.json").read_text(encoding="utf-8")
        )
        source_ids = {item["source_id"] for item in registry["sources"]}
        scenarios = [
            json.loads(line)
            for line in (root / "knowledge/tax/cases/problem-solving-scenarios.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertEqual(len(scenarios), 20)
        for scenario in scenarios:
            self.assertFalse(scenario["is_real_case"])
            self.assertFalse(scenario["production_eligible"])
            self.assertEqual(
                scenario["gold_answer_status"],
                "not_written_requires_primary_source_article_mapping",
            )
            self.assertTrue(set(scenario["target_source_ids"]).issubset(source_ids))

    def test_300_question_retrieval_benchmark_integrity(self):
        root = Path(__file__).resolve().parent.parent
        registry = json.loads(
            (root / "knowledge/tax/registry/source-registry.json").read_text(encoding="utf-8")
        )
        source_ids = {item["source_id"] for item in registry["sources"]}
        indexed_chunks = [
            json.loads(line)
            for line in (root / "knowledge/tax/chunks/seed-official-chunks.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        indexed_source_ids = {item["source_id"] for item in indexed_chunks}
        benchmark = [
            json.loads(line)
            for line in (root / "knowledge/tax/cases/retrieval-benchmark-300.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertEqual(len(benchmark), 300)
        self.assertEqual(len({item["benchmark_id"] for item in benchmark}), 300)
        self.assertEqual(len({item["scenario_id"] for item in benchmark}), 20)
        for item in benchmark:
            self.assertTrue(item["question"].strip())
            self.assertTrue(item["expected_source_ids"])
            self.assertTrue(set(item["expected_source_ids"]).issubset(source_ids))
            missing = set(item["expected_source_ids"]) - indexed_source_ids
            self.assertEqual(set(item["missing_expected_source_ids"]), missing)
            self.assertEqual(
                item["retrieval_status"],
                "blocked_missing_primary_source_chunks" if missing else "ready_for_retrieval_test",
            )
            self.assertEqual(item["benchmark_type"], "retrieval_target_only")
            self.assertEqual(item["answer_gold_status"], "not_created")
            self.assertFalse(item["production_eligible"])

    def test_official_tax_registry_and_case_index_integrity(self):
        root = Path(__file__).resolve().parent.parent
        registry = json.loads(
            (root / "knowledge/tax/registry/source-registry.json").read_text(encoding="utf-8")
        )
        source_ids = {item["source_id"] for item in registry["sources"]}
        self.assertGreaterEqual(len(source_ids), 22)
        cases = [
            json.loads(line)
            for line in (root / "knowledge/tax/cases/case-index.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(cases), 5)
        for case in cases:
            self.assertIn(case["source_id"], source_ids)
            self.assertTrue(case["source_url"].startswith("https://"))
            self.assertTrue(case["review_status"])

    def test_repository_relative_source_resolves_from_repo_root(self):
        meta = REPOSITORY_ROOT / "knowledge/tax/doc-019_collections_tax.meta.json"
        source = resolve_source_path(meta, "docs/P3-05_COLLECTIONS_TAX.md")
        expected = (REPOSITORY_ROOT / "docs/P3-05_COLLECTIONS_TAX.md").resolve()
        self.assertEqual(source, expected)
        self.assertTrue(source.read_text(encoding="utf-8").strip())

    def test_source_path_traversal_is_rejected(self):
        meta = REPOSITORY_ROOT / "knowledge/tax/example.meta.json"
        with self.assertRaises(ValueError):
            resolve_source_path(meta, "../../outside.txt")

    def test_missing_source_is_not_silently_ingested(self):
        meta = REPOSITORY_ROOT / "knowledge/tax/example.meta.json"
        with self.assertRaises(FileNotFoundError):
            resolve_source_path(meta, "docs/__missing_rag_source__.md")

    def test_common_document_is_explicitly_scoped_per_division(self):
        metadata = {"document_id": "common-test", "applicable_entity": "Common"}
        self.assertEqual(resolve_document_scope(metadata, "supplier_alkes"), "supplier_alkes")
        self.assertEqual(resolve_document_scope(metadata, "cadas"), "cadas")

    def test_entity_specific_document_cannot_be_ingested_into_other_division(self):
        metadata = {"document_id": "alkes-test", "applicable_entity": "Supplier Alkes"}
        with self.assertRaises(ValueError):
            resolve_document_scope(metadata, "cadas")
        self.assertEqual(resolve_document_scope(metadata, "supplier_alkes"), "supplier_alkes")

    def test_missing_entity_scope_fails_closed(self):
        with self.assertRaises(ValueError):
            resolve_document_scope({"document_id": "unknown"}, "supplier_alkes")

    def test_division_must_be_explicit(self):
        with self.assertRaises(ValueError):
            resolve_document_scope({"applicable_entity": "Common"}, None)

    def test_repository_corpus_preflight_is_complete_for_both_divisions(self):
        for division in ("supplier_alkes", "cadas"):
            result = preflight_corpus(division)
            self.assertEqual(result["errors"], [], msg=str(result["errors"]))
            self.assertGreater(result["eligible_documents"], 0)
            self.assertGreater(result["chunks"], result["eligible_documents"])
            self.assertLess(result["chunks"], result["source_bytes"] // 100)
            self.assertTrue(all(len(item["source_sha256"]) == 64 for item in result["manifest"]))
            print(
                f"RAG preflight {division}: "
                f"{result['eligible_documents']}/{result['metadata_documents']} documents, "
                f"{result['chunks']} chunks, {result['source_bytes']} source bytes"
            )

    def test_chunker_bounds_long_preamble_and_chunk_sizes(self):
        source = (
            "# Long document title\n\n"
            + ("Long preamble text that should be chunked. " * 200)
            + "\n\n## Section\n\n"
            + ("Article content remains readable. " * 40)
        )
        chunks = chunk_text(source, max_chunk_size=220)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 220 for chunk in chunks))
        self.assertTrue(all("# Long document title" in chunk for chunk in chunks))

    def test_chunker_retains_article_heading_in_each_chunk(self):
        source = (
            "# Regulation\n\nPasal 1\n\n"
            + ("Ketentuan ayat satu berlaku untuk wajib pajak. " * 8)
            + "\n\nPasal 2\n\nAyat (1) ketentuan berikutnya."
        )
        chunks = chunk_text(source, max_chunk_size=220)
        self.assertGreaterEqual(len(chunks), 2)
        self.assertTrue(all("# Regulation" in chunk for chunk in chunks))
        self.assertTrue(any("Pasal 1" in chunk for chunk in chunks))
        self.assertTrue(any("Pasal 2" in chunk for chunk in chunks))

    def test_metadata_ids_are_stable_and_division_scoped(self):
        first = stable_document_uuid("doc-019", "supplier_alkes")
        self.assertEqual(first, stable_document_uuid("doc-019", "supplier_alkes"))
        self.assertNotEqual(first, stable_document_uuid("doc-019", "cadas"))

    def test_source_classification_matches_database_constraint(self):
        self.assertEqual(classify_source({"document_type": "Tax regulation"}), "regulasi")
        self.assertEqual(
            classify_source({"document_type": "Technical specification"}),
            "dokumen_operasional",
        )

    def test_chunker_preserves_paragraph_content(self):
        source = "Pasal 1\n\nAyat (1) berlaku.\n\nPasal 2\n\nAyat (2) berlaku."
        chunks = chunk_text(source, max_chunk_size=200)
        self.assertGreaterEqual(len(chunks), 1)
        combined = "\n".join(chunks)
        self.assertIn("Pasal 1", combined)
        self.assertIn("Ayat (1) berlaku.", combined)
        self.assertIn("Pasal 2", combined)
        self.assertIn("Ayat (2) berlaku.", combined)


if __name__ == "__main__":
    unittest.main(verbosity=2)
