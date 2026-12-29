\set ON_ERROR_STOP on
BEGIN;
-- Verify that no invented owner identity remains usable in the database.
-- Migration 0010 seeded a hardcoded email ('koenbroto@gmail.com') and auth
-- subject UUID ('91c47fd6-e15e-442e-9b34-9dc364e5066c'); migration 0018 must
-- have cleared both so no invented identity can bind to either division.

DO $$
DECLARE owner_count integer; owner_email text; owner_subject text;
DECLARE membership_count integer;
BEGIN
  -- Exactly one row for the invented auth_subject must exist (not deleted,
  -- because historical migrations must not delete data).
  SELECT count(*) INTO owner_count FROM core.app_users
   WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c';
  IF owner_count <> 1 THEN
    RAISE EXCEPTION 'Expected exactly one owner auth_subject row, found %', owner_count;
  END IF;

  -- Both email and auth_subject must be NULL (invented identity removed).
  SELECT email, auth_subject INTO owner_email, owner_subject FROM core.app_users
   WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c';
  IF owner_email IS NOT NULL THEN
    RAISE EXCEPTION 'Owner email must be NULL (invented identity removed), found: %', owner_email;
  END IF;
  IF owner_subject IS NOT NULL THEN
    RAISE EXCEPTION 'Owner auth_subject must be NULL (invented identity removed), found: %', owner_subject;
  END IF;

  -- No division memberships may bind the invented identity to either division.
  SELECT count(*) INTO membership_count FROM core.division_memberships m
   JOIN core.app_users u ON u.id = m.user_id
   WHERE u.auth_subject IS NULL AND u.email IS NULL;
  IF membership_count <> 0 THEN
    RAISE EXCEPTION 'Division memberships must be cleared for invented identity, found %', membership_count;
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
