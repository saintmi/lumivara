\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE sa uuid; cd uuid; le_sa uuid; le_cd uuid;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  SELECT id INTO le_sa FROM core.legal_entities WHERE division_id=sa;
  SELECT id INTO le_cd FROM core.legal_entities WHERE division_id=cd;
  IF sa IS NULL OR cd IS NULL OR le_sa IS NULL OR le_cd IS NULL THEN
    RAISE EXCEPTION 'division or legal entity seed invalid';
  END IF;
END $$;

-- Knowledge schema exists (documents, versions, chunks).
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM information_schema.tables
   WHERE table_schema='knowledge' AND table_type='BASE TABLE';
  IF n <> 3 THEN RAISE EXCEPTION 'expected 3 knowledge tables, found %', n; END IF;
END $$;

-- Search function exists.
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM pg_proc WHERE proname='search_documents';
  IF n <> 1 THEN RAISE EXCEPTION 'search_documents function missing'; END IF;
END $$;

-- Seed active documents on both sides plus a superseded document.
INSERT INTO knowledge.documents(division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject)
SELECT (SELECT id FROM core.divisions WHERE code='supplier_alkes'), (SELECT le.id FROM core.legal_entities le JOIN core.divisions d ON d.id=le.division_id WHERE d.code='supplier_alkes'), 'SOP Penerimaan Barang', 'SOP', 'active', CURRENT_DATE, repeat(md5('sop-1'),2), 'ci-tester'
FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id WHERE d.code='supplier_alkes';
INSERT INTO knowledge.documents(division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject)
SELECT (SELECT id FROM core.divisions WHERE code='cadas'), (SELECT le.id FROM core.legal_entities le JOIN core.divisions d ON d.id=le.division_id WHERE d.code='cadas'), 'SOP Pembimbingan', 'SOP', 'active', CURRENT_DATE, repeat(md5('sop-2'),2), 'ci-tester'
FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id WHERE d.code='cadas';
INSERT INTO knowledge.documents(division_id,legal_entity_id,title,source,status,effective_date,content_hash,created_by_subject)
SELECT (SELECT id FROM core.divisions WHERE code='supplier_alkes'), (SELECT le.id FROM core.legal_entities le JOIN core.divisions d ON d.id=le.division_id WHERE d.code='supplier_alkes'), 'SOP Lama Dicabut', 'SOP', 'superseded', CURRENT_DATE, repeat(md5('sop-3'),2), 'ci-tester'
FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id WHERE d.code='supplier_alkes';

INSERT INTO knowledge.document_versions(division_id,document_id,version_no,content_text,content_hash,created_at)
SELECT d.division_id, d.id, 1, 'Panduan penerimaan barang alkes kedalam gudang.', repeat(md5('cv-1'),2), CURRENT_DATE
FROM knowledge.documents d WHERE d.title='SOP Penerimaan Barang';
INSERT INTO knowledge.document_versions(division_id,document_id,version_no,content_text,content_hash,created_at)
SELECT d.division_id, d.id, 1, 'Panduan sesi pembimbingan CADAS.', repeat(md5('cv-2'),2), CURRENT_DATE
FROM knowledge.documents d WHERE d.title='SOP Pembimbingan';

INSERT INTO knowledge.document_chunks(division_id,document_id,version_no,chunk_no,content)
SELECT d.division_id, d.id, 1, 1, 'Penerimaan barang dilakukan setelah QC lulus dan stok dicatat.'
FROM knowledge.documents d WHERE d.title='SOP Penerimaan Barang';
INSERT INTO knowledge.document_chunks(division_id,document_id,version_no,chunk_no,content)
SELECT d.division_id, d.id, 1, 1, 'Sesi pembimbingan dijadwalkan per mata kuliah.'
FROM knowledge.documents d WHERE d.title='SOP Pembimbingan';

-- Supplier Alkes search returns its own document with citation, not CADAS.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE n integer; src text;
BEGIN
  SELECT count(*), max(source) INTO n, src
  FROM knowledge.search_documents('supplier_alkes', 'penerimaan barang', 10);
  IF n <> 1 THEN RAISE EXCEPTION 'alkes search returned % rows', n; END IF;
  IF src <> 'SOP' THEN RAISE EXCEPTION 'search result missing source citation'; END IF;
  SELECT count(*) INTO n FROM knowledge.search_documents('supplier_alkes', 'pembimbingan', 10);
  IF n <> 0 THEN RAISE EXCEPTION 'alkes search should not return CADAS document'; END IF;
END $$;
RESET ROLE;

-- CADAS search returns its own document only.
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM knowledge.search_documents('cadas', 'pembimbingan', 10);
  IF n <> 1 THEN RAISE EXCEPTION 'cadas search returned % rows', n; END IF;
  SELECT count(*) INTO n FROM knowledge.search_documents('cadas', 'penerimaan barang', 10);
  IF n <> 0 THEN RAISE EXCEPTION 'cadas search should not return alkes document'; END IF;
END $$;
RESET ROLE;

-- Superseded document must not be returned.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM knowledge.search_documents('supplier_alkes', 'dicabut', 10);
  IF n <> 0 THEN RAISE EXCEPTION 'superseded document must not be retrieved'; END IF;
END $$;
RESET ROLE;

ROLLBACK;
