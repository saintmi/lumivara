\set ON_ERROR_STOP on
BEGIN;
-- Verify complete MFA database privilege boundaries.
--
-- lumivara_owner_auth_runtime must have the minimum privileges for the full
-- MFA workflow:
--   Enrollment:    INSERT into both tables
--   Confirmation:  UPDATE owner_mfa_credentials (enabled, secret_ciphertext)
--   Verification:  UPDATE owner_mfa_credentials (last_verified_at)
--   Recovery code: UPDATE owner_mfa_recovery_codes (used_at)
--
-- Other runtime roles must have NO access to MFA tables or columns.

DO $$
DECLARE
  -- owner_auth_runtime privileges on credentials table
  cred_select boolean; cred_insert boolean; cred_update boolean; cred_delete boolean;
  -- owner_auth_runtime privileges on recovery_codes table
  rec_select boolean; rec_insert boolean; rec_update boolean; rec_delete boolean;
  -- Non-owner roles: any access on credentials table
  supplier_any boolean; cadas_any boolean; readonly_any boolean;
  -- Column-level: non-owner cannot select secret_ciphertext
  supplier_secret boolean; cadas_secret boolean;
  -- Column-level: non-owner cannot select code_hash
  supplier_code boolean; cadas_code boolean;
BEGIN
  -- owner_auth_runtime: SELECT on auth.owner_mfa_credentials
  SELECT has_table_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_credentials', 'SELECT')
   INTO cred_select;
  IF NOT cred_select THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks SELECT on auth.owner_mfa_credentials';
  END IF;

  -- owner_auth_runtime: INSERT on auth.owner_mfa_credentials
  SELECT has_table_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_credentials', 'INSERT')
   INTO cred_insert;
  IF NOT cred_insert THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks INSERT on auth.owner_mfa_credentials';
  END IF;

  -- owner_auth_runtime: UPDATE on auth.owner_mfa_credentials
  SELECT has_table_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_credentials', 'UPDATE')
   INTO cred_update;
  IF NOT cred_update THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks UPDATE on auth.owner_mfa_credentials';
  END IF;

  -- owner_auth_runtime: SELECT on auth.owner_mfa_recovery_codes
  SELECT has_table_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_recovery_codes', 'SELECT')
   INTO rec_select;
  IF NOT rec_select THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks SELECT on auth.owner_mfa_recovery_codes';
  END IF;

  -- owner_auth_runtime: INSERT on auth.owner_mfa_recovery_codes
  SELECT has_table_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_recovery_codes', 'INSERT')
   INTO rec_insert;
  IF NOT rec_insert THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks INSERT on auth.owner_mfa_recovery_codes';
  END IF;

  -- owner_auth_runtime: UPDATE on auth.owner_mfa_recovery_codes
  SELECT has_table_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_recovery_codes', 'UPDATE')
   INTO rec_update;
  IF NOT rec_update THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks UPDATE on auth.owner_mfa_recovery_codes';
  END IF;

  -- Non-owner roles: no access on auth.owner_mfa_credentials
  SELECT has_table_privilege('lumivara_supplier_alkes_runtime', 'auth.owner_mfa_credentials', 'INSERT,UPDATE,DELETE,SELECT')
   INTO supplier_any;
  IF supplier_any THEN
    RAISE EXCEPTION 'lumivara_supplier_alkes_runtime must not access auth.owner_mfa_credentials';
  END IF;

  SELECT has_table_privilege('lumivara_cadas_runtime', 'auth.owner_mfa_credentials', 'INSERT,UPDATE,DELETE,SELECT')
   INTO cadas_any;
  IF cadas_any THEN
    RAISE EXCEPTION 'lumivara_cadas_runtime must not access auth.owner_mfa_credentials';
  END IF;

  SELECT has_table_privilege('lumivara_owner_readonly', 'auth.owner_mfa_credentials', 'INSERT,UPDATE,DELETE,SELECT')
   INTO readonly_any;
  IF readonly_any THEN
    RAISE EXCEPTION 'lumivara_owner_readonly must not have full access on auth.owner_mfa_credentials';
  END IF;

  -- Column-level: owner_auth_runtime can select secret_ciphertext
  SELECT has_column_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_credentials', 'secret_ciphertext', 'SELECT')
   INTO cred_select;
  IF NOT cred_select THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks SELECT on secret_ciphertext';
  END IF;

  -- Column-level: non-owner cannot select secret_ciphertext
  SELECT has_column_privilege('lumivara_supplier_alkes_runtime', 'auth.owner_mfa_credentials', 'secret_ciphertext', 'SELECT')
   INTO supplier_secret;
  IF supplier_secret THEN
    RAISE EXCEPTION 'lumivara_supplier_alkes_runtime must not select secret_ciphertext';
  END IF;

  SELECT has_column_privilege('lumivara_cadas_runtime', 'auth.owner_mfa_credentials', 'secret_ciphertext', 'SELECT')
   INTO cadas_secret;
  IF cadas_secret THEN
    RAISE EXCEPTION 'lumivara_cadas_runtime must not select secret_ciphertext';
  END IF;

  -- Column-level: owner_auth_runtime can select code_hash from recovery_codes
  SELECT has_column_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_recovery_codes', 'code_hash', 'SELECT')
   INTO rec_select;
  IF NOT rec_select THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks SELECT on code_hash';
  END IF;

  -- Column-level: non-owner cannot select code_hash
  SELECT has_column_privilege('lumivara_supplier_alkes_runtime', 'auth.owner_mfa_recovery_codes', 'code_hash', 'SELECT')
   INTO supplier_code;
  IF supplier_code THEN
    RAISE EXCEPTION 'lumivara_supplier_alkes_runtime must not select code_hash';
  END IF;

  SELECT has_column_privilege('lumivara_cadas_runtime', 'auth.owner_mfa_recovery_codes', 'code_hash', 'SELECT')
   INTO cadas_code;
  IF cadas_code THEN
    RAISE EXCEPTION 'lumivara_cadas_runtime must not select code_hash';
  END IF;
END $$;

ROLLBACK;
