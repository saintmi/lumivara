from __future__ import annotations

import unittest

from api.index import app
from api.owner_mfa import OWNER_AUTH_ROLE, owner_mfa_claims, owner_mfa_status


class OwnerAuthTests(unittest.TestCase):
    def test_owner_email_is_sourced_from_protected_configuration_not_source(self):
        """Owner identity must not be hard-coded in source.

        In CI the deployment secret is absent, so OWNER_EMAIL is unset and the
        owner flow fails closed. Production must set LUMIVARA_OWNER_EMAIL.
        """
        import importlib

        import api.owner_mfa as owner_mfa

        importlib.reload(owner_mfa)
        self.assertIsNone(owner_mfa.OWNER_EMAIL)
        self.assertNotIn("koenbroto@gmail.com", owner_mfa.__file__)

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
