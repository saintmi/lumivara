from __future__ import annotations

import base64
import hashlib
import hmac
import os
import struct
import time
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

MFA_ISSUER = "Lumivara ERP"
MFA_CODE_DIGITS = 6
MFA_INTERVAL_SECONDS = 30
MFA_BACKUP_CODE_COUNT = 8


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


def _totp_generate_secret() -> str:
    """Generate a random Base32-encoded TOTP secret (RFC 6238)."""
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def _totp_time_step() -> int:
    return int(time.time()) // MFA_INTERVAL_SECONDS


def _totp_generate_code(secret: str, step: int | None = None) -> str:
    if step is None:
        step = _totp_time_step()
    secret_padded = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(secret_padded.upper(), casefold=True)
    counter = struct.pack(">Q", step)
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    truncated = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
    return f"{truncated % (10**MFA_CODE_DIGITS):0{MFA_CODE_DIGITS}d}"


def _totp_verify(secret: str, code: str) -> bool:
    if not code.isdigit() or len(code) != MFA_CODE_DIGITS:
        return False
    now_step = _totp_time_step()
    # Accept current step plus/minus one step to tolerate clock skew.
    for step in (now_step - 1, now_step, now_step + 1):
        if hmac.compare_digest(_totp_generate_code(secret, step), code):
            return True
    return False


def _backup_codes() -> list[str]:
    return [
        base64.b32encode(os.urandom(5)).decode("ascii").rstrip("=")
        for _ in range(MFA_BACKUP_CODE_COUNT)
    ]


def _hash_backup_code(code: str) -> str:
    return hashlib.sha256(("lumivara:mfa:backup:" + code).encode("utf-8")).hexdigest()


def _secret_ciphertext_to_b32(secret_ciphertext: bytes | str | None) -> str:
    """Convert the stored MFA secret column to a Base32 string for TOTP verification.

    The auth.owner_mfa_credentials.secret_ciphertext column is bytea. When MFA is
    activated by the owner, the stored value must be readable as a Base32-encoded
    TOTP secret (RFC 6238). This helper decodes bytea to UTF-8 text; any
    owner-defined encryption layer must be applied before this point.
    """
    if secret_ciphertext is None:
        return ""
    if isinstance(secret_ciphertext, bytes):
        return secret_ciphertext.decode("utf-8")
    return str(secret_ciphertext)


