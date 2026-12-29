BEGIN;
-- Corrective migration: restore minimum MFA database privileges.
--
-- Migration 0013 revoked all privileges on auth.owner_mfa_credentials and
-- auth.owner_mfa_recovery_codes from lumivara_owner_auth_runtime. This
-- migration restores the minimum privileges required for the complete MFA
-- workflow:
--
--   Enrollment:    INSERT into owner_mfa_credentials and owner_mfa_recovery_codes
--   Confirmation:  UPDATE owner_mfa_credentials (enabled, secret_ciphertext)
--   Verification:  UPDATE owner_mfa_credentials (last_verified_at)
--   Recovery code: UPDATE owner_mfa_recovery_codes (used_at)
--
-- Other runtime roles (lumivara_supplier_alkes_runtime,
-- lumivara_cadas_runtime) are explicitly denied all access to these tables.
-- lumivara_owner_readonly may see is_enabled only (no secrets, no codes).

-- Explicitly deny all access from non-owner runtime roles.
REVOKE ALL ON TABLE auth.owner_mfa_credentials
    FROM lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;
REVOKE ALL ON TABLE auth.owner_mfa_recovery_codes
    FROM lumivara_supplier_alkes_runtime, lumivara_cadas_runtime, lumivara_owner_readonly;

-- Restore minimum privileges for the owner auth runtime role.
GRANT SELECT (secret_ciphertext, is_enabled, failed_attempts, locked_until, last_verified_at)
    ON TABLE auth.owner_mfa_credentials TO lumivara_owner_auth_runtime;
GRANT INSERT (user_id, secret_ciphertext, enabled, failed_attempts, locked_until, last_verified_at)
    ON TABLE auth.owner_mfa_credentials TO lumivara_owner_auth_runtime;
GRANT UPDATE (secret_ciphertext, enabled, failed_attempts, locked_until, last_verified_at)
    ON TABLE auth.owner_mfa_credentials TO lumivara_owner_auth_runtime;

GRANT SELECT (code_hash, used_at, created_at)
    ON TABLE auth.owner_mfa_recovery_codes TO lumivara_owner_auth_runtime;
GRANT INSERT (id, user_id, code_hash, used_at, created_at)
    ON TABLE auth.owner_mfa_recovery_codes TO lumivara_owner_auth_runtime;
GRANT UPDATE (used_at)
    ON TABLE auth.owner_mfa_recovery_codes TO lumivara_owner_auth_runtime;

-- Owner read-only role may see that MFA exists (enabled flag only) but not
-- secrets or recovery codes.
GRANT SELECT (is_enabled, last_verified_at)
    ON TABLE auth.owner_mfa_credentials TO lumivara_owner_readonly;

INSERT INTO core.schema_migrations(version, checksum_sha256)
VALUES('0019_core_mfa_privilege_restore','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
