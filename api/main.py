from __future__ import annotations

import base64
import binascii
import logging
import os
import re
from datetime import date
from typing import Annotated, Any

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from api.gemini_tax import GeminiTaxError, generate_grounded_tax_answer
from api.imports import ImportValidationError, apply_validated_import, stage_csv_import
from api.jwks import verify_neon_token
from api.owner_mfa import (
    mfa_confirm,
    mfa_enforce,
    mfa_enroll,
    mfa_verify,
    owner_mfa_claims,
    owner_mfa_status,
    owner_sensitive_claims,
)

# Owner login is a verified Neon Auth session; no second-factor enrollment is required.

app = FastAPI(title="Lumivara API", version="0.1.0", docs_url=None, redoc_url=None)

logger = logging.getLogger(__name__)

DIVISION_CONFIG = {
    "supplier_alkes": ("DATABASE_URL_ALKES", "lumivara_supplier_alkes_runtime"),
    "cadas": ("DATABASE_URL_CADAS", "lumivara_cadas_runtime"),
}

OWNER_CONFIG = ("DATABASE_URL_OWNER_READONLY", "lumivara_owner_readonly")


def verified_claims(authorization: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    return verify_neon_token(authorization)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "lumivara-api"}


RUNTIME_READINESS_CONFIG = (
    (
        "DATABASE_URL_ALKES",
        "lumivara_supplier_alkes_runtime",
        ("core", "alkes", "integration", "finance", "tax", "knowledge"),
        ("alkes", "integration", "finance", "tax", "knowledge"),
        (
            "core.divisions",
            "core.app_users",
            "core.division_memberships",
            "alkes.suppliers",
            "alkes.products",
            "finance.accounts",
            "finance.fiscal_periods",
            "finance.journal_entries",
            "finance.journal_lines",
            "finance.accounting_mappings",
            "finance.bank_accounts",
            "finance.subledger_documents",
            "finance.subledger_lines",
            "finance.payments",
            "finance.payment_allocations",
            "finance.bank_statement_lines",
            "tax.tax_profiles",
            "tax.tax_categories",
            "tax.tax_periods",
            "tax.tax_transactions",
            "tax.tax_export_records",
            "tax.tax_rule_versions",
            "knowledge.documents",
            "knowledge.document_versions",
            "knowledge.document_chunks",
        ),
        False,
    ),
    (
        "DATABASE_URL_CADAS",
        "lumivara_cadas_runtime",
        ("core", "cadas", "integration", "finance", "tax", "knowledge"),
        ("cadas", "integration", "finance", "tax", "knowledge"),
        (
            "core.divisions",
            "core.app_users",
            "core.division_memberships",
            "cadas.students",
            "cadas.tutors",
            "cadas.services",
            "cadas.class_groups",
            "finance.accounts",
            "finance.fiscal_periods",
            "finance.journal_entries",
            "finance.journal_lines",
            "finance.accounting_mappings",
            "finance.bank_accounts",
            "finance.subledger_documents",
            "finance.subledger_lines",
            "finance.payments",
            "finance.payment_allocations",
            "finance.bank_statement_lines",
            "tax.tax_profiles",
            "tax.tax_categories",
            "tax.tax_periods",
            "tax.tax_transactions",
            "tax.tax_export_records",
            "tax.tax_rule_versions",
            "knowledge.documents",
            "knowledge.document_versions",
            "knowledge.document_chunks",
        ),
        False,
    ),
    (
        "DATABASE_URL_OWNER_READONLY",
        "lumivara_owner_readonly",
        ("core", "alkes", "cadas", "integration", "finance", "tax", "knowledge"),
        ("alkes", "cadas", "integration", "finance", "tax", "knowledge"),
        (
            "core.divisions",
            "core.app_users",
            "core.division_memberships",
            "alkes.suppliers",
            "cadas.students",
            "finance.accounts",
            "finance.fiscal_periods",
            "finance.journal_entries",
            "finance.journal_lines",
            "finance.accounting_mappings",
            "finance.bank_accounts",
            "finance.subledger_documents",
            "finance.subledger_lines",
            "finance.payments",
            "finance.payment_allocations",
            "finance.bank_statement_lines",
            "tax.tax_profiles",
            "tax.tax_categories",
            "tax.tax_periods",
            "tax.tax_transactions",
            "tax.tax_export_records",
            "tax.tax_rule_versions",
            "knowledge.documents",
            "knowledge.document_versions",
            "knowledge.document_chunks",
        ),
        True,
    ),
    (
        "DATABASE_URL_OWNER_AUTH",
        "lumivara_owner_auth_runtime",
        ("auth", "core"),
        ("auth",),
        (
            "core.app_users",
            "core.divisions",
            "core.division_memberships",
            "auth.owner_mfa_credentials",
            "auth.owner_mfa_recovery_codes",
        ),
        False,
    ),
)


