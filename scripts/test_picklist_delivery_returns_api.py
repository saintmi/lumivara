"""Disposable PostgreSQL integration tests for Alkes picklist, delivery and return invariants."""

from __future__ import annotations

import unittest
from uuid import uuid4

from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

DIVISION = "supplier_alkes"
ROLE = "lumivara_supplier_alkes_runtime"


class AlkesFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = get_test_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: LUMIVARA_TEST_DATABASE_URL is not configured.")

    def _conn(self):
        conn = connect_test_db(self.dsn, row_factory=dict_row)
        conn.execute(f"SET ROLE {ROLE}")
        return conn

    def _owned_order_fixture(self, conn):
        did = conn.execute("SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)).fetchone()[
            "id"
        ]
        suffix = uuid4().hex
        unit = conn.execute(
            """INSERT INTO alkes.units_of_measure(division_id,code,name,precision)
               VALUES (%s,%s,'Test unit',0) RETURNING id""",
            (did, f"UT-{suffix}"),
        ).fetchone()
        product = conn.execute(
            """INSERT INTO alkes.products(division_id,sku,name,base_uom_id)
               VALUES (%s,%s,'Test product',%s) RETURNING id""",
            (did, f"SKU-{suffix}", unit["id"]),
        ).fetchone()
        order = conn.execute(
            """INSERT INTO alkes.sales_orders
               (division_id,order_number,customer_name,order_date,currency_code,created_by_subject)
               VALUES (%s,%s,'Fixture customer',CURRENT_DATE,'IDR','test') RETURNING id""",
            (did, f"SO-{suffix}"),
        ).fetchone()
        conn.execute(
            """INSERT INTO alkes.sales_order_lines
               (division_id,sales_order_id,line_no,product_id,ordered_qty,unit_price)
               VALUES (%s,%s,1,%s,3,100)""",
            (did, order["id"], product["id"]),
        )
        return did, order["id"]

    def test_01_picklist_fixture_is_unique_and_owned(self):
        with self._conn() as conn:
            did, order_id = self._owned_order_fixture(conn)
            number = f"PL-{uuid4().hex}"
            row = conn.execute(
                """INSERT INTO alkes.distribution_picklists
                   (division_id,picklist_number,sales_order_id,status,created_by_subject)
                   VALUES (%s,%s,%s,'draft','test') RETURNING id,status""",
                (did, number, order_id),
            ).fetchone()
            self.assertEqual(row["status"], "draft")
            changed = conn.execute(
                """UPDATE alkes.distribution_picklists SET status='reserved'
                   WHERE division_id=%s AND id=%s AND status='draft' RETURNING status""",
                (did, row["id"]),
            ).fetchone()
            self.assertEqual(changed["status"], "reserved")

    def test_02_picklist_line_quantity_constraint_is_present(self):
        with self._conn() as conn:
            row = conn.execute(
                """SELECT pg_get_constraintdef(oid) AS definition
                   FROM pg_constraint
                   WHERE conrelid='alkes.distribution_picklist_lines'::regclass
                     AND contype='c' AND pg_get_constraintdef(oid) LIKE '%picked_qty%'"""
            ).fetchone()
            self.assertIsNotNone(row, "Picklist quantity check constraint must exist")
            self.assertIn("allocated_qty", row["definition"])

    def test_03_picklist_allocation_trigger_is_present(self):
        with self._conn() as conn:
            row = conn.execute(
                """SELECT count(*) AS n FROM pg_trigger
                   WHERE tgrelid='alkes.distribution_picklist_lines'::regclass
                     AND tgname='trg_validate_picklist_allocation' AND NOT tgisinternal"""
            ).fetchone()
            self.assertEqual(row["n"], 1)

    def test_04_delivery_run_fixture_updates_only_its_row(self):
        with self._conn() as conn:
            did, order_id = self._owned_order_fixture(conn)
            run = conn.execute(
                """INSERT INTO alkes.delivery_runs
                   (division_id,run_number,status,created_by_subject)
                   VALUES (%s,%s,'planned','test') RETURNING id""",
                (did, f"RUN-{uuid4().hex}"),
            ).fetchone()
            conn.execute(
                """INSERT INTO alkes.delivery_run_orders
                   (division_id,delivery_run_id,sales_order_id,delivery_status)
                   VALUES (%s,%s,%s,'pending')""",
                (did, run["id"], order_id),
            )
            changed = conn.execute(
                """UPDATE alkes.delivery_runs SET status='in_transit',departed_at=now()
                   WHERE division_id=%s AND id=%s AND status='planned' RETURNING status""",
                (did, run["id"]),
            ).fetchone()
            self.assertEqual(changed["status"], "in_transit")
            linked = conn.execute(
                """SELECT count(*) AS n FROM alkes.delivery_run_orders
                   WHERE division_id=%s AND delivery_run_id=%s AND sales_order_id=%s""",
                (did, run["id"], order_id),
            ).fetchone()
            self.assertEqual(linked["n"], 1)

    def test_05_delivery_completion_fixture_is_scoped(self):
        with self._conn() as conn:
            did, order_id = self._owned_order_fixture(conn)
            run = conn.execute(
                """INSERT INTO alkes.delivery_runs
                   (division_id,run_number,status,created_by_subject)
                   VALUES (%s,%s,'in_transit','test') RETURNING id""",
                (did, f"RUN-{uuid4().hex}"),
            ).fetchone()
            conn.execute(
                """INSERT INTO alkes.delivery_run_orders
                   (division_id,delivery_run_id,sales_order_id,delivery_status)
                   VALUES (%s,%s,%s,'pending')""",
                (did, run["id"], order_id),
            )
            row = conn.execute(
                """UPDATE alkes.delivery_run_orders
                   SET delivery_status='delivered',delivered_at=now(),recipient_name='Fixture recipient'
                   WHERE division_id=%s AND delivery_run_id=%s AND sales_order_id=%s
                   RETURNING delivery_status""",
                (did, run["id"], order_id),
            ).fetchone()
            self.assertEqual(row["delivery_status"], "delivered")

    def test_06_return_movement_type_sign_constraints_are_present(self):
        with self._conn() as conn:
            row = conn.execute(
                """SELECT pg_get_constraintdef(oid) AS definition
                   FROM pg_constraint
                   WHERE conrelid='alkes.inventory_ledger'::regclass
                     AND contype='c' AND pg_get_constraintdef(oid) LIKE '%movement_type%'"""
            ).fetchone()
            self.assertIsNotNone(row, "Inventory movement sign constraint must exist")
            self.assertIn("customer_return", row["definition"])
            self.assertIn("supplier_return", row["definition"])

    def test_07_inventory_ledger_is_append_only(self):
        with self._conn() as conn:
            row = conn.execute(
                """SELECT count(*) AS n FROM pg_trigger
                   WHERE tgrelid='alkes.inventory_ledger'::regclass
                     AND tgname='trg_inventory_ledger_immutable' AND NOT tgisinternal"""
            ).fetchone()
            self.assertEqual(row["n"], 1)


if __name__ == "__main__":
    unittest.main()
