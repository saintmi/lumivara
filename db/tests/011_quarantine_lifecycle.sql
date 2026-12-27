DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'alkes'
          AND table_name = 'quarantine_events'
          AND column_name = 'prior_state'
    ) THEN
        RAISE EXCEPTION 'quarantine prior_state column is missing';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'alkes.quarantine_events'::regclass
          AND conname = 'quarantine_events_prior_state_check'
    ) THEN
        RAISE EXCEPTION 'quarantine prior_state constraint is missing';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes
        WHERE schemaname = 'alkes'
          AND tablename = 'quarantine_events'
          AND indexname = 'quarantine_events_open_idx'
    ) THEN
        RAISE EXCEPTION 'open quarantine index is missing';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_class
        WHERE oid = 'alkes.quarantine_events'::regclass
          AND relrowsecurity AND relforcerowsecurity
    ) THEN
        RAISE EXCEPTION 'quarantine events must retain forced RLS';
    END IF;
END
$$;
