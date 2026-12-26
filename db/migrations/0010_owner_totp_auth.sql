BEGIN;

CREATE SCHEMA IF NOT EXISTS auth;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lumivara_owner_auth_runtime') THEN
        CREATE ROLE lumivara_owner_auth_runtime NOLOGIN;
    END IF;
END
$$;

INSERT INTO core.app_users (auth_subject, email, display_name, is_active)
VALUES (
    '91c47fd6-e15e-442e-9b34-9dc364e5066c',
    'koenbroto@gmail.com',
    'Lumivara Owner',
    true
)
ON CONFLICT (auth_subject) DO UPDATE
SET email = EXCLUDED.email,
    display_name = EXCLUDED.display_name,
    is_active = true,
    updated_at = now();

INSERT INTO core.division_memberships (user_id, division_id, role_code)
SELECT u.id, d.id, 'owner'
FROM core.app_users u
CROSS JOIN core.divisions d
WHERE lower(u.email) = 'koenbroto@gmail.com'
  AND d.code IN ('supplier_alkes', 'cadas')
ON CONFLICT (user_id, division_id) DO UPDATE
SET role_code = 'owner';

CREATE TABLE auth.owner_mfa_credentials (
    user_id uuid PRIMARY KEY REFERENCES core.app_users(id) ON DELETE RESTRICT,
    secret_ciphertext bytea NOT NULL,
    enabled boolean NOT NULL DEFAULT false,
    failed_attempts integer NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until timestamptz,
    last_verified_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE auth.owner_mfa_recovery_codes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES core.app_users(id) ON DELETE RESTRICT,
    code_hash text NOT NULL,
    used_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, code_hash)
);

ALTER TABLE auth.owner_mfa_credentials ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth.owner_mfa_credentials FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_auth_runtime_all ON auth.owner_mfa_credentials
    FOR ALL USING (current_user = 'lumivara_owner_auth_runtime')
    WITH CHECK (current_user = 'lumivara_owner_auth_runtime');

ALTER TABLE auth.owner_mfa_recovery_codes ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth.owner_mfa_recovery_codes FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_auth_runtime_all ON auth.owner_mfa_recovery_codes
    FOR ALL USING (current_user = 'lumivara_owner_auth_runtime')
    WITH CHECK (current_user = 'lumivara_owner_auth_runtime');

DROP POLICY IF EXISTS app_user_owner_auth_read ON core.app_users;
CREATE POLICY app_user_owner_auth_read ON core.app_users
    FOR SELECT USING (current_user = 'lumivara_owner_auth_runtime');

DROP POLICY IF EXISTS membership_owner_auth_read ON core.division_memberships;
CREATE POLICY membership_owner_auth_read ON core.division_memberships
    FOR SELECT USING (current_user = 'lumivara_owner_auth_runtime');

GRANT USAGE ON SCHEMA auth, core TO lumivara_owner_auth_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON auth.owner_mfa_credentials, auth.owner_mfa_recovery_codes
    TO lumivara_owner_auth_runtime;
GRANT SELECT ON core.app_users, core.division_memberships, core.divisions
    TO lumivara_owner_auth_runtime;

INSERT INTO core.schema_migrations (version, checksum_sha256)
VALUES ('0010_owner_totp_auth', 'recorded-by-ci')
ON CONFLICT (version) DO NOTHING;

COMMIT;
