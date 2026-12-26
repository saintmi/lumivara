"""Real HTTP-to-PostgreSQL transaction tests against disposable PostgreSQL 18."""
from __future__ import annotations

import os
import unittest
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from api.index import app
from api.main import verified_claims
from lumivara_test_guard import get_test_dsn, validate_test_env, verify_server_is_loopback, verify_test_database

DIVISION = "supplier_alkes"


class SalesOrderHttpDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = get_test_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: LUMIVARA_TEST_DATABASE_URL is not configured.")
        os.environ["DATABASE_URL_ALKES"] = cls.dsn
        cls.subject = f"ci-http-{uuid4().hex}"
        with psycopg.connect(cls.dsn, row_factory=dict_row) as conn:
            if not verify_server_is_loopback(conn):
                raise RuntimeError("BLOCKED_ENV: PostgreSQL server address is not loopback.")
            verify_test_database(conn)
            did = conn.execute("SELECT id FROM core.divisions WHERE code=%s", (DIVISION,)).fetchone()["id"]
            user = conn.execute(
                """INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                   VALUES (%s,%s,'CI HTTP Integration',true) RETURNING id""",
                (cls.subject, f"{cls.subject}@example.invalid"),
            ).fetchone()
            conn.execute(
                """INSERT INTO core.division_memberships(user_id,division_id,role_code)
                   VALUES (%s,%s,'operator')""",
                (user["id"], did),
            )
            unit = conn.execute(
                """INSERT INTO alkes.units_of_measure(division_id,code,name,precision)
                   VALUES (%s,%s,'HTTP unit',0) RETURNING id""",
                (did, f"HTTP-UT-{uuid4().hex}"),
            ).fetchone()
            product = conn.execute(
                """INSERT INTO alkes.products(division_id,sku,name,base_uom_id)
                   VALUES (%s,%s,'HTTP product',%s) RETURNING id""",
                (did, f"HTTP-SKU-{uuid4().hex}", unit["id"]),
            ).fetchone()
            cls.product_id = str(product["id"])
        cls.previous_override = app.dependency_overrides.get(verified_claims)
        app.dependency_overrides[verified_claims] = lambda: {"sub": cls.subject}
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.pop(verified_claims, None)
        if cls.previous_override is not None:
            app.dependency_overrides[verified_claims] = cls.previous_override

    def _payload(self, order_number, product_id=None):
        return {
            "order_number": order_number,
            "customer_name": "CI transaction customer",
            "currency_code": "IDR",
            "lines": [{
                "line_no": 1,
                "product_id": product_id or self.product_id,
                "ordered_qty": 2,
                "unit_price": 125000,
            }],
        }

    def test_http_commit_and_idempotent_replay(self):
        number, key = f"HTTP-SO-{uuid4().hex}", f"HTTP-IDEM-{uuid4().hex}"
        payload = self._payload(number)
        first = self.client.post(
            f"/v1/{DIVISION}/sales-orders", json=payload, headers={"Idempotency-Key": key}
        )
        replay = self.client.post(
            f"/v1/{DIVISION}/sales-orders", json=payload, headers={"Idempotency-Key": key}
        )
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(replay.status_code, 201, replay.text)
        self.assertEqual(first.json()["id"], replay.json()["id"])
        with psycopg.connect(self.dsn, row_factory=dict_row) as conn:
            count = conn.execute(
                "SELECT count(*) AS n FROM alkes.sales_orders WHERE order_number=%s", (number,)
            ).fetchone()["n"]
            self.assertEqual(count, 1)

    def test_http_line_failure_rolls_back_order_and_idempotency(self):
        number, key = f"HTTP-ROLLBACK-{uuid4().hex}", f"HTTP-ROLLBACK-IDEM-{uuid4().hex}"
        response = self.client.post(
            f"/v1/{DIVISION}/sales-orders",
            json=self._payload(number, str(uuid4())),
            headers={"Idempotency-Key": key},
        )
        self.assertEqual(response.status_code, 409, response.text)
        with psycopg.connect(self.dsn, row_factory=dict_row) as conn:
            order_count = conn.execute(
                "SELECT count(*) AS n FROM alkes.sales_orders WHERE order_number=%s", (number,)
            ).fetchone()["n"]
            idem_count = conn.execute(
                """SELECT count(*) AS n FROM core.api_idempotency
                   WHERE idempotency_key=%s AND operation='sales-order:create'""",
                (key,),
            ).fetchone()["n"]
            self.assertEqual(order_count, 0)
            self.assertEqual(idem_count, 0)


if __name__ == "__main__":
    unittest.main()
