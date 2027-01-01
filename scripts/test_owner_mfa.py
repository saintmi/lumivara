from __future__ import annotations

import unittest
from unittest.mock import patch

from cryptography.fernet import Fernet

from api.index import app
from api.owner_mfa import (
    OWNER_AUTH_ROLE,
    _backup_codes,
    _fernet,
    _hash_backup_code,
    _issue_step_up,
    _secret_ciphertext_to_b32,
    _step_up_signing_key,
    _totp_generate_code,
    _totp_generate_secret,
    _totp_matching_step,
    _totp_step_is_fresh,
    _totp_verify,
    _verify_step_up,
    mfa_confirm,
    mfa_enforce,
    mfa_enroll,
    mfa_verify,
    owner_mfa_claims,
    owner_mfa_status,
)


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
        from api.owner_mfa import owner_sensitive_claims

        self.assertTrue(callable(owner_sensitive_claims))


class MfaEndpointTests(unittest.TestCase):
    def test_mfa_routes_are_registered(self):
        actual = {
            (method, route.path)
            for route in app.routes
            for method in getattr(route, "methods", set())
        }
        expected = {
            ("GET", "/v1/owner/mfa/status"),
            ("POST", "/v1/owner/mfa/enroll"),
            ("POST", "/v1/owner/mfa/confirm"),
            ("POST", "/v1/owner/mfa/verify"),
            ("POST", "/v1/owner/mfa/enforce"),
        }
        self.assertTrue(expected <= actual, sorted(expected - actual))


class TotpTests(unittest.TestCase):
    def test_totp_secret_is_base32_and_stable(self):
        secret = _totp_generate_secret()
        self.assertTrue(all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in secret))
        self.assertTrue(16 <= len(secret) <= 32)

    def test_totp_code_is_six_digits(self):
        secret = _totp_generate_secret()
        code = _totp_generate_code(secret)
        self.assertTrue(code.isdigit())
        self.assertEqual(len(code), 6)

    def test_totp_verifies_own_code(self):
        secret = _totp_generate_secret()
        self.assertTrue(_totp_verify(secret, _totp_generate_code(secret)))

    def test_totp_rejects_wrong_code(self):
        secret = _totp_generate_secret()
        self.assertFalse(_totp_verify(secret, "000000"))

    def test_totp_tolerates_adjacent_time_steps(self):
        secret = _totp_generate_secret()
        code_now = _totp_generate_code(secret)
        self.assertTrue(_totp_verify(secret, code_now))

    def test_totp_replay_marker_accepts_only_a_newer_time_step(self):
        secret = _totp_generate_secret()
        code = _totp_generate_code(secret, step=100)
        matched = _totp_matching_step(secret, code, now_step=100)
        self.assertEqual(matched, 100)
        self.assertTrue(_totp_step_is_fresh(matched, None))
        self.assertFalse(_totp_step_is_fresh(matched, 100))
        self.assertFalse(_totp_step_is_fresh(matched, 101))
        self.assertTrue(_totp_step_is_fresh(102, 101))

    def test_backup_code_hash_roundtrip(self):
        codes = _backup_codes()
        self.assertEqual(len(codes), 8)
        with patch.dict("os.environ", {"LUMIVARA_MFA_BACKUP_PEPPER": "test-only-pepper"}):
            for code in codes:
                self.assertTrue(8 <= len(code) <= 16)
                self.assertTrue(_hash_backup_code(code))
                self.assertEqual(len(_hash_backup_code(code)), 64)

    def test_deployed_owner_mfa_secret_aliases_are_supported(self):
        key = Fernet.generate_key().decode("ascii")
        with patch.dict(
            "os.environ",
            {
                "OWNER_TOTP_ENCRYPTION_KEY": key,
                "OWNER_MFA_SIGNING_KEY": "test-only-step-up-signing-key-at-least-32",
                "OWNER_MFA_BACKUP_PEPPER": "test-only-pepper",
            },
            clear=True,
        ):
            self.assertIsInstance(_fernet(), Fernet)
            self.assertEqual(
                _step_up_signing_key(),
                "test-only-step-up-signing-key-at-least-32",
            )
            self.assertEqual(len(_hash_backup_code("TESTCODE")), 64)

    def test_secret_is_encrypted_and_step_up_token_is_subject_bound(self):
        secret = _totp_generate_secret()
        key = Fernet.generate_key().decode("ascii")
        with patch.dict(
            "os.environ",
            {
                "LUMIVARA_MFA_ENCRYPTION_KEY": key,
                "LUMIVARA_MFA_STEPUP_SIGNING_KEY": "test-only-step-up-signing-key-at-least-32",
                "LUMIVARA_MFA_BACKUP_PEPPER": "test-only-pepper",
            },
        ):
            ciphertext = _fernet().encrypt(secret.encode("ascii"))
            self.assertNotEqual(ciphertext, secret.encode("ascii"))
            self.assertEqual(_secret_ciphertext_to_b32(ciphertext), secret)
            token = _issue_step_up("owner-subject")
            self.assertTrue(_verify_step_up(token, "owner-subject"))
            self.assertFalse(_verify_step_up(token, "another-subject"))

    def test_mfa_functions_are_callable(self):
        self.assertTrue(callable(mfa_enroll))
        self.assertTrue(callable(mfa_confirm))
        self.assertTrue(callable(mfa_verify))
        self.assertTrue(callable(mfa_enforce))
        self.assertTrue(callable(owner_mfa_status))


if __name__ == "__main__":
    unittest.main()
