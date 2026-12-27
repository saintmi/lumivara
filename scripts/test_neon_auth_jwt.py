from __future__ import annotations

import os
import time
import unittest
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException

from api.main import verified_claims


class NeonManagedAuthJwtTests(unittest.TestCase):
    def test_accepts_ed25519_token_with_exact_issuer_and_audience(self):
        issuer = "https://example.neonauth.aws.neon.tech"
        audience = issuer
        private_key = Ed25519PrivateKey.generate()
        now = int(time.time())
        token = jwt.encode(
            {
                "sub": "neon-user-123",
                "iss": issuer,
                "aud": audience,
                "iat": now,
                "exp": now + 300,
            },
            private_key,
            algorithm="EdDSA",
        )
        with (
            patch.dict(
                os.environ,
                {
                    "JWT_JWKS_URL": issuer + "/lumivara/auth/.well-known/jwks.json",
                    "JWT_ISSUER": issuer,
                    "JWT_AUDIENCE": audience,
                },
                clear=False,
            ),
            patch("api.main.PyJWKClient") as jwks,
        ):
            jwks.return_value.get_signing_key_from_jwt.return_value.key = private_key.public_key()
            claims = verified_claims("Bearer " + token)
        self.assertEqual(claims["sub"], "neon-user-123")

    def test_rejects_token_with_wrong_issuer(self):
        issuer = "https://example.neonauth.aws.neon.tech"
        private_key = Ed25519PrivateKey.generate()
        now = int(time.time())
        token = jwt.encode(
            {
                "sub": "neon-user-123",
                "iss": "https://wrong.example/auth",
                "aud": issuer,
                "iat": now,
                "exp": now + 300,
            },
            private_key,
            algorithm="EdDSA",
        )
        with (
            patch.dict(
                os.environ,
                {
                    "JWT_JWKS_URL": issuer + "/lumivara/auth/.well-known/jwks.json",
                    "JWT_ISSUER": issuer,
                    "JWT_AUDIENCE": issuer,
                },
                clear=False,
            ),
            patch("api.main.PyJWKClient") as jwks,
        ):
            jwks.return_value.get_signing_key_from_jwt.return_value.key = private_key.public_key()
            with self.assertRaises(HTTPException) as raised:
                verified_claims("Bearer " + token)
        self.assertEqual(raised.exception.status_code, 401)

    def test_missing_auth_configuration_fails_closed(self):
        with patch.dict(
            os.environ,
            {"JWT_JWKS_URL": "", "JWT_ISSUER": "", "JWT_AUDIENCE": ""},
            clear=False,
        ):
            with self.assertRaises(HTTPException) as raised:
                verified_claims("Bearer not-a-token")
        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
