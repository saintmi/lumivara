\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE sa uuid; cd uuid;
BEGIN
  SELECT id INTO sa FROM core.divisions WHERE code='supplier_alkes';
  SELECT id INTO cd FROM core.divisions WHERE code='cadas';
  IF sa IS NULL OR cd IS NULL OR sa=cd THEN RAISE EXCEPTION 'division seeds invalid'; END IF;
END $$;

-- One legal entity shell per division; official identity fields are intentionally NULL.
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM core.legal_entities;
  IF n <> 2 THEN RAISE EXCEPTION 'expected exactly two legal entity rows, found %', n; END IF;
  IF EXISTS(SELECT 1 FROM core.legal_entities WHERE legal_name IS NOT NULL OR tax_identifier IS NOT NULL) THEN
    RAISE EXCEPTION 'legal entity identity must not be prefilled';
  END IF;
  IF EXISTS(
    SELECT 1 FROM core.legal_entities a JOIN core.legal_entities b
      ON a.division_id=b.division_id AND a.id<>b.id
  ) THEN RAISE EXCEPTION 'duplicate division-to-entity mapping detected'; END IF;
END $$;

-- Invalid division is rejected by the foreign key.
DO $$
BEGIN
  INSERT INTO core.legal_entities(division_id, legal_name, tax_identifier)
  VALUES ('00000000-0000-0000-0000-000000000000','No Such Division','00');
  RAISE EXCEPTION 'invalid division insert unexpectedly succeeded';
EXCEPTION WHEN foreign_key_violation THEN NULL;
END $$;

-- Division runtime role sees only its own legal entity.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM core.legal_entities;
  IF n <> 1 THEN RAISE EXCEPTION 'supplier role sees % legal entity rows, expected 1', n; END IF;
  IF (SELECT division_id FROM core.legal_entities LIMIT 1) <>
     (SELECT id FROM core.divisions WHERE code='supplier_alkes') THEN
    RAISE EXCEPTION 'supplier role sees wrong division entity';
  END IF;
  BEGIN
    INSERT INTO core.legal_entities(division_id, legal_name, tax_identifier)
    SELECT id,'Cross','00' FROM core.divisions WHERE code='cadas';
    RAISE EXCEPTION 'cross-division entity insert unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;
RESET ROLE;

SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM core.legal_entities;
  IF n <> 1 THEN RAISE EXCEPTION 'cadas role sees % legal entity rows, expected 1', n; END IF;
  IF (SELECT division_id FROM core.legal_entities LIMIT 1) <>
     (SELECT id FROM core.divisions WHERE code='cadas') THEN
    RAISE EXCEPTION 'cadas role sees wrong division entity';
  END IF;
END $$;
RESET ROLE;

-- Owner read-only role sees both entities but cannot write.
SET LOCAL ROLE lumivara_owner_readonly;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM core.legal_entities;
  IF n <> 2 THEN RAISE EXCEPTION 'owner role sees % legal entity rows, expected 2', n; END IF;
  BEGIN
    UPDATE core.legal_entities SET legal_name='Owner Forced Name' WHERE is_active;
    RAISE EXCEPTION 'owner read-only unexpectedly wrote data';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;
RESET ROLE;

-- Server-side resolver returns the active entity for a division.
SET LOCAL ROLE lumivara_supplier_alkes_runtime;
DO $$
DECLARE cnt integer; name text;
BEGIN
  SELECT count(*), max(legal_name) INTO cnt, name FROM core.legal_entity_for_division('supplier_alkes');
  IF cnt <> 1 OR name IS NOT NULL THEN
    RAISE EXCEPTION 'legal entity resolver returned unexpected result';
  END IF;
  SELECT count(*) INTO cnt FROM core.legal_entity_for_division('cadas');
  IF cnt <> 0 THEN RAISE EXCEPTION 'supplier role resolved CADAS entity'; END IF;
END $$;
RESET ROLE;

-- UNIQUE(division_id) prevents re-mapping the same division.
DO $$
BEGIN
  INSERT INTO core.legal_entities(division_id, legal_name, tax_identifier)
  SELECT id,'Duplicate','00' FROM core.divisions WHERE code='supplier_alkes';
  RAISE EXCEPTION 'duplicate division mapping unexpectedly succeeded';
EXCEPTION WHEN unique_violation THEN NULL;
END $$;

ROLLBACK;
