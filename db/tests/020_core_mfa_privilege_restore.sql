\set ON_ERROR_STOP on
BEGIN;
-- Verify MFA database privilege boundaries.
--
-- lumivara_owner_auth_runtime must have minimum SELECT on MFA secret columns.
-- Other runtime roles must have NO access to MFA tables.

DO $$
DECLARE owner_auth_has_select boolean;
DECLARE supplier_has_access boolean;
DECLARE cadas_has_access boolean;
DECLARE readonly_has_access boolean;
BEGIN
  -- owner_auth_runtime can select secret_ciphertext from owner_mfa_credentials
  SELECT has_table_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_credentials', 'SELECT')
   INTO owner_auth_has_select;
  IF NOT owner_auth_has_select THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks SELECT on auth.owner_mfa_credentials';
  END IF;

  -- Non-owner roles must not have any access
  SELECT has_table_privilege('lumivara_supplier_alkes_runtime', 'auth.owner_mfa_credentials', 'INSERT,UPDATE,DELETE,SELECT,TRUNCATE,REFERENCES,TRIGGER')
   INTO supplier_has_access;
  IF supplier_has_access THEN
    RAISE EXCEPTION 'lumivara_supplier_alkes_runtime must not access auth.owner_mfa_credentials';
  END IF;

  SELECT has_table_privilege('lumivara_cadas_runtime', 'auth.owner_mfa_credentials', 'INSERT,UPDATE,DELETE,SELECT,TRUNCATE,REFERENCES,TRIGGER')
   INTO cadas_has_access;
  IF cadas_has_access THEN
    RAISE EXCEPTION 'lumivara_cadas_runtime must not access auth.owner_mfa_credentials';
  END IF;

  SELECT has_table_privilege('lumivara_owner_readonly', 'auth.owner_mfa_credentials', 'INSERT,UPDATE,DELETE,SELECT,TRUNCATE,REFERENCES,TRIGGER')
   INTO readonly_has_access;
  -- owner_readonly may have SELECT on is_enabled only, not full access
  IF readonly_has_access THEN
    RAISE EXCEPTION 'lumivara_owner_readonly must not have full access on auth.owner_mfa_credentials';
  END IF;
END $$;

-- Verify column-level privilege on secret_ciphertext (the actual TOTP secret).
DO $$
DECLARE has_secret_select boolean;
BEGIN
  SELECT has_column_privilege('lumivara_owner_auth_runtime', 'auth.owner_mfa_credentials', 'secret_ciphertext', 'SELECT')
   INTO has_secret_select;
  IF NOT has_secret_select THEN
    RAISE EXCEPTION 'lumivara_owner_auth_runtime lacks SELECT on secret_ciphertext';
  END IF;
END $$;

-- Verify non-owner roles cannot select secret_ciphertext.
DO $$
DECLARE supplier_secret boolean; DECLARE cadas_secret boolean;
BEGIN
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
END $$;

ROLLBACK;
