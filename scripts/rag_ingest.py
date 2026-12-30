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
from uuid import NAMESPACE_URL, uuid5

import psycopg
from psycopg.rows import dict_row

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_ROOT = REPOSITORY_ROOT / "knowledge"
METADATA_PATTERN = "*.meta.json"
ALLOWED_ROLES = {
    "supplier_alkes": "lumivara_supplier_alkes_runtime",
    "cadas": "lumivara_cadas_runtime",
}


def resolve_source_path(meta_path: Path, source_url: str) -> Path:
    """Resolve repository-relative source paths safely from the repository root."""
    if not isinstance(source_url, str) or not source_url.strip():
        raise ValueError("metadata source_url must be a non-empty repository-relative path")
    candidate = Path(source_url)
    if candidate.is_absolute() or candidate.suffix.lower() in {".url"}:
        raise ValueError(f"unsupported source_url path: {source_url}")
    root = REPOSITORY_ROOT.resolve()
    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"source_url escapes repository root: {source_url}")
    if not resolved.is_file():
        raise FileNotFoundError(f"source file not found for {meta_path}: {resolved}")
    return resolved


def is_other_entity_scope(metadata: dict[str, Any], division: str) -> bool:
    scope = str(metadata.get("applicable_entity", "")).strip().casefold()
    supplier_aliases = {"supplier alkes", "supplier_alkes"}
    return (division == "supplier_alkes" and scope == "cadas") or (
        division == "cadas" and scope in supplier_aliases
    )


def resolve_document_scope(metadata: dict[str, Any], division: str | None) -> str:
    """Resolve entity scope without silently assigning common or unknown docs."""
    if division not in ALLOWED_ROLES:
        raise ValueError("division must explicitly be supplier_alkes or cadas")
    scope = str(metadata.get("applicable_entity", "")).strip().casefold()
    if scope in {"common", "both"}:
        return division
    aliases = {
        "supplier alkes": "supplier_alkes",
        "supplier_alkes": "supplier_alkes",
        "cadas": "cadas",
    }
    entity = aliases.get(scope)
    if entity is None:
        raise ValueError(
            f"document {metadata.get('document_id', '<unknown>')} has missing/unsupported "
            f"applicable_entity: {metadata.get('applicable_entity')!r}"
        )
    if entity != division:
        raise ValueError(
            f"document {metadata.get('document_id', '<unknown>')} is scoped to {entity}, "
            f"not requested division {division}"
        )
    return entity


def stable_document_uuid(document_id: str, division: str) -> str:
    """Create a stable, division-specific UUID for a metadata document key."""
    if not document_id or not document_id.strip():
        raise ValueError("document_id must be a non-empty string")
    return str(uuid5(NAMESPACE_URL, f"urn:lumivara:knowledge:{division}:{document_id}"))


