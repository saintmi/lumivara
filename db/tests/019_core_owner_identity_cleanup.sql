\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE n integer;
BEGIN
  SELECT count(*) INTO n FROM core.app_users
  WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
     OR lower(email) = 'koenbroto@gmail.com';
  IF n <> 0 THEN RAISE EXCEPTION 'Hard-coded owner placeholder remains (% rows)', n; END IF;
  SELECT count(*) INTO n FROM core.division_memberships m
  JOIN core.app_users u ON u.id = m.user_id
  WHERE u.auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
     OR lower(u.email) = 'koenbroto@gmail.com';
  IF n <> 0 THEN RAISE EXCEPTION 'Memberships still reference owner placeholder (% rows)', n; END IF;
  IF to_regclass('auth.owner_mfa_credentials') IS NULL
     OR to_regclass('auth.owner_mfa_recovery_codes') IS NULL THEN
    RAISE EXCEPTION 'Owner MFA tables missing';
  END IF;
END $$;
ROLLBACK;
