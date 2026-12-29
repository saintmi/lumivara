\set ON_ERROR_STOP on
BEGIN;
-- Verify that no invented owner identity remains in the database.
-- Migration 0010 seeded a hardcoded email ('koenbroto@gmail.com') and auth
-- subject UUID; migration 0019 must have cleared the email to NULL.

DO $$
DECLARE owner_email text; owner_count integer;
BEGIN
  SELECT count(*) INTO owner_count FROM core.app_users
   WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c';
  IF owner_count <> 1 THEN
    RAISE EXCEPTION 'Expected exactly one owner auth_subject row, found %', owner_count;
  END IF;

  SELECT email INTO owner_email FROM core.app_users
   WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c';
  IF owner_email IS NOT NULL THEN
    RAISE EXCEPTION 'Owner email must be NULL (invented identity removed), found: %', owner_email;
  END IF;
END $$;

-- Verify owner_mfa tables exist (created by migration 0010).
DO $$
DECLARE cred_count integer; rec_count integer;
BEGIN
  SELECT count(*) INTO cred_count FROM information_schema.tables
   WHERE table_schema='auth' AND table_name='owner_mfa_credentials';
  IF cred_count <> 1 THEN
    RAISE EXCEPTION 'auth.owner_mfa_credentials table missing';
  END IF;
  SELECT count(*) INTO rec_count FROM information_schema.tables
   WHERE table_schema='auth' AND table_name='owner_mfa_recovery_codes';
  IF rec_count <> 1 THEN
    RAISE EXCEPTION 'auth.owner_mfa_recovery_codes table missing';
  END IF;
END $$;

ROLLBACK;
