"""PostgreSQL-backed /readyz tests.

CI uses its isolated PostgreSQL 18 service. The same test can be run against
real Neon credentials by supplying all four DATABASE_URL_* variables.
LUMIVARA_TEST_MODE is only for the disposable CI superuser connection.
"""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from api.main import app


class ReadyzIntegrationTests(unittest.TestCase):
    def test_readyz_checks_all_three_database_connections(self):
        dsn = os.environ.get("LUMIVARA_TEST_DATABASE_URL")
        if dsn:
            with patch.dict(
                os.environ,
                {
                    "DATABASE_URL_ALKES": dsn,
                    "DATABASE_URL_CADAS": dsn,
                    "DATABASE_URL_OWNER_READONLY": dsn,
                    "DATABASE_URL_OWNER_AUTH": dsn,
                    "LUMIVARA_TEST_MODE": "1",
                },
            ):
                response = TestClient(app).get("/readyz")
        else:
            required = (
                "DATABASE_URL_ALKES",
                "DATABASE_URL_CADAS",
                "DATABASE_URL_OWNER_READONLY",
                "DATABASE_URL_OWNER_AUTH",
            )
            missing = [name for name in required if not os.environ.get(name)]
            if missing:
                self.fail("BLOCKED_ENV: missing runtime DSNs: " + ", ".join(missing))
            with patch.dict(os.environ, {"LUMIVARA_TEST_MODE": "0"}):
                response = TestClient(app).get("/readyz")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"status": "ready"})

    def test_readyz_failure_hides_internal_database_details(self):
        internal_detail = (
            "DATABASE_URL_OWNER_READONLY login lumivara_owner_login "
            "role lumivara_owner_readonly failed"
        )
        with patch(
            "api.main._probe_runtime_database",
            side_effect=HTTPException(status_code=503, detail=internal_detail),
        ):
            response = TestClient(app).get("/readyz")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {"detail": "Database readiness checks failed"},
        )
        self.assertNotIn("DATABASE_URL_", response.text)
        self.assertNotIn("lumivara_owner_login", response.text)
        self.assertNotIn("lumivara_owner_readonly", response.text)


if __name__ == "__main__":
    unittest.main()
