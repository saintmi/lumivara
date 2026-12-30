BEGIN;
-- Remove only the exact placeholder pair inserted by migration 0010.
-- Never null NOT NULL identity columns or touch a partially changed account.
-- Preserve audit history; require manual review if referenced by an audit event.
DO $$
DECLARE placeholder_id uuid;
BEGIN
  SELECT id INTO placeholder_id FROM core.app_users
  WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
    AND lower(email) = 'koenbroto@gmail.com'
  FOR UPDATE;
  IF placeholder_id IS NOT NULL THEN
    -- Fail closed: never remove the only active Owner identity. A replacement
    -- must already be active and hold Owner membership in both legal entities.
    IF NOT EXISTS (
      SELECT 1
      FROM core.app_users replacement
      JOIN core.division_memberships alkes_membership
        ON alkes_membership.user_id = replacement.id
       AND alkes_membership.role_code = 'owner'
      JOIN core.divisions alkes_division
        ON alkes_division.id = alkes_membership.division_id
       AND alkes_division.code = 'supplier_alkes'
      JOIN core.division_memberships cadas_membership
        ON cadas_membership.user_id = replacement.id
       AND cadas_membership.role_code = 'owner'
      JOIN core.divisions cadas_division
        ON cadas_division.id = cadas_membership.division_id
       AND cadas_division.code = 'cadas'
      WHERE replacement.id <> placeholder_id
        AND replacement.is_active
    ) THEN
      RAISE EXCEPTION 'Refusing to remove Owner placeholder: an active replacement Owner must be provisioned for both legal entities first';
    END IF;
    IF EXISTS (SELECT 1 FROM core.audit_events WHERE actor_user_id = placeholder_id) THEN
      RAISE EXCEPTION 'Owner placeholder is referenced by audit_events; manual identity-preserving remediation required';
    END IF;
    DELETE FROM auth.owner_mfa_recovery_codes WHERE user_id = placeholder_id;
    DELETE FROM auth.owner_mfa_credentials WHERE user_id = placeholder_id;
    DELETE FROM core.division_memberships WHERE user_id = placeholder_id;
    DELETE FROM core.app_users WHERE id = placeholder_id;
  END IF;
END $$;
INSERT INTO core.schema_migrations(version, checksum_sha256)
VALUES('0018_core_owner_identity_cleanup','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
