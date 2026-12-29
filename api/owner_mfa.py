from __future__ import annotations

import os
from typing import Annotated, Any

import jwt
import psycopg
from fastapi import Header, HTTPException
from jwt import PyJWKClient
from psycopg.rows import dict_row

# Owner identity is read from protected deployment configuration. It is
# intentionally NOT hard-coded in source. When the deployment secret is absent
# the owner flow fails closed (503) instead of authenticating against a
# source-embedded address.
OWNER_EMAIL = os.environ.get("LUMIVARA_OWNER_EMAIL")
OWNER_AUTH_ROLE = "lumivara_owner_auth_runtime"


def _require_owner_identity_configured() -> None:
    if not OWNER_EMAIL:
        raise HTTPException(
            status_code=503,
            detail="Owner identity is not configured in deployment settings",
        )


def _owner_auth_connection() -> psycopg.Connection:
    dsn = os.environ.get("DATABASE_URL_OWNER_AUTH")
    if not dsn:
        raise HTTPException(
            status_code=503, detail="Owner authentication database is not configured"
        )
    try:
        conn = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)
        conn.execute(f"SET ROLE {OWNER_AUTH_ROLE}")
        return conn
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503, detail="Owner authentication database unavailable"
        ) from exc


def _owner_user(conn: psycopg.Connection, claims: dict[str, Any]) -> dict[str, Any]:
    _require_owner_identity_configured()
    email = str(claims.get("email", "")).lower()
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(status_code=403, detail="Token subject is missing")
    if email != OWNER_EMAIL:
        # Generic refusal: never reveal whether an account exists.
        raise HTTPException(status_code=403, detail="Owner identity required")
    row = conn.execute(
        """
        SELECT u.id, u.auth_subject, u.email
        FROM core.app_users u
        JOIN core.division_memberships m ON m.user_id = u.id
        JOIN core.divisions d ON d.id = m.division_id
        WHERE u.auth_subject = %s
          AND lower(u.email) = %s
          AND u.is_active
          AND d.is_active
          AND m.role_code = 'owner'
        GROUP BY u.id, u.auth_subject, u.email
        HAVING count(DISTINCT d.code) = 2
        """,
        (subject, OWNER_EMAIL),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=403, detail="Owner membership is not provisioned")
    return row


def owner_mfa_claims(authorization: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    """Validate the Neon Auth session and independently enforce provisioned Owner identity.

    TOTP is intentionally not part of the login path. Owner authorization remains
    bound to a verified Neon JWT and the database's active two-division Owner role.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    token = authorization.removeprefix("Bearer ").strip()
    jwks_url = os.environ.get("JWT_JWKS_URL")
    issuer = os.environ.get("JWT_ISSUER")
    audience = os.environ.get("JWT_AUDIENCE")
    if not jwks_url or not issuer or not audience:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    try:
        signing_key = PyJWKClient(jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["EdDSA"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid access token") from exc
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
    return claims


def owner_mfa_status(claims: dict[str, Any]) -> dict[str, Any]:
    """Compatibility endpoint used by the login UI to assert Owner membership.

    MFA enrollment/confirmation/verification is not active. Real-account Owner
    MFA requires owner-controlled UAT and is tracked as OWNER ACTION REQUIRED.
    """
    _require_owner_identity_configured()
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
    return {
        "owner": OWNER_EMAIL,
        "enabled": False,
        "second_factor_required": False,
    }
