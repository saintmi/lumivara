DO $$
DECLARE
    owner_id uuid;
    owner_memberships integer;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lumivara_owner_auth_runtime') THEN
        RAISE EXCEPTION 'Owner authentication runtime role is missing';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'auth' AND c.relname = 'owner_mfa_credentials'
          AND c.relrowsecurity AND c.relforcerowsecurity
    ) THEN
        RAISE EXCEPTION 'Owner MFA credentials table must force RLS';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'auth' AND c.relname = 'owner_mfa_recovery_codes'
          AND c.relrowsecurity AND c.relforcerowsecurity
    ) THEN
        RAISE EXCEPTION 'Owner recovery codes table must force RLS';
    END IF;
    SELECT id INTO owner_id FROM core.app_users
    WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
      AND lower(email) = 'koenbroto@gmail.com'
      AND is_active;
    IF owner_id IS NULL THEN
        RAISE EXCEPTION 'Provisioned Owner identity is missing';
    END IF;
    SELECT count(*) INTO owner_memberships
    FROM core.division_memberships
    WHERE user_id = owner_id AND role_code = 'owner';
    IF owner_memberships <> 2 THEN
        RAISE EXCEPTION 'Owner must have exactly two division memberships';
    END IF;
END
$$;