def _probe_runtime_database(
    env_name: str,
    expected_role: str,
    required_schemas: tuple[str, ...],
    rls_schemas: tuple[str, ...],
    required_relations: tuple[str, ...],
    read_only: bool,
) -> dict[str, Any]:
    dsn = os.environ.get(env_name)
    if not dsn:
        raise HTTPException(status_code=503, detail=f"{env_name} is not configured")

    test_mode = os.environ.get("LUMIVARA_TEST_MODE") == "1"
    try:
        with psycopg.connect(dsn, connect_timeout=5) as conn:
            login = conn.execute(
                """
                SELECT session_user, current_setting('server_version_num')::int,
                       r.rolsuper OR r.rolbypassrls AS elevated_login,
                       pg_has_role(session_user, %s, 'MEMBER') AS can_assume_runtime
                FROM pg_roles r
                WHERE r.rolname = session_user
                """,
                (expected_role,),
            ).fetchone()
            if login is None:
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} login identity is unavailable",
                )
            login_name, server_version_num, elevated_login, can_assume_runtime = login
            if int(server_version_num) < 180000:
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} requires Neon PostgreSQL 18",
                )
            if not test_mode and (elevated_login or not can_assume_runtime):
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} login is not least-privilege",
                )

            # Role names are fixed application constants, never request input.
            conn.execute(f"SET ROLE {expected_role}")
            effective = conn.execute(
                """
                SELECT current_user, rolsuper, rolbypassrls, rolcreatedb, rolcreaterole
                FROM pg_roles WHERE rolname = current_user
                """
            ).fetchone()
            if effective is None or effective[0] != expected_role:
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} did not assume its runtime role",
                )
            if any(bool(value) for value in effective[1:]):
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} runtime role has elevated privileges",
                )

            schema_usage = conn.execute(
                """
                SELECT bool_and(has_schema_privilege(current_user, schema_name, 'USAGE'))
                FROM unnest(%s::text[]) AS required(schema_name)
                """,
                (list(required_schemas),),
            ).fetchone()[0]
            if not schema_usage:
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} is missing required schema access",
                )

            relations_present, relations_selectable = conn.execute(
                """
                SELECT
                    coalesce(bool_and(to_regclass(relation_name) IS NOT NULL), false),
                    coalesce(bool_and(
                        to_regclass(relation_name) IS NOT NULL
                        AND has_table_privilege(current_user, relation_name, 'SELECT')
                    ), false)
                FROM unnest(%s::text[]) AS required(relation_name)
                """,
                (list(required_relations),),
            ).fetchone()
            if not relations_present or not relations_selectable:
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} is missing required tables or SELECT privileges",
                )

            rls_count, rls_ok = conn.execute(
                """
                SELECT count(*), coalesce(bool_and(c.relrowsecurity AND c.relforcerowsecurity), false)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = ANY(%s) AND c.relkind = 'r'
                """,
                (list(rls_schemas),),
            ).fetchone()
            if not rls_count or not rls_ok:
                raise HTTPException(
                    status_code=503,
                    detail=f"{env_name} RLS is not enabled and forced on all scoped tables",
                )

            if read_only:
                table_count, all_select, any_write = conn.execute(
                    """
                    SELECT count(*),
                           coalesce(bool_and(has_table_privilege(current_user, format('%%I.%%I', table_schema, table_name), 'SELECT')), false),
                           coalesce(bool_or(
                               has_table_privilege(current_user, format('%%I.%%I', table_schema, table_name), 'INSERT')
                               OR has_table_privilege(current_user, format('%%I.%%I', table_schema, table_name), 'UPDATE')
                               OR has_table_privilege(current_user, format('%%I.%%I', table_schema, table_name), 'DELETE')
                               OR has_table_privilege(current_user, format('%%I.%%I', table_schema, table_name), 'TRUNCATE')
                               OR has_table_privilege(current_user, format('%%I.%%I', table_schema, table_name), 'REFERENCES')
                               OR has_table_privilege(current_user, format('%%I.%%I', table_schema, table_name), 'TRIGGER')
                           ), false)
                    FROM information_schema.tables
                    WHERE table_schema = ANY(%s)
                    """,
                    (list(required_schemas),),
                ).fetchone()
                schema_create = conn.execute(
                    """
                    SELECT coalesce(bool_or(has_schema_privilege(current_user, schema_name, 'CREATE')), false)
                    FROM unnest(%s::text[]) AS required(schema_name)
                    """,
                    (list(required_schemas),),
                ).fetchone()[0]
                database_create = conn.execute(
                    "SELECT has_database_privilege(current_user, current_database(), 'CREATE')"
                ).fetchone()[0]
                if (
                    not table_count
                    or not all_select
                    or any_write
                    or schema_create
                    or database_create
                ):
                    raise HTTPException(
                        status_code=503,
                        detail=f"{env_name} is not SELECT-only",
                    )

            return {
                "connection": env_name,
                "role": expected_role,
                "login": login_name,
                "postgresql": int(server_version_num),
                "rls_tables": int(rls_count),
                "read_only": read_only,
            }
    except HTTPException:
        raise
    except psycopg.Error as exc:
        if test_mode:
            detail = (
                f"{env_name} database readiness check failed "
                f"({exc.sqlstate}: {exc.diag.message_primary})"
            )
        else:
            detail = f"{env_name} database readiness check failed"
        raise HTTPException(status_code=503, detail=detail) from exc


