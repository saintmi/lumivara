BEGIN;
-- Corrective migration: remove invented owner identity from migration 0010.
--
-- Migration 0010 seeded core.app_users with a hardcoded email
-- ('koenbroto@gmail.com') and auth_subject UUID ('91c47fd6-e15e-442e-9b34-9dc364e5066c').
-- This invents legal identity data that must not be hardcoded in source. Owner
-- identity is now supplied exclusively through the LUMIVARA_OWNER_EMAIL
-- deployment configuration, and owner_mfa.py fails closed (503) when that
-- configuration is absent.
--
-- This migration sets both the email and auth_subject to NULL so that no
-- invented identity remains usable. Production must provision the owner's real
-- email and auth_subject through deployment-controlled means before any owner
-- flow can succeed.
UPDATE core.app_users
SET email = NULL,
    auth_subject = NULL,
    display_name = 'Lumivara Owner (provisioning required)',
    updated_at = now()
WHERE auth_subject = '91c47fd6-e15e-442e-9b34-9dc364e5066c'
   OR email = 'koenbroto@gmail.com';

-- Division memberships created by 0010 reference the invented identity.
-- Clear them so no runtime path can bind the invented identity to either
-- division. They must be re-bound to the provisioned owner identity by the
-- deployment process.
DELETE FROM core.division_memberships
WHERE user_id IN (
    SELECT id FROM core.app_users
    WHERE auth_subject IS NULL OR email IS NULL
);

INSERT INTO core.schema_migrations(version, checksum_sha256)
VALUES('0018_core_owner_identity_cleanup','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
