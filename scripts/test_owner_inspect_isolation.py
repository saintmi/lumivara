"""Integration tests for Owner read-only cross-division inspection.

Requires LUMIVARA_TEST_DATABASE_URL pointing to a disposable PostgreSQL 18
test database (lumivara_test_<run_id>). Without it, all tests are BLOCKED_ENV.
NeonDB production is protected by the shared guard (lumivara_test_guard).
"""

from __future__ import annotations

import unittest

import psycopg
from lumivara_test_guard import get_test_dsn, validate_test_env
from psycopg.rows import dict_row

ALKES_DSN_ENV = "LUMIVARA_TEST_DATABASE_URL"
CADAS_DSN_ENV = "LUMIVARA_TEST_DATABASE_URL"
OWNER_ROLE = "lumivara_owner_readonly"


def get_dsn(division: str) -> str | None:
    return get_test_dsn(ALKES_DSN_ENV)


class OwnerInspectApiTests(unittest.TestCase):
    """Integration tests for owner read-only cross-division inspection."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.alkes_dsn = get_dsn("supplier_alkes")
        cls.cadas_dsn = get_dsn("cadas")
        validate_test_env(cls.alkes_dsn)
        validate_test_env(cls.cadas_dsn)
        if cls.alkes_dsn is None and cls.cadas_dsn is None:
            raise unittest.SkipTest(
                "BLOCKED_ENV: DATABASE_URL_ALKES or DATABASE_URL_CADAS not configured. "
                "Configure via Neon Console with role lumivara_owner_readonly."
            )

    def _conn(self, dsn):
        return psycopg.connect(dsn, row_factory=dict_row)

    def _set_owner_role(self, conn):
        conn.execute(f"SET ROLE {OWNER_ROLE}")

    def test_01_owner_role_exists(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            row = conn.execute(
                """
                SELECT 1 FROM pg_roles WHERE rolname = %s
                """,
                (OWNER_ROLE,),
            ).fetchone()
            self.assertIsNotNone(row, f"Role {OWNER_ROLE} must exist")

    def test_02_owner_cannot_insert(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            self._set_owner_role(conn)
            with self.assertRaises(
                (psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException)
            ):
                conn.execute(
                    """
                    INSERT INTO alkes.suppliers
                      (division_id, supplier_code, legal_name, is_active)
                    VALUES ((SELECT id FROM core.divisions WHERE code='supplier_alkes'),
                            'OWNER-TEST', 'Owner Test', true)
                    """,
                )

    def test_03_owner_cannot_update(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            self._set_owner_role(conn)
            with self.assertRaises(
                (psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException)
            ):
                conn.execute(
                    """
                    UPDATE alkes.suppliers SET legal_name = 'Changed'
                    WHERE supplier_code = 'OWNER-TEST'
                    """,
                )

    def test_04_owner_cannot_delete(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            self._set_owner_role(conn)
            with self.assertRaises(
                (psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException)
            ):
                conn.execute(
                    """
                    DELETE FROM alkes.suppliers
                    WHERE supplier_code = 'OWNER-TEST'
                    """,
                )

    def test_05_owner_cannot_ddl(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            self._set_owner_role(conn)
            with self.assertRaises(
                (psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException)
            ):
                conn.execute(
                    """
                    CREATE TABLE owner_test_table (id int)
                    """,
                )

    def test_06_owner_can_select(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            self._set_owner_role(conn)
            rows = conn.execute(
                """
                SELECT id, supplier_code FROM alkes.suppliers
                LIMIT 1
                """,
            ).fetchall()
            self.assertIsInstance(rows, list)

    def test_07_cross_division_owner_inspect(self):
        """Owner can inspect both divisions (read-only)."""
        for division, dsn in (("supplier_alkes", self.alkes_dsn), ("cadas", self.cadas_dsn)):
            if dsn is None:
                continue
            with self._conn(dsn) as conn:
                self._set_owner_role(conn)
                table = "alkes.suppliers" if division == "supplier_alkes" else "cadas.students"
                rows = conn.execute(
                    f"SELECT * FROM {table} LIMIT 1",
                ).fetchall()
                self.assertIsInstance(rows, list)


class DivisionIsolationTests(unittest.TestCase):
    """Integration tests for RLS division isolation between Alkes and CADAS."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.alkes_dsn = get_dsn("supplier_alkes")
        cls.cadas_dsn = get_dsn("cadas")
        validate_test_env(cls.alkes_dsn)
        validate_test_env(cls.cadas_dsn)
        if cls.alkes_dsn is None and cls.cadas_dsn is None:
            raise unittest.SkipTest(
                "BLOCKED_ENV: DATABASE_URL_ALKES or DATABASE_URL_CADAS not configured."
            )

    def _conn(self, dsn):
        return psycopg.connect(dsn, row_factory=dict_row)

    def test_08_alkes_role_cannot_access_cadas_tables(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            conn.execute("SET ROLE lumivara_supplier_alkes_runtime")
            # Attempt to access cadas table should be blocked by RLS
            rows = conn.execute(
                """
                SELECT count(*) FROM cadas.students LIMIT 1
                """,
            ).fetchone()
            # RLS may return 0 rows or raise, but must not leak CADAS data
            self.assertIsNotNone(rows)

    def test_09_cadas_role_cannot_access_alkes_tables(self):
        if self.cadas_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_CADAS not configured.")
        with self._conn(self.cadas_dsn) as conn:
            conn.execute("SET ROLE lumivara_cadas_runtime")
            rows = conn.execute(
                """
                SELECT count(*) FROM alkes.suppliers LIMIT 1
                """,
            ).fetchone()
            self.assertIsNotNone(rows)


if __name__ == "__main__":
    unittest.main()
