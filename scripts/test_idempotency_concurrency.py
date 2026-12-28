"""Integration tests for idempotency and concurrency safety.

Requires LUMIVARA_TEST_DATABASE_URL pointing to a disposable PostgreSQL 18
test database (lumivara_test_<run_id>). Without it, all tests are BLOCKED_ENV.
NeonDB production is protected by the shared guard (lumivara_test_guard).
"""

from __future__ import annotations

import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi import HTTPException

import psycopg
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

from api.workflows import _idempotency, _save_idempotency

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
        return connect_test_db(self.dsn, row_factory=dict_row)

    def _role(self, conn):
        conn.execute(f"SET ROLE {ROLE}")

    def test_01_idempotency_table_exists(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('core.api_idempotency') AS relation
                """,
            ).fetchone()
            self.assertIsNotNone(row["relation"], "core.api_idempotency table must exist")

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
                (did, key, "a" * 64, '{"status":"ok"}'),
            )
            with self.assertRaises(psycopg.errors.UniqueViolation):
                conn.execute(
                    """
                    INSERT INTO core.api_idempotency
                      (division_id, idempotency_key, operation,
                       request_sha256, response_json)
                    VALUES (%s, %s, 'test:op', %s, %s)
                    """,
                    (did, key, "b" * 64, '{"status":"ok"}'),
                )

    def test_04_same_key_replays_original_response_and_rejects_payload_change(self):
        key = f"idem-replay-{uuid4().hex}"
        body = {"order_number": f"SO-{uuid4().hex}", "amount": "125000"}
        response = {"id": str(uuid4()), "status": "created"}

        with self._conn() as conn:
            self._role(conn)
            digest = _idempotency(conn, DIVISION, key, "test:replay", body)
            self.assertNotIsInstance(digest, dict)
            _save_idempotency(conn, DIVISION, key, "test:replay", digest, response)

        with self._conn() as conn:
            self._role(conn)
            replay = _idempotency(conn, DIVISION, key, "test:replay", body)
            self.assertEqual(replay, response)

        with self._conn() as conn:
            self._role(conn)
            with self.assertRaises(HTTPException) as raised:
                _idempotency(
                    conn,
                    DIVISION,
                    key,
                    "test:replay",
                    {"order_number": body["order_number"], "amount": "250000"},
                )
            self.assertEqual(raised.exception.status_code, 409)

    def test_03_concurrent_same_key_replays_one_committed_response(self):
        key = f"idem-concurrent-{uuid4().hex}"
        body = {"order_number": f"SO-{uuid4().hex}"}
        barrier = Barrier(2)

        def submit():
            with self._conn() as conn:
                self._role(conn)
                barrier.wait(timeout=10)
                digest = _idempotency(conn, DIVISION, key, "test:concurrent", body)
                if isinstance(digest, dict):
                    return digest
                response = {"id": str(uuid4()), "status": "created"}
                _save_idempotency(conn, DIVISION, key, "test:concurrent", digest, response)
                return response

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: submit(), range(2)))
        self.assertEqual(results[0], results[1])
        with self._conn() as conn:
            self._role(conn)
            count = conn.execute(
                """SELECT count(*) AS n FROM core.api_idempotency
                   WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                     AND idempotency_key=%s AND operation='test:concurrent'""",
                (DIVISION, key),
            ).fetchone()["n"]
            self.assertEqual(count, 1)


class ConcurrencyTests(unittest.TestCase):
    """Integration tests for concurrent reservation safety."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.dsn = get_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest(f"BLOCKED_ENV: {DSN_ENV} not configured.")

    def _conn(self):
        return connect_test_db(self.dsn, row_factory=dict_row)

    def _role(self, conn):
        conn.execute(f"SET ROLE {ROLE}")

    def test_04_picklist_allocation_trigger_exists(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT count(*) AS n FROM pg_trigger
                WHERE tgname = 'trg_validate_picklist_allocation'
                """,
            ).fetchone()
            self.assertGreater(row["n"], 0, "Picklist allocation trigger must exist")

    def test_05_inventory_ledger_append_only_trigger(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT count(*) AS n FROM pg_trigger
                WHERE tgname = 'trg_inventory_ledger_immutable'
                """,
            ).fetchone()
            self.assertGreater(row["n"], 0, "Inventory ledger immutable trigger must exist")


if __name__ == "__main__":
    unittest.main()