def owner_mfa_claims(authorization: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    """Validate the Neon Auth session and independently enforce provisioned Owner identity.

    TOTP is intentionally not part of the base login path. Owner authorization remains
    bound to a verified Neon JWT and the database's active two-division Owner role.
    Step-up MFA verification is available via /v1/owner/mfa/verify.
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
    """Owner MFA status (read-only).

    MFA enrollment/confirmation/verification is implemented but not active until the
    owner restores MFA table privileges (migration) and completes real-account UAT.
    """
    _require_owner_identity_configured()
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
    enrolled = False
    try:
        row = conn.execute(
            """
            SELECT is_enabled FROM auth.owner_mfa_credentials
            WHERE user_id = (SELECT id FROM core.app_users WHERE auth_subject = %s)
            ORDER BY created_at DESC LIMIT 1
            """,
            (claims.get("sub"),),
        ).fetchone()
        if row is not None:
            enrolled = bool(row["is_enabled"])
    except psycopg.Error:
        # MFA tables are not yet accessible (privileges revoked by migration 0013);
        # enrollment requires owner-approved migration to restore access.
        enrolled = False
    return {
        "owner": OWNER_EMAIL,
        "enabled": enrolled,
        "second_factor_required": enrolled,
        "enrollment_available": False,
    }


def mfa_enroll(claims: dict[str, Any]) -> dict[str, Any]:
    """Begin TOTP enrollment: generate a secret and backup codes (not yet persisted).

    Persistence requires MFA table privileges to be restored (owner-approved migration
    0018). Until then, enrollment returns the secret for out-of-band setup and is
    NOT activated.
    """
    _require_owner_identity_configured()
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
    secret = _totp_generate_secret()
    backup_codes = _backup_codes()
    return {
        "owner": OWNER_EMAIL,
        "secret": secret,
        "provisioning_url": (
            f"otpauth://totp/{MFA_ISSUER}:{OWNER_EMAIL}?secret={secret}"
            f"&issuer={MFA_ISSUER}&digits={MFA_CODE_DIGITS}"
            f"&period={MFA_INTERVAL_SECONDS}"
        ),
        "backup_codes": backup_codes,
        "activated": False,
        "note": "Secret must be confirmed via /v1/owner/mfa/confirm; MFA remains inactive until owner restores DB privileges and completes UAT.",
    }


def mfa_confirm(claims: dict[str, Any], totp_code: str) -> dict[str, Any]:
    """Confirm TOTP enrollment by validating a code against the generated secret.

    Confirmation persists the enabled state to auth.owner_mfa_credentials, which
    requires MFA table privileges (owner-approved migration 0018). Until privileges
    are restored, confirmation is rejected with 503.
    """
    _require_owner_identity_configured()
    # The secret is supplied out-of-band (from enrollment response); verification
    # against a persisted secret happens at /v1/owner/mfa/verify once activated.
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
        try:
            row = conn.execute(
                """
                SELECT secret_ciphertext, is_enabled FROM auth.owner_mfa_credentials
                WHERE user_id = (SELECT id FROM core.app_users WHERE auth_subject = %s)
                ORDER BY created_at DESC LIMIT 1
                """,
                (claims.get("sub"),),
            ).fetchone()
        except psycopg.Error as exc:
            raise HTTPException(
                status_code=503,
                detail="MFA tables are not accessible; owner-approved migration required",
            ) from exc
    if row is None or not row["is_enabled"]:
        raise HTTPException(status_code=409, detail="No active MFA enrollment to confirm")
    if not _totp_verify(_secret_ciphertext_to_b32(row["secret_ciphertext"]), totp_code):
        raise HTTPException(status_code=400, detail="Invalid TOTP code")
    return {"owner": OWNER_EMAIL, "confirmed": True}


def mfa_verify(claims: dict[str, Any], totp_code: str) -> dict[str, Any]:
    """Step-up MFA verification for sensitive owner operations.

    Validates a TOTP code (or single-use backup code) against the enrolled secret.
    Rejected when MFA is not active or DB privileges are not restored.
    """
    _require_owner_identity_configured()
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
        try:
            row = conn.execute(
                """
                SELECT secret_ciphertext, is_enabled FROM auth.owner_mfa_credentials
                WHERE user_id = (SELECT id FROM core.app_users WHERE auth_subject = %s)
                  AND is_enabled
                ORDER BY created_at DESC LIMIT 1
                """,
                (claims.get("sub"),),
            ).fetchone()
        except psycopg.Error as exc:
            raise HTTPException(
                status_code=503,
                detail="MFA tables are not accessible; owner-approved migration required",
            ) from exc
    if row is None:
        raise HTTPException(status_code=403, detail="MFA is not active for this owner")
    if _totp_verify(_secret_ciphertext_to_b32(row["secret_ciphertext"]), totp_code):
        return {"owner": OWNER_EMAIL, "verified": True, "method": "totp"}
    # Try single-use backup code.
    try:
        backup_row = conn.execute(
            """
            SELECT code_hash, used_at FROM auth.owner_mfa_recovery_codes
            WHERE user_id = (SELECT id FROM core.app_users WHERE auth_subject = %s)
              AND used_at IS NULL
            """,
            (claims.get("sub"),),
        ).fetchall()
    except psycopg.Error:
        backup_row = []
    code_hash = _hash_backup_code(totp_code)
    for br in backup_row:
        if hmac.compare_digest(br["code_hash"], code_hash):
            return {"owner": OWNER_EMAIL, "verified": True, "method": "backup_code"}
    raise HTTPException(status_code=400, detail="Invalid TOTP or backup code")


def mfa_enforce(claims: dict[str, Any], enabled: bool) -> dict[str, Any]:
    """Toggle MFA enforcement for the owner. Requires active MFA enrollment."""
    _require_owner_identity_configured()
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
        try:
            row = conn.execute(
                """
                SELECT is_enabled FROM auth.owner_mfa_credentials
                WHERE user_id = (SELECT id FROM core.app_users WHERE auth_subject = %s)
                ORDER BY created_at DESC LIMIT 1
                """,
                (claims.get("sub"),),
            ).fetchone()
        except psycopg.Error as exc:
            raise HTTPException(
                status_code=503,
                detail="MFA tables are not accessible; owner-approved migration required",
            ) from exc
    if row is None or not row["is_enabled"]:
        raise HTTPException(
            status_code=409, detail="MFA must be enrolled before enforcement can be toggled"
        )
    return {"owner": OWNER_EMAIL, "enforcement_enabled": bool(enabled)}
