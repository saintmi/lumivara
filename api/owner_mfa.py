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
from cryptography.fernet import Fernet, InvalidToken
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
MFA_LOCK_THRESHOLD = 5
MFA_LOCK_SECONDS = 900
STEP_UP_SECONDS = 300


def _require_owner_identity_configured() -> None:
    if not OWNER_EMAIL:
        raise HTTPException(
            status_code=503,
            detail="Owner identity is not configured in deployment settings",
        )


def _fernet() -> Fernet:
    key = os.environ.get("LUMIVARA_MFA_ENCRYPTION_KEY") or os.environ.get(
        "OWNER_TOTP_ENCRYPTION_KEY"
    )
    if not key:
        raise HTTPException(status_code=503, detail="MFA encryption is not configured")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="MFA encryption key is invalid") from exc


def _step_up_signing_key() -> str:
    key = os.environ.get("LUMIVARA_MFA_STEPUP_SIGNING_KEY") or os.environ.get(
        "OWNER_MFA_SIGNING_KEY"
    )
    if not key or len(key.encode("utf-8")) < 32:
        raise HTTPException(
            status_code=503,
            detail="MFA step-up signing key is missing or too short",
        )
    return key


def _issue_step_up(subject: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": subject, "mfa": True, "iat": now, "exp": now + STEP_UP_SECONDS},
        _step_up_signing_key(),
        algorithm="HS256",
    )


def _verify_step_up(token: str, subject: str) -> bool:
    try:
        claims = jwt.decode(
            token,
            _step_up_signing_key(),
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]},
        )
        return claims.get("sub") == subject and claims.get("mfa") is True
    except (jwt.PyJWTError, HTTPException):
        return False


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


def _totp_matching_step(
    secret: str, code: str, now_step: int | None = None
) -> int | None:
    if not code.isdigit() or len(code) != MFA_CODE_DIGITS:
        return None
    if now_step is None:
        now_step = _totp_time_step()
    # Accept current step plus/minus one step to tolerate clock skew.
    for step in (now_step - 1, now_step, now_step + 1):
        if hmac.compare_digest(_totp_generate_code(secret, step), code):
            return step
    return None


def _totp_step_is_fresh(
    matched_step: int | None, last_accepted_step: int | None
) -> bool:
    return matched_step is not None and (
        last_accepted_step is None or matched_step > last_accepted_step
    )


def _totp_verify(secret: str, code: str) -> bool:
    return _totp_matching_step(secret, code) is not None


def _backup_codes() -> list[str]:
    return [
        base64.b32encode(os.urandom(5)).decode("ascii").rstrip("=")
        for _ in range(MFA_BACKUP_CODE_COUNT)
    ]


