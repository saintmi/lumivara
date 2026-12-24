\set ON_ERROR_STOP on
BEGIN;
DO $$
DECLARE division uuid; student uuid; tutor uuid; service uuid; grp uuid; enrollment uuid; session_id uuid;
BEGIN
 SELECT id INTO division FROM core.divisions WHERE code='cadas';
 INSERT INTO cadas.students(division_id,student_code,full_name) VALUES(division,'CI-STU-001','CI Student') RETURNING id INTO student;
 INSERT INTO cadas.tutors(division_id,tutor_code,full_name) VALUES(division,'CI-TUTOR-001','CI Tutor') RETURNING id INTO tutor;
 INSERT INTO cadas.services(division_id,service_code,name,subject_name,default_price) VALUES(division,'CI-SVC-001','CI Mathematics','Mathematics',100000) RETURNING id INTO service;
 INSERT INTO cadas.class_groups(division_id,group_code,name,service_id,tutor_id,meeting_days,start_time,end_time)
 VALUES(division,'CI-GROUP-001','CI Grade 9',service,tutor,ARRAY[1,3,5]::smallint[],'16:00','17:00') RETURNING id INTO grp;
 INSERT INTO cadas.student_enrollments(division_id,enrollment_code,student_id,service_id,class_group_id,start_date,status)
 VALUES(division,'CI-ENR-001',student,service,grp,CURRENT_DATE,'active') RETURNING id INTO enrollment;
 INSERT INTO cadas.class_sessions(division_id,session_code,class_group_id,scheduled_start,scheduled_end,delivery_mode)
 VALUES(division,'CI-SESSION-001',grp,now()+interval '1 day',now()+interval '2 days','in_person') RETURNING id INTO session_id;
 INSERT INTO cadas.session_attendance(division_id,session_id,student_id,attendance_status,recorded_by_subject)
 VALUES(division,session_id,student,'present','ci:test');
END $$;
SET LOCAL ROLE lumivara_cadas_runtime;
DO $$
BEGIN
 IF (SELECT count(*) FROM cadas.class_groups WHERE group_code='CI-GROUP-001')<>1 THEN
  RAISE EXCEPTION 'CADAS runtime cannot read own class groups';
 END IF;
END $$;
RESET ROLE;
SET LOCAL ROLE lumivara_owner_readonly;
DO $$
BEGIN
 IF (SELECT count(*) FROM cadas.session_attendance)<>1 THEN
  RAISE EXCEPTION 'owner cannot inspect CADAS attendance';
 END IF;
 BEGIN
  UPDATE cadas.session_attendance SET notes='forbidden';
  RAISE EXCEPTION 'owner read-only unexpectedly updated attendance';
 EXCEPTION WHEN insufficient_privilege THEN NULL;
 END;
END $$;
RESET ROLE;
ROLLBACK;
