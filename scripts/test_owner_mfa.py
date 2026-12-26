from __future__ import annotations

import unittest

from api.index import app
from api.owner_mfa import (
    OWNER_EMAIL,
    router as owner_mfa_router,
    decrypt_totp_secret,
    encrypt_totp_secret,
    totp_code,
    verify_totp,
)


class OwnerTotpTests(unittest.TestCase):
    def test_totp_matches_current_and_adjacent_time_steps(self):
        secret = "JBSWY3DPEHPK3PXP"
        timestamp = 1_700_000_000
        code = totp_code(secret, timestamp)
        self.assertTrue(verify_totp(secret, code, timestamp))
        self.assertTrue(verify_totp(secret, code, timestamp + 30))
        self.assertFalse(verify_totp(secret, "000000", timestamp, window=0))

    def test_encrypted_secret_is_bound_to_owner_id(self):
        key = bytes(range(32))
        encrypted = encrypt_totp_secret("JBSWY3DPEHPK3PXP", "owner-1", key)
        self.assertEqual(decrypt_totp_secret(encrypted, "owner-1", key), "JBSWY3DPEHPK3PXP")
        with self.assertRaises(Exception):
            decrypt_totp_secret(encrypted, "owner-2", key)

    def test_owner_mfa_routes_are_registered(self):
        required = {
            ("GET", "/v1/owner/mfa/status"),
            ("POST", "/v1/owner/mfa/enroll"),
            ("POST", "/v1/owner/mfa/confirm"),
            ("POST", "/v1/owner/mfa/verify"),
        }
        actual = {
            (method, route.path)
            for route in app.routes
            for method in getattr(route, "methods", set())
        }
        router_actual = {
            (method, "/v1/owner/mfa" + route.path)
            for route in owner_mfa_router.routes
            for method in getattr(route, "methods", set())
        }
        print("Owner MFA router routes:", sorted(router_actual))
        print("Owner MFA app routes:", sorted(x for x in actual if "owner" in x[1]))
        self.assertTrue(required <= router_actual, sorted(required - router_actual))
        self.assertTrue(required <= actual, sorted(required - actual))

    def test_owner_identity_is_fixed_to_the_provisioned_email(self):
        self.assertEqual(OWNER_EMAIL, "koenbroto@gmail.com")


if __name__ == "__main__":
    unittest.main()
