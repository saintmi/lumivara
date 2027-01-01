from __future__ import annotations

import os
import time
import unittest
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from jwt import PyJWKClientConnectionError

from api.jwks import jwks_client, reset_jwks_cache
from api.main import verified_claims


class NeonManagedAuthJwtTests(unittest.TestCase):
    def setUp(self):
        reset_jwks_cache()

    def tearDown(self):
        reset_jwks_cache()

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
            patch("api.jwks.PyJWKClient") as jwks,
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
            patch("api.jwks.PyJWKClient") as jwks,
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

    def _token(self, issuer, key, claims):
        base = {
            "sub": "neon-user-123",
            "iss": issuer,
            "aud": issuer,
            "iat": int(time.time()),
            "exp": int(time.time()) + 300,
        }
        base.update(claims)
        return jwt.encode(base, key, algorithm="EdDSA")

    def _env(self, issuer):
        return patch.dict(
            os.environ,
            {
                "JWT_JWKS_URL": issuer + "/lumivara/auth/.well-known/jwks.json",
                "JWT_ISSUER": issuer,
                "JWT_AUDIENCE": issuer,
            },
            clear=False,
        )

    def _rejects(self, token, key, status):
        issuer = "https://example.neonauth.aws.neon.tech"
        with self._env(issuer), patch("api.jwks.PyJWKClient") as jwks:
            jwks.return_value.get_signing_key_from_jwt.return_value.key = key
            with self.assertRaises(HTTPException) as raised:
                verified_claims("Bearer " + token)
        self.assertEqual(raised.exception.status_code, status, raised.exception.detail)

    def test_rejects_wrong_audience_and_expired_token(self):
        issuer = "https://example.neonauth.aws.neon.tech"
        key = Ed25519PrivateKey.generate()
        self._rejects(self._token(issuer, key, {"aud": "someone-else"}), key.public_key(), 401)
        self._rejects(
            self._token(issuer, key, {"exp": int(time.time()) - 10}), key.public_key(), 401
        )

    def test_rejects_missing_required_claims_and_algorithm_confusion(self):
        issuer = "https://example.neonauth.aws.neon.tech"
        key = Ed25519PrivateKey.generate()
        now = int(time.time())
        without_exp = jwt.encode(
            {"sub": "u", "iss": issuer, "aud": issuer, "iat": now}, key, algorithm="EdDSA"
        )
        self._rejects(without_exp, key.public_key(), 401)
        # Unsigned ("none") and HMAC-signed tokens never pass the pinned EdDSA check.
        unsigned = jwt.encode(
            {"sub": "u", "iss": issuer, "aud": issuer, "iat": now, "exp": now + 60},
            None,
            algorithm="none",
        )
        hmac = jwt.encode(
            {"sub": "u", "iss": issuer, "aud": issuer, "iat": now, "exp": now + 60},
            "secret",
            algorithm="HS256",
        )
        for token in (unsigned, hmac):
            with self._env(issuer), patch("api.jwks.PyJWKClient") as jwks:
                jwks.return_value.get_signing_key_from_jwt.return_value.key = key.public_key()
                with self.assertRaises(HTTPException) as raised:
                    verified_claims("Bearer " + token)
            self.assertEqual(raised.exception.status_code, 401)

    def test_identity_provider_outage_is_a_service_error_not_invalid_token(self):
        issuer = "https://example.neonauth.aws.neon.tech"
        key = Ed25519PrivateKey.generate()
        token = self._token(issuer, key, {})
        with self._env(issuer), patch("api.jwks.PyJWKClient") as jwks:
            jwks.return_value.get_signing_key_from_jwt.side_effect = PyJWKClientConnectionError(
                "connection refused"
            )
            with self.assertRaises(HTTPException) as raised:
                verified_claims("Bearer " + token)
        self.assertEqual(raised.exception.status_code, 503, raised.exception.detail)

    def test_jwks_client_is_cached_per_issuer_url(self):
        reset_jwks_cache()
        with patch("api.jwks.PyJWKClient") as jwks:
            jwks.side_effect = lambda url, **kwargs: {"url": url}
            first = jwks_client("https://a.example/jwks.json")
            second = jwks_client("https://a.example/jwks.json")
            other = jwks_client("https://b.example/jwks.json")
        self.assertIs(first, second)
        self.assertIsNot(first, other)
        self.assertEqual(jwks.call_count, 2)
        reset_jwks_cache()
        with patch("api.jwks.PyJWKClient") as jwks:
            jwks.side_effect = lambda url, **kwargs: {"url": url}
            jwks_client("https://a.example/jwks.json")
        self.assertEqual(jwks.call_count, 1)


if __name__ == "__main__":
    unittest.main()
