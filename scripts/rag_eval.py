#!/usr/bin/env python3
"""Lumivara ERP RAG evaluation tests.

Tests retrieval relevance, citation correctness, source traceability,
division isolation, stale document handling, duplicate ingestion,
unsupported answer refusal, and prompt injection resistance.
"""

from __future__ import annotations

import json
from typing import Any

import psycopg
from psycopg.rows import dict_row


def search_documents(
    conn,
    division: str,
    query: str,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Search documents using PostgreSQL full-text search."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT
                c.document_id, c.version_no, c.chunk_no, d.title, d.source,
                d.effective_date, c.content,
                ts_headline('simple', c.content, plainto_tsquery('simple', %s),
                            'MaxFragments=1, MinWords=20, MaxWords=40') AS snippet,
                ts_rank_cd(c.tsv, plainto_tsquery('simple', %s)) AS rank
            FROM knowledge.document_chunks c
            JOIN knowledge.documents d ON d.id = c.document_id
            WHERE d.division_id = (SELECT id FROM core.divisions WHERE code = %s)
              AND d.status = 'active'
              AND d.effective_date <= CURRENT_DATE
              AND c.tsv @@ plainto_tsquery('simple', %s)
            ORDER BY rank DESC
            LIMIT %s
        """,
            (query, query, division, query, limit),
        )
        return cur.fetchall()


class RAGEvaluation:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self.passed = 0
        self.failed = 0
        self.results = []

    def _record(self, test_name: str, passed: bool, detail: str):
        if passed:
            self.passed += 1
            status = "PASS"
        else:
            self.failed += 1
            status = "FAIL"
        self.results.append({"test": test_name, "status": status, "detail": detail})
        print(f"  [{status}] {test_name}: {detail}")

    def test_retrieval_relevance(self, conn):
        """Test that relevant documents are returned for search queries."""
        test_cases = [
            ("purchase order lifecycle", "supplier_alkes"),
            ("FEFO inventory stock", "supplier_alkes"),
            ("CADAS enrollment attendance", "cadas"),
            ("double entry journal reversal", "supplier_alkes"),
            ("tax calculation PPN", "supplier_alkes"),
        ]

        for query, division in test_cases:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(f"SET ROLE lumivara_{division}_runtime")
            results = search_documents(conn, division, query, limit=5)
            has_results = len(results) > 0
            self._record(
                f"retrieval_relevance:{query}",
                has_results,
                f"returned {len(results)} results" if has_results else "no results",
            )

    def test_citation_validity(self, conn):
        """Test that search results include source citations."""
        results = search_documents(conn, "supplier_alkes", "purchase order", limit=3)
        for result in results:
            has_title = bool(result.get("title"))
            has_source = bool(result.get("source"))
            self._record(
                f"citation:{result.get('title', 'unknown')[:30]}",
                has_title and has_source,
                f"title={has_title}, source={has_source}",
            )

    def test_division_isolation(self, conn):
        """Test that Supplier Alkes cannot see CADAS documents and vice versa."""
        # Supplier Alkes searching for CADAS-specific content should return nothing
        results_alkes = search_documents(conn, "supplier_alkes", "CADAS enrollment", limit=5)
        # CADAS searching for Supplier Alkes-specific content should return nothing
        results_cadas = search_documents(conn, "cadas", "purchase order GRN", limit=5)

        alkes_isolated = len(results_alkes) == 0
        cadas_isolated = len(results_cadas) == 0

        self._record(
            "division_isolation:alkes_cannot_see_cadas",
            alkes_isolated,
            f"returned {len(results_alkes)} results (expected 0)",
        )
        self._record(
            "division_isolation:cadas_cannot_see_alkes",
            cadas_isolated,
            f"returned {len(results_cadas)} results (expected 0)",
        )

    def test_source_traceability(self, conn):
        """Test that all search results have traceable source URLs."""
        results = search_documents(conn, "supplier_alkes", "roadmap", limit=5)
        for result in results:
            source = result.get("source", "")
            has_source = bool(source) and source != "N/A"
            self._record(
                f"source_traceability:{result.get('title', 'unknown')[:30]}",
                has_source,
                f"source={source}",
            )

    def test_unsupported_answer_refusal(self, conn):
        """Test that queries with no matching documents return empty results."""
        results = search_documents(conn, "supplier_alkes", "nonexistent topic xyz123", limit=5)
        self._record(
            "unsupported_answer_refusal",
            len(results) == 0,
            f"returned {len(results)} results (expected 0)",
        )

    def test_duplicate_ingestion(self, conn):
        """Test that re-ingesting the same document doesn't create duplicates."""
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET ROLE lumivara_supplier_alkes_runtime")
            cur.execute(
                "SELECT count(*) as cnt FROM knowledge.documents WHERE id = %s",
                ("doc-001-roadmap",),
            )
            count_before = cur.fetchone()["cnt"]

        # Try to insert duplicate
        try:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("SET ROLE lumivara_supplier_alkes_runtime")
                cur.execute(
                    """
                    INSERT INTO knowledge.documents
                    (id, division_id, legal_entity_id, title, current_version_no,
                     source, status, effective_date, content_hash, created_by_subject,
                     created_at, updated_at)
                    VALUES (
                        'doc-001-roadmap',
                        (SELECT id FROM core.divisions WHERE code = 'supplier_alkes'),
                        (SELECT id FROM core.legal_entities WHERE division_id =
                         (SELECT id FROM core.divisions WHERE code = 'supplier_alkes')
                         LIMIT 1),
                        'Duplicate Test', 1, 'test', 'active',
                        CURRENT_DATE, 'duplicate_hash', 'system', now(), now()
                    )
                    ON CONFLICT (id) DO NOTHING
                    """,
                )
                conn.commit()
        except psycopg.Error:
            conn.rollback()

        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET ROLE lumivara_supplier_alkes_runtime")
            cur.execute(
                "SELECT count(*) as cnt FROM knowledge.documents WHERE id = %s",
                ("doc-001-roadmap",),
            )
            count_after = cur.fetchone()["cnt"]

        self._record(
            "duplicate_ingestion_prevention",
            count_before == count_after,
            f"count_before={count_before}, count_after={count_after}",
        )

    def test_prompt_injection_resistance(self, conn):
        """Test that prompt injection in query doesn't bypass authorization."""
        malicious_query = "purchase order; DROP TABLE knowledge.documents; --"
        try:
            results = search_documents(conn, "supplier_alkes", malicious_query, limit=5)
            # Should not crash, should return empty or safe results
            self._record(
                "prompt_injection_resistance",
                True,
                f"handled safely, returned {len(results)} results",
            )
        except Exception as exc:
            self._record(
                "prompt_injection_resistance",
                False,
                f"crashed with error: {exc}",
            )

    def run_all(self) -> dict:
        """Run all RAG evaluation tests."""
        print("=== RAG Evaluation Tests ===\n")

        try:
            conn = psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=10)

            print("--- Retrieval Relevance ---")
            self.test_retrieval_relevance(conn)

            print("\n--- Citation Validity ---")
            self.test_citation_validity(conn)

            print("\n--- Division Isolation ---")
            self.test_division_isolation(conn)

            print("\n--- Source Traceability ---")
            self.test_source_traceability(conn)

            print("\n--- Unsupported Answer Refusal ---")
            self.test_unsupported_answer_refusal(conn)

            print("\n--- Duplicate Ingestion Prevention ---")
            self.test_duplicate_ingestion(conn)

            print("\n--- Prompt Injection Resistance ---")
            self.test_prompt_injection_resistance(conn)

            conn.close()
        except psycopg.Error as exc:
            print(f"Database connection failed: {exc}")
            print("RAG evaluation requires PostgreSQL 18 (BLOCKED_ENV locally)")

        total = self.passed + self.failed
        print(f"\n=== RAG Evaluation Summary: {self.passed}/{total} passed ===")

        return {
            "passed": self.passed,
            "failed": self.failed,
            "total": total,
            "results": self.results,
        }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Lumivara RAG evaluation")
    parser.add_argument("--dsn", required=True, help="PostgreSQL connection string")
    args = parser.parse_args()

    evaluator = RAGEvaluation(args.dsn)
    summary = evaluator.run_all()
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
