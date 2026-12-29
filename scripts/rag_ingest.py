#!/usr/bin/env python3
"""Lumivara ERP RAG ingestion script.

Indexes knowledge base documents into PostgreSQL full-text search with
division-scoped access control. Provides idempotent ingestion, metadata
tracking, and retrieval with source citation.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

KNOWLEDGE_ROOT = Path(__file__).resolve().parent.parent / "knowledge"
METADATA_PATTERN = "*.meta.json"


def compute_content_hash(text: str) -> str:
    """Compute SHA-256 hash of document content."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_metadata(meta_path: Path) -> dict[str, Any]:
    """Load document metadata from JSON file."""
    with open(meta_path, encoding="utf-8") as f:
        return json.load(f)


def discover_documents(root: Path = KNOWLEDGE_ROOT) -> list[tuple[Path, dict[str, Any]]]:
    """Discover all document metadata files and return (path, metadata) pairs."""
    documents = []
    for meta_path in root.rglob(METADATA_PATTERN):
        try:
            metadata = load_metadata(meta_path)
            documents.append((meta_path, metadata))
        except (json.JSONDecodeError, OSError) as exc:
            print(f"WARNING: Failed to load {meta_path}: {exc}", file=sys.stderr)
    return documents


def chunk_text(text: str, max_chunk_size: int = 1000) -> list[str]:
    """Split text into chunks preserving paragraph boundaries."""
    paragraphs = re.split(r"\n\s*\n", text.strip())
    chunks = []
    current_chunk = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if len(current_chunk) + len(para) + 2 <= max_chunk_size:
            current_chunk = (current_chunk + "\n\n" + para) if current_chunk else para
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = para

    if current_chunk:
        chunks.append(current_chunk)

    return chunks if chunks else [text]


def ingest_documents(dsn: str, role: str, division: str | None = None) -> dict[str, Any]:
    """Ingest all discovered documents into PostgreSQL full-text search.

    Args:
        dsn: PostgreSQL connection string.
        role: Database role to assume (lumivara_supplier_alkes_runtime or
              lumivara_cadas_runtime).
        division: Division code for scoping (supplier_alkes or cadas).

    Returns:
        Ingestion summary with counts and errors.
    """
    documents = discover_documents()
    results: dict[str, Any] = {
        "total_documents": len(documents),
        "ingested": 0,
        "skipped": 0,
        "errors": [],
        "documents": [],
    }

    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=10) as conn:
            conn.execute(f"SET ROLE {role}")

            for meta_path, metadata in documents:
                doc_id = metadata["document_id"]
                title = metadata["title"]
                content_hash = metadata.get("document_checksum", "computed")

                # Check if document already exists with same hash (idempotency)
                existing = conn.execute(
                    """
                    SELECT document_checksum FROM knowledge.documents
                    WHERE id = %s
                    """,
                    (doc_id,),
                ).fetchone()

                if existing and existing["document_checksum"] == content_hash:
                    results["skipped"] += 1
                    results["documents"].append(
                        {
                            "document_id": doc_id,
                            "title": title,
                            "status": "skipped (unchanged)",
                        }
                    )
                    continue

                # Build document content from metadata + source file
                source_path = Path(meta_path.parent / Path(metadata["source_url"]))
                content_text = ""
                if source_path.exists():
                    content_text = source_path.read_text(encoding="utf-8")

                full_content = f"""# {title}

Category: {metadata.get("category", "N/A")}
Type: {metadata.get("document_type", "N/A")}
Source: {metadata.get("source", "N/A")}
Entity: {metadata.get("applicable_entity", "Common")}
Version: {metadata.get("version", "N/A")}
Effective Date: {metadata.get("effective_date", "N/A")}
Verification: {metadata.get("verification_status", "N/A")}

{content_text}"""

                content_hash_actual = compute_content_hash(full_content)
                chunks = chunk_text(full_content)

                # Insert or update document
                try:
                    conn.execute(
                        """
                        INSERT INTO knowledge.documents
                        (id, division_id, legal_entity_id, title, current_version_no,
                         source, status, effective_date, content_hash, created_by_subject,
                         created_at, updated_at)
                        VALUES (
                            %s,
                            (SELECT id FROM core.divisions WHERE code = %s),
                            (SELECT id FROM core.legal_entities WHERE division_id =
                             (SELECT id FROM core.divisions WHERE code = %s)
                             LIMIT 1),
                            %s, 1, %s, 'active', %s, %s, %s, now(), now()
                        )
                        ON CONFLICT (id) DO UPDATE SET
                            title = EXCLUDED.title,
                            current_version_no = knowledge.documents.current_version_no + 1,
                            source = EXCLUDED.source,
                            effective_date = EXCLUDED.effective_date,
                            content_hash = EXCLUDED.content_hash,
                            updated_at = now()
                        """,
                        (
                            doc_id,
                            division or "supplier_alkes",
                            division or "supplier_alkes",
                            title,
                            metadata.get("source", "N/A"),
                            metadata.get("effective_date", date.today().isoformat()),
                            content_hash_actual,
                            "system",
                        ),
                    )
                except psycopg.Error as exc:
                    # Division/legal entity may not exist yet; record error
                    results["errors"].append(
                        {"document_id": doc_id, "title": title, "error": str(exc)}
                    )
                    results["skipped"] += 1
                    continue

                # Insert document version
                version_hash = compute_content_hash(full_content)
                conn.execute(
                    """
                    INSERT INTO knowledge.document_versions
                    (id, division_id, document_id, version_no, content_text,
                     content_hash, effective_from, created_at)
                    VALUES (
                        gen_random_uuid(),
                        (SELECT id FROM core.divisions WHERE code = %s),
                        %s, 1, %s, %s, %s, now()
                    )
                    ON CONFLICT (document_id, version_no) DO UPDATE SET
                        content_text = EXCLUDED.content_text,
                        content_hash = EXCLUDED.content_hash,
                        effective_from = EXCLUDED.effective_from,
                        created_at = now()
                    """,
                    (
                        division or "supplier_alkes",
                        doc_id,
                        full_content,
                        version_hash,
                        metadata.get("effective_date", date.today().isoformat()),
                    ),
                )

                # Insert document chunks with full-text search vectors
                for chunk_no, chunk_content in enumerate(chunks, start=1):
                    conn.execute(
                        """
                        INSERT INTO knowledge.document_chunks
                        (id, division_id, document_id, version_no, chunk_no, content, created_at)
                        VALUES (
                            gen_random_uuid(),
                            (SELECT id FROM core.divisions WHERE code = %s),
                            %s, 1, %s, %s, now()
                        )
                        ON CONFLICT (document_id, version_no, chunk_no) DO UPDATE SET
                            content = EXCLUDED.content,
                            created_at = now()
                    """,
                        (
                            division or "supplier_alkes",
                            doc_id,
                            chunk_no,
                            chunk_content,
                        ),
                    )

                results["ingested"] += 1
                results["documents"].append(
                    {
                        "document_id": doc_id,
                        "title": title,
                        "chunks": len(chunks),
                        "status": "ingested",
                    }
                )

    except psycopg.Error as exc:
        results["errors"].append({"database_error": str(exc)})

    return results