def _hash_backup_code(code: str) -> str:
    pepper = os.environ.get("LUMIVARA_MFA_BACKUP_PEPPER") or os.environ.get(
        "OWNER_MFA_BACKUP_PEPPER"
    )
    if not pepper:
        raise HTTPException(status_code=503, detail="MFA recovery-code hashing is not configured")
    return hmac.new(
        pepper.encode("utf-8"), code.upper().encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _secret_ciphertext_to_b32(secret_ciphertext: bytes | str | None) -> str:
    if secret_ciphertext is None:
        return ""
    token = (
        secret_ciphertext.encode("ascii")
        if isinstance(secret_ciphertext, str)
        else secret_ciphertext
    )
    try:
        return _fernet().decrypt(token).decode("ascii")
    except (InvalidToken, UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(
            status_code=503, detail="Stored MFA secret cannot be decrypted"
        ) from exc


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


def _mfa_row(claims: dict[str, Any]) -> dict[str, Any] | None:
    with _owner_auth_connection() as conn:
        return conn.execute(
            """SELECT c.user_id,c.enabled,c.enforcement_enabled,c.failed_attempts,c.locked_until,c.secret_ciphertext
               FROM auth.owner_mfa_credentials c JOIN core.app_users u ON u.id=c.user_id
               WHERE u.auth_subject=%s""",
            (claims["sub"],),
        ).fetchone()


def owner_sensitive_claims(
    authorization: Annotated[str | None, Header()] = None,
    x_lumivara_mfa: Annotated[str | None, Header(alias="X-Lumivara-MFA")] = None,
) -> dict[str, Any]:
    claims = owner_mfa_claims(authorization)
    row = _mfa_row(claims)
    if row and row["enabled"] and row["enforcement_enabled"]:
        if not x_lumivara_mfa or not _verify_step_up(x_lumivara_mfa, claims["sub"]):
            raise HTTPException(status_code=428, detail="Owner MFA step-up verification required")
    return claims


def owner_mfa_status(claims: dict[str, Any]) -> dict[str, Any]:
    _require_owner_identity_configured()
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
    row = _mfa_row(claims)
    enabled = bool(row and row["enabled"])
    enforced = bool(row and row["enforcement_enabled"])
    return {
        "owner": OWNER_EMAIL,
        "enabled": enabled,
        "enforcement_enabled": enforced,
        "second_factor_required": enabled and enforced,
        "enrollment_available": True,
    }


def mfa_enroll(claims: dict[str, Any]) -> dict[str, Any]:
    _require_owner_identity_configured()
    secret = _totp_generate_secret()
    backup_codes = _backup_codes()
    ciphertext = _fernet().encrypt(secret.encode("ascii"))
    hashes = [_hash_backup_code(code) for code in backup_codes]
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        current = conn.execute(
            "SELECT enabled FROM auth.owner_mfa_credentials WHERE user_id=%s FOR UPDATE",
            (user["id"],),
        ).fetchone()
        if current and current["enabled"]:
            raise HTTPException(status_code=409, detail="MFA is already enabled")
        conn.execute(
            """INSERT INTO auth.owner_mfa_credentials(user_id,secret_ciphertext,enabled,enforcement_enabled,failed_attempts,locked_until,last_totp_step)
               VALUES(%s,%s,false,false,0,NULL,NULL)
               ON CONFLICT(user_id) DO UPDATE SET secret_ciphertext=EXCLUDED.secret_ciphertext,
                 enabled=false,enforcement_enabled=false,failed_attempts=0,locked_until=NULL,last_totp_step=NULL,updated_at=now()""",
            (user["id"], ciphertext),
        )
        conn.execute(
            "UPDATE auth.owner_mfa_recovery_codes SET used_at=COALESCE(used_at,now()) WHERE user_id=%s",
            (user["id"],),
        )
        conn.executemany(
            "INSERT INTO auth.owner_mfa_recovery_codes(user_id,code_hash) VALUES(%s,%s)",
            [(user["id"], value) for value in hashes],
        )
    return {
        "owner": OWNER_EMAIL,
        "secret": secret,
        "provisioning_url": (
            f"otpauth://totp/{MFA_ISSUER}:{OWNER_EMAIL}?secret={secret}"
            f"&issuer={MFA_ISSUER}&digits=6&period=30"
        ),
        "backup_codes": backup_codes,
        "activated": False,
        "note": "Simpan recovery codes sekarang. Konfirmasi dengan kode TOTP untuk mengaktifkan MFA.",
    }


def mfa_confirm(claims: dict[str, Any], totp_code: str) -> dict[str, Any]:
    valid = False
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        row = conn.execute(
            "SELECT secret_ciphertext,failed_attempts,locked_until,last_totp_step FROM auth.owner_mfa_credentials WHERE user_id=%s FOR UPDATE",
            (user["id"],),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=409, detail="Enrollment has not been started")
        if row["locked_until"] and row["locked_until"].timestamp() > time.time():
            raise HTTPException(
                status_code=429, detail="MFA enrollment confirmation is temporarily locked"
            )
        matched_step = _totp_matching_step(
            _secret_ciphertext_to_b32(row["secret_ciphertext"]), totp_code
        )
        valid = _totp_step_is_fresh(matched_step, row["last_totp_step"])
        if valid:
            conn.execute(
                "UPDATE auth.owner_mfa_credentials SET enabled=true,last_totp_step=%s,failed_attempts=0,locked_until=NULL,updated_at=now() WHERE user_id=%s",
                (matched_step, user["id"]),
            )
        else:
            attempts = int(row["failed_attempts"]) + 1
            conn.execute(
                """UPDATE auth.owner_mfa_credentials SET failed_attempts=%s,
                   locked_until=CASE WHEN %s THEN now()+(%s*interval '1 second') ELSE locked_until END,
                   updated_at=now() WHERE user_id=%s""",
                (attempts, attempts >= MFA_LOCK_THRESHOLD, MFA_LOCK_SECONDS, user["id"]),
            )
    if not valid:
        raise HTTPException(status_code=400, detail="Invalid TOTP code")
    return {"owner": OWNER_EMAIL, "confirmed": True, "enabled": True}


def mfa_verify(claims: dict[str, Any], totp_code: str) -> dict[str, Any]:
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        row = conn.execute(
            "SELECT secret_ciphertext,enabled,failed_attempts,locked_until,last_totp_step FROM auth.owner_mfa_credentials WHERE user_id=%s FOR UPDATE",
            (user["id"],),
        ).fetchone()
        if row is None or not row["enabled"]:
            raise HTTPException(status_code=403, detail="MFA is not active for this owner")
        if row["locked_until"] and row["locked_until"].timestamp() > time.time():
            raise HTTPException(status_code=429, detail="MFA is temporarily locked")
        matched_step = _totp_matching_step(
            _secret_ciphertext_to_b32(row["secret_ciphertext"]), totp_code
        )
        valid = _totp_step_is_fresh(matched_step, row["last_totp_step"])
        method = "totp"
        if not valid:
            code_hash = _hash_backup_code(totp_code)
            used = conn.execute(
                """UPDATE auth.owner_mfa_recovery_codes SET used_at=now()
                   WHERE id=(SELECT id FROM auth.owner_mfa_recovery_codes
                     WHERE user_id=%s AND code_hash=%s AND used_at IS NULL
                     LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id""",
                (user["id"], code_hash),
            ).fetchone()
            valid = used is not None
            method = "backup_code"
        if not valid:
            attempts = int(row["failed_attempts"]) + 1
            conn.execute(
                """UPDATE auth.owner_mfa_credentials SET failed_attempts=%s,
                   locked_until=CASE WHEN %s THEN now()+(%s*interval '1 second') ELSE locked_until END,
                   updated_at=now() WHERE user_id=%s""",
                (attempts, attempts >= MFA_LOCK_THRESHOLD, MFA_LOCK_SECONDS, user["id"]),
            )
        else:
            conn.execute(
                "UPDATE auth.owner_mfa_credentials SET failed_attempts=0,locked_until=NULL,last_verified_at=now(),last_totp_step=COALESCE(%s,last_totp_step),updated_at=now() WHERE user_id=%s",
                (matched_step, user["id"]),
            )
    if not valid:
        raise HTTPException(status_code=400, detail="Invalid TOTP or recovery code")
    return {
        "owner": OWNER_EMAIL,
        "verified": True,
        "method": method,
        "step_up_token": _issue_step_up(claims["sub"]),
        "expires_in": STEP_UP_SECONDS,
    }


def mfa_enforce(claims: dict[str, Any], enabled: bool) -> dict[str, Any]:
    """Toggle MFA enforcement for the owner. Requires active MFA enrollment."""
    _require_owner_identity_configured()
    with _owner_auth_connection() as conn:
        _owner_user(conn, claims)
        try:
            row = conn.execute(
                """
                SELECT enabled FROM auth.owner_mfa_credentials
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
    if row is None or not row["enabled"]:
        raise HTTPException(
            status_code=409, detail="MFA must be enrolled before enforcement can be toggled"
        )
    with _owner_auth_connection() as conn:
        user = _owner_user(conn, claims)
        conn.execute(
            "UPDATE auth.owner_mfa_credentials SET enforcement_enabled=%s,updated_at=now() WHERE user_id=%s",
            (enabled, user["id"]),
        )
    return {"owner": OWNER_EMAIL, "enforcement_enabled": bool(enabled)}
