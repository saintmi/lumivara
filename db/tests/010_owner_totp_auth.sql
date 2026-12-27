DO $$
DECLARE
    owner_id uuid;
    owner_memberships integer;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = 'lumivara_owner_auth_runtime'
          AND rolcanlogin = false
    ) THEN
        RAISE EXCEPTION 'Owner authentication runtime role must exist and be NOLOGIN';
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
