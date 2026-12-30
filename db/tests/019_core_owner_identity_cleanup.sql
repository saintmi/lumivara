\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE
  owner_id uuid;
  n integer;
BEGIN
  SELECT id INTO owner_id
  FROM core.app_users
  WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
    AND lower(email) = 'koenbroto@gmail.com'
    AND is_active;
  IF owner_id IS NULL THEN
    RAISE EXCEPTION 'Canonical Owner registration koenbroto@gmail.com is missing or inactive';
  END IF;

  SELECT count(DISTINCT d.code) INTO n
  FROM core.division_memberships m
  JOIN core.divisions d ON d.id=m.division_id
  WHERE m.user_id=owner_id
    AND m.role_code='owner'
    AND d.code IN ('supplier_alkes','cadas');
  IF n <> 2 THEN
    RAISE EXCEPTION 'Canonical Owner must retain Owner membership in both legal entities; found %', n;
  END IF;

  IF to_regclass('auth.owner_mfa_credentials') IS NULL
     OR to_regclass('auth.owner_mfa_recovery_codes') IS NULL THEN
    RAISE EXCEPTION 'Owner MFA tables missing';
  END IF;
END $$;
ROLLBACK;
