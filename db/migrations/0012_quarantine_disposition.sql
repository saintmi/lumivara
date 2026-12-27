-- Enforce QC-aware quarantine state transitions and explicit release/rejection disposition.
BEGIN;

ALTER TABLE alkes.quarantine_events
    ADD COLUMN IF NOT EXISTS disposition text NOT NULL DEFAULT 'released';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'quarantine_events_disposition_check'
          AND conrelid = 'alkes.quarantine_events'::regclass
    ) THEN
        ALTER TABLE alkes.quarantine_events
            ADD CONSTRAINT quarantine_events_disposition_check
            CHECK (disposition IN ('released', 'rejected'));
    END IF;
END
$$;

CREATE OR REPLACE FUNCTION alkes.apply_quarantine_release()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    restored_state text;
BEGIN
    IF OLD.released_at IS NULL AND NEW.released_at IS NOT NULL THEN
        IF NEW.disposition = 'rejected' THEN
            restored_state := 'rejected';
        ELSE
            restored_state := NEW.prior_state;
        END IF;
        IF restored_state IS NULL THEN
            RAISE EXCEPTION 'Quarantine event has no restorable prior state';
        END IF;
        IF NEW.batch_id IS NOT NULL THEN
            UPDATE alkes.inventory_batches
            SET quality_state = restored_state
            WHERE division_id = NEW.division_id AND id = NEW.batch_id;
        ELSE
            UPDATE alkes.serial_units
            SET lifecycle_state = restored_state
            WHERE division_id = NEW.division_id AND id = NEW.serial_unit_id;
        END IF;
    END IF;
    RETURN NEW;
END
$$;

DROP TRIGGER IF EXISTS trg_apply_quarantine_release ON alkes.quarantine_events;
CREATE TRIGGER trg_apply_quarantine_release
AFTER UPDATE OF released_at ON alkes.quarantine_events
FOR EACH ROW EXECUTE FUNCTION alkes.apply_quarantine_release();

CREATE OR REPLACE FUNCTION alkes.apply_qc_disposition()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    has_open_quarantine boolean;
BEGIN
    IF NEW.batch_id IS NOT NULL THEN
        SELECT EXISTS (
            SELECT 1 FROM alkes.quarantine_events
            WHERE division_id = NEW.division_id
              AND batch_id = NEW.batch_id
              AND released_at IS NULL
        ) INTO has_open_quarantine;

        IF NEW.result = 'quarantined' THEN
            IF NOT has_open_quarantine THEN
                INSERT INTO alkes.quarantine_events
                  (division_id,batch_id,reason_code,reason_detail,opened_by_subject,prior_state)
                VALUES
                  (NEW.division_id,NEW.batch_id,'QC_RESULT',
                   COALESCE(NULLIF(btrim(NEW.notes),''),'QC disposition requires quarantine'),
                   NEW.inspected_by_subject,'released');
            END IF;
        ELSIF NEW.result = 'rejected' AND has_open_quarantine THEN
            UPDATE alkes.quarantine_events
            SET disposition='rejected',
                released_by_subject=NEW.inspected_by_subject,
                released_at=now(),
                release_notes=COALESCE(NULLIF(btrim(NEW.notes),''),'Rejected by QC')
            WHERE division_id=NEW.division_id
              AND batch_id=NEW.batch_id
              AND released_at IS NULL;
        ELSE
            UPDATE alkes.inventory_batches
            SET quality_state = CASE
                WHEN NEW.result='accepted' AND has_open_quarantine THEN 'quarantine'
                WHEN NEW.result='accepted' THEN 'released'
                WHEN NEW.result='quarantined' THEN 'quarantine'
                ELSE 'rejected'
            END
            WHERE division_id=NEW.division_id AND id=NEW.batch_id;
        END IF;
    END IF;

    IF NEW.serial_unit_id IS NOT NULL THEN
        SELECT EXISTS (
            SELECT 1 FROM alkes.quarantine_events
            WHERE division_id = NEW.division_id
              AND serial_unit_id = NEW.serial_unit_id
              AND released_at IS NULL
        ) INTO has_open_quarantine;

        IF NEW.result = 'quarantined' THEN
            IF NOT has_open_quarantine THEN
                INSERT INTO alkes.quarantine_events
                  (division_id,serial_unit_id,reason_code,reason_detail,opened_by_subject,prior_state)
                VALUES
                  (NEW.division_id,NEW.serial_unit_id,'QC_RESULT',
                   COALESCE(NEW.notes,'QC disposition requires quarantine'),
                   NEW.inspected_by_subject,'available');
            END IF;
        ELSIF NEW.result = 'rejected' AND has_open_quarantine THEN
            UPDATE alkes.quarantine_events
            SET disposition='rejected',
                released_by_subject=NEW.inspected_by_subject,
                released_at=now(),
                release_notes=COALESCE(NEW.notes,'Rejected by QC')
            WHERE division_id=NEW.division_id
              AND serial_unit_id=NEW.serial_unit_id
              AND released_at IS NULL;
        ELSE
            UPDATE alkes.serial_units
            SET lifecycle_state = CASE
                WHEN NEW.result='accepted' AND has_open_quarantine THEN 'quarantine'
                WHEN NEW.result='accepted' THEN 'available'
                WHEN NEW.result='quarantined' THEN 'quarantine'
                ELSE 'rejected'
            END
            WHERE division_id=NEW.division_id AND id=NEW.serial_unit_id;
        END IF;
    END IF;
    RETURN NEW;
END
$$;

INSERT INTO core.schema_migrations (version, checksum_sha256)
VALUES ('0012_quarantine_disposition', 'pending')
ON CONFLICT (version) DO NOTHING;

COMMIT;
