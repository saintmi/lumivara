from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

import jwt
import psycopg
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

OWNER_EMAIL = "koenbroto@gmail.com"
OWNER_AUTH_ROLE = "lumivara_owner_auth_runtime"
TOTP_PERIOD_SECONDS = 30
TOTP_DIGITS = 6


class TotpCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=32, pattern=r"^[A-Za-z0-9-]+$")


def totp_code(secret: str, timestamp: float | None = None) -> str:
    counter = int((time.time() if timestamp is None else timestamp) // TOTP_PERIOD_SECONDS)
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
    return str(binary % (10**TOTP_DIGITS)).zfill(TOTP_DIGITS)


def verify_totp(secret: str, code: str, timestamp: float | None = None, window: int = 1) -> bool:
    if len(code) != TOTP_DIGITS or not code.isdigit():
        return False
    current = time.time() if timestamp is None else timestamp
    return any(
        hmac.compare_digest(totp_code(secret, current + (step * TOTP_PERIOD_SECONDS)), code)
        for step in range(-window, window + 1)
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
    email = str(claims.get("email", "")).lower()
    subject = claims.get("sub")
    if email != OWNER_EMAIL or not isinstance(subject, str) or not subject:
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


def _encryption_key() -> bytes:
    value = os.environ.get("OWNER_TOTP_ENCRYPTION_KEY", "")
    try:
        key = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, base64.binascii.Error) as exc:
        raise HTTPException(
            status_code=503, detail="Owner TOTP encryption is not configured"
        ) from exc
    if len(key) != 32:
        raise HTTPException(status_code=503, detail="Owner TOTP encryption key must be 32 bytes")
    return key


def encrypt_totp_secret(secret: str, user_id: str, key: bytes) -> bytes:
    nonce = secrets.token_bytes(12)
    encrypted = AESGCM(key).encrypt(nonce, secret.encode("ascii"), user_id.encode("ascii"))
    return nonce + encrypted


def decrypt_totp_secret(ciphertext: bytes, user_id: str, key: bytes) -> str:
    nonce, encrypted = ciphertext[:12], ciphertext[12:]
    return AESGCM(key).decrypt(nonce, encrypted, user_id.encode("ascii")).decode("ascii")


def _signing_key() -> str:
    key = os.environ.get("OWNER_MFA_SIGNING_KEY", "")
    if len(key) < 32:
        raise HTTPException(status_code=503, detail="Owner MFA signing key is not configured")
    return key


def _issue_owner_token(user: dict[str, Any]) -> str:
    now = datetime.now(timezone.utc)
    issuer = os.environ.get("OWNER_MFA_ISSUER", "https://lumivara-api.vercel.app/owner-mfa")
    audience = os.environ.get("OWNER_MFA_AUDIENCE", "lumivara-owner")
    return jwt.encode(
        {
            "sub": user["auth_subject"],
            "email": OWNER_EMAIL,
            "role": "owner",
            "amr": ["pwd", "totp"],
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=15)).timestamp()),
            "iss": issuer,
            "aud": audience,
        },
        _signing_key(),
        algorithm="HS256",
    )


