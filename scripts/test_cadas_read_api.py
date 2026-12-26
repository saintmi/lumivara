"""Integration tests for CADAS read and reporting API.

Requires LUMIVARA_TEST_DATABASE_URL pointing to a disposable PostgreSQL 18
test database (lumivara_test_<run_id>). Without it, all tests are BLOCKED_ENV.
NeonDB production is protected by the shared guard (lumivara_test_guard).
"""

from __future__ import annotations

import unittest

import psycopg
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

DSN_ENV = "LUMIVARA_TEST_DATABASE_URL"
DIVISION = "cadas"
ROLE = "lumivara_cadas_runtime"


def get_dsn() -> str | None:
    return get_test_dsn(DSN_ENV)


class CadasReadApiTests(unittest.TestCase):
    """Integration tests for CADAS catalog read endpoints."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.dsn = get_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest(
                f"BLOCKED_ENV: {DSN_ENV} not configured. "
                "Configure via Neon Console with role lumivara_cadas_runtime."
            )

    def _conn(self):
        return connect_test_db(self.dsn, row_factory=dict_row)

    def _role(self, conn):
        conn.execute(f"SET ROLE {ROLE}")

    def _division_id(self, conn):
        row = conn.execute("SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)).fetchone()
        self.assertIsNotNone(row, f"Division {DIVISION} not found")
        return row["id"]

    def test_01_students_table_accessible(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('cadas.students') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "cadas.students table must exist")

    def test_02_tutors_table_accessible(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('cadas.tutors') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "cadas.tutors table must exist")

    def test_03_services_table_accessible(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('cadas.services') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "cadas.services table must exist")

    def test_04_class_groups_table_accessible(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('cadas.class_groups') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "cadas.class_groups table must exist")

    def test_05_student_enrollments_table_accessible(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('cadas.student_enrollments') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "cadas.student_enrollments table must exist")

    def test_06_class_sessions_table_accessible(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('cadas.class_sessions') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "cadas.class_sessions table must exist")

    def test_07_session_attendance_table_accessible(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('cadas.session_attendance') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "cadas.session_attendance table must exist")

    def test_08_pagination_limits(self):
        with self._conn() as conn:
            self._role(conn)
            # Verify LIMIT/OFFSET works on cadas tables
            rows = conn.execute(
                """
                SELECT id, student_code FROM cadas.students
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                LIMIT 1 OFFSET 0
                """,
                (DIVISION,),
            ).fetchall()
            self.assertIsInstance(rows, list)

    def test_09_enrollment_report_structure(self):
        with self._conn() as conn:
            self._role(conn)
            rows = conn.execute(
                """
                SELECT s.service_code, s.name AS service_name,
                       COUNT(e.id) AS enrollment_count
                FROM cadas.services s
                LEFT JOIN cadas.student_enrollments e
                  ON e.division_id = s.division_id AND e.service_id = s.id
                WHERE s.division_id = (SELECT id FROM core.divisions WHERE code=%s)
                GROUP BY s.id, s.service_code, s.name
                ORDER BY enrollment_count DESC
                """,
                (DIVISION,),
            ).fetchall()
            for r in rows:
                self.assertIn("service_code", r)
                self.assertIn("service_name", r)
                self.assertIn("enrollment_count", r)

    def test_10_attendance_report_structure(self):
        with self._conn() as conn:
            self._role(conn)
            rows = conn.execute(
                """
                SELECT cs.session_code, sa.attendance_status, COUNT(*) AS count
                FROM cadas.session_attendance sa
                JOIN cadas.class_sessions cs
                  ON cs.division_id = sa.division_id AND cs.id = sa.session_id
                WHERE sa.division_id = (SELECT id FROM core.divisions WHERE code=%s)
                GROUP BY cs.session_code, sa.attendance_status
                ORDER BY cs.session_code, sa.attendance_status
                """,
                (DIVISION,),
            ).fetchall()
            self.assertIsInstance(rows, list)


if __name__ == "__main__":
    unittest.main()
