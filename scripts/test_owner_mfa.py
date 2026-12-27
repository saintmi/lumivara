from __future__ import annotations

import unittest

from api.index import app
from api.owner_mfa import OWNER_AUTH_ROLE, OWNER_EMAIL, owner_mfa_claims, owner_mfa_status


class OwnerAuthTests(unittest.TestCase):
    def test_owner_identity_is_fixed_to_the_provisioned_email(self):
        self.assertEqual(OWNER_EMAIL, "koenbroto@gmail.com")

    def test_owner_authorization_uses_neon_session_and_runtime_role(self):
        self.assertTrue(callable(owner_mfa_claims))
        self.assertEqual(OWNER_AUTH_ROLE, "lumivara_owner_auth_runtime")
        self.assertTrue(callable(owner_mfa_status))

    def test_only_owner_membership_status_route_is_exposed(self):
        actual = {
            (method, route.path)
            for route in app.routes
            for method in getattr(route, "methods", set())
        }
        self.assertIn(("GET", "/v1/owner/mfa/status"), actual)
        forbidden = {
            ("POST", "/v1/owner/mfa/enroll"),
            ("POST", "/v1/owner/mfa/confirm"),
            ("POST", "/v1/owner/mfa/verify"),
        }
        self.assertFalse(forbidden & actual, sorted(forbidden & actual))


if __name__ == "__main__":
    unittest.main()
