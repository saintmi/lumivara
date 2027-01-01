"""Neon Managed Auth access-token verification shared by every router.

One cached JWKS client per issuer is reused across requests instead of being
rebuilt per call (a per-request client fetched the key set from the identity
provider on every authenticated request). An identity-provider outage is a
service-side failure (503), never reported as an invalid credential (401).
"""

from __future__ import annotations

import os
import threading
from typing import Any

import jwt
from fastapi import HTTPException
from jwt import PyJWKClient, PyJWKClientConnectionError

REQUIRED_CLAIMS = ["exp", "iat", "sub", "iss", "aud"]

_clients: dict[str, PyJWKClient] = {}
_lock = threading.Lock()


def jwks_client(url: str) -> PyJWKClient:
    with _lock:
        client = _clients.get(url)
        if client is None:
            # PyJWKClient keeps the fetched key set for its cache lifespan.
            client = PyJWKClient(url, timeout=10)
            _clients[url] = client
        return client


def reset_jwks_cache() -> None:
    """Forget cached key sets (tests and issuer changes)."""
    with _lock:
        _clients.clear()


def verify_neon_token(token: str) -> dict[str, Any]:
    token = token.removeprefix("Bearer ").strip()
    jwks_url = os.environ.get("JWT_JWKS_URL")
    issuer = os.environ.get("JWT_ISSUER")
    audience = os.environ.get("JWT_AUDIENCE")
    if not jwks_url or not issuer or not audience:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    try:
        signing_key = jwks_client(jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            # Algorithm is pinned; "none", HMAC and RSA tokens are rejected.
            algorithms=["EdDSA"],
            issuer=issuer,
            audience=audience,
            options={"require": REQUIRED_CLAIMS},
        )
    except PyJWKClientConnectionError as exc:
        raise HTTPException(status_code=503, detail="Identity provider is unavailable") from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid access token") from exc
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise HTTPException(status_code=401, detail="Token subject is missing")
    return claims
