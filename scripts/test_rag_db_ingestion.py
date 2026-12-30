#!/usr/bin/env python3
"""Disposable-PostgreSQL integration test for complete RAG ingestion and retrieval."""

from __future__ import annotations

import os

import psycopg
from psycopg.rows import dict_row
from rag_ingest import ingest_documents, preflight_corpus, search_documents


def run_if_configured() -> None:
    dsn = os.environ.get("LUMIVARA_TEST_DATABASE_URL")
    if not dsn:
        print("RAG disposable database ingestion: SKIP (no test database URL)")
        return

    expected = {"supplier_alkes": 31, "cadas": 25}
    for division, expected_documents in expected.items():
        role = (
            "lumivara_supplier_alkes_runtime"
            if division == "supplier_alkes"
            else "lumivara_cadas_runtime"
        )
        preflight = preflight_corpus(division)
        first = ingest_documents(dsn, role, division)
        assert first["errors"] == [], first["errors"]
        assert first["ingested"] == expected_documents, first
        assert first["skipped"] == (0 if division == "supplier_alkes" else 6), first
        chunk_count = sum(
            item.get("chunks", 0) for item in first["documents"] if item.get("status") == "ingested"
        )
        assert 0 < chunk_count < preflight["source_bytes"] // 100, (
            division,
            chunk_count,
            preflight["source_bytes"],
        )
        assert chunk_count == preflight["chunks"], (division, chunk_count, preflight["chunks"])

        second = ingest_documents(dsn, role, division)
        assert second["errors"] == [], second["errors"]
        assert second["ingested"] == 0, second
        assert second["skipped"] == 31, second

        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=10) as conn:
            conn.execute(f"SET ROLE {role}")
            document_count = conn.execute(
                """
                SELECT count(*) AS count
                FROM knowledge.documents d
                JOIN core.divisions v ON v.id = d.division_id
                WHERE v.code = %s AND d.status = %s
                """,
                (division, "active"),
            ).fetchone()["count"]
            stored_chunks = conn.execute(
                """
                SELECT count(*) AS count
                FROM knowledge.document_chunks c
                JOIN knowledge.documents d ON d.id = c.document_id
                JOIN core.divisions v ON v.id = d.division_id
                WHERE v.code = %s AND d.current_version_no = c.version_no
                """,
                (division,),
            ).fetchone()["count"]
        assert document_count == expected_documents, (division, document_count)
        assert stored_chunks == chunk_count, (division, stored_chunks, chunk_count)

        results = search_documents(dsn, role, division, "tax", limit=5)
        assert results, f"RAG full-text search returned no results for {division}"
        assert all(item["document_id"] and item["title"] for item in results)
        print(
            f"RAG DB ingest {division}: {document_count} documents, "
            f"{stored_chunks} chunks, idempotent rerun PASS, search PASS"
        )


if __name__ == "__main__":
    run_if_configured()
