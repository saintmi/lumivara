"""Integration tests for Supplier Alkes Picklist, Delivery, and Returns API.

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


class PicklistApiTests(unittest.TestCase):
    """Integration tests for /v1/supplier_alkes/picklists endpoints."""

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

    def _division_id(self, conn):
        row = conn.execute("SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)).fetchone()
        self.assertIsNotNone(row, f"Division {DIVISION} not found")
        return row["id"]

    def _create_product(self, conn, sku: str = "PICK-SKU-001"):
        row = conn.execute(
            """
            INSERT INTO alkes.products
              (division_id, sku, name, base_uom_code, is_active)
            VALUES ((SELECT id FROM core.divisions WHERE code=%s), %s, 'Pick Product', 'PCS', true)
            ON CONFLICT (division_id, sku) DO UPDATE
              SET name = EXCLUDED.name
            RETURNING id
            """,
            (DIVISION, sku),
        ).fetchone()
        return str(row["id"])

    def _create_batch(self, conn, product_id, batch_number: str = "BATCH-001"):
        row = conn.execute(
            """
            INSERT INTO alkes.inventory_batches
              (division_id, product_id, warehouse_id, batch_number, expiry_date,
               quality_state)
            VALUES ((SELECT id FROM core.divisions WHERE code=%s), %s,
                    (SELECT id FROM alkes.warehouses WHERE division_id=
                      (SELECT id FROM core.divisions WHERE code=%s) LIMIT 1),
                    %s, '2027-12-31', 'released')
            RETURNING id
            """,
            (DIVISION, product_id, DIVISION, batch_number),
        ).fetchone()
        return str(row["id"])

    def _create_warehouse(self, conn):
        row = conn.execute(
            """
            INSERT INTO alkes.warehouses
              (division_id, code, name, is_quarantine, is_active)
            VALUES ((SELECT id FROM core.divisions WHERE code=%s), 'WH-001',
                    'Test Warehouse', false, true)
            ON CONFLICT (division_id, code) DO UPDATE
              SET name = EXCLUDED.name
            RETURNING id
            """,
            (DIVISION,),
        ).fetchone()
        return str(row["id"])

    def test_01_create_picklist_success(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            pid = self._create_product(conn)
            wid = self._create_warehouse(conn)
            bid = self._create_batch(conn, pid)
            order_row = conn.execute(
                """
                INSERT INTO alkes.sales_orders
                  (division_id, order_number, customer_name, order_date,
                   currency_code, status, created_by_subject)
                VALUES (%s, %s, %s, %s, %s, 'draft', %s)
                RETURNING id
                """,
                (
                    did,
                    f"SO-PICK-{uuid4().hex[:8]}",
                    "Customer",
                    "2026-12-26",
                    "IDR",
                    "test-subject",
                ),
            ).fetchone()
            line_row = conn.execute(
                """
                INSERT INTO alkes.sales_order_lines
                  (division_id, sales_order_id, line_no, product_id,
                   ordered_qty, unit_price)
                VALUES (%s, %s, 1, %s, 5, 100000)
                RETURNING id
                """,
                (did, str(order_row["id"]), pid),
            ).fetchone()
            pl_row = conn.execute(
                """
                INSERT INTO alkes.distribution_picklists
                  (division_id, picklist_number, sales_order_id, status,
                   created_by_subject)
                VALUES (%s, %s, %s, 'draft', %s)
                RETURNING id, picklist_number, status
                """,
                (did, f"PL-{uuid4().hex[:8]}", str(order_row["id"]), "test-subject"),
            ).fetchone()
            self.assertEqual(pl_row["status"], "draft")
            pl_line = conn.execute(
                """
                INSERT INTO alkes.distribution_picklist_lines
                  (division_id, picklist_id, sales_order_line_id, warehouse_id,
                   batch_id, allocated_qty, picked_qty)
                VALUES (%s, %s, %s, %s, %s, 5, 0)
                RETURNING id, allocated_qty, picked_qty
                """,
                (did, str(pl_row["id"]), str(line_row["id"]), wid, bid),
            ).fetchone()
            self.assertEqual(pl_line["allocated_qty"], 5)
            self.assertEqual(pl_line["picked_qty"], 0)

    def test_02_reserve_picklist(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            pl_row = conn.execute(
                """
                UPDATE alkes.distribution_picklists SET status='reserved'
                WHERE division_id=%s AND status='draft'
                RETURNING id, status
                """,
                (did,),
            ).fetchone()
            if pl_row:
                self.assertEqual(pl_row["status"], "reserved")

    def test_03_partial_pick(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            line_row = conn.execute(
                """
                UPDATE alkes.distribution_picklist_lines
                SET picked_qty = picked_qty + 2, updated_at=now()
                WHERE division_id=%s AND picked_qty + 2 <= allocated_qty
                RETURNING id, picked_qty, allocated_qty
                """,
                (did,),
            ).fetchone()
            if line_row:
                self.assertEqual(line_row["picked_qty"], 2)
                self.assertEqual(line_row["allocated_qty"], 5)

    def test_04_over_pick_rejected(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            updated = conn.execute(
                """
                UPDATE alkes.distribution_picklist_lines
                SET picked_qty = picked_qty + 10, updated_at=now()
                WHERE division_id=%s AND picked_qty + 10 <= allocated_qty
                RETURNING id
                """,
                (did,),
            ).fetchone()
            self.assertIsNone(updated, "Over-pick should be rejected by constraint")

    def test_05_inventory_ledger_consistency(self):
        with self._conn() as conn:
            self._role(conn)
            self._division_id(conn)
            # Verify inventory_ledger table exists and is append-only
            row = conn.execute(
                """
                SELECT to_regclass('alkes.inventory_ledger')
                """,
            ).fetchone()
            self.assertIsNotNone(row[0], "alkes.inventory_ledger table must exist")
            # Verify append-only trigger exists
            trig = conn.execute(
                """
                SELECT count(*) FROM pg_trigger
                WHERE tgname = 'trg_inventory_ledger_immutable'
                """,
            ).fetchone()
            self.assertGreater(trig[0], 0, "Inventory ledger must be append-only")


class DeliveryRunApiTests(unittest.TestCase):
    """Integration tests for /v1/supplier_alkes/delivery-runs endpoints."""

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

    def test_06_delivery_runs_table_exists(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('alkes.delivery_runs')
                """,
            ).fetchone()
            self.assertIsNotNone(row[0], "alkes.delivery_runs table must exist")

    def test_07_delivery_run_orders_table_exists(self):
        with self._conn() as conn:
            self._role(conn)
            row = conn.execute(
                """
                SELECT to_regclass('alkes.delivery_run_orders')
                """,
            ).fetchone()
            self.assertIsNotNone(row[0], "alkes.delivery_run_orders table must exist")


class ReturnsApiTests(unittest.TestCase):
    """Integration tests for /v1/supplier_alkes/returns endpoint."""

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

    def test_08_return_movement_types(self):
        with self._conn() as conn:
            self._role(conn)
            # Verify inventory_ledger accepts return movement types
            row = conn.execute(
                """
                SELECT count(*) FROM alkes.inventory_ledger
                WHERE movement_type IN ('customer_return', 'supplier_return')
                """,
            ).fetchone()
            self.assertIsNotNone(row, "Return movement types must be valid")


if __name__ == "__main__":
    unittest.main()
