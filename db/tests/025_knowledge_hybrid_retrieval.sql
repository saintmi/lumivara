\\set ON_ERROR_STOP on
BEGIN;

DO $$
DECLARE
    supplier_division uuid;
    supplier_entity uuid;
    doc_id uuid;
    found_count integer;
BEGIN
    SELECT id INTO supplier_division
    FROM core.divisions WHERE code = 'supplier_alkes';
    SELECT id INTO supplier_entity
    FROM core.legal_entities WHERE division_id = supplier_division;

    IF supplier_division IS NULL OR supplier_entity IS NULL THEN
        RAISE EXCEPTION 'Supplier Alkes division/entity seed missing';
    END IF;

    INSERT INTO knowledge.documents(
        division_id, legal_entity_id, title, source, status,
        effective_date, content_hash, created_by_subject
    )
    VALUES (
        supplier_division, supplier_entity, 'Hybrid retrieval acceptance fixture',
        'regulasi', 'active', CURRENT_DATE, repeat(md5('hybrid-doc'), 2), 'ci-hybrid'
    )
    RETURNING id INTO doc_id;

    INSERT INTO knowledge.document_versions(
        division_id, document_id, version_no, content_text, content_hash
    )
    VALUES (
        supplier_division, doc_id, 1,
        'Ketentuan perpanjangan jangka waktu pelaporan pajak harus didukung bukti yang sah.',
        repeat(md5('hybrid-version'), 2)
    );

    INSERT INTO knowledge.document_chunks(
        division_id, document_id, version_no, chunk_no, content
    )
    VALUES (
        supplier_division, doc_id, 1, 1,
        'Ketentuan perpanjangan jangka waktu pelaporan pajak harus didukung bukti yang sah.'
    );

    SELECT count(*) INTO found_count
    FROM knowledge.search_documents(
        'supplier_alkes', 'perpanjang waktu lapor pajak', 10
    )
    WHERE document_id = doc_id;

    IF found_count <> 1 THEN
        RAISE EXCEPTION 'hybrid trigram retrieval did not find fuzzy Indonesian query; found %', found_count;
    END IF;

    SELECT count(*) INTO found_count
    FROM knowledge.search_documents('supplier_alkes', '   ', 10);

    IF found_count <> 0 THEN
        RAISE EXCEPTION 'empty query must return no retrieval results';
    END IF;
END $$;

ROLLBACK;
