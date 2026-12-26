"""Unit tests for the shared test environment guard.

These tests do not connect to any database. They verify the guard logic
against a matrix of DSN and environment combinations.
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lumivara_test_guard import get_test_dsn, is_allowed_test_server_address, validate_test_env


class GuardEnvironmentTests(unittest.TestCase):
    """Test guard behavior across environment variables."""

    def setUp(self):
        self._original_environment = {key: os.environ.get(key) for key in ("GITHUB_ACTIONS", "CI")}
        os.environ.pop("LUMIVARA_TEST_MODE", None)
        os.environ.pop("LUMIVARA_TEST_DATABASE_URL", None)

    def tearDown(self):
        os.environ.pop("LUMIVARA_TEST_MODE", None)
        os.environ.pop("LUMIVARA_TEST_DATABASE_URL", None)
        for key, value in self._original_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_guard_passes_with_loopback_test_mode(self):
        dsn = "postgresql://test:test@127.0.0.1:5432/lumivara_test_run1?sslmode=disable"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        # Should not raise
        validate_test_env(dsn)

    def test_guard_passes_with_localhost(self):
        dsn = "postgresql://test:test@localhost:5432/lumivara_test_run2?sslmode=disable"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        validate_test_env(dsn)

    def test_guard_passes_with_ipv6_loopback(self):
        dsn = "postgresql://test:test@[::1]:5432/lumivara_test_run3?sslmode=disable"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        validate_test_env(dsn)

    def test_guard_fails_without_test_mode(self):
        dsn = "postgresql://test:test@127.0.0.1:5432/lumivara_test_run1?sslmode=disable"
        os.environ.pop("LUMIVARA_TEST_MODE", None)
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_env(dsn)
        self.assertIn("BLOCKED_ENV", str(ctx.exception))

    def test_guard_fails_on_neon_hostname(self):
        dsn = "postgresql://user:pass@ep-xyz.neon.tech/lumivara_test_run?sslmode=require"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_env(dsn)
        self.assertIn("BLOCKED_ENV", str(ctx.exception))

    def test_guard_fails_on_public_hostname(self):
        dsn = "postgresql://user:pass@db.example.com:5432/lumivara_test_run?sslmode=require"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_env(dsn)
        self.assertIn("BLOCKED_ENV", str(ctx.exception))

    def test_guard_fails_on_production_database(self):
        dsn = "postgresql://test:test@127.0.0.1:5432/lumivara?sslmode=disable"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_env(dsn)
        self.assertIn("BLOCKED_ENV", str(ctx.exception))

    def test_guard_fails_on_non_test_database(self):
        dsn = "postgresql://test:test@127.0.0.1:5432/myapp_db?sslmode=disable"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_env(dsn)
        self.assertIn("BLOCKED_ENV", str(ctx.exception))

    def test_guard_fails_on_database_with_prod_word(self):
        dsn = "postgresql://test:test@127.0.0.1:5432/lumivara_test_prod?sslmode=disable"
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_env(dsn)
        self.assertIn("BLOCKED_ENV", str(ctx.exception))

    def test_guard_passes_with_none_dsn(self):
        # None DSN means not configured; callers skip, no raise.
        os.environ.pop("LUMIVARA_TEST_MODE", None)
        validate_test_env(None)

    def test_guard_fails_on_invalid_dsn(self):
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_env("not-a-dsn")
        self.assertIn("BLOCKED_ENV", str(ctx.exception))

    def test_get_test_dsn_returns_none_when_unset(self):
        os.environ.pop("LUMIVARA_TEST_MODE", None)
        dsn = get_test_dsn()
        self.assertIsNone(dsn)

    def test_get_test_dsn_returns_dsn_when_passes(self):
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        os.environ["LUMIVARA_TEST_DATABASE_URL"] = (
            "postgresql://test:test@127.0.0.1:5432/lumivara_test_run1?sslmode=disable"
        )
        dsn = get_test_dsn()
        self.assertIsNotNone(dsn)

    def test_server_address_accepts_loopback(self):
        self.assertTrue(is_allowed_test_server_address("127.0.0.1"))
        self.assertTrue(is_allowed_test_server_address("::1"))

    def test_private_bridge_requires_github_actions(self):
        os.environ.pop("GITHUB_ACTIONS", None)
        os.environ.pop("CI", None)
        self.assertFalse(is_allowed_test_server_address("172.18.0.2"))
        os.environ["GITHUB_ACTIONS"] = "true"
        os.environ["CI"] = "true"
        self.assertTrue(is_allowed_test_server_address("172.18.0.2"))
        self.assertFalse(is_allowed_test_server_address("8.8.8.8"))

    def test_get_test_dsn_returns_none_when_guard_fails(self):
        os.environ["LUMIVARA_TEST_MODE"] = "1"
        os.environ["LUMIVARA_TEST_DATABASE_URL"] = (
            "postgresql://user:pass@neon.tech/lumivara_test?sslmode=require"
        )
        # get_test_dsn raises; that is the guard working.
        # For the None-return case, we test with a failing DSN by catching.
        try:
            get_test_dsn()
            # If it doesn't raise, that's a failure of the guard
            self.fail("Guard did not reject NeonDB DSN")
        except RuntimeError:
            pass


if __name__ == "__main__":
    unittest.main()
