BEGIN;
CREATE SCHEMA IF NOT EXISTS knowledge;

-- Document registry with legal-entity scope, versioning, effective dates and status.
CREATE TABLE knowledge.documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    legal_entity_id uuid NOT NULL REFERENCES core.legal_entities(id) ON DELETE RESTRICT,
    title text NOT NULL,
    current_version_no integer NOT NULL DEFAULT 1,
    source text NOT NULL CHECK(source IN ('SOP','kontrak','regulasi','dokumen_perusahaan','dokumen_operasional')),
    status text NOT NULL CHECK(status IN ('draft','active','superseded','retired')) DEFAULT 'draft',
    effective_date date NOT NULL DEFAULT CURRENT_DATE,
    content_hash char(64) NOT NULL CHECK(content_hash ~ '^[0-9a-f]{64}$'),
    created_by_subject text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(division_id, id)
);

CREATE TABLE knowledge.document_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    document_id uuid NOT NULL REFERENCES knowledge.documents(id) ON DELETE CASCADE,
    version_no integer NOT NULL DEFAULT 1,
    content_text text NOT NULL,
    content_hash char(64) NOT NULL CHECK(content_hash ~ '^[0-9a-f]{64}$'),
    effective_from date NOT NULL DEFAULT CURRENT_DATE,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(document_id, version_no),
    UNIQUE(division_id, id)
);

-- Retrieval chunks backed by PostgreSQL full-text search (no paid embedding service).
CREATE TABLE knowledge.document_chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    division_id uuid NOT NULL REFERENCES core.divisions(id) ON DELETE RESTRICT,
    document_id uuid NOT NULL REFERENCES knowledge.documents(id) ON DELETE CASCADE,
    version_no integer NOT NULL DEFAULT 1,
    chunk_no integer NOT NULL DEFAULT 1,
    content text NOT NULL,
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(document_id, version_no, chunk_no),
    UNIQUE(division_id, id)
);
CREATE INDEX idx_knowledge_chunks_tsv ON knowledge.document_chunks USING GIN(tsv);

-- Division-scoped retrieval with source citation. Returns only active, effective
-- documents within the caller's division/legal entity; never cross-entity.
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
DECLARE q text;
BEGIN
    IF p_limit < 1 OR p_limit > 50 THEN
        RAISE EXCEPTION 'limit must be between 1 and 50';
    END IF;
    q := coalesce(NULLIF(trim(p_query), ''), '');
    RETURN QUERY
    SELECT
        c.document_id, c.version_no, c.chunk_no, d.title, d.source,
        d.effective_date, c.content,
        ts_headline('simple', c.content, plainto_tsquery('simple', q),
                    'MaxFragments=1, MinWords=20, MaxWords=40') AS snippet,
        ts_rank_cd(c.tsv, plainto_tsquery('simple', q))::double precision AS rank
    FROM knowledge.document_chunks c
    JOIN knowledge.documents d ON d.id = c.document_id AND d.current_version_no = c.version_no
    WHERE d.division_id = (SELECT id FROM core.divisions WHERE code = p_division)
      AND d.status = 'active'
      AND d.effective_date <= CURRENT_DATE
      AND c.tsv @@ plainto_tsquery('simple', q)
    ORDER BY rank DESC
    LIMIT p_limit;
END;
$$;

REVOKE ALL ON FUNCTION knowledge.search_documents(text, text, integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION knowledge.search_documents(text, text, integer)
    TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;

ALTER TABLE knowledge.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge.documents FORCE ROW LEVEL SECURITY;
ALTER TABLE knowledge.document_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge.document_versions FORCE ROW LEVEL SECURITY;
ALTER TABLE knowledge.document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge.document_chunks FORCE ROW LEVEL SECURITY;

DO $$
DECLARE t text; p text;
BEGIN
    FOREACH t IN ARRAY ARRAY['knowledge.documents','knowledge.document_versions','knowledge.document_chunks'] LOOP
        p := $policy$
        (
            (current_user = 'lumivara_supplier_alkes_runtime'
             AND division_id = (SELECT id FROM core.divisions WHERE code='supplier_alkes'))
            OR
            (current_user = 'lumivara_cadas_runtime'
             AND division_id = (SELECT id FROM core.divisions WHERE code='cadas'))
        )
        $policy$;
        EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING %s WITH CHECK %s',
            t, p, p);
        EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user = %L)',
            t, 'lumivara_owner_readonly');
    END LOOP;
END $$;

GRANT USAGE ON SCHEMA knowledge TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;
GRANT SELECT,INSERT,UPDATE ON knowledge.documents, knowledge.document_versions, knowledge.document_chunks
    TO lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA knowledge TO lumivara_owner_readonly;

-- AI is read-only: knowledge retrieval only; no financial posting, master-data
-- change, tax submission, or authorization bypass. Production indexing of real
-- documents waits for accepted access controls (F1/F2/F3) and an owner decision.
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0017_core_knowledge_rag','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
