\set ON_ERROR_STOP on
DO $$
DECLARE owner_memberships integer; mfa_rows integer;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = 'lumivara_owner_auth_runtime' AND rolcanlogin = false
    ) THEN
        RAISE EXCEPTION 'Owner authentication runtime role must exist and be NOLOGIN';
    END IF;

    -- No owner subject, email, or membership is fabricated by migrations.
    SELECT count(*) INTO owner_memberships
    FROM core.division_memberships WHERE role_code = 'owner';
    IF owner_memberships <> 0 THEN
        RAISE EXCEPTION 'Clean database must not contain fabricated Owner memberships';
    END IF;

    IF to_regclass('auth.owner_mfa_credentials') IS NULL
       OR to_regclass('auth.owner_mfa_recovery_codes') IS NULL THEN
        RAISE EXCEPTION 'Owner MFA tables are missing';
    END IF;
    SELECT count(*) INTO mfa_rows FROM auth.owner_mfa_credentials;
    IF mfa_rows <> 0 THEN
        RAISE EXCEPTION 'Clean database must not contain fabricated MFA credentials';
    END IF;
    IF NOT (SELECT relrowsecurity AND relforcerowsecurity
            FROM pg_class WHERE oid='auth.owner_mfa_credentials'::regclass) THEN
        RAISE EXCEPTION 'Owner MFA credentials must enforce RLS';
    END IF;
END
$$;
