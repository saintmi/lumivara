"""Integration tests for idempotency and concurrency safety.

Requires LUMIVARA_TEST_DATABASE_URL pointing to a disposable PostgreSQL 18
test database (lumivara_test_<run_id>). Without it, all tests are BLOCKED_ENV.
NeonDB production is protected by the shared guard (lumivara_test_guard).
"""

from __future__ import annotations

import unittest
from uuid import uuid4

import psycopg
from lumivara_test_guard import get_test_dsn, validate_test_env
from psycopg.rows import dict_row

DSN_ENV = "LUMIVARA_TEST_DATABASE_URL"
DIVISION = "supplier_alkes"
ROLE = "lumivara_supplier_alkes_runtime"


def get_dsn() -> str | None:
    return get_test_dsn(DSN_ENV)


class IdempotencyTests(unittest.TestCase):
    """Integration tests for idempotency key behavior."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.dsn = get_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest(
                f"BLOCKED_ENV: {DSN_ENV} not configured. "
                "Configure via Neon Console with role lumivara_supplier_alkes_runtime."
            )

    def _conn(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def _role(self, conn):
        conn.execute(f"SET ROLE {ROLE}")

    def test_01_idempotency_table_exists(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('core.api_idempotency')
                """,
            ).fetchone()
            self.assertIsNotNone(row[0], "core.api_idempotency table must exist")

    def test_02_idempotency_unique_constraint(self):
        with self._conn() as conn:
            self._role(conn)
            did = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)
            ).fetchone()["id"]
            key = f"idem-test-{uuid4().hex}"
            conn.execute(
                """
                INSERT INTO core.api_idempotency
                  (division_id, idempotency_key, operation, request_sha256,
                   response_json)
                VALUES (%s, %s, 'test:op', %s, %s)
                """,
                (did, key, "abc123", '{"status":"ok"}'),
            )
            with self.assertRaises(psycopg.errors.UniqueViolation):
                conn.execute(
                    """
                    INSERT INTO core.api_idempotency
                      (division_id, idempotency_key, operation,
                       request_sha256, response_json)
                    VALUES (%s, %s, 'test:op', %s, %s)
                    """,
                    (did, key, "test:op", "def456", '{"status":"ok"}'),
                )

    def test_03_advisory_lock_available(self):
        with self._conn() as conn:
            self._role(conn)
            # Verify pg_advisory_xact_lock works
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (hash("idem-test"),))


class ConcurrencyTests(unittest.TestCase):
    """Integration tests for concurrent reservation safety."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.dsn = get_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest(f"BLOCKED_ENV: {DSN_ENV} not configured.")

    def _conn(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def _role(self, conn):
        conn.execute(f"SET ROLE {ROLE}")

    def test_04_picklist_allocation_trigger_exists(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT count(*) FROM pg_trigger
                WHERE tgname = 'trg_validate_picklist_allocation'
                """,
            ).fetchone()
            self.assertGreater(row[0], 0, "Picklist allocation trigger must exist")

    def test_05_inventory_ledger_append_only_trigger(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT count(*) FROM pg_trigger
                WHERE tgname = 'trg_inventory_ledger_immutable'
                """,
            ).fetchone()
            self.assertGreater(row[0], 0, "Inventory ledger immutable trigger must exist")


if __name__ == "__main__":
    unittest.main()