@app.get("/readyz")
def readyz() -> dict[str, str]:
    # Keep detailed role, login, PostgreSQL and RLS checks server-side.
    # The public endpoint exposes only an aggregate state, never internal topology.
    for (
        env_name,
        role,
        schemas,
        rls_schemas,
        required_relations,
        read_only,
    ) in RUNTIME_READINESS_CONFIG:
        try:
            _probe_runtime_database(
                env_name, role, schemas, rls_schemas, required_relations, read_only
            )
        except HTTPException:
            logger.warning("Database readiness check failed for %s", env_name)
            raise HTTPException(
                status_code=503,
                detail="Database readiness checks failed",
            ) from None
    return {"status": "ready"}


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


HISTORICAL_TAX_PERIOD_RE = re.compile(
    r"\b(?:tahun\s+pajak|masa\s+pajak|periode\s+pajak|spt(?:\s+tahunan)?)\b.{0,40}?\b(19\d{2}|20\d{2})\b",
    re.IGNORECASE,
)


def _mentions_historical_tax_period(question: str, *, current_year: int | None = None) -> bool:
    """Fail closed when a question explicitly names a tax period before this year."""
    year = current_year if current_year is not None else date.today().year
    return any(int(match) < year for match in HISTORICAL_TAX_PERIOD_RE.findall(question))


