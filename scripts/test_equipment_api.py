"""Integration tests for Supplier Alkes Equipment Lifecycle API.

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


class EquipmentApiTests(unittest.TestCase):
    """Integration tests for equipment asset and lifecycle endpoints."""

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

    def _create_product(self, conn):
        suffix = uuid4().hex
        unit = conn.execute(
            """INSERT INTO alkes.units_of_measure(division_id,code,name,precision)
               VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,'Test unit',0)
               RETURNING id""",
            (DIVISION, f"EQ-UT-{suffix}"),
        ).fetchone()
        row = conn.execute(
            """INSERT INTO alkes.products
               (division_id,sku,name,base_uom_id,requires_serial,is_active)
               VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,'Serial Product',%s,true,true)
               RETURNING id""",
            (DIVISION, f"EQ-SKU-{suffix}", str(unit["id"])),
        ).fetchone()
        return str(row["id"])

    def _create_serial(self, conn, product_id, serial_number: str = "SN-001"):
        row = conn.execute(
            """
            INSERT INTO alkes.serial_units
              (division_id, product_id, serial_number, lifecycle_state)
            VALUES ((SELECT id FROM core.divisions WHERE code=%s), %s, %s,
                    'available')
            ON CONFLICT (division_id, product_id, serial_number) DO UPDATE
              SET lifecycle_state = EXCLUDED.lifecycle_state
            RETURNING id
            """,
            (DIVISION, product_id, serial_number),
        ).fetchone()
        return str(row["id"])

    def test_01_create_equipment_asset(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            pid = self._create_product(conn)
            sid = self._create_serial(conn, pid)
            row = conn.execute(
                """
                INSERT INTO alkes.equipment_assets
                  (division_id, product_id, serial_unit_id, customer_name,
                   customer_site, asset_tag, lifecycle_state)
                VALUES (%s, %s, %s, %s, %s, %s, 'received')
                RETURNING id, asset_tag, lifecycle_state
                """,
                (did, pid, sid, "Test Customer", "Test Site", f"ASSET-{uuid4().hex[:8]}"),
            ).fetchone()
            self.assertEqual(row["lifecycle_state"], "received")

    def test_02_equipment_asset_unique_tag(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            pid = self._create_product(conn)
            sid = self._create_serial(conn, pid)
            tag = f"ASSET-DUP-{uuid4().hex[:8]}"
            conn.execute(
                """
                INSERT INTO alkes.equipment_assets
                  (division_id, product_id, serial_unit_id, asset_tag,
                   lifecycle_state)
                VALUES (%s, %s, %s, %s, 'received')
                """,
                (did, pid, sid, tag),
            )
            with self.assertRaises(psycopg.errors.UniqueViolation):
                conn.execute(
                    """
                    INSERT INTO alkes.equipment_assets
                      (division_id, product_id, serial_unit_id, asset_tag,
                       lifecycle_state)
                    VALUES (%s, %s, %s, %s, 'received')
                    """,
                    (did, pid, self._create_serial(conn, pid, f"SN-{uuid4().hex}"), tag),
                )

    def test_03_lifecycle_event_append_only(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            pid = self._create_product(conn)
            sid = self._create_serial(conn, pid)
            asset_row = conn.execute(
                """
                INSERT INTO alkes.equipment_assets
                  (division_id, product_id, serial_unit_id, asset_tag,
                   lifecycle_state)
                VALUES (%s, %s, %s, %s, 'received')
                RETURNING id
                """,
                (did, pid, sid, f"ASSET-EVT-{uuid4().hex[:8]}"),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO alkes.equipment_lifecycle_events
                  (division_id, asset_id, event_type, performed_by)
                VALUES (%s, %s, 'installed', 'test-subject')
                """,
                (did, str(asset_row["id"])),
            )
            # Attempt UPDATE should fail (append-only trigger)
            with self.assertRaises(psycopg.errors.RaiseException):
                conn.execute(
                    """
                    UPDATE alkes.equipment_lifecycle_events
                    SET event_type='commissioned'
                    WHERE division_id=%s AND asset_id=%s
                    """,
                    (did, str(asset_row["id"])),
                )

    def test_04_lifecycle_state_transition(self):
        with self._conn() as conn:
            self._role(conn)
            did = self._division_id(conn)
            pid = self._create_product(conn)
            sid = self._create_serial(conn, pid)
            asset_row = conn.execute(
                """
                INSERT INTO alkes.equipment_assets
                  (division_id, product_id, serial_unit_id, asset_tag,
                   lifecycle_state)
                VALUES (%s, %s, %s, %s, 'received')
                RETURNING id, lifecycle_state
                """,
                (did, pid, sid, f"ASSET-STATE-{uuid4().hex[:8]}"),
            ).fetchone()
            self.assertEqual(asset_row["lifecycle_state"], "received")
            conn.execute(
                """
                INSERT INTO alkes.equipment_lifecycle_events
                  (division_id, asset_id, event_type, performed_by)
                VALUES (%s, %s, 'installed', 'test-subject')
                """,
                (did, str(asset_row["id"])),
            )
            updated = conn.execute(
                """
                SELECT lifecycle_state FROM alkes.equipment_assets
                WHERE division_id=%s AND id=%s
                """,
                (did, str(asset_row["id"])),
            ).fetchone()
            self.assertEqual(updated["lifecycle_state"], "installed")


if __name__ == "__main__":
    unittest.main()
