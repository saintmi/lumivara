from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi import HTTPException

from api.main import DIVISION_CONFIG, current_user, verified_claims
from api.workflows import (
    OWNER_MFA_CLAIMS,
    VERIFIED_CLAIMS,
    _context,
    _write_context,
    router,
)


class NegativeAuthorizationTests(unittest.TestCase):
    def test_only_two_legal_entities_are_configured(self):
        self.assertEqual(set(DIVISION_CONFIG.keys()), {"supplier_alkes", "cadas"})

    def test_write_context_rejects_cross_division(self):
        with (
            patch("api.workflows.current_user", return_value={"role": "division_admin"}),
            patch("api.workflows._division_connection", return_value=("dsn", "role", None)),
        ):
            # cadas user must not mutate supplier_alkes workflows.
            with self.assertRaises(HTTPException) as ctx:
                _write_context("cadas", {}, "supplier_alkes")
            self.assertEqual(ctx.exception.status_code, 404)

            # supplier_alkes user must not mutate cadas workflows.
            with self.assertRaises(HTTPException) as ctx:
                _write_context("supplier_alkes", {}, "cadas")
            self.assertEqual(ctx.exception.status_code, 404)

    def test_context_returns_correct_role_per_division(self):
        with (
            patch("api.workflows.current_user", return_value={"role": "operator"}),
            patch("api.workflows._division_connection", return_value=("dsn", "role", None)),
        ):
            for division in ("supplier_alkes", "cadas"):
                ctx = _context(division, {}, division)
                self.assertEqual(ctx[0]["role"], "operator")

    def test_current_user_rejects_unknown_division(self):
        with self.assertRaises(HTTPException) as ctx:
            current_user("nonexistent_division", {"sub": "x"})
        self.assertEqual(ctx.exception.status_code, 404)

    def test_verified_claims_rejects_missing_token(self):
        with self.assertRaises(HTTPException) as ctx:
            verified_claims(None)
        self.assertEqual(ctx.exception.status_code, 401)

    def test_verified_claims_rejects_non_bearer_token(self):
        with self.assertRaises(HTTPException) as ctx:
            verified_claims("Basic abc123")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_router_prefix_is_v1_division(self):
        self.assertEqual(router.prefix, "/v1/{division}")

    def test_owner_mfa_claims_dependency_is_distinct_from_verified_claims(self):
        self.assertIsNot(OWNER_MFA_CLAIMS, VERIFIED_CLAIMS)

    def test_all_write_routes_have_idempotency_and_write_context(self):
        for route in router.routes:
            methods = getattr(route, "methods", set())
            if methods & {"POST", "PUT", "PATCH", "DELETE"}:
                if "/owner/" in route.path:
                    self.assertTrue(
                        any(
                            dependency.call.__name__ == "owner_sensitive_claims"
                            for dependency in route.dependant.dependencies
                        ),
                        f"missing Owner MFA step-up: {route.path}",
                    )
                    continue
                if "/knowledge/" in route.path and route.path.endswith("/status"):
                    self.assertIn("current_user", route.endpoint.__code__.co_names)
                    self.assertIn("_division_connection", route.endpoint.__code__.co_names)
                    continue
                header_params = route.dependant.header_params
                idempotency = [
                    p for p in header_params if getattr(p, "alias", None) == "Idempotency-Key"
                ]
                self.assertEqual(len(idempotency), 1, f"missing Idempotency-Key: {route.path}")
                self.assertIn(
                    "_write_context",
                    route.endpoint.__code__.co_names,
                    f"missing _write_context: {route.path}",
                )


if __name__ == "__main__":
    unittest.main()
