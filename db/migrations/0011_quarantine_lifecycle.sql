-- Preserve the pre-quarantine inventory state so release restores the exact prior state.
BEGIN;

ALTER TABLE alkes.quarantine_events
    ADD COLUMN IF NOT EXISTS prior_state text;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'quarantine_events_prior_state_check'
          AND conrelid = 'alkes.quarantine_events'::regclass
    ) THEN
        ALTER TABLE alkes.quarantine_events
            ADD CONSTRAINT quarantine_events_prior_state_check
            CHECK (
                prior_state IS NULL
                OR prior_state IN ('released', 'available', 'allocated', 'returned')
            );
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS quarantine_events_open_idx
    ON alkes.quarantine_events (division_id, opened_at DESC)
    WHERE released_at IS NULL;

INSERT INTO core.schema_migrations (version, checksum_sha256)
VALUES ('0011_quarantine_lifecycle', 'pending')
ON CONFLICT (version) DO NOTHING;

COMMIT;
