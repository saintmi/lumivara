DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='alkes' AND table_name='quarantine_events'
          AND column_name='disposition'
    ) THEN
        RAISE EXCEPTION 'quarantine disposition column is missing';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid='alkes.quarantine_events'::regclass
          AND conname='quarantine_events_disposition_check'
    ) THEN
        RAISE EXCEPTION 'quarantine disposition constraint is missing';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgrelid='alkes.quarantine_events'::regclass
          AND tgname='trg_apply_quarantine_release' AND NOT tgisinternal
    ) THEN
        RAISE EXCEPTION 'quarantine release trigger is missing';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgrelid='alkes.qc_inspections'::regclass
          AND tgname='trg_apply_qc_disposition' AND NOT tgisinternal
    ) THEN
        RAISE EXCEPTION 'QC disposition trigger is missing';
    END IF;
END
$$;
