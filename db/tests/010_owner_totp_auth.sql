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

    -- The canonical Owner must be preserved with access to both legal entities.
    SELECT count(DISTINCT d.code) INTO owner_memberships
    FROM core.app_users u
    JOIN core.division_memberships m ON m.user_id = u.id
    JOIN core.divisions d ON d.id = m.division_id
    WHERE u.auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
      AND lower(u.email) = 'koenbroto@gmail.com'
      AND u.is_active
      AND m.role_code = 'owner'
      AND d.code IN ('supplier_alkes', 'cadas');
    IF owner_memberships <> 2 THEN
        RAISE EXCEPTION 'Canonical Owner must remain active with Owner membership in both legal entities; found %', owner_memberships;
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