def owner_mfa_claims(authorization: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Owner MFA bearer token required")
    issuer = os.environ.get("OWNER_MFA_ISSUER", "https://lumivara-api.vercel.app/owner-mfa")
    audience = os.environ.get("OWNER_MFA_AUDIENCE", "lumivara-owner")
    try:
        claims = jwt.decode(
            authorization.removeprefix("Bearer ").strip(),
            _signing_key(),
            algorithms=["HS256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired Owner MFA token") from exc
    if claims.get("role") != "owner" or "totp" not in claims.get("amr", []):
        raise HTTPException(status_code=403, detail="Owner TOTP verification required")
    return claims


def owner_mfa_status(claims: dict[str, Any]) -> dict[str, Any]:
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        row = conn.execute(
            "SELECT enabled FROM auth.owner_mfa_credentials WHERE user_id = %s",
            (user["id"],),
        ).fetchone()
    return {"owner": OWNER_EMAIL, "enabled": bool(row and row["enabled"])}


def owner_mfa_enroll(claims: dict[str, Any]) -> dict[str, str]:
    key = _encryption_key()
    secret = base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        existing = conn.execute(
            """
            SELECT enabled, failed_attempts, locked_until
            FROM auth.owner_mfa_credentials WHERE user_id = %s
            """,
            (user["id"],),
        ).fetchone()
        if existing and existing["enabled"]:
            raise HTTPException(status_code=409, detail="Owner TOTP is already enabled")
        if (
            existing
            and existing["locked_until"]
            and existing["locked_until"] > datetime.now(timezone.utc)
        ):
            raise HTTPException(
                status_code=429, detail="Owner TOTP enrollment is temporarily locked"
            )
        if existing and int(existing["failed_attempts"]) >= 5:
            raise HTTPException(
                status_code=429,
                detail="Owner TOTP enrollment requires administrator reset",
            )
        conn.execute(
            """
            INSERT INTO auth.owner_mfa_credentials
                (user_id, secret_ciphertext, enabled, failed_attempts, locked_until, updated_at)
            VALUES (%s, %s, false, 0, NULL, now())
            ON CONFLICT (user_id) DO UPDATE
            SET secret_ciphertext = EXCLUDED.secret_ciphertext,
                enabled = false,
                failed_attempts = 0,
                locked_until = NULL,
                updated_at = now()
            """,
            (user["id"], encrypt_totp_secret(secret, str(user["id"]), key)),
        )
    return {
        "secret": secret,
        "otpauth_uri": (
            f"otpauth://totp/Lumivara%3A{OWNER_EMAIL}?secret={secret}"
            f"&issuer=Lumivara&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD_SECONDS}"
        ),
    }


def owner_mfa_confirm(request: TotpCodeRequest, claims: dict[str, Any]) -> dict[str, Any]:
    key = _encryption_key()
    recovery_codes = [secrets.token_hex(5).upper() for _ in range(10)]
    denied = False
    locked = False
    user: dict[str, Any] | None = None
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        row = conn.execute(
            """
            SELECT secret_ciphertext, enabled, failed_attempts, locked_until
            FROM auth.owner_mfa_credentials WHERE user_id = %s
            """,
            (user["id"],),
        ).fetchone()
        if row is None or row["enabled"]:
            raise HTTPException(status_code=409, detail="Owner TOTP enrollment is not pending")
        now = datetime.now(timezone.utc)
        if row["locked_until"] and row["locked_until"] > now:
            locked = True
        else:
            secret = decrypt_totp_secret(row["secret_ciphertext"], str(user["id"]), key)
            if not verify_totp(secret, request.code):
                failed_attempts = int(row["failed_attempts"]) + 1
                lock_until = now + timedelta(minutes=15) if failed_attempts >= 5 else None
                conn.execute(
                    """
                    UPDATE auth.owner_mfa_credentials
                    SET failed_attempts = %s, locked_until = %s, updated_at = now()
                    WHERE user_id = %s
                    """,
                    (failed_attempts, lock_until, user["id"]),
                )
                denied = True
            else:
                conn.execute(
                    """
                    UPDATE auth.owner_mfa_credentials
                    SET enabled = true, failed_attempts = 0, locked_until = NULL,
                        last_verified_at = now(), updated_at = now()
                    WHERE user_id = %s
                    """,
                    (user["id"],),
                )
                conn.execute(
                    "DELETE FROM auth.owner_mfa_recovery_codes WHERE user_id = %s",
                    (user["id"],),
                )
                with conn.cursor() as cursor:
                    cursor.executemany(
                        """
                        INSERT INTO auth.owner_mfa_recovery_codes (user_id, code_hash)
                        VALUES (%s, %s)
                        """,
                        [
                            (user["id"], hashlib.sha256(code.encode("ascii")).hexdigest())
                            for code in recovery_codes
                        ],
                    )
    if locked:
        raise HTTPException(
            status_code=429, detail="Owner TOTP enrollment is temporarily locked"
        )
    if denied or user is None:
        raise HTTPException(status_code=422, detail="TOTP code did not match")
    return {
        "owner_token": _issue_owner_token(user),
        "expires_in": 900,
        "recovery_codes": recovery_codes,
    }

def owner_mfa_verify(request: TotpCodeRequest, claims: dict[str, Any]) -> dict[str, Any]:
    key = _encryption_key()
    denied = False
    locked = False
    user: dict[str, Any] | None = None
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        row = conn.execute(
            """
            SELECT secret_ciphertext, enabled, failed_attempts, locked_until
            FROM auth.owner_mfa_credentials WHERE user_id = %s
            """,
            (user["id"],),
        ).fetchone()
        if row is None or not row["enabled"]:
            raise HTTPException(status_code=409, detail="Owner TOTP is not enabled")
        now = datetime.now(timezone.utc)
        if row["locked_until"] and row["locked_until"] > now:
            locked = True
        else:
            secret = decrypt_totp_secret(row["secret_ciphertext"], str(user["id"]), key)
            valid = verify_totp(secret, request.code)
            recovery_id = None
            if not valid and request.code.isalnum():
                recovery_hash = hashlib.sha256(request.code.upper().encode("ascii")).hexdigest()
                recovery = conn.execute(
                    """
                    SELECT id FROM auth.owner_mfa_recovery_codes
                    WHERE user_id = %s AND code_hash = %s AND used_at IS NULL
                    """,
                    (user["id"], recovery_hash),
                ).fetchone()
                if recovery:
                    valid = True
                    recovery_id = recovery["id"]
            if valid:
                if recovery_id:
                    conn.execute(
                        "UPDATE auth.owner_mfa_recovery_codes SET used_at = now() WHERE id = %s",
                        (recovery_id,),
                    )
                conn.execute(
                    """
                    UPDATE auth.owner_mfa_credentials
                    SET failed_attempts = 0, locked_until = NULL,
                        last_verified_at = now(), updated_at = now()
                    WHERE user_id = %s
                    """,
                    (user["id"],),
                )
            else:
                failed_attempts = int(row["failed_attempts"]) + 1
                lock_until = now + timedelta(minutes=15) if failed_attempts >= 5 else None
                conn.execute(
                    """
                    UPDATE auth.owner_mfa_credentials
                    SET failed_attempts = %s, locked_until = %s, updated_at = now()
                    WHERE user_id = %s
                    """,
                    (failed_attempts, lock_until, user["id"]),
                )
                denied = True
    if locked:
        raise HTTPException(status_code=429, detail="Owner MFA is temporarily locked")
    if denied or user is None:
        raise HTTPException(status_code=401, detail="Invalid TOTP or recovery code")
    return {"owner_token": _issue_owner_token(user), "expires_in": 900}
