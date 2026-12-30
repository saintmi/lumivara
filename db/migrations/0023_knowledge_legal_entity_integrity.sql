BEGIN;

-- A division has exactly one legal-entity row. The composite key prevents a
-- document from being tagged to the other entity while retaining its division.
CREATE UNIQUE INDEX IF NOT EXISTS uq_core_legal_entities_division_id_id
    ON core.legal_entities(division_id, id);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM knowledge.documents d
        JOIN core.legal_entities le ON le.id = d.legal_entity_id
        WHERE d.division_id <> le.division_id
    ) THEN
        RAISE EXCEPTION 'knowledge.documents contains division/legal-entity mismatches; reconcile explicitly before migration';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM knowledge.document_versions v
        JOIN knowledge.documents d ON d.id = v.document_id
        WHERE v.division_id <> d.division_id
    ) THEN
        RAISE EXCEPTION 'knowledge.document_versions contains cross-division document references';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM knowledge.document_chunks c
        JOIN knowledge.documents d ON d.id = c.document_id
        WHERE c.division_id <> d.division_id
    ) THEN
        RAISE EXCEPTION 'knowledge.document_chunks contains cross-division document references';
    END IF;
END $$;

ALTER TABLE knowledge.documents
    DROP CONSTRAINT IF EXISTS documents_legal_entity_id_fkey;
ALTER TABLE knowledge.documents
    ADD CONSTRAINT fk_knowledge_documents_division_entity
    FOREIGN KEY (division_id, legal_entity_id)
    REFERENCES core.legal_entities(division_id, id)
    ON DELETE RESTRICT;

ALTER TABLE knowledge.document_versions
    DROP CONSTRAINT IF EXISTS document_versions_document_id_fkey;
ALTER TABLE knowledge.document_versions
    ADD CONSTRAINT fk_knowledge_versions_division_document
    FOREIGN KEY (division_id, document_id)
    REFERENCES knowledge.documents(division_id, id)
    ON DELETE CASCADE;

ALTER TABLE knowledge.document_chunks
    DROP CONSTRAINT IF EXISTS document_chunks_document_id_fkey;
ALTER TABLE knowledge.document_chunks
    ADD CONSTRAINT fk_knowledge_chunks_division_document
    FOREIGN KEY (division_id, document_id)
    REFERENCES knowledge.documents(division_id, id)
    ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS idx_knowledge_documents_division_entity
    ON knowledge.documents(division_id, legal_entity_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_versions_division_document
    ON knowledge.document_versions(division_id, document_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_division_document
    ON knowledge.document_chunks(division_id, document_id);

INSERT INTO core.schema_migrations(version, checksum_sha256)
VALUES ('0023_knowledge_legal_entity_integrity', 'recorded-by-ci')
ON CONFLICT(version) DO NOTHING;

COMMIT;
