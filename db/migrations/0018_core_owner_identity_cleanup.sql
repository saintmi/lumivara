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
