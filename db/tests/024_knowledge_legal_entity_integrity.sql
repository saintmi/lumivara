\set ON_ERROR_STOP on
BEGIN;

DO $$
DECLARE
    supplier_division uuid;
    cadas_division uuid;
    supplier_entity uuid;
    cadas_entity uuid;
    document_id uuid;
BEGIN
    SELECT id INTO supplier_division FROM core.divisions WHERE code = 'supplier_alkes';
    SELECT id INTO cadas_division FROM core.divisions WHERE code = 'cadas';
    SELECT id INTO supplier_entity FROM core.legal_entities WHERE division_id = supplier_division;
    SELECT id INTO cadas_entity FROM core.legal_entities WHERE division_id = cadas_division;

    IF supplier_division IS NULL OR cadas_division IS NULL
       OR supplier_entity IS NULL OR cadas_entity IS NULL THEN
        RAISE EXCEPTION 'division/entity seeds are missing';
    END IF;

    -- A document cannot carry the other division's legal entity.
    BEGIN
        INSERT INTO knowledge.documents(
            division_id, legal_entity_id, title, source, status,
            effective_date, content_hash, created_by_subject
        )
        VALUES (
            supplier_division, cadas_entity, 'Invalid cross-entity RAG doc',
            'regulasi', 'active', CURRENT_DATE, repeat(md5('bad-doc'), 2), 'ci-tester'
        );
        RAISE EXCEPTION 'cross-entity knowledge document unexpectedly inserted';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;

    INSERT INTO knowledge.documents(
        division_id, legal_entity_id, title, source, status,
        effective_date, content_hash, created_by_subject
    )
    VALUES (
        supplier_division, supplier_entity, 'Valid supplier RAG doc',
        'regulasi', 'active', CURRENT_DATE, repeat(md5('good-doc'), 2), 'ci-tester'
    )
    RETURNING id INTO document_id;

    -- A version cannot point at a document under a different division.
    BEGIN
        INSERT INTO knowledge.document_versions(
            division_id, document_id, version_no, content_text, content_hash
        )
        VALUES (
            cadas_division, document_id, 2, 'invalid cross-division version',
            repeat(md5('bad-version'), 2)
        );
        RAISE EXCEPTION 'cross-division knowledge version unexpectedly inserted';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;

    INSERT INTO knowledge.document_versions(
        division_id, document_id, version_no, content_text, content_hash
    )
    VALUES (
        supplier_division, document_id, 1, 'valid supplier version',
        repeat(md5('good-version'), 2)
    );

    -- A chunk cannot point at a document under a different division.
    BEGIN
        INSERT INTO knowledge.document_chunks(
            division_id, document_id, version_no, chunk_no, content
        )
        VALUES (
            cadas_division, document_id, 1, 2, 'invalid cross-division chunk'
        );
        RAISE EXCEPTION 'cross-division knowledge chunk unexpectedly inserted';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;
END $$;

ROLLBACK;
