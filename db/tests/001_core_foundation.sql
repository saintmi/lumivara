\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE s uuid; c uuid;
BEGIN
 SELECT id INTO s FROM core.divisions WHERE code='supplier_alkes';
 SELECT id INTO c FROM core.divisions WHERE code='cadas';
 IF s IS NULL OR c IS NULL OR s=c THEN RAISE EXCEPTION 'division seeds invalid'; END IF;
 IF (SELECT count(*) FROM core.divisions)<>2 THEN RAISE EXCEPTION 'expected exactly two division rows'; END IF;
 IF EXISTS(SELECT 1 FROM alkes.suppliers) OR EXISTS(SELECT 1 FROM alkes.products)
 OR EXISTS(SELECT 1 FROM cadas.students) OR EXISTS(SELECT 1 FROM cadas.tutors)
 OR EXISTS(SELECT 1 FROM cadas.services) THEN RAISE EXCEPTION 'fresh database is not empty'; END IF;
END $$;
INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
SELECT id,'CI-SUPPLIER-1','CI Supplier One' FROM core.divisions WHERE code='supplier_alkes';
INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
SELECT id,'CI-CADAS-1','CI Isolation Probe' FROM core.divisions WHERE code='cadas';
SET LOCAL ROLE lumivara_app_runtime;
SELECT set_config('lumivara.is_owner','false',true);
SELECT set_config('lumivara.division_id',(SELECT id::text FROM core.divisions WHERE code='supplier_alkes'),true);
DO $$
BEGIN
 IF (SELECT count(*) FROM alkes.suppliers)<>1 THEN RAISE EXCEPTION 'division read isolation failed'; END IF;
 BEGIN
  INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
  SELECT id,'CI-CROSS-BLOCKED','Must fail' FROM core.divisions WHERE code='cadas';
  RAISE EXCEPTION 'cross-division insert unexpectedly succeeded';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
SELECT set_config('lumivara.division_id',(SELECT id::text FROM core.divisions WHERE code='cadas'),true);
DO $$
BEGIN
 IF (SELECT count(*) FROM alkes.suppliers)<>1 THEN RAISE EXCEPTION 'second division read isolation failed'; END IF;
END $$;
RESET ROLE;
ROLLBACK;
