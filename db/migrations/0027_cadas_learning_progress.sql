BEGIN;

-- 0027_cadas_learning_progress.sql
-- Division-scoped learning progress, attached to an existing enrollment.
-- No score/grade is inferred: this records tutor/administrator supplied progress
-- state and percentage against a stable activity key.

CREATE TABLE cadas.learning_progress (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  division_id uuid NOT NULL,
  enrollment_id uuid NOT NULL,
  student_id uuid NOT NULL,
  session_id uuid,
  progress_key text NOT NULL CHECK (length(trim(progress_key)) BETWEEN 1 AND 100),
  title text NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 200),
  status text NOT NULL DEFAULT 'in_progress'
    CHECK (status IN ('not_started','in_progress','completed','needs_support')),
  progress_percent smallint NOT NULL DEFAULT 0 CHECK (progress_percent BETWEEN 0 AND 100),
  evidence_reference text CHECK (
    evidence_reference IS NULL OR length(trim(evidence_reference)) BETWEEN 1 AND 500
  ),
  notes text CHECK (notes IS NULL OR length(notes) <= 2000),
  recorded_by_subject text NOT NULL CHECK (length(trim(recorded_by_subject)) BETWEEN 1 AND 200),
  recorded_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (division_id,id),
  UNIQUE (division_id,enrollment_id,progress_key),
  FOREIGN KEY (division_id,enrollment_id)
    REFERENCES cadas.student_enrollments(division_id,id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id,student_id)
    REFERENCES cadas.students(division_id,id) ON DELETE RESTRICT,
  FOREIGN KEY (division_id,session_id)
    REFERENCES cadas.class_sessions(division_id,id) ON DELETE RESTRICT,
  CHECK (
    (status <> 'completed' OR progress_percent = 100)
    AND (status <> 'not_started' OR progress_percent = 0)
    AND (status <> 'in_progress' OR progress_percent BETWEEN 1 AND 99)
  )
);

CREATE OR REPLACE FUNCTION cadas.validate_learning_progress()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  enrollment_student uuid;
  enrollment_group uuid;
  enrollment_status text;
  session_group uuid;
  session_date date;
  enrollment_start date;
  enrollment_end date;
BEGIN
  SELECT student_id,class_group_id,status,start_date,end_date
    INTO enrollment_student,enrollment_group,enrollment_status,enrollment_start,enrollment_end
  FROM cadas.student_enrollments
  WHERE division_id=NEW.division_id AND id=NEW.enrollment_id;

  IF enrollment_student IS NULL OR enrollment_student<>NEW.student_id THEN
    RAISE EXCEPTION 'Learning progress student must match the enrollment';
  END IF;
  IF enrollment_status NOT IN ('active','completed') THEN
    RAISE EXCEPTION 'Learning progress requires an active or completed enrollment';
  END IF;

  IF NEW.session_id IS NOT NULL THEN
    SELECT class_group_id,scheduled_start::date
      INTO session_group,session_date
    FROM cadas.class_sessions
    WHERE division_id=NEW.division_id AND id=NEW.session_id
      AND status<>'cancelled';

    IF session_group IS NULL OR enrollment_group IS NULL OR session_group<>enrollment_group THEN
      RAISE EXCEPTION 'Learning progress session must belong to the enrollment class group';
    END IF;
    IF session_date<enrollment_start OR (enrollment_end IS NOT NULL AND session_date>enrollment_end) THEN
      RAISE EXCEPTION 'Learning progress session is outside the enrollment period';
    END IF;
  END IF;

  NEW.updated_at := now();
  RETURN NEW;
END $$;

CREATE TRIGGER trg_validate_learning_progress
BEFORE INSERT OR UPDATE ON cadas.learning_progress
FOR EACH ROW EXECUTE FUNCTION cadas.validate_learning_progress();

CREATE INDEX idx_cadas_learning_progress_student
  ON cadas.learning_progress(division_id,student_id,recorded_at DESC);
CREATE INDEX idx_cadas_learning_progress_enrollment
  ON cadas.learning_progress(division_id,enrollment_id,updated_at DESC);

ALTER TABLE cadas.learning_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE cadas.learning_progress FORCE ROW LEVEL SECURITY;
CREATE POLICY division_runtime_scope ON cadas.learning_progress
  FOR ALL
  USING (
    current_user='lumivara_cadas_runtime'
    AND division_id=(SELECT id FROM core.divisions WHERE code='cadas')
  )
  WITH CHECK (
    current_user='lumivara_cadas_runtime'
    AND division_id=(SELECT id FROM core.divisions WHERE code='cadas')
  );
CREATE POLICY owner_read_scope ON cadas.learning_progress
  FOR SELECT USING (current_user='lumivara_owner_readonly');

GRANT SELECT,INSERT,UPDATE ON cadas.learning_progress TO lumivara_cadas_runtime;
GRANT SELECT ON cadas.learning_progress TO lumivara_owner_readonly;

INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0027_cadas_learning_progress','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;

COMMIT;