def search_documents(
    dsn: str,
    role: str,
    division: str,
    query: str,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Search documents using PostgreSQL full-text search with division isolation.

    Args:
        dsn: PostgreSQL connection string.
        role: Database role to assume.
        division: Division code for scoping.
        query: Search query text.
        limit: Maximum number of results.

    Returns:
        List of search results with citations.
    """
    results: list[dict[str, Any]] = []

    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=10) as conn:
        conn.execute(f"SET ROLE {role}")

        rows = conn.execute(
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
        ).fetchall()

        for row in rows:
            results.append(
                {
                    "document_id": str(row["document_id"]),
                    "version_no": row["version_no"],
                    "chunk_no": row["chunk_no"],
                    "title": row["title"],
                    "source": row["source"],
                    "effective_date": (
                        row["effective_date"].isoformat() if row["effective_date"] else None
                    ),
                    "snippet": row["snippet"],
                    "rank": float(row["rank"]) if row["rank"] is not None else 0.0,
                }
            )

    return results


def main() -> None:
    """CLI entry point for RAG ingestion."""
    import argparse

    parser = argparse.ArgumentParser(description="Lumivara RAG ingestion")
    parser.add_argument("--dsn", required=True, help="PostgreSQL connection string")
    parser.add_argument(
        "--role",
        default="lumivara_supplier_alkes_runtime",
        help="Database role to assume",
    )
    parser.add_argument(
        "--division",
        default="supplier_alkes",
        help="Division code for scoping",
    )
    parser.add_argument(
        "--search",
        help="Search query to test retrieval",
    )
    args = parser.parse_args()

    if args.search:
        results = search_documents(args.dsn, args.role, args.division, args.search)
        print(json.dumps(results, indent=2, default=str))
    else:
        summary = ingest_documents(args.dsn, args.role, args.division)
        print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
