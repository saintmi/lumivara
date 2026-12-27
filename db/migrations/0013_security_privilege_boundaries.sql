BEGIN;

-- Audit rows are append-only for application roles. Keep INSERT/SELECT but remove mutation.
REVOKE UPDATE ON TABLE core.audit_events
    FROM lumivara_supplier_alkes_runtime, lumivara_cadas_runtime;

-- Owner TOTP was removed from the authentication flow. Retain historical tables,
-- but remove all access from the live Owner Auth login/runtime roles.
DO $security$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lumivara_owner_auth_runtime') THEN
        EXECUTE 'REVOKE ALL PRIVILEGES ON TABLE auth.owner_mfa_credentials, auth.owner_mfa_recovery_codes FROM lumivara_owner_auth_runtime';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lumivara_owner_auth_login') THEN
        EXECUTE 'REVOKE ALL PRIVILEGES ON TABLE auth.owner_mfa_credentials, auth.owner_mfa_recovery_codes FROM lumivara_owner_auth_login';
    END IF;
END;
$security$;

INSERT INTO core.schema_migrations (version, checksum_sha256)
VALUES ('0013_security_privilege_boundaries', 'pending')
ON CONFLICT (version) DO NOTHING;

COMMIT;
