"""Integration tests for runtime role privileges and RLS policies.

Requires LUMIVARA_TEST_DATABASE_URL pointing to a disposable PostgreSQL 18
test database (lumivara_test_<run_id>). Without it, all tests are BLOCKED_ENV.
NeonDB production is protected by the shared guard (lumivara_test_guard).
"""

from __future__ import annotations

import unittest

from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

ALKES_DSN_ENV = "LUMIVARA_TEST_DATABASE_URL"
CADAS_DSN_ENV = "LUMIVARA_TEST_DATABASE_URL"


def get_dsn(division: str) -> str | None:
    return get_test_dsn(ALKES_DSN_ENV)


class RuntimePrivilegeTests(unittest.TestCase):
    """Integration tests for runtime role privileges and RLS."""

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
        return connect_test_db(dsn, row_factory=dict_row)

    def test_01_alkes_runtime_role_exists(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            row = conn.execute(
                """
                SELECT 1 FROM pg_roles WHERE rolname = 'lumivara_supplier_alkes_runtime'
                """,
            ).fetchone()
            self.assertIsNotNone(row, "Runtime role lumivara_supplier_alkes_runtime must exist")

    def test_02_cadas_runtime_role_exists(self):
        if self.cadas_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_CADAS not configured.")
        with self._conn(self.cadas_dsn) as conn:
            row = conn.execute(
                """
                SELECT 1 FROM pg_roles WHERE rolname = 'lumivara_cadas_runtime'
                """,
            ).fetchone()
            self.assertIsNotNone(row, "Runtime role lumivara_cadas_runtime must exist")

    def test_03_owner_readonly_role_exists(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            row = conn.execute(
                """
                SELECT 1 FROM pg_roles WHERE rolname = 'lumivara_owner_readonly'
                """,
            ).fetchone()
            self.assertIsNotNone(row, "Role lumivara_owner_readonly must exist")

    def test_04_rls_enabled_on_alkes_tables(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            tables = [
                "alkes.sales_orders",
                "alkes.sales_order_lines",
                "alkes.distribution_picklists",
                "alkes.distribution_picklist_lines",
                "alkes.delivery_runs",
                "alkes.delivery_run_orders",
                "alkes.equipment_assets",
                "alkes.equipment_lifecycle_events",
                "alkes.equipment_service_orders",
                "alkes.inventory_batches",
                "alkes.serial_units",
                "alkes.qc_inspections",
                "alkes.inventory_ledger",
                "alkes.recall_cases",
                "alkes.recall_targets",
            ]
            for table in tables:
                row = conn.execute(
                    """
                    SELECT relrowsecurity, relforcerowsecurity
                    FROM pg_class
                    WHERE relname = %s AND relnamespace =
                      (SELECT oid FROM pg_namespace WHERE nspname = %s)
                    """,
                    (table.split(".")[1], table.split(".")[0]),
                ).fetchone()
                self.assertIsNotNone(row, f"Required RLS table is missing: {table}")
                self.assertTrue(row["relrowsecurity"], f"RLS must be enabled on {table}")
                self.assertTrue(row["relforcerowsecurity"], f"FORCE RLS must be enabled on {table}")

    def test_05_rls_enabled_on_cadas_tables(self):
        if self.cadas_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_CADAS not configured.")
        with self._conn(self.cadas_dsn) as conn:
            tables = [
                "cadas.students",
                "cadas.tutors",
                "cadas.services",
                "cadas.class_groups",
                "cadas.student_enrollments",
                "cadas.class_sessions",
                "cadas.session_attendance",
            ]
            for table in tables:
                row = conn.execute(
                    """
                    SELECT relrowsecurity, relforcerowsecurity
                    FROM pg_class
                    WHERE relname = %s AND relnamespace =
                      (SELECT oid FROM pg_namespace WHERE nspname = %s)
                    """,
                    (table.split(".")[1], table.split(".")[0]),
                ).fetchone()
                self.assertIsNotNone(row, f"Required RLS table is missing: {table}")
                self.assertTrue(row["relrowsecurity"], f"RLS must be enabled on {table}")
                self.assertTrue(row["relforcerowsecurity"], f"FORCE RLS must be enabled on {table}")

    def test_06_odoo_outbox_rls(self):
        if self.alkes_dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: DATABASE_URL_ALKES not configured.")
        with self._conn(self.alkes_dsn) as conn:
            row = conn.execute(
                """
                SELECT relrowsecurity, relforcerowsecurity
                FROM pg_class
                WHERE relname = 'odoo_outbox' AND relnamespace =
                  (SELECT oid FROM pg_namespace WHERE nspname = 'integration')
                """,
            ).fetchone()
            self.assertIsNotNone(row, "Required RLS table is missing: integration.odoo_outbox")
            self.assertTrue(row["relrowsecurity"], "RLS must be enabled on integration.odoo_outbox")
            self.assertTrue(
                row["relforcerowsecurity"], "FORCE RLS must be enabled on integration.odoo_outbox"
            )


if __name__ == "__main__":
    unittest.main()
