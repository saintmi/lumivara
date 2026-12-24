from __future__ import annotations

import base64
import binascii
import os
from typing import Annotated, Any

import jwt
import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from jwt import PyJWKClient
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from api.imports import ImportValidationError, apply_validated_import, stage_csv_import

app = FastAPI(title="Lumivara API", version="0.1.0", docs_url=None, redoc_url=None)

DIVISION_CONFIG = {
    "supplier_alkes": ("DATABASE_URL_ALKES", "lumivara_supplier_alkes_runtime"),
    "cadas": ("DATABASE_URL_CADAS", "lumivara_cadas_runtime"),
}


def verified_claims(authorization: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    jwks_url = os.environ.get("JWT_JWKS_URL")
    issuer = os.environ.get("JWT_ISSUER")
    audience = os.environ.get("JWT_AUDIENCE")
    if not jwks_url or not issuer or not audience:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    try:
        signing_key = PyJWKClient(jwks_url).get_signing_key_from_jwt(
            authorization.removeprefix("Bearer ").strip()
        )
        claims = jwt.decode(
            authorization.removeprefix("Bearer ").strip(),
            signing_key.key,
            algorithms=["RS256", "ES256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid access token") from exc
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise HTTPException(status_code=401, detail="Token subject is missing")
    return claims


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "lumivara-api"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    for env_name, role in DIVISION_CONFIG.values():
        dsn = os.environ.get(env_name)
        if not dsn:
            raise HTTPException(status_code=503, detail=f"{env_name} is not configured")
        try:
            with psycopg.connect(dsn, connect_timeout=5) as conn:
                conn.execute(f"SET ROLE {role}")
                version = conn.execute("SHOW server_version_num").fetchone()[0]
                if int(version) < 180000:
                    raise HTTPException(status_code=503, detail="Neon PostgreSQL 18 is required")
        except psycopg.Error as exc:
            raise HTTPException(status_code=503, detail="Database readiness check failed") from exc
    return {"status": "ready", "database": "Neon PostgreSQL 18"}


@app.get("/v1/{division}/me")
def current_user(
    division: str,
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
) -> dict[str, Any]:
    config = DIVISION_CONFIG.get(division)
    if config is None:
        raise HTTPException(status_code=404, detail="Unknown division")
    env_name, role = config
    dsn = os.environ.get(env_name)
    if not dsn:
        raise HTTPException(
            status_code=503, detail="Division database connection is not configured"
        )
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            row = conn.execute(
                """
                SELECT u.id, u.auth_subject, u.email, u.display_name, m.role_code, d.code AS division
                FROM core.app_users u
                JOIN core.division_memberships m ON m.user_id = u.id
                JOIN core.divisions d ON d.id = m.division_id
                WHERE u.auth_subject = %s AND d.code = %s AND u.is_active AND d.is_active
                """,
                (claims["sub"], division),
            ).fetchone()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Identity lookup failed") from exc
    if row is None:
        raise HTTPException(status_code=403, detail="No active membership in this division")
    return {
        "user_id": str(row["id"]),
        "subject": row["auth_subject"],
        "email": row["email"],
        "display_name": row["display_name"],
        "role": row["role_code"],
        "division": row["division"],
    }


# Read-only operational master-data endpoints. Table and column names are
# selected exclusively from this server-side allowlist, never from user SQL.
CATALOGS: dict[str, dict[str, tuple[str, ...]]] = {
    "supplier_alkes": {
        "suppliers": (
            "alkes.suppliers",
            (
                "id",
                "supplier_code",
                "legal_name",
                "tax_identifier",
                "contact_name",
                "email",
                "phone",
                "is_active",
            ),
        ),
        "products": (
            "alkes.products",
            (
                "id",
                "sku",
                "name",
                "description",
                "manufacturer",
                "brand",
                "barcode",
                "requires_batch",
                "requires_serial",
                "is_active",
            ),
        ),
        "warehouses": (
            "alkes.warehouses",
            ("id", "code", "name", "location_text", "is_quarantine", "is_active"),
        ),
        "units": ("alkes.units_of_measure", ("id", "code", "name", "precision", "is_active")),
        "categories": (
            "alkes.product_categories",
            ("id", "code", "name", "parent_id", "is_active"),
        ),
    },
    "cadas": {
        "students": (
            "cadas.students",
            (
                "id",
                "student_code",
                "full_name",
                "guardian_name",
                "guardian_phone",
                "email",
                "school_name",
                "grade_level",
                "is_active",
            ),
        ),
        "tutors": (
            "cadas.tutors",
            (
                "id",
                "tutor_code",
                "full_name",
                "email",
                "phone",
                "expertise",
                "compensation_basis",
                "is_active",
            ),
        ),
        "services": (
            "cadas.services",
            (
                "id",
                "service_code",
                "name",
                "description",
                "subject_name",
                "grade_level",
                "default_price",
                "billing_unit",
                "is_active",
            ),
        ),
        "class_groups": (
            "cadas.class_groups",
            (
                "id",
                "group_code",
                "name",
                "service_id",
                "tutor_id",
                "delivery_mode",
                "capacity",
                "is_active",
            ),
        ),
    },
}


@app.get("/v1/{division}/catalog/{resource}")
def list_catalog(
    division: str,
    resource: str,
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
    limit: int = 100,
    offset: int = 0,
    include_inactive: bool = False,
) -> dict[str, Any]:
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    user = current_user(division, claims)
    division_catalogs = CATALOGS.get(division)
    if division_catalogs is None:
        raise HTTPException(status_code=404, detail="Unknown division")
    definition = division_catalogs.get(resource)
    if definition is None:
        raise HTTPException(status_code=404, detail="Unknown catalog resource")
    table, columns = definition
    dsn, role, _ = _division_connection(division)
    selected = ", ".join(columns)
    active_filter = "" if include_inactive else " AND is_active"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                f"SELECT {selected} FROM {table} WHERE division_id = "
                "(SELECT id FROM core.divisions WHERE code = %s)"
                + active_filter
                + " ORDER BY 2 LIMIT %s OFFSET %s",
                (division, limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Catalog query failed") from exc
    return {
        "division": division,
        "resource": resource,
        "items": [{**row, "id": str(row["id"])} for row in rows],
        "limit": limit,
        "offset": offset,
        "requested_by": user["subject"],
    }


class ImportPreviewRequest(BaseModel):
    target_entity: str = Field(min_length=1, max_length=64)
    source_filename: str = Field(min_length=1, max_length=255)
    source_content_base64: str = Field(min_length=1, max_length=14_000_000)


def _division_connection(division: str) -> tuple[str, str, str]:
    config = DIVISION_CONFIG.get(division)
    if config is None:
        raise HTTPException(status_code=404, detail="Unknown division")
    env_name, role = config
    dsn = os.environ.get(env_name)
    if not dsn:
        raise HTTPException(
            status_code=503, detail="Division database connection is not configured"
        )
    return dsn, role, env_name


@app.post("/v1/{division}/imports/preview")
def preview_import(
    division: str,
    request: ImportPreviewRequest,
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "division_admin":
        raise HTTPException(status_code=403, detail="Division administrator role required")
    dsn, role, _ = _division_connection(division)
    try:
        content = base64.b64decode(request.source_content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Source content must be valid base64") from exc
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            result = stage_csv_import(
                conn,
                division,
                user["subject"],
                request.target_entity,
                request.source_filename,
                content,
            )
    except ImportValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Import staging failed") from exc
    return result


@app.post("/v1/{division}/imports/{batch_id}/apply")
def apply_import(
    division: str,
    batch_id: str,
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "division_admin":
        raise HTTPException(status_code=403, detail="Division administrator role required")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            result = apply_validated_import(conn, division, user["subject"], batch_id)
    except ImportValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Import application failed") from exc
    return result


# Operational command/query API routes are isolated in a dedicated module.
from api.workflows import router as workflows_router  # noqa: E402

app.include_router(workflows_router)
