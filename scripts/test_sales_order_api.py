"""Integration tests for Supplier Alkes Sales Order API.

Requires LUMIVARA_TEST_DATABASE_URL pointing to a disposable PostgreSQL 18
test database (lumivara_test_<run_id>). Without it, all tests are BLOCKED_ENV.
NeonDB production is protected by the shared guard (lumivara_test_guard).
"""

from __future__ import annotations

import unittest
from uuid import uuid4

import psycopg
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

DSN_ENV = "LUMIVARA_TEST_DATABASE_URL"
DIVISION = "supplier_alkes"
ROLE = "lumivara_supplier_alkes_runtime"


def get_dsn() -> str | None:
    return get_test_dsn(DSN_ENV)


class SalesOrderApiTests(unittest.TestCase):
    """Integration tests for /v1/supplier_alkes/sales-orders endpoints."""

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

    def _division_id(self, conn):
        row = conn.execute("SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)).fetchone()
        self.assertIsNotNone(row, f"Division {DIVISION} not found")
        return row["id"]

    def _create_product(self, conn, sku: str | None = None):
        suffix = uuid4().hex
        unit = conn.execute(
            """INSERT INTO alkes.units_of_measure(division_id,code,name,precision)
               VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,'Test unit',0)
               RETURNING id""",
            (DIVISION, f"UT-{suffix}"),
        ).fetchone()
        row = conn.execute(
            """INSERT INTO alkes.products(division_id,sku,name,base_uom_id,is_active)
               VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,'Test Product',%s,true)
               RETURNING id,sku""",
            (DIVISION, sku or f"SKU-{suffix}", str(unit["id"])),
        ).fetchone()
        return str(row["id"])

    def test_01_create_sales_order_success(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            pid = self._create_product(conn)
            payload = {
                "order_number": f"SO-{uuid4().hex[:8]}",
                "customer_name": "Test Customer",
                "order_date": "2026-12-26",
                "currency_code": "IDR",
                "lines": [
                    {
                        "line_no": 1,
                        "product_id": pid,
                        "ordered_qty": 2,
                        "unit_price": 150000,
                    }
                ],
            }
            # NOTE: Actual HTTP test requires running server. DB-level test:
            row = conn.execute(
                """
                INSERT INTO alkes.sales_orders
                  (division_id, order_number, customer_name, order_date,
                   currency_code, notes, created_by_subject)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, order_number, status
                """,
                (
                    did,
                    payload["order_number"],
                    payload["customer_name"],
                    payload["order_date"],
                    payload["currency_code"],
                    "integration test",
                    "test-subject",
                ),
            ).fetchone()
            self.assertEqual(row["status"], "draft")
            self.assertEqual(row["order_number"], payload["order_number"])

    def test_02_duplicate_order_number_rejected(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            order_number = f"SO-DUP-{uuid4().hex[:8]}"
            conn.execute(
                """
                INSERT INTO alkes.sales_orders
                  (division_id, order_number, customer_name, order_date,
                   currency_code, notes, created_by_subject)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    did,
                    order_number,
                    "Customer 1",
                    "2026-12-26",
                    "IDR",
                    "first",
                    "test-subject",
                ),
            )
            with self.assertRaises(psycopg.errors.UniqueViolation):
                conn.execute(
                    """
                    INSERT INTO alkes.sales_orders
                      (division_id, order_number, customer_name, order_date,
                       currency_code, notes, created_by_subject)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        did,
                        order_number,
                        "Customer 2",
                        "2026-12-26",
                        "IDR",
                        "second",
                        "test-subject",
                    ),
                )

    def test_03_invalid_product_rejected(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            fake_product_id = str(uuid4())
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                conn.execute(
                    """
                    INSERT INTO alkes.sales_order_lines
                      (division_id, sales_order_id, line_no, product_id,
                       ordered_qty, unit_price)
                    VALUES (%s, %s, 1, %s, 1, 100)
                    """,
                    (did, fake_product_id, fake_product_id),
                )

    def test_04_idempotency_key_structure(self):
        with self._conn() as conn:
            self._role(conn)
            # Verify idempotency table exists
            row = conn.execute(
                """
                SELECT to_regclass('core.api_idempotency')
                """,
            ).fetchone()
            self.assertIsNotNone(row[0], "core.api_idempotency table must exist")

    def test_05_status_transition_draft_to_confirmed(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            order_number = f"SO-STATUS-{uuid4().hex[:8]}"
            row = conn.execute(
                """
                INSERT INTO alkes.sales_orders
                  (division_id, order_number, customer_name, order_date,
                   currency_code, status, created_by_subject)
                VALUES (%s, %s, %s, %s, %s, 'draft', %s)
                RETURNING id, status
                """,
                (did, order_number, "Customer", "2026-12-26", "IDR", "test-subject"),
            ).fetchone()
            self.assertEqual(row["status"], "draft")
            updated = conn.execute(
                """
                UPDATE alkes.sales_orders SET status='confirmed', updated_at=now()
                WHERE division_id=%s AND id=%s AND status='draft'
                RETURNING status
                """,
                (did, str(row["id"])),
            ).fetchone()
            self.assertEqual(updated["status"], "confirmed")

    def test_06_invalid_status_transition_rejected(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            order_number = f"SO-INVALID-{uuid4().hex[:8]}"
            conn.execute(
                """
                INSERT INTO alkes.sales_orders
                  (division_id, order_number, customer_name, order_date,
                   currency_code, status, created_by_subject)
                VALUES (%s, %s, %s, %s, %s, 'delivered', %s)
                """,
                (did, order_number, "Customer", "2026-12-26", "IDR", "test-subject"),
            )
            # Cannot go from delivered back to draft
            updated = conn.execute(
                """
                UPDATE alkes.sales_orders SET status='draft', updated_at=now()
                WHERE division_id=%s AND order_number=%s AND status='delivered'
                RETURNING id
                """,
                (did, order_number),
            ).fetchone()
            self.assertIsNone(updated, "Should not allow delivered -> draft")


if __name__ == "__main__":
    unittest.main()