def classify_source(metadata: dict[str, Any]) -> str:
    """Map descriptive metadata to the database's constrained source vocabulary."""
    values = " ".join(
        str(metadata.get(key, "")) for key in ("category", "document_type", "source")
    ).casefold()
    if any(
        term in values
        for term in (
            "peraturan",
            "regulasi",
            "regulation",
            "tax law",
            "undang-undang",
            "pmk",
            "pp ",
        )
    ):
        return "regulasi"
    if "sop" in values or "standard operating" in values:
        return "SOP"
    if "kontrak" in values or "contract" in values or "agreement" in values:
        return "kontrak"
    if "perusahaan" in values or "corporate" in values:
        return "dokumen_perusahaan"
    return "dokumen_operasional"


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
    """Chunk on legal/article headings while bounding repeated document context."""
    if max_chunk_size < 200:
        raise ValueError("max_chunk_size must be at least 200 characters")
    normalized = text.strip()
    if not normalized:
        return []
    lines = normalized.splitlines()
    prefix_lines: list[str] = []
    body_start = 0
    if lines and lines[0].startswith("# "):
        prefix_lines.append(lines[0].strip())
        body_start = 1
        verification_index = next(
            (i for i, line in enumerate(lines[1:], start=1) if line.startswith("Verification:")),
            None,
        )
        if verification_index is not None:
            prefix_lines = [line for line in lines[: verification_index + 1] if line.strip()]
            body_start = verification_index + 1
            while body_start < len(lines) and not lines[body_start].strip():
                body_start += 1
        else:
            while body_start < len(lines) and not lines[body_start].strip():
                body_start += 1
    # Keep repeated context bounded; the remainder is ordinary chunkable content.
    prefix = "\n".join(prefix_lines).strip()
    prefix_budget = min(360, max_chunk_size // 3)
    if len(prefix) > prefix_budget:
        prefix = prefix[:prefix_budget].rsplit(" ", 1)[0]
    content_lines = lines[body_start:]
    heading_re = re.compile(
        r"^(?:#{2,6}\s+|Pasal\s+\d+[A-Za-z]?\b|BAB\s+[IVXLCDM]+\b|BAGIAN\s+[IVXLCDM]+\b|LAMPIRAN\b)",
        re.IGNORECASE,
    )
    sections: list[tuple[str, list[str]]] = []
    preamble: list[str] = []
    heading = ""
    body: list[str] = []
    found_heading = False
    for line in content_lines:
        stripped = line.strip()
        if heading_re.match(stripped):
            if found_heading:
                sections.append((heading, body))
            elif preamble:
                sections.append(("", preamble))
            heading, body = stripped, []
            found_heading = True
        elif found_heading:
            body.append(line)
        else:
            preamble.append(line)
    if found_heading:
        sections.append((heading, body))
    elif preamble:
        sections.append(("", preamble))
    chunks: list[str] = []
    for section_heading, section_lines in sections:
        context = "\n\n".join(part for part in (prefix, section_heading) if part)
        context = context[: max_chunk_size // 2]
        paragraphs = [
            paragraph.strip()
            for paragraph in re.split(r"\n\s*\n", "\n".join(section_lines))
            if paragraph.strip()
        ]
        current = context
        for paragraph in paragraphs:
            candidate = f"{current}\n\n{paragraph}" if current else paragraph
            if len(candidate) <= max_chunk_size:
                current = candidate
                continue
            if current and current != context:
                chunks.append(current)
            remaining = paragraph
            while remaining:
                room = max_chunk_size - len(context) - 2 if context else max_chunk_size
                if len(remaining) <= room:
                    current = f"{context}\n\n{remaining}" if context else remaining
                    remaining = ""
                    break
                split_at = remaining.rfind(" ", 0, room + 1)
                if split_at <= 0:
                    split_at = room
                piece = remaining[:split_at].strip()
                remaining = remaining[split_at:].strip()
                if piece:
                    chunks.append(f"{context}\n\n{piece}" if context else piece)
                current = context
        if current and current != context:
            chunks.append(current)
    if not chunks and normalized:
        # Plain text or title-only fallback, always respecting the size bound.
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
        current = ""
        for paragraph in paragraphs:
            candidate = f"{current}\n\n{paragraph}" if current else paragraph
            if len(candidate) <= max_chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                remaining = paragraph
                while len(remaining) > max_chunk_size:
                    split_at = remaining.rfind(" ", 0, max_chunk_size + 1)
                    if split_at <= 0:
                        split_at = max_chunk_size
                    chunks.append(remaining[:split_at].strip())
                    remaining = remaining[split_at:].strip()
                current = remaining
        if current:
            chunks.append(current)
    return chunks or [normalized[:max_chunk_size]]


def preflight_corpus(division: str) -> dict[str, Any]:
    """Validate source availability, scope and deterministic chunking without DB writes."""
    if division not in ALLOWED_ROLES:
        raise ValueError("unsupported division")
    documents = discover_documents()
    result: dict[str, Any] = {
        "division": division,
        "metadata_documents": len(documents),
        "eligible_documents": 0,
        "source_bytes": 0,
        "chunks": 0,
        "errors": [],
        "manifest": [],
    }
    for meta_path, metadata in documents:
        doc_key = metadata.get("document_id", "unknown")
        try:
            scope = resolve_document_scope(metadata, division)
            source_path = resolve_source_path(meta_path, metadata.get("source_url"))
            source_bytes = source_path.read_bytes()
            source_text = source_bytes.decode("utf-8")
            if not source_text.strip():
                raise ValueError("source file is empty")
            title = metadata.get("title", str(doc_key))
            full_content = f"""# {title}

Category: {metadata.get("category", "N/A")}
Type: {metadata.get("document_type", "N/A")}
Source: {metadata.get("source", "N/A")}
Entity: {metadata.get("applicable_entity", "Common")}
Version: {metadata.get("version", "N/A")}
Effective Date: {metadata.get("effective_date", "N/A")}
Verification: {metadata.get("verification_status", "N/A")}

{source_text}"""
            chunks = chunk_text(full_content)
            result["eligible_documents"] += 1
            result["source_bytes"] += len(source_bytes)
            result["chunks"] += len(chunks)
            result["manifest"].append(
                {
                    "document_key": doc_key,
                    "division": scope,
                    "source_path": str(source_path.relative_to(REPOSITORY_ROOT)),
                    "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
                    "content_sha256": compute_content_hash(full_content),
                    "chunk_count": len(chunks),
                }
            )
        except (KeyError, OSError, UnicodeDecodeError, ValueError) as exc:
            # Entity-specific documents for the other division are expected exclusions.
            if not is_other_entity_scope(metadata, division):
                result["errors"].append(
                    {"document_key": doc_key, "metadata_path": str(meta_path), "error": str(exc)}
                )
    result["manifest"].sort(key=lambda item: item["document_key"])
    return result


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
            if role not in ALLOWED_ROLES.values():
                raise ValueError("unsupported database role")
            conn.execute(f"SET ROLE {role}")

            if division not in ALLOWED_ROLES or ALLOWED_ROLES[division] != role:
                raise ValueError("database role does not match requested division")

            for meta_path, metadata in documents:
                doc_key = metadata.get("document_id")
                doc_id = str(doc_key or "unknown")
                title = metadata.get("title", str(doc_key or "Untitled document"))
                try:
                    target_division = resolve_document_scope(metadata, division)
                    if not isinstance(doc_key, str) or not doc_key.strip():
                        raise ValueError("metadata document_id must be a non-empty string")
                    doc_id = stable_document_uuid(doc_key, target_division)
                    source_path = resolve_source_path(meta_path, metadata["source_url"])
                    content_text = source_path.read_text(encoding="utf-8")
                    if not content_text.strip():
                        raise ValueError(f"source file is empty: {source_path}")
                except (KeyError, OSError, ValueError) as exc:
                    if is_other_entity_scope(metadata, division):
                        results["skipped"] += 1
                        results["documents"].append(
                            {
                                "document_id": doc_id,
                                "title": title,
                                "status": "excluded (other legal entity)",
                            }
                        )
                        continue
                    results["errors"].append(
                        {"document_id": doc_id, "title": title, "error": str(exc)}
                    )
                    results["skipped"] += 1
                    continue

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

                # Compare the actual content hash, not the metadata placeholder "computed".
                existing = conn.execute(
                    """
                    SELECT content_hash, current_version_no FROM knowledge.documents
                    WHERE id = %s
                    """,
                    (doc_id,),
                ).fetchone()

                if existing and existing["content_hash"] == content_hash_actual:
                    results["skipped"] += 1
                    results["documents"].append(
                        {
                            "document_id": doc_id,
                            "title": title,
                            "status": "skipped (unchanged)",
                        }
                    )
                    continue

                next_version = int(existing["current_version_no"]) + 1 if existing else 1
                chunks = chunk_text(full_content)

                # Insert or update document with a monotonic version number.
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
                        %s, %s, %s, 'active', %s, %s, %s, now(), now()
                    )
                    ON CONFLICT (id) DO UPDATE SET
                        title = EXCLUDED.title,
                        current_version_no = EXCLUDED.current_version_no,
                        source = EXCLUDED.source,
                        effective_date = EXCLUDED.effective_date,
                        content_hash = EXCLUDED.content_hash,
                        updated_at = now()
                    """,
                    (
                        doc_id,
                        target_division,
                        target_division,
                        title,
                        next_version,
                        classify_source(metadata),
                        metadata.get("effective_date", date.today().isoformat()),
                        content_hash_actual,
                        "system",
                    ),
                )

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
                        %s, %s, %s, %s, %s, now()
                    )
                    ON CONFLICT (document_id, version_no) DO UPDATE SET
                        content_text = EXCLUDED.content_text,
                        content_hash = EXCLUDED.content_hash,
                        effective_from = EXCLUDED.effective_from,
                        created_at = now()
                    """,
                    (
                        target_division,
                        doc_id,
                        next_version,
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
                            %s, %s, %s, %s, now()
                        )
                        ON CONFLICT (document_id, version_no, chunk_no) DO UPDATE SET
                            content = EXCLUDED.content,
                            created_at = now()
                    """,
                        (
                            target_division,
                            doc_id,
                            next_version,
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

    if role not in ALLOWED_ROLES.values():
        raise ValueError("unsupported database role")
    if division not in ALLOWED_ROLES:
        raise ValueError("unsupported division")
    if ALLOWED_ROLES[division] != role:
        raise ValueError("database role does not match requested division")
    if limit < 1 or limit > 100:
        raise ValueError("limit must be between 1 and 100")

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
            JOIN knowledge.documents d ON d.id = c.document_id AND d.current_version_no = c.version_no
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
        required=True,
        choices=sorted(ALLOWED_ROLES),
        help="Explicit division scope; common documents are ingested separately per division",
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
