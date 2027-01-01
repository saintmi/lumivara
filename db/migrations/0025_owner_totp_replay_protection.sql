BEGIN;

-- Prevent a valid TOTP time-step from being accepted more than once.
-- The API locks the credential row and advances this marker atomically.
ALTER TABLE auth.owner_mfa_credentials
  ADD COLUMN last_totp_step bigint;

INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0025_owner_totp_replay_protection','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;

COMMIT;