class TaxQuestionRequest(BaseModel):
    question: str = Field(min_length=5, max_length=4000)
    allow_external_processing: bool = False
    data_is_synthetic_or_anonymized: bool = False
    retrieval_limit: int = Field(default=6, ge=1, le=8)


@app.post("/v1/{division}/tax/ask")
def ask_tax_intelligence(
    division: str,
    request: TaxQuestionRequest,
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
) -> dict[str, Any]:
    """Read-only, explicitly consented Gemini answer grounded in division RAG evidence."""
    user = current_user(division, claims)
    if not request.allow_external_processing or not request.data_is_synthetic_or_anonymized:
        raise HTTPException(
            status_code=422,
            detail="External AI requires per-request consent and synthetic/anonymized data only",
        )
    if _mentions_historical_tax_period(request.question):
        return {
            "status": "unsupported_historical_period",
            "division": division,
            "answer": (
                "Pertanyaan menyebut masa/tahun pajak historis. Versi regulasi berdasarkan tanggal "
                "berlaku belum dapat dipastikan oleh RAG saat ini; pertanyaan tidak diteruskan ke Gemini."
            ),
            "citations": [],
            "requested_by": user["subject"],
        }
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                "SELECT * FROM knowledge.search_documents(%s, %s, %s)",
                (division, request.question, request.retrieval_limit),
            ).fetchall()
        # External Gemini processing is restricted to public regulatory sources.
        rows = [row for row in rows if row["source"] == "regulasi"]
    except psycopg.Error as exc:
        logger.warning("Tax RAG retrieval failed for division=%s", division)
        raise HTTPException(status_code=503, detail="Tax knowledge retrieval failed") from exc
    if not rows:
        return {
            "status": "insufficient_evidence",
            "division": division,
            "answer": "Dokumen RAG yang terverifikasi belum mendukung jawaban. Pertanyaan tidak diteruskan ke model.",
            "citations": [],
            "requested_by": user["subject"],
        }
    evidence = [
        {
            "document_id": str(row["document_id"]),
            "title": row["title"],
            "version_no": row["version_no"],
            "chunk_no": row["chunk_no"],
            "source": row["source"],
            "effective_date": row["effective_date"].isoformat() if row["effective_date"] else None,
            "content": row["content"],
        }
        for row in rows
    ]
    try:
        generated = generate_grounded_tax_answer(request.question, evidence)
    except GeminiTaxError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    return {
        "status": "answer_generated",
        "division": division,
        "model": generated["model"],
        "thinking_level": generated["thinking_level"],
        "answer": generated["answer"],
        "citations": [
            {
                "document_id": evidence[index - 1]["document_id"],
                "title": evidence[index - 1]["title"],
                "version_no": evidence[index - 1]["version_no"],
                "chunk_no": evidence[index - 1]["chunk_no"],
                "effective_date": evidence[index - 1]["effective_date"],
            }
            for index in generated["citation_indices"]
        ],
        "response_id": generated["response_id"],
        "usage": generated["usage"],
        "requested_by": user["subject"],
        "retrieval_basis": "current-date-only; historical tax-period resolution is not yet supported",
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


@app.get("/v1/{division}/imports")
def list_import_batches(
    division: str,
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "division_admin":
        raise HTTPException(status_code=403, detail="Division administrator role required")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    dsn, role, _ = _division_connection(division)
    status_filter = " AND status=%s" if status is not None else ""
    params: tuple[Any, ...] = (
        (division, status, limit, offset) if status is not None else (division, limit, offset)
    )
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                "SELECT id,target_entity,source_filename,source_sha256,source_size_bytes,"
                "row_count,status,created_by_subject,created_at,validated_at,completed_at "
                "FROM integration.master_import_batches "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)"
                f"{status_filter} ORDER BY created_at DESC LIMIT %s OFFSET %s",
                params,
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Import batch query failed") from exc
    return {
        "division": division,
        "items": [{**row, "id": str(row["id"])} for row in rows],
        "limit": limit,
        "offset": offset,
        "count": len(rows),
    }


@app.get("/v1/{division}/imports/{batch_id}")
def get_import_batch(
    division: str,
    batch_id: str,
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "division_admin":
        raise HTTPException(status_code=403, detail="Division administrator role required")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            batch = conn.execute(
                "SELECT id,target_entity,source_filename,source_sha256,source_size_bytes,"
                "row_count,status,created_by_subject,created_at,validated_at,completed_at "
                "FROM integration.master_import_batches "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, batch_id),
            ).fetchone()
            if batch is None:
                raise HTTPException(status_code=404, detail="Import batch not found")
            rows = conn.execute(
                "SELECT id,row_number,natural_key,row_sha256,status,duplicate_of,"
                "target_record_id,created_at,applied_at "
                "FROM integration.master_import_rows "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND batch_id=%s "
                "ORDER BY row_number LIMIT 500",
                (division, batch_id),
            ).fetchall()
            rejections = conn.execute(
                "SELECT r.id,ir.row_number,ir.natural_key,r.rejection_code,r.field_name,"
                "r.message,r.severity,r.created_at "
                "FROM integration.master_import_rejections r "
                "JOIN integration.master_import_rows ir "
                "ON ir.division_id=r.division_id AND ir.id=r.import_row_id "
                "WHERE r.division_id=(SELECT id FROM core.divisions WHERE code=%s) "
                "AND ir.batch_id=%s ORDER BY ir.row_number,r.created_at LIMIT 1000",
                (division, batch_id),
            ).fetchall()
            reports = conn.execute(
                "SELECT id,report_type,total_rows,accepted_rows,rejected_rows,duplicate_rows,"
                "applied_rows,report_payload,report_sha256,generated_by_subject,generated_at "
                "FROM integration.master_import_reports "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND batch_id=%s "
                "ORDER BY generated_at DESC",
                (division, batch_id),
            ).fetchall()
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Import batch detail query failed") from exc
    return {
        "division": division,
        "batch": {**batch, "id": str(batch["id"])},
        "rows": [{**row, "id": str(row["id"])} for row in rows],
        "rejections": [{**row, "id": str(row["id"])} for row in rejections],
        "reports": [{**row, "id": str(row["id"])} for row in reports],
    }


@app.get("/v1/owner/mfa/status")
def owner_mfa_status_route(
    claims: Annotated[dict[str, Any], Depends(verified_claims)],
) -> dict[str, Any]:
    return owner_mfa_status(claims)


class MFAConfirmRequest(BaseModel):
    totp_code: str


class MFAVerifyRequest(BaseModel):
    totp_code: str


class MFAEnforceRequest(BaseModel):
    enabled: bool


@app.post("/v1/owner/mfa/enroll")
def owner_mfa_enroll_route(
    claims: Annotated[dict[str, Any], Depends(owner_mfa_claims)],
) -> dict[str, Any]:
    return mfa_enroll(claims)


@app.post("/v1/owner/mfa/confirm")
def owner_mfa_confirm_route(
    request: MFAConfirmRequest,
    claims: Annotated[dict[str, Any], Depends(owner_mfa_claims)],
) -> dict[str, Any]:
    return mfa_confirm(claims, request.totp_code)


@app.post("/v1/owner/mfa/verify")
def owner_mfa_verify_route(
    request: MFAVerifyRequest,
    claims: Annotated[dict[str, Any], Depends(owner_mfa_claims)],
) -> dict[str, Any]:
    return mfa_verify(claims, request.totp_code)


@app.post("/v1/owner/mfa/enforce")
def owner_mfa_enforce_route(
    request: MFAEnforceRequest,
    claims: Annotated[dict[str, Any], Depends(owner_sensitive_claims)],
) -> dict[str, Any]:
    return mfa_enforce(claims, request.enabled)
