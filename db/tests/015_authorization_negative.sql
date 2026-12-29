\set ON_ERROR_STOP on
BEGIN;
-- Cross-division authorization must be enforced by PostgreSQL RLS, never by
-- trusting a client-supplied division or legal-entity identifier.

DO $$
DECLARE sa uuid; cd uuid;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  IF sa IS NULL OR cd IS NULL OR sa=cd THEN RAISE EXCEPTION 'division seeds invalid'; END IF;
END $$;

-- Seed master data on both sides.
INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
SELECT id,'CI-SUPPLIER-NEG','Negative Supplier' FROM core.divisions WHERE code='supplier_alkes';
INSERT INTO cadas.students(division_id,student_code,full_name)
SELECT id,'CI-STUDENT-NEG','Negative Student' FROM core.divisions WHERE code='cadas';

-- A Supplier Alkes runtime role must not see CADAS data.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE n integer;
BEGIN
  BEGIN
    SELECT count(*) INTO n FROM cadas.students;
    RAISE EXCEPTION 'alkes role cross-division SELECT unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
  SELECT count(*) INTO n FROM alkes.suppliers;
  IF n <> 1 THEN RAISE EXCEPTION 'alkes role must see exactly one supplier row'; END IF;
  BEGIN
    INSERT INTO cadas.students(division_id,student_code,full_name)
    SELECT id,'CI-CROSS-SELECT','Blocked' FROM core.divisions WHERE code='cadas';
    RAISE EXCEPTION 'alkes role cross-division insert unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;
RESET ROLE;

-- A CADAS runtime role must not see Supplier Alkes data.
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  BEGIN
    SELECT count(*) INTO n FROM alkes.suppliers;
    RAISE EXCEPTION 'cadas role cross-division SELECT unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
  SELECT count(*) INTO n FROM cadas.students;
  IF n <> 1 THEN RAISE EXCEPTION 'cadas role must see exactly one student row'; END IF;
  BEGIN
    INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name)
    SELECT id,'CI-CROSS-INSERT','Blocked' FROM core.divisions WHERE code='supplier_alkes';
    RAISE EXCEPTION 'cadas role cross-division insert unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;
RESET ROLE;

-- A fake/invalid division code cannot be used to fabricate legal-entity access.
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM core.legal_entities le
  JOIN core.divisions d ON d.id=le.division_id
  WHERE d.code NOT IN ('supplier_alkes','cadas');
  IF n <> 0 THEN RAISE EXCEPTION 'legal entity exists outside the two legal entities'; END IF;
END $$;

-- A normal division runtime role cannot mutate the append-only audit trail.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
BEGIN
  UPDATE core.audit_events SET payload='{"tampered":true}' WHERE id IS NOT NULL;
  RAISE EXCEPTION 'division role audit mutation unexpectedly succeeded';
EXCEPTION WHEN insufficient_privilege THEN NULL;
END $$;
RESET ROLE;

ROLLBACK;
