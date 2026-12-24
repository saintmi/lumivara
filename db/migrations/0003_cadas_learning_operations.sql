BEGIN;
CREATE OR REPLACE FUNCTION cadas.valid_meeting_days(days smallint[])
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
 SELECT count(*)=count(DISTINCT d)
  AND count(*)=count(d)
  AND COALESCE(bool_and(d BETWEEN 1 AND 7),true)
 FROM unnest(COALESCE(days,ARRAY[]::smallint[])) AS x(d)$$;
CREATE TABLE cadas.class_groups (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 group_code text NOT NULL,
 name text NOT NULL,
 service_id uuid NOT NULL,
 tutor_id uuid,
 meeting_days smallint[] NOT NULL DEFAULT ARRAY[]::smallint[],
 start_time time,
 end_time time,
 delivery_mode text NOT NULL DEFAULT 'in_person' CHECK(delivery_mode IN ('in_person','online','hybrid')),
 capacity integer NOT NULL DEFAULT 1 CHECK(capacity>0),
 is_active boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,group_code),
 UNIQUE(division_id,id),
 UNIQUE(division_id,id,service_id),
 FOREIGN KEY(division_id,service_id) REFERENCES cadas.services(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,tutor_id) REFERENCES cadas.tutors(division_id,id) ON DELETE RESTRICT,
 CHECK((start_time IS NULL AND end_time IS NULL) OR (start_time IS NOT NULL AND end_time>start_time)),
 CHECK(cadas.valid_meeting_days(meeting_days))
);
CREATE TABLE cadas.student_enrollments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 enrollment_code text NOT NULL,
 student_id uuid NOT NULL,
 service_id uuid NOT NULL,
 class_group_id uuid,
 start_date date NOT NULL,
 end_date date,
 status text NOT NULL DEFAULT 'pending'
  CHECK(status IN ('pending','active','paused','completed','cancelled')),
 agreed_price numeric(14,2) CHECK(agreed_price IS NULL OR agreed_price>=0),
 notes text,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,enrollment_code),
 UNIQUE(division_id,id),
 FOREIGN KEY(division_id,student_id) REFERENCES cadas.students(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,service_id) REFERENCES cadas.services(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,class_group_id,service_id) REFERENCES cadas.class_groups(division_id,id,service_id) ON DELETE RESTRICT,
 CHECK(end_date IS NULL OR end_date>=start_date)
);
CREATE TABLE cadas.class_sessions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 session_code text NOT NULL,
 class_group_id uuid NOT NULL,
 scheduled_start timestamptz NOT NULL,
 scheduled_end timestamptz NOT NULL,
 status text NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled','completed','cancelled')),
 topic text,
 delivery_mode text NOT NULL CHECK(delivery_mode IN ('in_person','online','hybrid')),
 meeting_url text,
 tutor_notes text,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,session_code),
 UNIQUE(division_id,id),
 UNIQUE(division_id,class_group_id,scheduled_start),
 FOREIGN KEY(division_id,class_group_id) REFERENCES cadas.class_groups(division_id,id) ON DELETE RESTRICT,
 CHECK(scheduled_end>scheduled_start)
);
CREATE TABLE cadas.session_attendance (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 division_id uuid NOT NULL,
 session_id uuid NOT NULL,
 student_id uuid NOT NULL,
 attendance_status text NOT NULL CHECK(attendance_status IN ('present','absent','late','excused')),
 recorded_by_subject text NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT now(),
 notes text,
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(division_id,session_id,student_id),
 FOREIGN KEY(division_id,session_id) REFERENCES cadas.class_sessions(division_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(division_id,student_id) REFERENCES cadas.students(division_id,id) ON DELETE RESTRICT
);
CREATE OR REPLACE FUNCTION cadas.validate_enrollment_group()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE group_active boolean;
BEGIN
 IF NEW.class_group_id IS NOT NULL THEN
  SELECT is_active INTO group_active FROM cadas.class_groups
   WHERE division_id=NEW.division_id AND id=NEW.class_group_id AND service_id=NEW.service_id;
  IF group_active IS DISTINCT FROM true THEN
   RAISE EXCEPTION 'Enrollment class group must be active and match the selected service';
  END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_validate_enrollment_group
BEFORE INSERT OR UPDATE ON cadas.student_enrollments
FOR EACH ROW EXECUTE FUNCTION cadas.validate_enrollment_group();

CREATE OR REPLACE FUNCTION cadas.validate_session_attendance()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE group_id uuid;
DECLARE session_date date;
BEGIN
 SELECT class_group_id,scheduled_start::date INTO group_id,session_date
 FROM cadas.class_sessions WHERE division_id=NEW.division_id AND id=NEW.session_id;
 IF group_id IS NULL OR NOT EXISTS(
  SELECT 1 FROM cadas.student_enrollments e
  WHERE e.division_id=NEW.division_id AND e.student_id=NEW.student_id
   AND e.class_group_id=group_id AND e.status='active'
   AND e.start_date<=session_date AND (e.end_date IS NULL OR e.end_date>=session_date)
 ) THEN
  RAISE EXCEPTION 'Attendance requires an active enrollment in the session class group';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER trg_validate_session_attendance
BEFORE INSERT OR UPDATE ON cadas.session_attendance
FOR EACH ROW EXECUTE FUNCTION cadas.validate_session_attendance();

CREATE INDEX idx_cadas_groups_service ON cadas.class_groups(division_id,service_id,is_active);
CREATE INDEX idx_cadas_enrollments_student_status ON cadas.student_enrollments(division_id,student_id,status);
CREATE INDEX idx_cadas_sessions_group_start ON cadas.class_sessions(division_id,class_group_id,scheduled_start);
CREATE INDEX idx_cadas_attendance_student ON cadas.session_attendance(division_id,student_id,recorded_at);

DO $$
DECLARE t text; policy_expr text;
BEGIN
 FOREACH t IN ARRAY ARRAY['cadas.class_groups','cadas.student_enrollments','cadas.class_sessions','cadas.session_attendance'] LOOP
  EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY',t);
  policy_expr := $policy$ current_user='lumivara_cadas_runtime'
   AND division_id=(SELECT id FROM core.divisions WHERE code='cadas') $policy$;
  EXECUTE format('CREATE POLICY division_runtime_scope ON %s FOR ALL USING (%s) WITH CHECK (%s)',t,policy_expr,policy_expr);
  EXECUTE format('CREATE POLICY owner_read_scope ON %s FOR SELECT USING (current_user=%L)',t,'lumivara_owner_readonly');
 END LOOP;
END $$;
GRANT SELECT,INSERT,UPDATE ON cadas.class_groups,cadas.student_enrollments,cadas.class_sessions,cadas.session_attendance
 TO lumivara_cadas_runtime;
GRANT SELECT ON cadas.class_groups,cadas.student_enrollments,cadas.class_sessions,cadas.session_attendance
 TO lumivara_owner_readonly;
INSERT INTO core.schema_migrations(version,checksum_sha256)
VALUES('0003_cadas_learning_operations','recorded-by-ci')
ON CONFLICT(version) DO NOTHING;
COMMIT;
