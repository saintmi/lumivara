"""PostgreSQL-backed /readyz tests.

CI uses its isolated PostgreSQL 18 service. The same test can be run against
real Neon credentials by supplying all three DATABASE_URL_* variables.
LUMIVARA_TEST_MODE is only for the disposable CI superuser connection.
"""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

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
                    "LUMIVARA_TEST_MODE": "1",
                },
            ):
                response = TestClient(app).get("/readyz")
        else:
            required = (
                "DATABASE_URL_ALKES",
                "DATABASE_URL_CADAS",
                "DATABASE_URL_OWNER_READONLY",
            )
            missing = [name for name in required if not os.environ.get(name)]
            if missing:
                self.fail("BLOCKED_ENV: missing runtime DSNs: " + ", ".join(missing))
            with patch.dict(os.environ, {"LUMIVARA_TEST_MODE": "0"}):
                response = TestClient(app).get("/readyz")

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["status"], "ready")
        self.assertEqual(
            {item["connection"] for item in payload["checks"]},
            {
                "DATABASE_URL_ALKES",
                "DATABASE_URL_CADAS",
                "DATABASE_URL_OWNER_READONLY",
            },
        )
        self.assertTrue(
            all(item["postgresql"] >= 180000 for item in payload["checks"])
        )
        self.assertTrue(all(item["role"] for item in payload["checks"]))
        owner = next(
            item
            for item in payload["checks"]
            if item["connection"] == "DATABASE_URL_OWNER_READONLY"
        )
        self.assertTrue(owner["read_only"])


if __name__ == "__main__":
    unittest.main()
