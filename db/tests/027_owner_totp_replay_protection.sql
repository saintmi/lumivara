\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema='auth'
      AND table_name='owner_mfa_credentials'
      AND column_name='last_totp_step'
      AND data_type='bigint'
  ) THEN
    RAISE EXCEPTION 'Owner MFA TOTP replay marker is missing';
  END IF;

  IF NOT has_column_privilege(
    'lumivara_owner_auth_runtime',
    'auth.owner_mfa_credentials',
    'last_totp_step',
    'UPDATE'
  ) THEN
    RAISE EXCEPTION 'Owner auth runtime cannot persist TOTP replay marker';
  END IF;

  IF has_column_privilege(
    'lumivara_supplier_alkes_runtime',
    'auth.owner_mfa_credentials',
    'last_totp_step',
    'UPDATE'
  ) OR has_column_privilege(
    'lumivara_cadas_runtime',
    'auth.owner_mfa_credentials',
    'last_totp_step',
    'UPDATE'
  ) THEN
    RAISE EXCEPTION 'Division runtime role can modify Owner MFA replay marker';
  END IF;
END $$;
ROLLBACK;
