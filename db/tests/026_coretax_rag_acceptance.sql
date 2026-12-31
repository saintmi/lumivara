\set ON_ERROR_STOP on
BEGIN;

DO $$
DECLARE
    sa uuid;
    ca uuid;
    sea uuid;
    cea uuid;
    d_sa uuid;
    d_ca uuid;
    d_future uuid;
    found_count integer;
    found_title text;
    found_source text;
BEGIN
    SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
    SELECT id INTO ca FROM core.divisions WHERE code='cadas';
    SELECT id INTO sea FROM core.legal_entities WHERE division_id=sa;
    SELECT id INTO cea FROM core.legal_entities WHERE division_id=ca;
    IF sa IS NULL OR ca IS NULL OR sea IS NULL OR cea IS NULL THEN
        RAISE EXCEPTION 'Coretax RAG test requires both legal entities';
    END IF;

    INSERT INTO knowledge.documents(division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject)
    VALUES(sa,sea,'Coretax fixture PMK 1/2026 — Supplier Alkes','regulasi','active',DATE '2026-01-22',repeat(md5('ct-sa-doc'),2),'ci-coretax')
    RETURNING id INTO d_sa;
    INSERT INTO knowledge.document_versions(division_id,document_id,version_no,content_text,content_hash,effective_from)
    VALUES(sa,d_sa,1,'PMK 1 Tahun 2026 mengubah ketentuan administrasi Coretax. Bukti sumber dan tanggal efektif harus disertakan.',repeat(md5('ct-sa-ver'),2),DATE '2026-01-22');
    INSERT INTO knowledge.document_chunks(division_id,document_id,version_no,chunk_no,content)
    VALUES(sa,d_sa,1,1,'Coretax PMK 1 Tahun 2026 mengubah ketentuan administrasi Coretax dengan tanggal efektif 22 Januari 2026.');

    INSERT INTO knowledge.documents(division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject)
    VALUES(ca,cea,'Coretax fixture PMK 1/2026 — CADAS','regulasi','active',DATE '2026-01-22',repeat(md5('ct-ca-doc'),2),'ci-coretax')
    RETURNING id INTO d_ca;
    INSERT INTO knowledge.document_versions(division_id,document_id,version_no,content_text,content_hash,effective_from)
    VALUES(ca,d_ca,1,'CADAS legal entity Coretax fixture, isolated from Supplier Alkes.',repeat(md5('ct-ca-ver'),2),DATE '2026-01-22');
    INSERT INTO knowledge.document_chunks(division_id,document_id,version_no,chunk_no,content)
    VALUES(ca,d_ca,1,'CADAS Coretax legal entity fixture PMK 1 Tahun 2026.');

    INSERT INTO knowledge.documents(division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject)
    VALUES(sa,sea,'Coretax future rule fixture','regulasi','active',CURRENT_DATE + 1,repeat(md5('ct-future-doc'),2),'ci-coretax')
    RETURNING id INTO d_future;
    INSERT INTO knowledge.document_versions(division_id,document_id,version_no,content_text,content_hash,effective_from)
    VALUES(sa,d_future,1,'Aturan Coretax masa depan tidak boleh muncul sebelum tanggal efektif.',repeat(md5('ct-future-ver'),2),CURRENT_DATE + 1);
    INSERT INTO knowledge.document_chunks(division_id,document_id,version_no,chunk_no,content)
    VALUES(sa,d_future,1,1,'Aturan Coretax masa depan tidak boleh muncul sebelum tanggal efektif.');

    SET LOCAL ROLE lumivara_supplier_alkes_runtime;
    SELECT count(*), max(title), max(source) INTO found_count, found_title, found_source
    FROM knowledge.search_documents('supplier_alkes','Coretax PMK 1 Tahun 2026',20)
    WHERE document_id=d_sa;
    IF found_count <> 1 OR found_title IS NULL OR found_source <> 'regulasi' THEN
        RAISE EXCEPTION 'Supplier Alkes Coretax source/citation missing';
    END IF;
    SELECT count(*) INTO found_count
    FROM knowledge.search_documents('supplier_alkes','CADAS Coretax legal entity',20)
    WHERE document_id=d_ca;
    IF found_count <> 0 THEN RAISE EXCEPTION 'Supplier Alkes retrieved CADAS Coretax source'; END IF;
    SELECT count(*) INTO found_count
    FROM knowledge.search_documents('supplier_alkes','Aturan Coretax masa depan',20)
    WHERE document_id=d_future;
    IF found_count <> 0 THEN RAISE EXCEPTION 'Future-effective Coretax source was retrieved'; END IF;
    RESET ROLE;

    SET LOCAL ROLE lumivara_cadas_runtime;
    SELECT count(*) INTO found_count
    FROM knowledge.search_documents('cadas','Coretax PMK 1 Tahun 2026',20)
    WHERE document_id=d_ca;
    IF found_count <> 1 THEN RAISE EXCEPTION 'CADAS Coretax source not retrievable'; END IF;
    SELECT count(*) INTO found_count
    FROM knowledge.search_documents('cadas','Supplier Alkes Coretax',20)
    WHERE document_id=d_sa;
    IF found_count <> 0 THEN RAISE EXCEPTION 'CADAS retrieved Supplier Alkes Coretax source'; END IF;
    RESET ROLE;
END $$;

ROLLBACK;
