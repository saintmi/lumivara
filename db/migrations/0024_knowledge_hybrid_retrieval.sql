BEGIN;

-- Hybrid retrieval: PostgreSQL full-text ranking plus trigram word similarity.
-- This is lexical/fuzzy hybrid retrieval, not embedding-based semantic search.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_content_trgm
    ON knowledge.document_chunks USING GIN (content gin_trgm_ops);

CREATE OR REPLACE FUNCTION knowledge.search_documents(
    p_division text,
    p_query text,
    p_limit integer DEFAULT 10
)
RETURNS TABLE (
    document_id uuid, version_no integer, chunk_no integer, title text,
    source text, effective_date date, content text, snippet text,
    rank float8
)
LANGUAGE plpgsql SECURITY INVOKER AS $$
DECLARE
    q text := coalesce(NULLIF(trim(p_query), ''), '');
    tsq tsquery;
BEGIN
    IF p_limit < 1 OR p_limit > 50 THEN
        RAISE EXCEPTION 'limit must be between 1 and 50';
    END IF;
    IF q = '' THEN
        RETURN;
    END IF;
    tsq := plainto_tsquery('simple', q);

    RETURN QUERY
    SELECT
        c.document_id,
        c.version_no,
        c.chunk_no,
        d.title,
        d.source,
        d.effective_date,
        c.content,
        ts_headline(
            'simple', c.content, tsq,
            'MaxFragments=1, MinWords=20, MaxWords=40'
        ) AS snippet,
        (
            ts_rank_cd(c.tsv, tsq)
            + 0.35 * greatest(
                similarity(c.content, q),
                word_similarity(q, c.content)
            )
        )::double precision AS rank
    FROM knowledge.document_chunks c
    JOIN knowledge.documents d
      ON d.id = c.document_id
     AND d.current_version_no = c.version_no
    WHERE d.division_id = (
        SELECT id FROM core.divisions WHERE code = p_division
    )
      AND d.status = 'active'
      AND d.effective_date <= CURRENT_DATE
      AND (
          c.tsv @@ tsq
          OR c.content % q
          OR q <% c.content
      )
    ORDER BY rank DESC, d.effective_date DESC, c.chunk_no
    LIMIT p_limit;
END;
$$;

REVOKE ALL ON FUNCTION knowledge.search_documents(text, text, integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION knowledge.search_documents(text, text, integer)
    TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;

INSERT INTO core.schema_migrations(version, checksum_sha256)
VALUES ('0024_knowledge_hybrid_retrieval', 'recorded-by-ci')
ON CONFLICT(version) DO NOTHING;

COMMIT;
