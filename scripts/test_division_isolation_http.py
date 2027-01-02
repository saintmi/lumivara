"""Wave 3 HTTP authorization tests against disposable PostgreSQL 18.

These tests exercise real API routing, membership lookup, role-specific DB access,
and cross-division denial. They must never target production Neon.
"""

from __future__ import annotations

import os
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from lumivara_test_guard import connect_test_db, get_test_dsn, validate_test_env
from psycopg.rows import dict_row

from api.index import app
from api.main import verified_claims


class DivisionIsolationHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dsn = get_test_dsn()
        validate_test_env(cls.dsn)
        if cls.dsn is None:
            raise unittest.SkipTest("BLOCKED_ENV: LUMIVARA_TEST_DATABASE_URL is not configured.")

        os.environ["DATABASE_URL_ALKES"] = cls.dsn
        os.environ["DATABASE_URL_CADAS"] = cls.dsn
        cls.alkes_subject = f"ci-w3-alkes-{uuid4().hex}"
        cls.cadas_subject = f"ci-w3-cadas-{uuid4().hex}"
        cls.inactive_subject = f"ci-w3-inactive-{uuid4().hex}"

        with connect_test_db(cls.dsn, row_factory=dict_row) as conn:
            divisions = {
                row["code"]: row["id"]
                for row in conn.execute(
                    "SELECT code,id FROM core.divisions WHERE code IN ('supplier_alkes','cadas')"
                ).fetchall()
            }
            if set(divisions) != {"supplier_alkes", "cadas"}:
                raise AssertionError("Both canonical divisions must exist")

            for subject, email, division, active in (
                (cls.alkes_subject, f"{cls.alkes_subject}@example.invalid", "supplier_alkes", True),
                (cls.cadas_subject, f"{cls.cadas_subject}@example.invalid", "cadas", True),
                (
                    cls.inactive_subject,
                    f"{cls.inactive_subject}@example.invalid",
                    "supplier_alkes",
                    False,
                ),
            ):
                user = conn.execute(
                    """
                    INSERT INTO core.app_users(auth_subject,email,display_name,is_active)
                    VALUES (%s,%s,%s,%s) RETURNING id
                    """,
                    (subject, email, "Wave 3 isolation test", active),
                ).fetchone()
                conn.execute(
                    """
                    INSERT INTO core.division_memberships(user_id,division_id,role_code)
                    VALUES (%s,%s,'division_admin')
                    """,
                    (user["id"], divisions[division]),
                )

        cls.previous_override = app.dependency_overrides.get(verified_claims)
        cls.subject = cls.alkes_subject
        app.dependency_overrides[verified_claims] = lambda: {"sub": cls.subject}
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.dependency_overrides.pop(verified_claims, None)
        if cls.previous_override is not None:
            app.dependency_overrides[verified_claims] = cls.previous_override

    def _as_subject(self, subject: str) -> None:
        type(self).subject = subject

    def test_01_alkes_member_can_access_only_alkes_identity_and_catalog(self):
        self._as_subject(self.alkes_subject)
        own = self.client.get("/v1/supplier_alkes/me")
        foreign = self.client.get("/v1/cadas/me")
        own_catalog = self.client.get("/v1/supplier_alkes/catalog/suppliers")
        foreign_catalog = self.client.get("/v1/cadas/catalog/students")
        self.assertEqual(own.status_code, 200, own.text)
        self.assertEqual(own.json()["division"], "supplier_alkes")
        self.assertEqual(foreign.status_code, 403, foreign.text)
        self.assertEqual(own_catalog.status_code, 200, own_catalog.text)
        self.assertEqual(foreign_catalog.status_code, 403, foreign_catalog.text)

    def test_02_cadas_member_can_access_only_cadas_identity_and_catalog(self):
        self._as_subject(self.cadas_subject)
        own = self.client.get("/v1/cadas/me")
        foreign = self.client.get("/v1/supplier_alkes/me")
        own_catalog = self.client.get("/v1/cadas/catalog/students")
        foreign_catalog = self.client.get("/v1/supplier_alkes/catalog/suppliers")
        self.assertEqual(own.status_code, 200, own.text)
        self.assertEqual(own.json()["division"], "cadas")
        self.assertEqual(foreign.status_code, 403, foreign.text)
        self.assertEqual(own_catalog.status_code, 200, own_catalog.text)
        self.assertEqual(foreign_catalog.status_code, 403, foreign_catalog.text)

    def test_03_inactive_user_is_denied_even_with_membership(self):
        self._as_subject(self.inactive_subject)
        response = self.client.get("/v1/supplier_alkes/me")
        self.assertEqual(response.status_code, 403, response.text)

    def test_04_unknown_division_is_not_routed_to_a_runtime_role(self):
        self._as_subject(self.alkes_subject)
        response = self.client.get("/v1/unknown-division/me")
        self.assertEqual(response.status_code, 404, response.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
