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

SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE alkes_role oid; owner_role oid;
BEGIN
 IF (SELECT count(*) FROM alkes.suppliers)<>1 THEN
  RAISE EXCEPTION 'Supplier Alkes role can see rows outside its division';
 END IF;
 BEGIN
  INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
  SELECT id,'CI-CROSS-BLOCKED','Must fail' FROM core.divisions WHERE code='cadas';
  RAISE EXCEPTION 'cross-division insert unexpectedly succeeded';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
 SELECT oid INTO alkes_role FROM pg_roles WHERE rolname='lumivara_supplier_alkes_runtime';
 SELECT oid INTO owner_role FROM pg_roles WHERE rolname='lumivara_owner_readonly';
 IF EXISTS(SELECT 1 FROM pg_auth_members WHERE member=alkes_role AND roleid=owner_role) THEN
  RAISE EXCEPTION 'division role must not inherit owner role';
 END IF;
END $$;

RESET ROLE;
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
BEGIN
 IF (SELECT count(*) FROM cadas.students)<>0 THEN
  RAISE EXCEPTION 'unexpected CADAS fixture rows';
 END IF;
END $$;

RESET ROLE;
SET LOCAL ROLE lumivara_owner_readonly;
DO $$
BEGIN
 IF (SELECT count(*) FROM alkes.suppliers)<>2 THEN
  RAISE EXCEPTION 'owner read-only role cannot inspect both divisions';
 END IF;
 BEGIN
  INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
  SELECT id,'CI-OWNER-WRITE-BLOCKED','Must fail' FROM core.divisions WHERE code='supplier_alkes';
  RAISE EXCEPTION 'owner read-only unexpectedly wrote data';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
RESET ROLE;
ROLLBACK;
