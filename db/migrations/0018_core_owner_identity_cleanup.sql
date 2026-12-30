BEGIN;
-- Preserve the canonical Owner registration created by migration 0010.
-- The production Owner confirmed that koenbroto@gmail.com is the intended
-- account. Never delete or replace this identity as part of schema migration.
DO $$
DECLARE
  owner_id uuid;
  owner_active boolean;
  owner_membership_count integer;
BEGIN
  SELECT id, is_active
    INTO owner_id, owner_active
  FROM core.app_users
  WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
    AND lower(email) = 'koenbroto@gmail.com'
  FOR UPDATE;

  IF owner_id IS NULL THEN
    RAISE EXCEPTION 'Refusing migration: canonical Owner koenbroto@gmail.com is missing';
  END IF;

  IF owner_id IS NOT NULL THEN
    SELECT count(DISTINCT d.code)
      INTO owner_membership_count
    FROM core.division_memberships m
    JOIN core.divisions d ON d.id = m.division_id
    WHERE m.user_id = owner_id
      AND m.role_code = 'owner'
      AND d.code IN ('supplier_alkes', 'cadas');

    IF NOT owner_active OR owner_membership_count <> 2 THEN
      RAISE EXCEPTION 'Refusing migration: canonical Owner koenbroto@gmail.com must remain active with Owner membership in Supplier Alkes and CADAS';
    END IF;
  END IF;
END $$;

INSERT INTO core.schema_migrations(version, checksum_sha256)
VALUES('0018_core_owner_identity_cleanup','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
