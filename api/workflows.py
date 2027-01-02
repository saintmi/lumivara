from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from api.main import OWNER_CONFIG, _division_connection, current_user, verified_claims
from api.owner_mfa import OWNER_EMAIL, owner_mfa_claims, owner_sensitive_claims

router = APIRouter(prefix="/v1/{division}", tags=["operational-workflows"])


VERIFIED_AUTH_CLAIMS = Depends(verified_claims)


def sensitive_division_claims(
    division: str,
    claims: dict[str, Any] = VERIFIED_AUTH_CLAIMS,
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_lumivara_mfa: str | None = Header(default=None, alias="X-Lumivara-MFA"),
) -> dict[str, Any]:
    if OWNER_EMAIL and str(claims.get("email", "")).lower() == OWNER_EMAIL:
        owner_sensitive_claims(authorization, x_lumivara_mfa)
    return claims


VERIFIED_CLAIMS = Depends(sensitive_division_claims)
OWNER_MFA_CLAIMS = Depends(owner_mfa_claims)
OWNER_SENSITIVE_CLAIMS = Depends(owner_sensitive_claims)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class POLine(StrictModel):
    product_id: UUID
    uom_id: UUID
    ordered_qty: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    notes: str | None = None


class POCreate(StrictModel):
    po_number: str = Field(min_length=1, max_length=80)
    supplier_id: UUID
    order_date: date
    expected_delivery_date: date | None = None
    currency_code: str = Field(default="IDR", min_length=3, max_length=3)
    supplier_quote_reference: str | None = None
    notes: str | None = None
    lines: list[POLine] = Field(min_length=1, max_length=200)


class GRNLine(StrictModel):
    purchase_order_line_id: UUID
    received_qty: Decimal = Field(gt=0)
    supplier_batch_no: str | None = None
    expiry_date: date | None = None
    serial_numbers: list[str] = Field(default_factory=list)
    discrepancy_reason: str | None = None
    evidence_object_key: str | None = None


class GRNCreate(StrictModel):
    grn_number: str = Field(min_length=1, max_length=80)
    purchase_order_id: UUID
    delivery_note_object_key: str | None = None
    delivery_note_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    discrepancy_notes: str | None = None
    lines: list[GRNLine] = Field(min_length=1, max_length=200)


class EnrollmentCreate(StrictModel):
    enrollment_code: str = Field(min_length=1, max_length=80)
    student_id: UUID
    service_id: UUID
    class_group_id: UUID | None = None
    start_date: date
    end_date: date | None = None
    agreed_price: Decimal | None = Field(default=None, ge=0)
    notes: str | None = None


class EnrollmentStatus(StrictModel):
    status: str = Field(pattern=r"^(active|paused|completed|cancelled)$")


class SessionCreate(StrictModel):
    session_code: str = Field(min_length=1, max_length=80)
    class_group_id: UUID
    scheduled_start: datetime
    scheduled_end: datetime
    delivery_mode: str = Field(pattern=r"^(in_person|online|hybrid)$")
    topic: str | None = None
    meeting_url: str | None = None
    tutor_notes: str | None = None


class AttendanceItem(StrictModel):
    student_id: UUID
    attendance_status: str = Field(pattern=r"^(present|absent|late|excused)$")
    notes: str | None = None


class AttendanceBatch(StrictModel):
    records: list[AttendanceItem] = Field(min_length=1, max_length=200)


class LearningProgressUpdate(StrictModel):
    progress_key: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    status: str = Field(pattern=r"^(not_started|in_progress|completed|needs_support)$")
    progress_percent: int = Field(ge=0, le=100)
    session_id: UUID | None = None
    evidence_reference: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)


class BatchCreate(StrictModel):
    product_id: UUID
    warehouse_id: UUID
    batch_number: str = Field(min_length=1, max_length=100)
    manufacture_date: date | None = None
    expiry_date: date


class SerialCreate(StrictModel):
    product_id: UUID
    serial_number: str = Field(min_length=1, max_length=120)
    batch_id: UUID | None = None


class QCInspection(StrictModel):
    grn_line_id: UUID
    batch_id: UUID | None = None
    serial_unit_id: UUID | None = None
    inspection_number: str = Field(min_length=1, max_length=100)
    result: str = Field(pattern=r"^(accepted|quarantined|rejected)$")
    evidence_object_key: str | None = None
    evidence_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    notes: str | None = None


class QuarantineOpen(StrictModel):
    batch_id: UUID | None = None
    serial_unit_id: UUID | None = None
    reason_code: str = Field(min_length=1, max_length=80)
    reason_detail: str = Field(min_length=1, max_length=2000)


class QuarantineRelease(StrictModel):
    release_notes: str = Field(min_length=1, max_length=2000)


class StockReceipt(StrictModel):
    movement_number: str = Field(min_length=1, max_length=100)
    product_id: UUID
    warehouse_id: UUID
    batch_id: UUID | None = None
    serial_unit_id: UUID | None = None
    quantity: Decimal = Field(gt=0)
    grn_line_id: UUID
    qc_inspection_id: UUID


class RecallCreate(StrictModel):
    recall_number: str = Field(min_length=1, max_length=100)
    source_type: str = Field(pattern=r"^(manufacturer|regulator|internal|customer)$")
    source_reference: str | None = None
    reason: str = Field(min_length=1, max_length=2000)


class RecallTarget(StrictModel):
    batch_id: UUID | None = None
    serial_unit_id: UUID | None = None
    customer_name: str | None = None
    customer_reference: str | None = None
    affected_quantity: Decimal | None = Field(default=None, gt=0)
    notes: str | None = None


class RecallTargetUpdate(StrictModel):
    containment_state: str = Field(
        pattern=r"^(pending|located|blocked|customer_notified|returned|resolved)$"
    )
    notes: str | None = None


class RecallClose(StrictModel):
    closure_notes: str = Field(min_length=1, max_length=2000)


def _context(division: str, claims: dict[str, Any], required_division: str):
    if division != required_division:
        raise HTTPException(status_code=404, detail="Unknown operational resource")
    user = current_user(division, claims)
    if user["role"] not in {"division_admin", "operator"}:
        raise HTTPException(status_code=403, detail="Operational role required")
    dsn, role, _ = _division_connection(division)
    return user, dsn, role


def _write_context(division: str, claims: dict[str, Any], required_division: str):
    user, dsn, role = _context(division, claims, required_division)
    if user["role"] != "division_admin":
        raise HTTPException(status_code=403, detail="Division admin role required for mutations")
    return user, dsn, role


def _audit(
    conn,
    division: str,
    actor_id: str,
    event: str,
    table: str,
    entity_id: str,
    correlation_id: str | None,
):
    conn.execute(
        """
        INSERT INTO core.audit_events
          (division_id, actor_user_id, event_type, entity_schema, entity_table, entity_id, correlation_id, payload)
        VALUES ((SELECT id FROM core.divisions WHERE code=%s), %s, %s, %s, %s, %s, %s, '{}'::jsonb)
        """,
        (
            division,
            actor_id,
            event,
            table.split(".")[0],
            table.split(".")[1],
            entity_id,
            correlation_id,
        ),
    )


def _idempotency(conn, division: str, key: str | None, operation: str, body: dict[str, Any]):
    if not key or len(key) > 200:
        raise HTTPException(status_code=400, detail="A valid Idempotency-Key header is required")
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
    # Advisory transaction lock serializes simultaneous retries of the same request.
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
        (division + ":" + operation + ":" + key,),
    )
    existing = conn.execute(
        "SELECT request_sha256, response_json FROM core.api_idempotency WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND idempotency_key=%s AND operation=%s",
        (division, key, operation),
    ).fetchone()
    if existing:
        if existing["request_sha256"] != digest:
            raise HTTPException(
                status_code=409, detail="Idempotency key reused with different request"
            )
        return existing["response_json"]
    return digest


def _save_idempotency(
    conn, division: str, key: str, operation: str, digest: str, response: dict[str, Any]
):
    conn.execute(
        """
        INSERT INTO core.api_idempotency(division_id,idempotency_key,operation,request_sha256,response_json)
        VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s::jsonb)
        """,
        (division, key, operation, digest, json.dumps(response, default=str)),
    )


@router.get("/legal-entity")
def legal_entity(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    user = current_user(division, claims)
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            row = conn.execute(
                "SELECT id,division_id,division_code,legal_name,tax_identifier,is_active "
                "FROM core.legal_entity_for_division(%s)",
                (division,),
            ).fetchone()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Legal entity lookup failed") from exc
    if row is None:
        raise HTTPException(
            status_code=404, detail="No active legal entity is mapped to this division"
        )
    return {
        "division": division,
        "legal_entity": {
            "id": str(row["id"]),
            "division_id": str(row["division_id"]),
            "division_code": row["division_code"],
            "legal_name": row["legal_name"],
            "tax_identifier": row["tax_identifier"],
            "is_active": row["is_active"],
        },
        "resolved_by": user["subject"],
    }


class LegalEntityUpdate(StrictModel):
    legal_name: str | None = Field(default=None, min_length=1, max_length=250)
    tax_identifier: str | None = Field(default=None, max_length=64)


class TaxProfileUpdate(StrictModel):
    tax_id: str | None = Field(default=None, max_length=64)
    tax_name: str | None = Field(default=None, max_length=250)
    is_active: bool = True


class TaxCategoryCreate(StrictModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=160)
    type: str = Field(pattern="^(input|output|withholding)$")
    rate: Decimal | None = Field(default=None, ge=0, le=100)


class TaxRuleDraftCreate(StrictModel):
    tax_category_id: UUID
    rule_code: str = Field(min_length=1, max_length=80)
    version_no: int = Field(gt=0)
    effective_from: date
    effective_thru: date | None = None
    rate: Decimal | None = Field(default=None, ge=0)
    formula: dict[str, Any] = Field(default_factory=dict)
    source_document_id: UUID
    source_version_no: int = Field(gt=0)
    source_locator: str = Field(min_length=1, max_length=300)


@router.put("/owner/legal-entity")
def update_legal_entity(
    division: str,
    request: LegalEntityUpdate,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "owner":
        raise HTTPException(status_code=403, detail="Owner role required")
    if request.legal_name is None and request.tax_identifier is None:
        raise HTTPException(status_code=422, detail="At least one legal-entity field is required")
    operation = "legal-entity:update"
    body = request.model_dump(mode="json")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                UPDATE core.legal_entities le
                SET legal_name=CASE WHEN %s THEN %s ELSE le.legal_name END,
                    tax_identifier=CASE WHEN %s THEN %s ELSE le.tax_identifier END,
                    updated_at=now()
                FROM core.divisions d
                WHERE le.division_id=d.id AND d.code=%s AND le.is_active
                RETURNING le.id,le.legal_name,le.tax_identifier,le.is_active
                """,
                (
                    request.legal_name is not None,
                    request.legal_name,
                    request.tax_identifier is not None,
                    request.tax_identifier,
                    division,
                ),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Legal entity mapping not found")
            response = {
                "division": division,
                "legal_entity": {**row, "id": str(row["id"])},
                "updated_by": claims["sub"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "legal_entity.updated",
                "core.legal_entities",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Legal-entity configuration failed") from exc


@router.get("/owner/tax-configuration")
def get_tax_configuration(
    division: str,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
) -> dict[str, Any]:
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            profile = conn.execute(
                """
                SELECT id,tax_id,tax_name,effective_from,effective_thru,is_active
                FROM tax.tax_profiles
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                ORDER BY created_at DESC LIMIT 1
                """,
                (division,),
            ).fetchone()
            categories = conn.execute(
                """
                SELECT id,code,name,type,rate,is_active
                FROM tax.tax_categories
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                ORDER BY code
                """,
                (division,),
            ).fetchall()
            rule_versions = conn.execute(
                """
                SELECT id,tax_category_id,rule_code,version_no,effective_from,effective_thru,
                       rate,formula,source_document_id,source_version_no,source_locator,status,
                       source_verified_at,practitioner_reviewed_at,approved_at
                FROM tax.tax_rule_versions
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                ORDER BY rule_code,version_no DESC
                """,
                (division,),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Tax configuration lookup failed") from exc
    return {
        "division": division,
        "configured": bool(profile and profile["tax_id"] and profile["tax_name"]),
        "profile": {**profile, "id": str(profile["id"])} if profile else None,
        "categories": [
            {
                **row,
                "id": str(row["id"]),
                "rate": str(row["rate"]) if row["rate"] is not None else None,
            }
            for row in categories
        ],
        "rule_versions": [
            {
                **row,
                "id": str(row["id"]),
                "tax_category_id": str(row["tax_category_id"]),
                "source_document_id": str(row["source_document_id"]),
                "rate": str(row["rate"]) if row["rate"] is not None else None,
                "effective_from": row["effective_from"].isoformat(),
                "effective_thru": (
                    row["effective_thru"].isoformat() if row["effective_thru"] else None
                ),
                "source_verified_at": (
                    row["source_verified_at"].isoformat() if row["source_verified_at"] else None
                ),
                "practitioner_reviewed_at": (
                    row["practitioner_reviewed_at"].isoformat()
                    if row["practitioner_reviewed_at"]
                    else None
                ),
                "approved_at": row["approved_at"].isoformat() if row["approved_at"] else None,
            }
            for row in rule_versions
        ],
    }


@router.put("/owner/tax-profile")
def update_tax_profile(
    division: str,
    request: TaxProfileUpdate,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "owner":
        raise HTTPException(status_code=403, detail="Owner role required")
    operation = "tax-profile:update"
    body = request.model_dump(mode="json")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO tax.tax_profiles(division_id,legal_entity_id,tax_id,tax_name,is_active)
                SELECT d.id,le.id,%s,%s,%s
                FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
                WHERE d.code=%s AND le.is_active
                ON CONFLICT(division_id) DO UPDATE SET
                    tax_id=EXCLUDED.tax_id,tax_name=EXCLUDED.tax_name,
                    is_active=EXCLUDED.is_active,updated_at=now()
                RETURNING id,tax_id,tax_name,is_active
                """,
                (request.tax_id, request.tax_name, request.is_active, division),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Legal entity mapping not found")
            response = {
                "division": division,
                "profile": {**row, "id": str(row["id"])},
                "updated_by": claims["sub"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "tax_profile.updated",
                "tax.tax_profiles",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Tax profile update failed") from exc


@router.post("/owner/tax-categories", status_code=201)
def create_tax_category(
    division: str,
    request: TaxCategoryCreate,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "owner":
        raise HTTPException(status_code=403, detail="Owner role required")
    operation = "tax-category:create"
    body = request.model_dump(mode="json")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO tax.tax_categories(division_id,legal_entity_id,code,name,type,rate)
                SELECT d.id,le.id,%s,%s,%s,%s
                FROM core.divisions d JOIN core.legal_entities le ON le.division_id=d.id
                WHERE d.code=%s AND le.is_active
                RETURNING id,code,name,type,rate,is_active
                """,
                (request.code, request.name, request.type, request.rate, division),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Legal entity mapping not found")
            response = {
                "division": division,
                "category": {
                    **row,
                    "id": str(row["id"]),
                    "rate": str(row["rate"]) if row["rate"] is not None else None,
                },
                "created_by": claims["sub"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "tax_category.created",
                "tax.tax_categories",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(status_code=409, detail="Tax category code already exists") from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Tax category creation failed") from exc


@router.post("/owner/tax-rules/drafts", status_code=201)
def create_tax_rule_draft(
    division: str,
    request: TaxRuleDraftCreate,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] != "owner":
        raise HTTPException(status_code=403, detail="Owner role required")
    if request.effective_thru is not None and request.effective_thru < request.effective_from:
        raise HTTPException(
            status_code=422, detail="effective_thru must not precede effective_from"
        )
    operation = "tax-rule-draft:create"
    body = request.model_dump(mode="json")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO tax.tax_rule_versions(
                  division_id,legal_entity_id,tax_category_id,rule_code,version_no,
                  effective_from,effective_thru,rate,formula,source_document_id,
                  source_version_no,source_locator,created_by_subject
                )
                SELECT d.id,le.id,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s
                FROM core.divisions d
                JOIN core.legal_entities le ON le.division_id=d.id AND le.is_active
                WHERE d.code=%s
                RETURNING id,tax_category_id,rule_code,version_no,effective_from,
                          effective_thru,rate,formula,source_document_id,source_version_no,
                          source_locator,status
                """,
                (
                    request.tax_category_id,
                    request.rule_code,
                    request.version_no,
                    request.effective_from,
                    request.effective_thru,
                    request.rate,
                    json.dumps(request.formula),
                    request.source_document_id,
                    request.source_version_no,
                    request.source_locator,
                    claims["sub"],
                    division,
                ),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Legal entity mapping not found")
            response = {
                "division": division,
                "rule_version": {
                    **row,
                    "id": str(row["id"]),
                    "tax_category_id": str(row["tax_category_id"]),
                    "source_document_id": str(row["source_document_id"]),
                    "effective_from": row["effective_from"].isoformat(),
                    "effective_thru": (
                        row["effective_thru"].isoformat() if row["effective_thru"] else None
                    ),
                    "rate": str(row["rate"]) if row["rate"] is not None else None,
                },
                "created_by": claims["sub"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "tax_rule.draft_created",
                "tax.tax_rule_versions",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409, detail="Tax rule code/version already exists"
        ) from exc
    except psycopg.errors.ForeignKeyViolation as exc:
        raise HTTPException(
            status_code=422,
            detail="Tax category or source document version is not valid for this entity",
        ) from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Tax rule draft creation failed") from exc


@router.get("/knowledge/search")
def knowledge_search(
    division: str,
    q: str,
    limit: int = 10,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    current_user(division, claims)
    if limit < 1 or limit > 50:
        raise HTTPException(status_code=400, detail="Limit must be between 1 and 50")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                "SELECT * FROM knowledge.search_documents(%s, %s, %s)", (division, q, limit)
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge search unavailable") from exc
    return {
        "division": division,
        "query": q,
        "read_only": True,
        "results": [
            {
                "document_id": str(r["document_id"]),
                "version_no": r["version_no"],
                "chunk_no": r["chunk_no"],
                "title": r["title"],
                "source": r["source"],
                "effective_date": r["effective_date"].isoformat() if r["effective_date"] else None,
                "snippet": r["snippet"],
                "rank": float(r["rank"]) if r["rank"] is not None else 0.0,
            }
            for r in rows
        ],
    }


@router.post("/purchase-orders", status_code=201)
def create_purchase_order(
    division: str,
    request: POCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "purchase-order:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            po = conn.execute(
                """
                INSERT INTO alkes.purchase_orders
                  (division_id,po_number,supplier_id,order_date,expected_delivery_date,currency_code,supplier_quote_reference,notes)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,po_number,status,created_at
                """,
                (
                    division,
                    request.po_number,
                    str(request.supplier_id),
                    request.order_date,
                    request.expected_delivery_date,
                    request.currency_code,
                    request.supplier_quote_reference,
                    request.notes,
                ),
            ).fetchone()
            for index, line in enumerate(request.lines, start=1):
                conn.execute(
                    """
                    INSERT INTO alkes.purchase_order_lines
                      (division_id,purchase_order_id,line_no,product_id,uom_id,ordered_qty,unit_price,notes)
                    VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        division,
                        po["id"],
                        index,
                        str(line.product_id),
                        str(line.uom_id),
                        line.ordered_qty,
                        line.unit_price,
                        line.notes,
                    ),
                )
            response = {"id": str(po["id"]), "po_number": po["po_number"], "status": po["status"]}
            _audit(
                conn,
                division,
                user["user_id"],
                "purchase_order.created",
                "alkes.purchase_orders",
                str(po["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Purchase order rejected by business constraints"
        ) from exc


@router.post("/purchase-orders/{po_id}/submit")
def submit_purchase_order(
    division: str,
    po_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    body = {"po_id": str(po_id)}
    operation = "purchase-order:submit"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                UPDATE alkes.purchase_orders SET status='submitted',submitted_at=now(),updated_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND status='draft'
                RETURNING id,po_number,status,submitted_at
                """,
                (division, str(po_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=409, detail="Purchase order not found or not draft")
            response = {
                "id": str(row["id"]),
                "po_number": row["po_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "purchase_order.submitted",
                "alkes.purchase_orders",
                str(po_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Purchase order submission failed") from exc


@router.post("/purchase-orders/{po_id}/cancel")
def cancel_purchase_order(
    division: str,
    po_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    body = {"po_id": str(po_id)}
    operation = "purchase-order:cancel"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # A draft or submitted order can be cancelled only while no
            # non-cancelled receipt is staged against it.
            row = conn.execute(
                """
                UPDATE alkes.purchase_orders SET status='cancelled',updated_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND status IN ('draft','submitted')
                  AND NOT EXISTS (SELECT 1 FROM alkes.grn_staging gs
                                  WHERE gs.division_id=alkes.purchase_orders.division_id
                                    AND gs.purchase_order_id=alkes.purchase_orders.id
                                    AND gs.status<>'cancelled')
                RETURNING id,po_number,status
                """,
                (division, str(po_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=409,
                    detail="Purchase order not found, closed or already received",
                )
            response = {
                "id": str(row["id"]),
                "po_number": row["po_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "purchase_order.cancelled",
                "alkes.purchase_orders",
                str(po_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Purchase order cancellation failed") from exc


@router.post("/grn-staging", status_code=201)
def create_grn(
    division: str,
    request: GRNCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "grn:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            header = conn.execute(
                """
                INSERT INTO alkes.grn_staging(division_id,grn_number,purchase_order_id,received_by_subject,
                  delivery_note_object_key,delivery_note_sha256,discrepancy_notes)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s)
                RETURNING id,grn_number,status
                """,
                (
                    division,
                    request.grn_number,
                    str(request.purchase_order_id),
                    user["subject"],
                    request.delivery_note_object_key,
                    request.delivery_note_sha256,
                    request.discrepancy_notes,
                ),
            ).fetchone()
            for line in request.lines:
                pol = conn.execute(
                    "SELECT purchase_order_id FROM alkes.purchase_order_lines WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                    (division, str(line.purchase_order_line_id)),
                ).fetchone()
                if not pol or str(pol["purchase_order_id"]) != str(request.purchase_order_id):
                    raise HTTPException(
                        status_code=422,
                        detail="GRN line must belong to the selected purchase order",
                    )
                # Receiving above the ordered quantity is a business error:
                # compare against what remains after other non-cancelled GRNs.
                remaining = conn.execute(
                    """
                    SELECT pol.ordered_qty - coalesce((
                        SELECT sum(other.received_qty) FROM alkes.grn_staging_lines other
                        JOIN alkes.grn_staging other_header
                          ON other_header.division_id=other.division_id
                         AND other_header.id=other.grn_staging_id
                        WHERE other.division_id=pol.division_id
                          AND other.purchase_order_line_id=pol.id
                          AND other_header.status<>'cancelled'),0) AS remaining
                    FROM alkes.purchase_order_lines pol WHERE pol.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                      AND pol.id=%s
                    """,
                    (division, str(line.purchase_order_line_id)),
                ).fetchone()
                if remaining is None or line.received_qty > remaining["remaining"]:
                    raise HTTPException(
                        status_code=422,
                        detail="GRN line received quantity exceeds the open ordered quantity",
                    )
                conn.execute(
                    """
                    INSERT INTO alkes.grn_staging_lines
                      (division_id,grn_staging_id,purchase_order_id,purchase_order_line_id,received_qty,
                       supplier_batch_no,expiry_date,serial_numbers,discrepancy_reason,evidence_object_key)
                    VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        division,
                        header["id"],
                        str(request.purchase_order_id),
                        str(line.purchase_order_line_id),
                        line.received_qty,
                        line.supplier_batch_no,
                        line.expiry_date,
                        line.serial_numbers,
                        line.discrepancy_reason,
                        line.evidence_object_key,
                    ),
                )
            response = {
                "id": str(header["id"]),
                "grn_number": header["grn_number"],
                "status": header["status"],
                "posting": "none",
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "grn_staging.created",
                "alkes.grn_staging",
                str(header["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="GRN staging rejected by business constraints"
        ) from exc


@router.post("/grn-staging/{grn_id}/submit")
def submit_grn(
    division: str,
    grn_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "grn:submit"
    body = {"grn_id": str(grn_id)}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                UPDATE alkes.grn_staging SET status='submitted',submitted_at=now(),updated_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s AND status='draft'
                RETURNING id,grn_number,status
                """,
                (division, str(grn_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=409, detail="GRN not found or not draft")
            response = {
                "id": str(row["id"]),
                "grn_number": row["grn_number"],
                "status": row["status"],
                "posting": "none",
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "grn_staging.submitted",
                "alkes.grn_staging",
                str(grn_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="GRN submission failed") from exc


@router.post("/grn-staging/{grn_id}/cancel")
def cancel_grn_staging(
    division: str,
    grn_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    body = {"grn_id": str(grn_id)}
    operation = "grn-staging:cancel"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # A receipt can be withdrawn only while no stock was booked
            # against its lines.
            row = conn.execute(
                """
                UPDATE alkes.grn_staging SET status='cancelled',updated_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND status IN ('draft','submitted')
                  AND NOT EXISTS (SELECT 1 FROM alkes.grn_staging_lines gl
                                  JOIN alkes.inventory_ledger il
                                    ON il.division_id=gl.division_id
                                   AND il.source_type='grn_staging_line'
                                   AND il.source_id=gl.id::text
                                  WHERE gl.division_id=alkes.grn_staging.division_id
                                    AND gl.grn_staging_id=alkes.grn_staging.id)
                RETURNING id,grn_number,status
                """,
                (division, str(grn_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=409, detail="GRN not found or already booked into stock"
                )
            response = {
                "id": str(row["id"]),
                "grn_number": row["grn_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "grn_staging.cancelled",
                "alkes.grn_staging",
                str(grn_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="GRN cancellation failed") from exc


@router.post("/inventory/batches", status_code=201)
def create_batch(
    division: str,
    request: BatchCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "inventory:batch:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.inventory_batches(division_id,product_id,warehouse_id,batch_number,manufacture_date,expiry_date)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s)
                RETURNING id,batch_number,quality_state,expiry_date
                """,
                (
                    division,
                    str(request.product_id),
                    str(request.warehouse_id),
                    request.batch_number,
                    request.manufacture_date,
                    request.expiry_date,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "batch_number": row["batch_number"],
                "quality_state": row["quality_state"],
                "expiry_date": row["expiry_date"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "inventory.batch.created",
                "alkes.inventory_batches",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Batch rejected by product/warehouse constraints"
        ) from exc


@router.post("/inventory/serials", status_code=201)
def create_serial(
    division: str,
    request: SerialCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "inventory:serial:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.serial_units(division_id,product_id,batch_id,serial_number)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s)
                RETURNING id,serial_number,lifecycle_state
                """,
                (
                    division,
                    str(request.product_id),
                    str(request.batch_id) if request.batch_id else None,
                    request.serial_number,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "serial_number": row["serial_number"],
                "lifecycle_state": row["lifecycle_state"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "inventory.serial.created",
                "alkes.serial_units",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Serial rejected by product/batch constraints"
        ) from exc


@router.post("/inventory/qc-inspections", status_code=201)
def create_qc_inspection(
    division: str,
    request: QCInspection,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "inventory:qc:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            # Quality inspection applies to a submitted receipt, never to a
            # draft or cancelled GRN line.
            grn_state = conn.execute(
                """
                SELECT gs.status FROM alkes.grn_staging_lines gl
                JOIN alkes.grn_staging gs ON gs.division_id=gl.division_id AND gs.id=gl.grn_staging_id
                WHERE gl.division_id=(SELECT id FROM core.divisions WHERE code=%s) AND gl.id=%s
                """,
                (division, str(request.grn_line_id)),
            ).fetchone()
            if grn_state is None or grn_state["status"] != "submitted":
                raise HTTPException(
                    status_code=409, detail="QC inspection requires a submitted GRN line"
                )
            row = conn.execute(
                """
                INSERT INTO alkes.qc_inspections(division_id,grn_line_id,batch_id,serial_unit_id,inspection_number,
                  result,inspected_by_subject,evidence_object_key,evidence_sha256,notes)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,inspection_number,result,inspected_at
                """,
                (
                    division,
                    str(request.grn_line_id),
                    str(request.batch_id) if request.batch_id else None,
                    str(request.serial_unit_id) if request.serial_unit_id else None,
                    request.inspection_number,
                    request.result,
                    user["subject"],
                    request.evidence_object_key,
                    request.evidence_sha256,
                    request.notes,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "inspection_number": row["inspection_number"],
                "result": row["result"],
                "inspected_at": row["inspected_at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "inventory.qc.created",
                "alkes.qc_inspections",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="QC inspection rejected by GRN/product constraints"
        ) from exc


@router.post("/inventory/quarantine-events", status_code=201)
def open_quarantine_event(
    division: str,
    request: QuarantineOpen,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    if (request.batch_id is None) == (request.serial_unit_id is None):
        raise HTTPException(
            status_code=422, detail="Exactly one batch_id or serial_unit_id is required"
        )
    operation = "inventory:quarantine:open"
    body = request.model_dump(mode="json")
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            division_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (division,)
            ).fetchone()["id"]
            if request.batch_id:
                target = conn.execute(
                    """
                    SELECT quality_state FROM alkes.inventory_batches
                    WHERE division_id=%s AND id=%s FOR UPDATE
                    """,
                    (division_id, str(request.batch_id)),
                ).fetchone()
                if target is None:
                    raise HTTPException(status_code=404, detail="Batch not found")
                prior_state = target["quality_state"]
                if prior_state != "released":
                    raise HTTPException(
                        status_code=409, detail="Only released batches can enter quarantine"
                    )
            else:
                target = conn.execute(
                    """
                    SELECT lifecycle_state FROM alkes.serial_units
                    WHERE division_id=%s AND id=%s FOR UPDATE
                    """,
                    (division_id, str(request.serial_unit_id)),
                ).fetchone()
                if target is None:
                    raise HTTPException(status_code=404, detail="Serial unit not found")
                prior_state = target["lifecycle_state"]
                if prior_state not in {"available", "allocated", "returned"}:
                    raise HTTPException(
                        status_code=409, detail="Serial unit is not eligible for quarantine"
                    )
            row = conn.execute(
                """
                INSERT INTO alkes.quarantine_events
                  (division_id,batch_id,serial_unit_id,reason_code,reason_detail,opened_by_subject,prior_state)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,opened_at
                """,
                (
                    division_id,
                    str(request.batch_id) if request.batch_id else None,
                    str(request.serial_unit_id) if request.serial_unit_id else None,
                    request.reason_code,
                    request.reason_detail,
                    user["subject"],
                    prior_state,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "status": "quarantine",
                "prior_state": prior_state,
                "opened_at": row["opened_at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "inventory.quarantine.opened",
                "alkes.quarantine_events",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Quarantine event rejected by inventory constraints"
        ) from exc


@router.post("/inventory/quarantine-events/{event_id}/release")
def release_quarantine_event(
    division: str,
    event_id: UUID,
    request: QuarantineRelease,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "inventory:quarantine:release"
    body = {"event_id": str(event_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            division_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (division,)
            ).fetchone()["id"]
            event = conn.execute(
                """
                SELECT id,batch_id,serial_unit_id,prior_state,opened_at,released_at,disposition
                FROM alkes.quarantine_events
                WHERE division_id=%s AND id=%s FOR UPDATE
                """,
                (division_id, str(event_id)),
            ).fetchone()
            if event is None:
                raise HTTPException(status_code=404, detail="Quarantine event not found")
            if event["released_at"] is not None:
                raise HTTPException(status_code=409, detail="Quarantine event is already released")
            if not event["prior_state"]:
                raise HTTPException(
                    status_code=409, detail="Quarantine event requires manual state reconciliation"
                )
            if event["batch_id"]:
                qc = conn.execute(
                    """
                    SELECT 1 FROM alkes.qc_inspections
                    WHERE division_id=%s AND batch_id=%s AND result='accepted'
                      AND inspected_at >= %s LIMIT 1
                    """,
                    (division_id, event["batch_id"], event["opened_at"]),
                ).fetchone()
            else:
                qc = conn.execute(
                    """
                    SELECT 1 FROM alkes.qc_inspections
                    WHERE division_id=%s AND serial_unit_id=%s AND result='accepted'
                      AND inspected_at >= %s LIMIT 1
                    """,
                    (division_id, event["serial_unit_id"], event["opened_at"]),
                ).fetchone()
            if qc is None:
                raise HTTPException(
                    status_code=409,
                    detail="Release requires an accepted QC inspection after quarantine opened",
                )
            recall = conn.execute(
                """
                SELECT 1
                FROM alkes.recall_targets t
                JOIN alkes.recall_cases c
                  ON c.division_id=t.division_id AND c.id=t.recall_case_id
                WHERE t.division_id=%s AND c.status <> 'closed'
                  AND ((%s::uuid IS NOT NULL AND t.batch_id=%s)
                    OR (%s::uuid IS NOT NULL AND t.serial_unit_id=%s))
                LIMIT 1
                """,
                (
                    division_id,
                    event["batch_id"],
                    event["batch_id"],
                    event["serial_unit_id"],
                    event["serial_unit_id"],
                ),
            ).fetchone()
            if recall:
                raise HTTPException(
                    status_code=409, detail="Active recall containment prevents quarantine release"
                )
            conn.execute(
                """
                UPDATE alkes.quarantine_events
                SET disposition='released',released_by_subject=%s,released_at=now(),release_notes=%s
                WHERE division_id=%s AND id=%s
                """,
                (user["subject"], request.release_notes, division_id, str(event_id)),
            )
            response = {
                "id": str(event_id),
                "status": "released",
                "restored_state": event["prior_state"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "inventory.quarantine.released",
                "alkes.quarantine_events",
                str(event_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409,
            detail="Quarantine release rejected by QC, recall or inventory constraints",
        ) from exc


@router.get("/inventory/fefo")
def list_fefo_stock(
    division: str,
    product_id: UUID,
    warehouse_id: UUID | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    limit: int = 100,
):
    _context(division, claims, "supplier_alkes")
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=422, detail="Invalid limit")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT product_id,warehouse_id,batch_id,on_hand_quantity,batch_number,expiry_date,fefo_rank
                FROM alkes.fefo_available_stock
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND product_id=%s AND (%s::uuid IS NULL OR warehouse_id=%s)
                ORDER BY expiry_date,batch_number LIMIT %s
                """,
                (
                    division,
                    str(product_id),
                    str(warehouse_id) if warehouse_id else None,
                    str(warehouse_id) if warehouse_id else None,
                    limit,
                ),
            ).fetchall()
            return {
                "items": [
                    {
                        **r,
                        "product_id": str(r["product_id"]),
                        "warehouse_id": str(r["warehouse_id"]),
                        "batch_id": str(r["batch_id"]),
                        "on_hand_quantity": str(r["on_hand_quantity"]),
                        "expiry_date": r["expiry_date"].isoformat(),
                    }
                    for r in rows
                ]
            }
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="FEFO query failed") from exc


@router.post("/recalls", status_code=201)
def create_recall(
    division: str,
    request: RecallCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "recall:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.recall_cases(division_id,recall_number,source_type,source_reference,reason,opened_by_subject)
                VALUES((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s)
                RETURNING id,recall_number,status
                """,
                (
                    division,
                    request.recall_number,
                    request.source_type,
                    request.source_reference,
                    request.reason,
                    user["subject"],
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "recall_number": row["recall_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "recall.created",
                "alkes.recall_cases",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Recall rejected by constraints") from exc


@router.post("/recalls/{recall_id}/targets", status_code=201)
def add_recall_target(
    division: str,
    recall_id: UUID,
    request: RecallTarget,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "recall:target:create"
    body = {"recall_id": str(recall_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.recall_targets(division_id,recall_case_id,batch_id,serial_unit_id,customer_name,customer_reference,affected_quantity,notes)
                VALUES((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,containment_state
                """,
                (
                    division,
                    str(recall_id),
                    str(request.batch_id) if request.batch_id else None,
                    str(request.serial_unit_id) if request.serial_unit_id else None,
                    request.customer_name,
                    request.customer_reference,
                    request.affected_quantity,
                    request.notes,
                ),
            ).fetchone()
            response = {"id": str(row["id"]), "containment_state": row["containment_state"]}
            _audit(
                conn,
                division,
                user["user_id"],
                "recall.target.created",
                "alkes.recall_targets",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Recall target rejected by constraints"
        ) from exc


@router.patch("/recalls/{recall_id}/targets/{target_id}")
def update_recall_target(
    division: str,
    recall_id: UUID,
    target_id: UUID,
    request: RecallTargetUpdate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "recall:target:update"
    body = {
        "recall_id": str(recall_id),
        "target_id": str(target_id),
        **request.model_dump(mode="json"),
    }
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            division_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (division,)
            ).fetchone()["id"]
            case = conn.execute(
                "SELECT status FROM alkes.recall_cases WHERE division_id=%s AND id=%s FOR UPDATE",
                (division_id, str(recall_id)),
            ).fetchone()
            if case is None:
                raise HTTPException(status_code=404, detail="Recall case not found")
            if case["status"] == "closed":
                raise HTTPException(status_code=409, detail="Closed recall cannot be changed")
            row = conn.execute(
                """
                UPDATE alkes.recall_targets
                SET containment_state=%s,notes=%s
                WHERE division_id=%s AND recall_case_id=%s AND id=%s
                RETURNING id,containment_state
                """,
                (
                    request.containment_state,
                    request.notes,
                    division_id,
                    str(recall_id),
                    str(target_id),
                ),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Recall target not found")
            response = {"id": str(row["id"]), "containment_state": row["containment_state"]}
            _audit(
                conn,
                division,
                user["user_id"],
                "recall.target.updated",
                "alkes.recall_targets",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Recall target update rejected") from exc


@router.post("/recalls/{recall_id}/close")
def close_recall(
    division: str,
    recall_id: UUID,
    request: RecallClose,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "recall:close"
    body = {"recall_id": str(recall_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            division_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (division,)
            ).fetchone()["id"]
            case = conn.execute(
                "SELECT status FROM alkes.recall_cases WHERE division_id=%s AND id=%s FOR UPDATE",
                (division_id, str(recall_id)),
            ).fetchone()
            if case is None:
                raise HTTPException(status_code=404, detail="Recall case not found")
            if case["status"] == "closed":
                raise HTTPException(status_code=409, detail="Recall is already closed")
            counts = conn.execute(
                """
                SELECT count(*) AS total,
                       count(*) FILTER (WHERE containment_state IN ('pending','located')) AS unresolved
                FROM alkes.recall_targets
                WHERE division_id=%s AND recall_case_id=%s
                """,
                (division_id, str(recall_id)),
            ).fetchone()
            if counts["total"] == 0 or counts["unresolved"] > 0:
                raise HTTPException(
                    status_code=409,
                    detail="Recall cannot close while targets are missing or unresolved",
                )
            row = conn.execute(
                """
                UPDATE alkes.recall_cases
                SET status='closed',closed_at=now(),closed_by_subject=%s,closure_notes=%s
                WHERE division_id=%s AND id=%s
                RETURNING id,status,closed_at
                """,
                (user["subject"], request.closure_notes, division_id, str(recall_id)),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "status": row["status"],
                "closed_at": row["closed_at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "recall.closed",
                "alkes.recall_cases",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Recall closure rejected") from exc


@router.post("/enrollments", status_code=201)
def create_enrollment(
    division: str,
    request: EnrollmentCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "cadas")
    operation = "cadas:enrollment:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO cadas.student_enrollments(division_id,enrollment_code,student_id,service_id,class_group_id,start_date,end_date,agreed_price,notes)
                VALUES((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,enrollment_code,status
                """,
                (
                    division,
                    request.enrollment_code,
                    str(request.student_id),
                    str(request.service_id),
                    str(request.class_group_id) if request.class_group_id else None,
                    request.start_date,
                    request.end_date,
                    request.agreed_price,
                    request.notes,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "enrollment_code": row["enrollment_code"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "cadas.enrollment.created",
                "cadas.student_enrollments",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Enrollment rejected by constraints") from exc


@router.patch("/enrollments/{enrollment_id}/status")
def change_enrollment_status(
    division: str,
    enrollment_id: UUID,
    request: EnrollmentStatus,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "cadas")
    operation = "cadas:enrollment:status"
    body = {"enrollment_id": str(enrollment_id), "status": request.status}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                UPDATE cadas.student_enrollments SET status=%s,updated_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                RETURNING id,enrollment_code,status
                """,
                (request.status, division, str(enrollment_id)),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Enrollment not found")
            response = {
                "id": str(row["id"]),
                "enrollment_code": row["enrollment_code"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "cadas.enrollment.status_changed",
                "cadas.student_enrollments",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Enrollment status transition rejected"
        ) from exc


@router.post("/class-sessions", status_code=201)
def create_class_session(
    division: str,
    request: SessionCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "cadas")
    operation = "cadas:session:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO cadas.class_sessions(division_id,session_code,class_group_id,scheduled_start,scheduled_end,delivery_mode,topic,meeting_url,tutor_notes)
                VALUES((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,session_code,status,scheduled_start,scheduled_end
                """,
                (
                    division,
                    request.session_code,
                    str(request.class_group_id),
                    request.scheduled_start,
                    request.scheduled_end,
                    request.delivery_mode,
                    request.topic,
                    request.meeting_url,
                    request.tutor_notes,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "session_code": row["session_code"],
                "status": row["status"],
                "scheduled_start": row["scheduled_start"].isoformat(),
                "scheduled_end": row["scheduled_end"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "cadas.class_session.created",
                "cadas.class_sessions",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Class session rejected by constraints"
        ) from exc


@router.put("/class-sessions/{session_id}/attendance")
def record_attendance(
    division: str,
    session_id: UUID,
    request: AttendanceBatch,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "cadas")
    operation = "cadas:attendance:upsert"
    body = {
        "session_id": str(session_id),
        "records": [r.model_dump(mode="json") for r in request.records],
    }
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            saved = []
            for item in request.records:
                row = conn.execute(
                    """
                    INSERT INTO cadas.session_attendance(division_id,session_id,student_id,attendance_status,recorded_by_subject,notes)
                    VALUES((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s)
                    ON CONFLICT(division_id,session_id,student_id) DO UPDATE
                    SET attendance_status=EXCLUDED.attendance_status,recorded_by_subject=EXCLUDED.recorded_by_subject,
                        recorded_at=now(),notes=EXCLUDED.notes
                    RETURNING id,student_id,attendance_status
                    """,
                    (
                        division,
                        str(session_id),
                        str(item.student_id),
                        item.attendance_status,
                        user["subject"],
                        item.notes,
                    ),
                ).fetchone()
                saved.append(
                    {
                        "id": str(row["id"]),
                        "student_id": str(row["student_id"]),
                        "attendance_status": row["attendance_status"],
                    }
                )
            response = {"session_id": str(session_id), "count": len(saved), "records": saved}
            _audit(
                conn,
                division,
                user["user_id"],
                "cadas.attendance.recorded",
                "cadas.session_attendance",
                str(session_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409,
            detail="Attendance rejected; session and active enrollment are required",
        ) from exc


@router.put("/enrollments/{enrollment_id}/progress")
def upsert_learning_progress(
    division: str,
    enrollment_id: UUID,
    request: LearningProgressUpdate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "cadas")
    operation = "cadas:learning-progress:upsert"
    body = {"enrollment_id": str(enrollment_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            enrollment = conn.execute(
                """
                SELECT student_id FROM cadas.student_enrollments
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                """,
                (division, str(enrollment_id)),
            ).fetchone()
            if enrollment is None:
                raise HTTPException(status_code=404, detail="Enrollment not found")
            row = conn.execute(
                """
                INSERT INTO cadas.learning_progress
                  (division_id,enrollment_id,student_id,session_id,progress_key,title,status,
                   progress_percent,evidence_reference,notes,recorded_by_subject)
                VALUES
                  ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (division_id,enrollment_id,progress_key) DO UPDATE
                SET session_id=EXCLUDED.session_id,
                    title=EXCLUDED.title,
                    status=EXCLUDED.status,
                    progress_percent=EXCLUDED.progress_percent,
                    evidence_reference=EXCLUDED.evidence_reference,
                    notes=EXCLUDED.notes,
                    recorded_by_subject=EXCLUDED.recorded_by_subject,
                    recorded_at=now(),
                    updated_at=now()
                RETURNING id,progress_key,title,status,progress_percent,session_id,
                          evidence_reference,notes,recorded_by_subject,recorded_at,updated_at
                """,
                (
                    division,
                    str(enrollment_id),
                    enrollment["student_id"],
                    str(request.session_id) if request.session_id else None,
                    request.progress_key,
                    request.title,
                    request.status,
                    request.progress_percent,
                    request.evidence_reference,
                    request.notes,
                    user["subject"],
                ),
            ).fetchone()
            response = {
                **row,
                "id": str(row["id"]),
                "enrollment_id": str(enrollment_id),
                "student_id": str(enrollment["student_id"]),
                "session_id": str(row["session_id"]) if row["session_id"] else None,
                "recorded_at": row["recorded_at"].isoformat(),
                "updated_at": row["updated_at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "cadas.learning_progress.upserted",
                "cadas.learning_progress",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Learning progress rejected by enrollment/session constraints"
        ) from exc


@router.get("/reports/learning-progress")
def report_cadas_learning_progress(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    enrollment_id: UUID | None = None,
    student_id: UUID | None = None,
    limit: int = 100,
    offset: int = 0,
):
    _context(division, claims, "cadas")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    dsn, role, _ = _division_connection(division)
    clauses = ["lp.division_id=(SELECT id FROM core.divisions WHERE code=%s)"]
    params: list[Any] = [division]
    if enrollment_id is not None:
        clauses.append("lp.enrollment_id=%s")
        params.append(str(enrollment_id))
    if student_id is not None:
        clauses.append("lp.student_id=%s")
        params.append(str(student_id))
    params.extend([limit, offset])
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                f"""
                SELECT lp.id,lp.enrollment_id,lp.student_id,lp.session_id,lp.progress_key,
                       lp.title,lp.status,lp.progress_percent,lp.evidence_reference,
                       lp.recorded_by_subject,lp.recorded_at,lp.updated_at,
                       e.enrollment_code,s.student_code,s.full_name AS student_name
                FROM cadas.learning_progress lp
                JOIN cadas.student_enrollments e
                  ON e.division_id=lp.division_id AND e.id=lp.enrollment_id
                JOIN cadas.students s
                  ON s.division_id=lp.division_id AND s.id=lp.student_id
                WHERE {" AND ".join(clauses)}
                ORDER BY lp.updated_at DESC,lp.id
                LIMIT %s OFFSET %s
                """,
                params,
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503, detail="Learning progress report query failed"
        ) from exc
    return {
        "division": division,
        "report": "learning-progress",
        "items": [
            {
                **row,
                "id": str(row["id"]),
                "enrollment_id": str(row["enrollment_id"]),
                "student_id": str(row["student_id"]),
                "session_id": str(row["session_id"]) if row["session_id"] else None,
                "recorded_at": row["recorded_at"].isoformat(),
                "updated_at": row["updated_at"].isoformat(),
            }
            for row in rows
        ],
        "limit": limit,
        "offset": offset,
    }


@router.post("/inventory/receipts", status_code=201)
def record_qc_released_receipt(
    division: str,
    request: StockReceipt,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "inventory:receipt:create"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(
                conn, division, idempotency_key, operation, request.model_dump(mode="json")
            )
            if isinstance(digest, dict):
                return digest
            eligible = conn.execute(
                """
                SELECT gs.status AS grn_status, q.result, gl.received_qty,
                       pol.product_id, gl.serial_numbers
                FROM alkes.grn_staging_lines gl
                JOIN alkes.grn_staging gs ON gs.division_id=gl.division_id AND gs.id=gl.grn_staging_id
                JOIN alkes.purchase_order_lines pol ON pol.division_id=gl.division_id
                  AND pol.purchase_order_id=gl.purchase_order_id AND pol.id=gl.purchase_order_line_id
                JOIN alkes.qc_inspections q ON q.division_id=gl.division_id AND q.grn_line_id=gl.id
                WHERE gl.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND gl.id=%s AND q.id=%s
                """,
                (division, str(request.grn_line_id), str(request.qc_inspection_id)),
            ).fetchone()
            if (
                not eligible
                or eligible["grn_status"] != "submitted"
                or eligible["result"] != "accepted"
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Receipt requires submitted GRN and accepted QC evidence",
                )
            if str(eligible["product_id"]) != str(request.product_id):
                raise HTTPException(
                    status_code=422, detail="Receipt product does not match GRN line"
                )
            if request.serial_unit_id and request.quantity != Decimal("1"):
                raise HTTPException(
                    status_code=422, detail="Serial receipt quantity must equal one per serial"
                )
            # Cumulative stock receipts for one GRN line may not exceed what the
            # supplier delivered on that line.
            already = conn.execute(
                """
                SELECT coalesce(sum(quantity_delta),0) AS received
                FROM alkes.inventory_ledger
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND source_type='grn_staging_line' AND source_id=%s
                  AND movement_type='receipt'
                """,
                (division, str(request.grn_line_id)),
            ).fetchone()["received"]
            if already + request.quantity > eligible["received_qty"]:
                raise HTTPException(
                    status_code=422, detail="Stock receipt exceeds the GRN line received quantity"
                )
            row = conn.execute(
                """
                INSERT INTO alkes.inventory_ledger
                  (division_id,movement_number,product_id,warehouse_id,batch_id,serial_unit_id,
                   movement_type,quantity_delta,source_type,source_id,qc_inspection_id,recorded_by_subject,correlation_id)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,
                  'receipt',%s,'grn_staging_line',%s,%s,%s,%s)
                RETURNING id,movement_number,quantity_delta,occurred_at
                """,
                (
                    division,
                    request.movement_number,
                    str(request.product_id),
                    str(request.warehouse_id),
                    str(request.batch_id) if request.batch_id else None,
                    str(request.serial_unit_id) if request.serial_unit_id else None,
                    request.quantity,
                    str(request.grn_line_id),
                    str(request.qc_inspection_id),
                    user["subject"],
                    idempotency_key,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "movement_number": row["movement_number"],
                "quantity_delta": str(row["quantity_delta"]),
                "occurred_at": row["occurred_at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "inventory.receipt.posted",
                "alkes.inventory_ledger",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Receipt rejected by stock, batch, serial or QC constraints"
        ) from exc


# =====================================================================
# SALES ORDER — Supplier Alkes
# =====================================================================


class SalesOrderLineCreate(StrictModel):
    line_no: int = Field(gt=0)
    product_id: UUID
    ordered_qty: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    notes: str | None = None


class SalesOrderCreate(StrictModel):
    order_number: str = Field(min_length=1, max_length=80)
    customer_name: str = Field(min_length=1, max_length=200)
    customer_reference: str | None = Field(default=None, max_length=200)
    order_date: date | None = None
    required_date: date | None = None
    currency_code: str = Field(default="IDR", min_length=3, max_length=3)
    notes: str | None = None
    lines: list[SalesOrderLineCreate] = Field(min_length=1, max_length=200)


class SalesOrderStatusChange(StrictModel):
    status: str = Field(pattern=r"^(confirmed|cancelled)$")


@router.post("/sales-orders", status_code=201)
def create_sales_order(
    division: str,
    request: SalesOrderCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "sales-order:create"
    body = request.model_dump(mode="json")
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            order_date = request.order_date or date.today()
            row = conn.execute(
                """
                INSERT INTO alkes.sales_orders
                  (division_id,order_number,customer_name,customer_reference,
                   order_date,required_date,currency_code,notes,created_by_subject)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,order_number,status,order_date
                """,
                (
                    division,
                    request.order_number,
                    request.customer_name,
                    request.customer_reference,
                    order_date,
                    request.required_date,
                    request.currency_code,
                    request.notes,
                    user["subject"],
                ),
            ).fetchone()
            for line in request.lines:
                conn.execute(
                    """
                    INSERT INTO alkes.sales_order_lines
                      (division_id,sales_order_id,line_no,product_id,ordered_qty,unit_price,notes)
                    VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        division,
                        str(row["id"]),
                        line.line_no,
                        str(line.product_id),
                        line.ordered_qty,
                        line.unit_price,
                        line.notes,
                    ),
                )
            response = {
                "id": str(row["id"]),
                "order_number": row["order_number"],
                "status": row["status"],
                "order_date": row["order_date"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "sales_order.created",
                "alkes.sales_orders",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Sales order rejected by business constraints"
        ) from exc


@router.post("/sales-orders/{order_id}/status")
def change_sales_order_status(
    division: str,
    order_id: UUID,
    request: SalesOrderStatusChange,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = f"sales-order:{request.status}"
    body = {"order_id": str(order_id), "status": request.status}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # Confirmation needs a draft order. Cancellation additionally
            # accepts a confirmed order that has no reserved or picked picklist,
            # so stock already allocated for it can never be orphaned.
            row = conn.execute(
                """
                UPDATE alkes.sales_orders SET status=%s,updated_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND (status='draft'
                       OR (status='confirmed' AND %s='cancelled' AND NOT EXISTS (
                             SELECT 1 FROM alkes.distribution_picklists p
                             WHERE p.division_id=alkes.sales_orders.division_id
                               AND p.sales_order_id=alkes.sales_orders.id
                               AND p.status IN ('reserved','picked'))))
                RETURNING id,order_number,status
                """,
                (request.status, division, str(order_id), request.status),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=409,
                    detail="Sales order not found, not draft, or has reserved picklists",
                )
            response = {
                "id": str(row["id"]),
                "order_number": row["order_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                f"sales_order.{request.status}",
                "alkes.sales_orders",
                str(order_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Sales order status transition rejected"
        ) from exc


# =====================================================================
# PICKLIST — Supplier Alkes
# =====================================================================


class PicklistLineCreate(StrictModel):
    sales_order_line_id: UUID
    warehouse_id: UUID
    batch_id: UUID | None = None
    serial_unit_id: UUID | None = None
    allocated_qty: Decimal = Field(gt=0)


class PicklistCreate(StrictModel):
    picklist_number: str = Field(min_length=1, max_length=80)
    sales_order_id: UUID
    lines: list[PicklistLineCreate] = Field(min_length=1, max_length=200)


class PicklistPick(StrictModel):
    picked_qty: Decimal = Field(gt=0)


@router.post("/picklists", status_code=201)
def create_picklist(
    division: str,
    request: PicklistCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "picklist:create"
    body = request.model_dump(mode="json")
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # Only a confirmed sales order can be picked; draft, cancelled,
            # dispatched or delivered orders have no pickable demand.
            order = conn.execute(
                """
                SELECT status FROM alkes.sales_orders
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                FOR UPDATE
                """,
                (division, str(request.sales_order_id)),
            ).fetchone()
            if order is None or order["status"] != "confirmed":
                raise HTTPException(
                    status_code=409, detail="Sales order not found or not confirmed"
                )
            header = conn.execute(
                """
                INSERT INTO alkes.distribution_picklists
                  (division_id,picklist_number,sales_order_id,status,created_by_subject)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,'draft',%s)
                RETURNING id,picklist_number,status
                """,
                (
                    division,
                    request.picklist_number,
                    str(request.sales_order_id),
                    user["subject"],
                ),
            ).fetchone()
            for line in request.lines:
                conn.execute(
                    """
                    INSERT INTO alkes.distribution_picklist_lines
                      (division_id,picklist_id,sales_order_line_id,warehouse_id,
                       batch_id,serial_unit_id,allocated_qty,picked_qty)
                    VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,0)
                    """,
                    (
                        division,
                        str(header["id"]),
                        str(line.sales_order_line_id),
                        str(line.warehouse_id),
                        str(line.batch_id) if line.batch_id else None,
                        str(line.serial_unit_id) if line.serial_unit_id else None,
                        line.allocated_qty,
                    ),
                )
            response = {
                "id": str(header["id"]),
                "picklist_number": header["picklist_number"],
                "status": header["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "picklist.created",
                "alkes.distribution_picklists",
                str(header["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Picklist rejected by allocation constraints"
        ) from exc


@router.post("/picklists/{picklist_id}/reserve")
def reserve_picklist(
    division: str,
    picklist_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "picklist:reserve"
    body = {"picklist_id": str(picklist_id)}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # Lock the header; only a draft picklist can be reserved. The table
            # has no updated_at column, so no such column is written here.
            header = conn.execute(
                """
                SELECT id,picklist_number,status FROM alkes.distribution_picklists
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                FOR UPDATE
                """,
                (division, str(picklist_id)),
            ).fetchone()
            if header is None or header["status"] != "draft":
                raise HTTPException(status_code=409, detail="Picklist not found or not draft")
            # Re-run allocation validation against current stock: the
            # no-change touch fires trg_validate_picklist_allocation on every
            # line, so stock consumed by another reserved picklist is caught.
            conn.execute(
                """
                UPDATE alkes.distribution_picklist_lines SET warehouse_id=warehouse_id
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND picklist_id=%s
                """,
                (division, str(picklist_id)),
            )
            row = conn.execute(
                """
                UPDATE alkes.distribution_picklists SET status='reserved'
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND status='draft'
                RETURNING id,picklist_number,status
                """,
                (division, str(picklist_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=409, detail="Picklist not found or not draft")
            response = {
                "id": str(row["id"]),
                "picklist_number": row["picklist_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "picklist.reserved",
                "alkes.distribution_picklists",
                str(picklist_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Picklist reservation rejected") from exc


@router.post("/picklists/{picklist_id}/cancel")
def cancel_picklist(
    division: str,
    picklist_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    body = {"picklist_id": str(picklist_id)}
    operation = "picklist:cancel"
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # A reserved picklist can be released only while nothing was picked
            # from it, so issued stock is never orphaned.
            row = conn.execute(
                """
                UPDATE alkes.distribution_picklists SET status='cancelled'
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND (status='draft'
                       OR (status='reserved' AND NOT EXISTS (
                             SELECT 1 FROM alkes.distribution_picklist_lines pl
                             WHERE pl.division_id=alkes.distribution_picklists.division_id
                               AND pl.picklist_id=alkes.distribution_picklists.id
                               AND pl.picked_qty>0)))
                RETURNING id,picklist_number,status
                """,
                (division, str(picklist_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=409, detail="Picklist not found or already picked")
            response = {
                "id": str(row["id"]),
                "picklist_number": row["picklist_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "picklist.cancelled",
                "alkes.distribution_picklists",
                str(picklist_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Picklist cancellation failed") from exc


@router.patch("/picklists/{picklist_id}/lines/{line_id}")
def pick_picklist_line(
    division: str,
    picklist_id: UUID,
    line_id: UUID,
    request: PicklistPick,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "picklist:pick"
    body = {
        "picklist_id": str(picklist_id),
        "line_id": str(line_id),
        "picked_qty": str(request.picked_qty),
    }
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # The request carries the cumulative picked quantity of the line.
            # It may only grow up to the allocation; the ledger trigger posts
            # the difference. The table has no updated_at column.
            header = conn.execute(
                """
                SELECT status FROM alkes.distribution_picklists
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                FOR UPDATE
                """,
                (division, str(picklist_id)),
            ).fetchone()
            if header is None or header["status"] != "reserved":
                raise HTTPException(
                    status_code=409, detail="Picklist must be reserved before picking"
                )
            row = conn.execute(
                """
                UPDATE alkes.distribution_picklist_lines SET picked_qty=%s
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND picklist_id=%s AND id=%s
                  AND %s >= picked_qty AND %s <= allocated_qty
                RETURNING id,picked_qty,allocated_qty
                """,
                (
                    request.picked_qty,
                    division,
                    str(picklist_id),
                    str(line_id),
                    request.picked_qty,
                    request.picked_qty,
                ),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=409, detail="Picklist line not found or insufficient allocation"
                )
            response = {
                "id": str(row["id"]),
                "picked_qty": str(row["picked_qty"]),
                "allocated_qty": str(row["allocated_qty"]),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "picklist.picked",
                "alkes.distribution_picklist_lines",
                str(line_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Picking rejected by stock constraints"
        ) from exc


# =====================================================================
# DELIVERY RUN — Supplier Alkes
# =====================================================================


class DeliveryRunCreate(StrictModel):
    run_number: str = Field(min_length=1, max_length=80)
    carrier_name: str | None = Field(default=None, max_length=200)
    driver_name: str | None = Field(default=None, max_length=200)
    vehicle_reference: str | None = Field(default=None, max_length=200)


class DeliveryDispatch(StrictModel):
    sales_order_ids: list[UUID] = Field(min_length=1, max_length=200)


class DeliveryComplete(StrictModel):
    proof_object_key: str = Field(min_length=1, max_length=500)
    proof_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    # Name of the person who received the goods; required by the database
    # before an order may be recorded as delivered.
    recipient_name: str = Field(min_length=1, max_length=200)


@router.post("/delivery-runs", status_code=201)
def create_delivery_run(
    division: str,
    request: DeliveryRunCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "delivery-run:create"
    body = request.model_dump(mode="json")
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.delivery_runs
                  (division_id,run_number,status,carrier_name,driver_name,
                   vehicle_reference,created_by_subject)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,'planned',%s,%s,%s,%s)
                RETURNING id,run_number,status
                """,
                (
                    division,
                    request.run_number,
                    request.carrier_name,
                    request.driver_name,
                    request.vehicle_reference,
                    user["subject"],
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "run_number": row["run_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "delivery_run.created",
                "alkes.delivery_runs",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Delivery run rejected by constraints") from exc


@router.post("/delivery-runs/{run_id}/dispatch")
def dispatch_delivery_run(
    division: str,
    run_id: UUID,
    request: DeliveryDispatch,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "delivery-run:dispatch"
    body = {"run_id": str(run_id), "sales_order_ids": [str(o) for o in request.sales_order_ids]}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            # The table has no updated_at column; dispatch stamps departed_at.
            run_row = conn.execute(
                """
                UPDATE alkes.delivery_runs SET status='in_transit',departed_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND status='planned'
                RETURNING id,run_number
                """,
                (division, str(run_id)),
            ).fetchone()
            if run_row is None:
                raise HTTPException(status_code=409, detail="Delivery run not found or not planned")
            for so_id in request.sales_order_ids:
                # An order can only ship once at least one of its picklists is
                # reserved or picked; a confirmed order with no allocation is not
                # dispatchable.
                cur = conn.execute(
                    """
                    UPDATE alkes.sales_orders SET status='dispatched',updated_at=now()
                    WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                      AND status='confirmed'
                      AND EXISTS (SELECT 1 FROM alkes.distribution_picklists p
                                  WHERE p.division_id=alkes.sales_orders.division_id
                                    AND p.sales_order_id=alkes.sales_orders.id
                                    AND p.status IN ('reserved','picked'))
                    """,
                    (division, str(so_id)),
                )
                if cur.rowcount == 0:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Sales order {so_id} not found, not confirmed, or has no reserved picklist",
                    )
                conn.execute(
                    """
                    INSERT INTO alkes.delivery_run_orders
                      (division_id,delivery_run_id,sales_order_id,delivery_status)
                    VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,'pending')
                    ON CONFLICT (division_id,delivery_run_id,sales_order_id) DO NOTHING
                    """,
                    (division, str(run_id), str(so_id)),
                )
            response = {
                "id": str(run_row["id"]),
                "run_number": run_row["run_number"],
                "status": "in_transit",
                "orders_dispatched": len(request.sales_order_ids),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "delivery_run.dispatched",
                "alkes.delivery_runs",
                str(run_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=409, detail="Dispatch rejected by constraints") from exc


@router.post("/delivery-runs/{run_id}/complete")
def complete_delivery_run(
    division: str,
    run_id: UUID,
    request: DeliveryComplete,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "delivery-run:complete"
    body = {
        "run_id": str(run_id),
        "proof_object_key": request.proof_object_key,
        "proof_sha256": request.proof_sha256,
        "recipient_name": request.recipient_name,
    }
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                UPDATE alkes.delivery_runs SET status='completed',completed_at=now(),
                  proof_object_key=%s,proof_sha256=%s
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s
                  AND status='in_transit'
                RETURNING id,run_number,status
                """,
                (request.proof_object_key, request.proof_sha256, division, str(run_id)),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=409, detail="Delivery run not found or not in_transit"
                )
            cur = conn.execute(
                """
                UPDATE alkes.delivery_run_orders
                SET delivery_status='delivered',delivered_at=now(),recipient_name=%s
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND delivery_run_id=%s AND delivery_status='pending'
                """,
                (request.recipient_name, division, str(run_id)),
            )
            if cur.rowcount == 0:
                raise HTTPException(
                    status_code=409, detail="No pending delivery run orders to complete"
                )
            cur = conn.execute(
                """
                UPDATE alkes.sales_orders SET status='delivered',updated_at=now()
                WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND id IN (SELECT sales_order_id FROM alkes.delivery_run_orders
                             WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                               AND delivery_run_id=%s)
                """,
                (division, division, str(run_id)),
            )
            response = {
                "id": str(row["id"]),
                "run_number": row["run_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "delivery_run.completed",
                "alkes.delivery_runs",
                str(run_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Delivery completion rejected by constraints"
        ) from exc


# =====================================================================
# RETURNS — Supplier Alkes
# =====================================================================


class StockReturnCreate(StrictModel):
    movement_number: str = Field(min_length=1, max_length=100)
    product_id: UUID
    warehouse_id: UUID
    batch_id: UUID | None = None
    serial_unit_id: UUID | None = None
    quantity: Decimal = Field(gt=0)
    movement_type: str = Field(pattern=r"^(customer_return|supplier_return)$")
    source_type: str = Field(min_length=1, max_length=50)
    source_id: str = Field(min_length=1, max_length=100)
    notes: str | None = None


@router.post("/returns", status_code=201)
def create_stock_return(
    division: str,
    request: StockReturnCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "stock-return:create"
    body = request.model_dump(mode="json")
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.inventory_ledger
                  (division_id,movement_number,product_id,warehouse_id,batch_id,
                   serial_unit_id,movement_type,quantity_delta,source_type,source_id,
                   recorded_by_subject,correlation_id)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,
                  %s,%s,%s,%s,%s,%s)
                RETURNING id,movement_number,quantity_delta,occurred_at
                """,
                (
                    division,
                    request.movement_number,
                    str(request.product_id),
                    str(request.warehouse_id),
                    str(request.batch_id) if request.batch_id else None,
                    str(request.serial_unit_id) if request.serial_unit_id else None,
                    request.movement_type,
                    request.quantity
                    if request.movement_type == "customer_return"
                    else -request.quantity,
                    request.source_type,
                    request.source_id,
                    user["subject"],
                    idempotency_key,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "movement_number": row["movement_number"],
                "quantity_delta": str(row["quantity_delta"]),
                "occurred_at": row["occurred_at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                f"stock_return.{request.movement_type}",
                "alkes.inventory_ledger",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Return rejected by stock, batch, serial or QC constraints"
        ) from exc


# =====================================================================
# EQUIPMENT LIFECYCLE — Supplier Alkes
# =====================================================================


class EquipmentAssetCreate(StrictModel):
    product_id: UUID
    serial_unit_id: UUID
    customer_name: str | None = Field(default=None, max_length=200)
    customer_site: str | None = Field(default=None, max_length=200)
    asset_tag: str = Field(min_length=1, max_length=100)
    installation_date: date | None = None
    commissioning_date: date | None = None
    warranty_start: date | None = None
    warranty_end: date | None = None


class EquipmentLifecycleEventCreate(StrictModel):
    event_type: str = Field(
        pattern=r"^(received|allocated|sold|delivered|installed|commissioned|warranty_started|maintenance|calibration|repair|decommissioned|returned)$"
    )
    event_at: datetime | None = None
    location_text: str | None = None
    performed_by: str = Field(min_length=1, max_length=200)
    reference_number: str | None = Field(default=None, max_length=200)
    evidence_object_key: str | None = None
    evidence_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    notes: str | None = None


class EquipmentServiceOrderCreate(StrictModel):
    asset_id: UUID
    service_number: str = Field(min_length=1, max_length=80)
    service_type: str = Field(pattern=r"^(preventive|corrective|calibration|installation)$")
    scheduled_at: datetime | None = None
    assigned_to: str | None = Field(default=None, max_length=200)
    findings: str | None = None
    actions_taken: str | None = None


class EquipmentServiceOrderStatusChange(StrictModel):
    status: str = Field(pattern=r"^(scheduled|in_progress|completed|cancelled)$")
    findings: str | None = None
    actions_taken: str | None = None
    evidence_object_key: str | None = None
    evidence_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


@router.post("/equipment/assets", status_code=201)
def create_equipment_asset(
    division: str,
    request: EquipmentAssetCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "equipment:asset:create"
    body = request.model_dump(mode="json")
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.equipment_assets
                  (division_id,product_id,serial_unit_id,customer_name,customer_site,
                   asset_tag,installation_date,commissioning_date,warranty_start,warranty_end)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,asset_tag,lifecycle_state
                """,
                (
                    division,
                    str(request.product_id),
                    str(request.serial_unit_id),
                    request.customer_name,
                    request.customer_site,
                    request.asset_tag,
                    request.installation_date,
                    request.commissioning_date,
                    request.warranty_start,
                    request.warranty_end,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "asset_tag": row["asset_tag"],
                "lifecycle_state": row["lifecycle_state"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "equipment.asset.created",
                "alkes.equipment_assets",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Equipment asset rejected by constraints"
        ) from exc


@router.post("/equipment/assets/{asset_id}/lifecycle-events", status_code=201)
def create_equipment_lifecycle_event(
    division: str,
    asset_id: UUID,
    request: EquipmentLifecycleEventCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "equipment:lifecycle:event"
    # The path identifies the asset; include it so the same body on another
    # asset can never replay this asset's cached response.
    body = {"asset_id": str(asset_id), **request.model_dump(mode="json")}
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.equipment_lifecycle_events
                  (division_id,asset_id,event_type,event_at,location_text,performed_by,
                   reference_number,evidence_object_key,evidence_sha256,notes)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id,event_type,event_at
                """,
                (
                    division,
                    str(asset_id),
                    request.event_type,
                    request.event_at or datetime.utcnow(),
                    request.location_text,
                    request.performed_by,
                    request.reference_number,
                    request.evidence_object_key,
                    request.evidence_sha256,
                    request.notes,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "event_type": row["event_type"],
                "event_at": row["event_at"].isoformat(),
            }
            _audit(
                conn,
                division,
                user["user_id"],
                f"equipment.lifecycle.{request.event_type}",
                "alkes.equipment_lifecycle_events",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Lifecycle event rejected by constraints"
        ) from exc


@router.post("/equipment/service-orders", status_code=201)
def create_equipment_service_order(
    division: str,
    request: EquipmentServiceOrderCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "equipment:service:order"
    body = request.model_dump(mode="json")
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                INSERT INTO alkes.equipment_service_orders
                  (division_id,asset_id,service_number,service_type,status,
                   scheduled_at,assigned_to,findings,actions_taken)
                VALUES ((SELECT id FROM core.divisions WHERE code=%s),%s,%s,%s,'open',%s,%s,%s,%s)
                RETURNING id,service_number,status
                """,
                (
                    division,
                    str(request.asset_id),
                    request.service_number,
                    request.service_type,
                    request.scheduled_at,
                    request.assigned_to,
                    request.findings,
                    request.actions_taken,
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "service_number": row["service_number"],
                "status": row["status"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "equipment.service.created",
                "alkes.equipment_service_orders",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Service order rejected by constraints"
        ) from exc


@router.patch("/equipment/service-orders/{service_order_id}/status")
def update_equipment_service_order_status(
    division: str,
    service_order_id: UUID,
    request: EquipmentServiceOrderStatusChange,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _write_context(division, claims, "supplier_alkes")
    operation = "equipment:service:status"
    body = {"service_order_id": str(service_order_id), **request.model_dump(mode="json")}
    transitions = {
        "open": {"scheduled", "in_progress", "cancelled"},
        "scheduled": {"in_progress", "cancelled"},
        "in_progress": {"completed", "cancelled"},
    }
    try:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            division_id = conn.execute(
                "SELECT id FROM core.divisions WHERE code=%s", (division,)
            ).fetchone()["id"]
            current = conn.execute(
                """
                SELECT status,findings,actions_taken
                FROM alkes.equipment_service_orders
                WHERE division_id=%s AND id=%s FOR UPDATE
                """,
                (division_id, str(service_order_id)),
            ).fetchone()
            if current is None:
                raise HTTPException(status_code=404, detail="Equipment service order not found")
            if request.status not in transitions.get(current["status"], set()):
                raise HTTPException(
                    status_code=409, detail="Invalid equipment service status transition"
                )
            if request.status == "completed" and not (
                (request.findings or current["findings"])
                and (request.actions_taken or current["actions_taken"])
            ):
                raise HTTPException(
                    status_code=422, detail="Completion requires findings and actions_taken"
                )
            row = conn.execute(
                """
                UPDATE alkes.equipment_service_orders
                SET status=%s,
                    completed_at=CASE WHEN %s='completed' THEN now() ELSE completed_at END,
                    findings=COALESCE(%s,findings),
                    actions_taken=COALESCE(%s,actions_taken),
                    evidence_object_key=COALESCE(%s,evidence_object_key),
                    evidence_sha256=COALESCE(%s,evidence_sha256)
                WHERE division_id=%s AND id=%s
                RETURNING id,service_number,status,completed_at
                """,
                (
                    request.status,
                    request.status,
                    request.findings,
                    request.actions_taken,
                    request.evidence_object_key,
                    request.evidence_sha256,
                    division_id,
                    str(service_order_id),
                ),
            ).fetchone()
            response = {
                "id": str(row["id"]),
                "service_number": row["service_number"],
                "status": row["status"],
                "completed_at": row["completed_at"].isoformat() if row["completed_at"] else None,
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "equipment.service.status_changed",
                "alkes.equipment_service_orders",
                str(row["id"]),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=409, detail="Equipment service status change rejected"
        ) from exc


# =====================================================================
# CADAS READ ENDPOINTS & OPERATIONAL REPORTING
# =====================================================================


@router.get("/students")
def list_cadas_students(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    limit: int = 100,
    offset: int = 0,
    include_inactive: bool = False,
):
    _context(division, claims, "cadas")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    dsn, role, _ = _division_connection(division)
    active_filter = "" if include_inactive else " AND is_active"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                f"SELECT id,student_code,full_name,guardian_name,guardian_phone,email,school_name,grade_level,is_active "
                f"FROM cadas.students WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)"
                f"{active_filter} ORDER BY student_code LIMIT %s OFFSET %s",
                (division, limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Student catalog query failed") from exc
    return {
        "division": division,
        "resource": "students",
        "items": [{**r, "id": str(r["id"])} for r in rows],
        "limit": limit,
        "offset": offset,
    }


@router.get("/tutors")
def list_cadas_tutors(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    limit: int = 100,
    offset: int = 0,
    include_inactive: bool = False,
):
    _context(division, claims, "cadas")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    dsn, role, _ = _division_connection(division)
    active_filter = "" if include_inactive else " AND is_active"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                f"SELECT id,tutor_code,full_name,email,phone,expertise,compensation_basis,is_active "
                f"FROM cadas.tutors WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)"
                f"{active_filter} ORDER BY tutor_code LIMIT %s OFFSET %s",
                (division, limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Tutor catalog query failed") from exc
    return {
        "division": division,
        "resource": "tutors",
        "items": [{**r, "id": str(r["id"])} for r in rows],
        "limit": limit,
        "offset": offset,
    }


@router.get("/services")
def list_cadas_services(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    limit: int = 100,
    offset: int = 0,
    include_inactive: bool = False,
):
    _context(division, claims, "cadas")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    dsn, role, _ = _division_connection(division)
    active_filter = "" if include_inactive else " AND is_active"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                f"SELECT id,service_code,name,description,subject_name,grade_level,default_price,billing_unit,is_active "
                f"FROM cadas.services WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)"
                f"{active_filter} ORDER BY service_code LIMIT %s OFFSET %s",
                (division, limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Service catalog query failed") from exc
    return {
        "division": division,
        "resource": "services",
        "items": [{**r, "id": str(r["id"])} for r in rows],
        "limit": limit,
        "offset": offset,
    }


@router.get("/class-groups")
def list_cadas_class_groups(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    limit: int = 100,
    offset: int = 0,
    include_inactive: bool = False,
):
    _context(division, claims, "cadas")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    dsn, role, _ = _division_connection(division)
    active_filter = "" if include_inactive else " AND is_active"
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                f"SELECT id,group_code,name,service_id,tutor_id,delivery_mode,capacity,is_active "
                f"FROM cadas.class_groups WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)"
                f"{active_filter} ORDER BY group_code LIMIT %s OFFSET %s",
                (division, limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Class group catalog query failed") from exc
    return {
        "division": division,
        "resource": "class_groups",
        "items": [{**r, "id": str(r["id"])} for r in rows],
        "limit": limit,
        "offset": offset,
    }


@router.get("/reports/enrollment-by-service")
def report_cadas_enrollment_by_service(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
):
    _context(division, claims, "cadas")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                """
                SELECT s.service_code,s.name AS service_name,
                       COUNT(e.id) AS enrollment_count,
                       COUNT(e.id) FILTER (WHERE e.status='active') AS active_enrollments
                FROM cadas.services s
                LEFT JOIN cadas.student_enrollments e
                  ON e.division_id=s.division_id AND e.service_id=s.id
                WHERE s.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                GROUP BY s.id,s.service_code,s.name
                ORDER BY enrollment_count DESC
                """,
                (division,),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Enrollment report query failed") from exc
    return {
        "division": division,
        "report": "enrollment-by-service",
        "items": [
            {
                **r,
                "enrollment_count": int(r["enrollment_count"]),
                "active_enrollments": int(r["active_enrollments"]),
            }
            for r in rows
        ],
    }


@router.get("/reports/attendance-by-session")
def report_cadas_attendance_by_session(
    division: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    session_id: UUID | None = None,
):
    _context(division, claims, "cadas")
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            if session_id:
                rows = conn.execute(
                    """
                    SELECT cs.session_code,sa.student_id,sa.attendance_status,sa.recorded_at
                    FROM cadas.session_attendance sa
                    JOIN cadas.class_sessions cs ON cs.division_id=sa.division_id AND cs.id=sa.session_id
                    WHERE sa.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                      AND sa.session_id=%s
                    ORDER BY cs.session_code,sa.student_id
                    """,
                    (division, str(session_id)),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT cs.session_code,sa.attendance_status,COUNT(*) AS count
                    FROM cadas.session_attendance sa
                    JOIN cadas.class_sessions cs ON cs.division_id=sa.division_id AND cs.id=sa.session_id
                    WHERE sa.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                    GROUP BY cs.session_code,sa.attendance_status
                    ORDER BY cs.session_code,sa.attendance_status
                    """,
                    (division,),
                ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Attendance report query failed") from exc
    return {
        "division": division,
        "report": "attendance-by-session",
        "session_id": str(session_id) if session_id else None,
        "items": rows,
    }


# =====================================================================
# OWNER READ-ONLY CROSS-DIVISION INSPECTION
# =====================================================================

OWNER_INSPECT_ALLOWLIST: dict[str, tuple[str, tuple[str, ...]]] = {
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
        "inventory_batches": (
            "alkes.inventory_batches",
            ("id", "product_id", "warehouse_id", "batch_number", "quality_state", "expiry_date"),
        ),
        "sales_orders": (
            "alkes.sales_orders",
            ("id", "order_number", "customer_name", "order_date", "status"),
        ),
        "equipment_assets": (
            "alkes.equipment_assets",
            ("id", "asset_tag", "customer_name", "customer_site", "lifecycle_state"),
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
                "school_name",
                "grade_level",
                "is_active",
            ),
        ),
        "tutors": (
            "cadas.tutors",
            ("id", "tutor_code", "full_name", "expertise", "compensation_basis", "is_active"),
        ),
        "services": (
            "cadas.services",
            (
                "id",
                "service_code",
                "name",
                "subject_name",
                "grade_level",
                "default_price",
                "billing_unit",
                "is_active",
            ),
        ),
        "class_groups": (
            "cadas.class_groups",
            ("id", "group_code", "name", "delivery_mode", "capacity", "is_active"),
        ),
        "enrollments": (
            "cadas.student_enrollments",
            ("id", "enrollment_code", "student_id", "service_id", "status"),
        ),
    },
}


class OwnerInspectRequest(StrictModel):
    division: str = Field(pattern=r"^(supplier_alkes|cadas)$")
    resource: str = Field(min_length=1, max_length=64)
    limit: int = Field(default=100, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


@router.get("/owner/inspect/catalog/{resource}")
def owner_inspect_catalog(
    division: str,
    resource: str,
    claims: dict[str, Any] = OWNER_SENSITIVE_CLAIMS,
    limit: int = 100,
    offset: int = 0,
):
    # Owner inspection: requires owner-scoped JWT and separate owner read-only DSN.
    # Non-owner users (Alkes, CADAS) are rejected. Owner uses DATABASE_URL_OWNER_READONLY
    # with SET ROLE lumivara_owner_readonly (SELECT-only, RLS enforced).
    if claims.get("role") != "owner":
        raise HTTPException(
            status_code=403, detail="Owner role required for cross-division inspection"
        )
    if division not in OWNER_INSPECT_ALLOWLIST:
        raise HTTPException(status_code=404, detail="Unknown division")
    definition = OWNER_INSPECT_ALLOWLIST[division].get(resource)
    if definition is None:
        raise HTTPException(status_code=404, detail="Unknown catalog resource")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    env_name, _ = OWNER_CONFIG
    dsn = os.environ.get(env_name)
    if not dsn:
        raise HTTPException(status_code=503, detail="Owner database connection is not configured")
    table, columns = definition
    selected = ", ".join(columns)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute("SET ROLE lumivara_owner_readonly")
            rows = conn.execute(
                f"SELECT {selected} FROM {table} LIMIT %s OFFSET %s",
                (limit, offset),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Owner inspection query failed") from exc
    return {
        "division": division,
        "resource": resource,
        "inspected_by": claims.get("sub"),
        "role": "lumivara_owner_readonly",
        "items": [{**r, "id": str(r["id"])} if "id" in r else r for r in rows],
        "limit": limit,
        "offset": offset,
    }


# Read-only operational workflow catalogs. Every identifier is a server-side
# allowlist entry; request values are only bound parameters.
WORKFLOW_READS: dict[str, dict[str, tuple[str, tuple[str, ...], str, bool]]] = {
    "supplier_alkes": {
        "purchase-orders": (
            "alkes.purchase_orders",
            (
                "id",
                "po_number",
                "supplier_id",
                "order_date",
                "expected_delivery_date",
                "status",
                "currency_code",
                "submitted_at",
                "created_at",
                "updated_at",
            ),
            "created_at",
            True,
        ),
        "purchase-order-lines": (
            "alkes.purchase_order_lines",
            (
                "id",
                "purchase_order_id",
                "line_no",
                "product_id",
                "uom_id",
                "ordered_qty",
                "unit_price",
                "notes",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "grn-staging": (
            "alkes.grn_staging",
            (
                "id",
                "grn_number",
                "purchase_order_id",
                "status",
                "received_at",
                "received_by_subject",
                "discrepancy_notes",
                "submitted_at",
                "created_at",
                "updated_at",
            ),
            "created_at",
            True,
        ),
        "grn-lines": (
            "alkes.grn_staging_lines",
            (
                "id",
                "grn_staging_id",
                "purchase_order_id",
                "purchase_order_line_id",
                "received_qty",
                "supplier_batch_no",
                "expiry_date",
                "serial_numbers",
                "inspection_status",
                "discrepancy_reason",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "inventory-batches": (
            "alkes.inventory_batches",
            (
                "id",
                "product_id",
                "warehouse_id",
                "batch_number",
                "manufacture_date",
                "expiry_date",
                "quality_state",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "serial-units": (
            "alkes.serial_units",
            (
                "id",
                "product_id",
                "batch_id",
                "serial_number",
                "lifecycle_state",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "qc-inspections": (
            "alkes.qc_inspections",
            (
                "id",
                "grn_line_id",
                "batch_id",
                "serial_unit_id",
                "inspection_number",
                "result",
                "inspected_by_subject",
                "inspected_at",
                "evidence_object_key",
                "evidence_sha256",
                "notes",
            ),
            "inspected_at",
            True,
        ),
        "quarantine-events": (
            "alkes.quarantine_events",
            (
                "id",
                "batch_id",
                "serial_unit_id",
                "reason_code",
                "reason_detail",
                "prior_state",
                "disposition",
                "opened_by_subject",
                "opened_at",
                "released_by_subject",
                "released_at",
                "release_notes",
            ),
            "opened_at",
            True,
        ),
        "inventory-ledger": (
            "alkes.inventory_ledger",
            (
                "id",
                "movement_number",
                "product_id",
                "warehouse_id",
                "batch_id",
                "serial_unit_id",
                "movement_type",
                "quantity_delta",
                "source_type",
                "source_id",
                "qc_inspection_id",
                "occurred_at",
                "recorded_by_subject",
                "correlation_id",
            ),
            "occurred_at",
            True,
        ),
        "inventory-balances": (
            "alkes.inventory_balances",
            (
                "product_id",
                "warehouse_id",
                "batch_id",
                "serial_unit_id",
                "on_hand_quantity",
            ),
            "product_id",
            False,
        ),
        "fefo-stock": (
            "alkes.fefo_available_stock",
            (
                "product_id",
                "warehouse_id",
                "batch_id",
                "on_hand_quantity",
                "batch_number",
                "expiry_date",
                "fefo_rank",
            ),
            "fefo_rank",
            False,
        ),
        "recalls": (
            "alkes.recall_cases",
            (
                "id",
                "recall_number",
                "source_type",
                "source_reference",
                "reason",
                "status",
                "opened_by_subject",
                "opened_at",
                "closed_by_subject",
                "closed_at",
                "closure_notes",
            ),
            "opened_at",
            True,
        ),
        "recall-targets": (
            "alkes.recall_targets",
            (
                "id",
                "recall_case_id",
                "batch_id",
                "serial_unit_id",
                "customer_name",
                "customer_reference",
                "affected_quantity",
                "containment_state",
                "notes",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "sales-orders": (
            "alkes.sales_orders",
            (
                "id",
                "order_number",
                "customer_name",
                "customer_reference",
                "order_date",
                "required_date",
                "status",
                "currency_code",
                "notes",
                "created_by_subject",
                "created_at",
                "updated_at",
                "customer_id",
            ),
            "created_at",
            True,
        ),
        "sales-order-lines": (
            "alkes.sales_order_lines",
            (
                "id",
                "sales_order_id",
                "line_no",
                "product_id",
                "ordered_qty",
                "unit_price",
                "notes",
            ),
            "sales_order_id",
            True,
        ),
        "picklists": (
            "alkes.distribution_picklists",
            (
                "id",
                "picklist_number",
                "sales_order_id",
                "status",
                "created_by_subject",
                "created_at",
                "picked_at",
            ),
            "created_at",
            True,
        ),
        "picklist-lines": (
            "alkes.distribution_picklist_lines",
            (
                "id",
                "picklist_id",
                "sales_order_line_id",
                "warehouse_id",
                "batch_id",
                "serial_unit_id",
                "allocated_qty",
                "picked_qty",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "delivery-runs": (
            "alkes.delivery_runs",
            (
                "id",
                "run_number",
                "status",
                "carrier_name",
                "driver_name",
                "vehicle_reference",
                "departed_at",
                "completed_at",
                "proof_object_key",
                "proof_sha256",
                "created_by_subject",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "delivery-run-orders": (
            "alkes.delivery_run_orders",
            (
                "delivery_run_id",
                "sales_order_id",
                "delivery_status",
                "delivered_at",
                "recipient_name",
                "proof_object_key",
                "proof_sha256",
                "notes",
            ),
            "delivered_at",
            False,
        ),
        "equipment-assets": (
            "alkes.equipment_assets",
            (
                "id",
                "product_id",
                "serial_unit_id",
                "customer_name",
                "customer_site",
                "asset_tag",
                "installation_date",
                "commissioning_date",
                "warranty_start",
                "warranty_end",
                "lifecycle_state",
                "created_at",
                "updated_at",
            ),
            "created_at",
            True,
        ),
        "equipment-events": (
            "alkes.equipment_lifecycle_events",
            (
                "id",
                "asset_id",
                "event_type",
                "event_at",
                "location_text",
                "performed_by",
                "reference_number",
                "evidence_object_key",
                "evidence_sha256",
                "notes",
            ),
            "event_at",
            True,
        ),
        "equipment-service-orders": (
            "alkes.equipment_service_orders",
            (
                "id",
                "asset_id",
                "service_number",
                "service_type",
                "status",
                "scheduled_at",
                "completed_at",
                "assigned_to",
                "findings",
                "actions_taken",
                "evidence_object_key",
                "evidence_sha256",
                "created_at",
            ),
            "created_at",
            True,
        ),
        "sales-document-intake": (
            "alkes.sales_document_intake",
            (
                "id",
                "customer_name",
                "document_type",
                "source_object_key",
                "source_sha256",
                "extracted_payload",
                "review_state",
                "reviewed_by_subject",
                "reviewed_at",
                "review_notes",
                "created_at",
                "updated_at",
            ),
            "created_at",
            True,
        ),
        "customers": (
            "alkes.customers",
            (
                "id",
                "customer_code",
                "legal_name",
                "customer_type",
                "tax_identifier",
                "email",
                "phone",
                "contact_name",
                "billing_address",
                "shipping_address",
                "external_reference",
                "is_active",
                "created_at",
                "updated_at",
            ),
            "created_at",
            True,
        ),
        "customer-qualification": (
            "alkes.customer_qualification_evidence",
            (
                "id",
                "customer_id",
                "customer_name",
                "evidence_type",
                "reference_number",
                "object_key",
                "issue_date",
                "expiry_date",
                "review_status",
                "reviewed_by_subject",
                "reviewed_at",
                "review_notes",
                "created_at",
                "updated_at",
            ),
            "created_at",
            True,
        ),
    },
    "cadas": {
        "enrollments": (
            "cadas.student_enrollments",
            (
                "id",
                "enrollment_code",
                "student_id",
                "service_id",
                "class_group_id",
                "start_date",
                "end_date",
                "status",
                "agreed_price",
                "notes",
                "created_at",
                "updated_at",
            ),
            "created_at",
            True,
        ),
        "class-sessions": (
            "cadas.class_sessions",
            (
                "id",
                "session_code",
                "class_group_id",
                "scheduled_start",
                "scheduled_end",
                "delivery_mode",
                "topic",
                "meeting_url",
                "tutor_notes",
                "status",
                "created_at",
            ),
            "scheduled_start",
            True,
        ),
        "attendance": (
            "cadas.session_attendance",
            (
                "id",
                "session_id",
                "student_id",
                "attendance_status",
                "recorded_at",
                "notes",
            ),
            "recorded_at",
            True,
        ),
    },
}


@router.get("/workflows/{resource}")
def list_workflow_records(
    division: str,
    resource: str,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    limit: int = 100,
    offset: int = 0,
    status: str | None = None,
):
    if division not in WORKFLOW_READS:
        raise HTTPException(status_code=404, detail="Unknown division")
    _, dsn, role = _context(division, claims, division)
    definition = WORKFLOW_READS[division].get(resource)
    if definition is None:
        raise HTTPException(status_code=404, detail="Unknown workflow resource")
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    table, columns, order_by, _ = definition
    if status is not None and "status" not in columns:
        raise HTTPException(
            status_code=422, detail="Status filtering is not supported for this resource"
        )
    selected = ", ".join(columns)
    status_filter = " AND status=%s" if status is not None else ""
    params: tuple[Any, ...] = (
        (division, status, limit, offset) if status is not None else (division, limit, offset)
    )
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            rows = conn.execute(
                f"SELECT {selected} FROM {table} "
                f"WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)"
                f"{status_filter} ORDER BY {order_by} DESC LIMIT %s OFFSET %s",
                params,
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Workflow catalog query failed") from exc
    return {
        "division": division,
        "resource": resource,
        "items": [{**row, "id": str(row["id"])} if "id" in row else row for row in rows],
        "limit": limit,
        "offset": offset,
        "count": len(rows),
    }


@router.get("/workflows/{resource}/{record_id}")
def get_workflow_record(
    division: str,
    resource: str,
    record_id: UUID,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
):
    if division not in WORKFLOW_READS:
        raise HTTPException(status_code=404, detail="Unknown division")
    _, dsn, role = _context(division, claims, division)
    definition = WORKFLOW_READS[division].get(resource)
    if definition is None:
        raise HTTPException(status_code=404, detail="Unknown workflow resource")
    table, columns, _, has_id = definition
    if not has_id:
        raise HTTPException(status_code=404, detail="Resource does not expose record identifiers")
    selected = ", ".join(columns)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            row = conn.execute(
                f"SELECT {selected} FROM {table} "
                "WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s) AND id=%s",
                (division, str(record_id)),
            ).fetchone()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Workflow record query failed") from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Workflow record not found")
    return {"division": division, "resource": resource, "item": {**row, "id": str(row["id"])}}


# ---------------------------------------------------------------------------
# Native accounting reports (read-only). All aggregates are computed server-side
# from finance.journal_lines/journal_entries and scoped to the caller's division
# and legal entity via PostgreSQL RLS. No live posting is performed here.
# ---------------------------------------------------------------------------


class AccountingPeriod(StrictModel):
    period_id: UUID | None = None


def _period_end_date(conn: psycopg.Connection, division: str, period_id: UUID | None) -> date:
    if period_id is not None:
        row = conn.execute(
            """
            SELECT fp.end_date
            FROM finance.fiscal_periods fp
            WHERE fp.division_id=(SELECT id FROM core.divisions WHERE code=%s)
              AND fp.id=%s
            """,
            (division, str(period_id)),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Fiscal period not found")
        return row["end_date"]
    row = conn.execute(
        """
        SELECT COALESCE(max(je.entry_date), CURRENT_DATE) AS end_date
        FROM finance.journal_entries je
        WHERE je.division_id=(SELECT id FROM core.divisions WHERE code=%s)
          AND je.status IN ('posted','reversed')
        """,
        (division,),
    ).fetchone()
    return row["end_date"]


def _period_start_date(conn: psycopg.Connection, division: str, period_id: UUID | None) -> date:
    if period_id is not None:
        row = conn.execute(
            """
            SELECT fp.start_date
            FROM finance.fiscal_periods fp
            WHERE fp.division_id=(SELECT id FROM core.divisions WHERE code=%s)
              AND fp.id=%s
            """,
            (division, str(period_id)),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Fiscal period not found")
        return row["start_date"]
    row = conn.execute(
        """
        SELECT COALESCE(min(je.entry_date), CURRENT_DATE) AS start_date
        FROM finance.journal_entries je
        WHERE je.division_id=(SELECT id FROM core.divisions WHERE code=%s)
          AND je.status IN ('posted','reversed')
        """,
        (division,),
    ).fetchone()
    return row["start_date"]


@router.get("/accounting/trial-balance")
def accounting_trial_balance(
    division: str,
    period_id: UUID | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    current_user(division, claims)
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            end_date = _period_end_date(conn, division, period_id)
            rows = conn.execute(
                """
                SELECT a.code, a.name, a.type, a.normal_side,
                       COALESCE(sum(jl.debit) FILTER (WHERE je.id IS NOT NULL), 0) AS total_debit,
                       COALESCE(sum(jl.credit) FILTER (WHERE je.id IS NOT NULL), 0) AS total_credit
                FROM finance.accounts a
                LEFT JOIN finance.journal_lines jl
                  ON jl.division_id=a.division_id
                 AND jl.account_id=a.id
                LEFT JOIN finance.journal_entries je
                  ON je.id=jl.journal_entry_id
                 AND je.division_id=jl.division_id
                 AND (je.status IN ('posted','reversed'))
                 AND (je.entry_date<=%s)
                WHERE a.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND a.is_active
                GROUP BY a.id, a.code, a.name, a.type, a.normal_side
                ORDER BY a.code
                """,
                (end_date, division),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Trial balance query failed") from exc
    total_debit = Decimal("0")
    total_credit = Decimal("0")
    items = []
    for row in rows:
        debit = row["total_debit"] or Decimal("0")
        credit = row["total_credit"] or Decimal("0")
        total_debit += debit
        total_credit += credit
        items.append(
            {
                "account_code": row["code"],
                "account_name": row["name"],
                "account_type": row["type"],
                "normal_side": row["normal_side"],
                "debit": str(debit),
                "credit": str(credit),
                "balance": str(debit - credit if row["normal_side"] == "debit" else credit - debit),
            }
        )
    return {
        "division": division,
        "as_of": end_date.isoformat(),
        "total_debit": str(total_debit),
        "total_credit": str(total_credit),
        "balanced": total_debit == total_credit,
        "items": items,
    }


@router.get("/accounting/balance-sheet")
def accounting_balance_sheet(
    division: str,
    period_id: UUID | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    current_user(division, claims)
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            end_date = _period_end_date(conn, division, period_id)
            rows = conn.execute(
                """
                SELECT a.type,
                       COALESCE(
                         sum(
                           CASE WHEN a.normal_side='debit' THEN jl.debit - jl.credit
                                ELSE jl.credit - jl.debit END
                         ) FILTER (WHERE je.id IS NOT NULL), 0
                       ) AS balance
                FROM finance.accounts a
                LEFT JOIN finance.journal_lines jl
                  ON jl.division_id=a.division_id AND jl.account_id=a.id
                LEFT JOIN finance.journal_entries je
                  ON je.id=jl.journal_entry_id
                 AND je.division_id=jl.division_id
                 AND je.status IN ('posted','reversed')
                 AND je.entry_date<=%s
                WHERE a.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND a.is_active
                  AND a.type IN ('asset','liability','equity')
                GROUP BY a.type
                ORDER BY a.type
                """,
                (end_date, division),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Balance sheet query failed") from exc
    assets = liabilities = equity = Decimal("0")
    by_type = {}
    for row in rows:
        bal = row["balance"] or Decimal("0")
        by_type[row["type"]] = str(bal)
        if row["type"] == "asset":
            assets += bal
        elif row["type"] == "liability":
            liabilities += bal
        elif row["type"] == "equity":
            equity += bal
    return {
        "division": division,
        "as_of": end_date.isoformat(),
        "assets": str(assets),
        "liabilities": str(liabilities),
        "equity": str(equity),
        "balanced": assets == liabilities + equity,
        "by_type": by_type,
    }


@router.get("/accounting/profit-loss")
def accounting_profit_loss(
    division: str,
    period_id: UUID | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    current_user(division, claims)
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            start_date = _period_start_date(conn, division, period_id)
            end_date = _period_end_date(conn, division, period_id)
            rows = conn.execute(
                """
                SELECT a.type,
                       COALESCE(
                         sum(
                           CASE WHEN a.normal_side='credit' THEN jl.credit - jl.debit
                                ELSE jl.debit - jl.credit END
                         ) FILTER (WHERE je.id IS NOT NULL), 0
                       ) AS amount
                FROM finance.accounts a
                LEFT JOIN finance.journal_lines jl
                  ON jl.division_id=a.division_id AND jl.account_id=a.id
                LEFT JOIN finance.journal_entries je
                  ON je.id=jl.journal_entry_id
                 AND je.division_id=jl.division_id
                 AND je.status IN ('posted','reversed')
                 AND je.entry_date>=%s
                 AND je.entry_date<=%s
                WHERE a.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND a.is_active
                  AND a.type IN ('revenue','expense')
                GROUP BY a.type
                ORDER BY a.type
                """,
                (start_date, end_date, division),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Profit and loss query failed") from exc
    revenue = expense = Decimal("0")
    by_type = {}
    for row in rows:
        amt = row["amount"] or Decimal("0")
        by_type[row["type"]] = str(amt)
        if row["type"] == "revenue":
            revenue += amt
        elif row["type"] == "expense":
            expense += amt
    return {
        "division": division,
        "as_of": end_date.isoformat(),
        "revenue": str(revenue),
        "expense": str(expense),
        "net_income": str(revenue - expense),
        "by_type": by_type,
    }


@router.get("/accounting/cash-flow")
def accounting_cash_flow(
    division: str,
    period_id: UUID | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    current_user(division, claims)
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            end_date = _period_end_date(conn, division, period_id)
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Cash-flow configuration query failed") from exc
    return {
        "division": division,
        "status": "NOT_CONFIGURED",
        "as_of": end_date.isoformat(),
        "net_change": None,
        "items": [],
        "reason": "Cash and bank accounts require explicit, owner-verified chart-of-accounts classification. A cash-flow report is withheld until that classification is implemented and configured.",
    }


@router.get("/accounting/ledger")
def accounting_ledger(
    division: str,
    account_id: UUID | None = None,
    period_id: UUID | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    current_user(division, claims)
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            end_date = _period_end_date(conn, division, period_id)
            params: list[Any] = [end_date, division]
            account_filter = ""
            if account_id is not None:
                account_filter = " AND jl.account_id=%s"
                params.append(str(account_id))
            rows = conn.execute(
                f"""
                SELECT je.entry_date, je.journal_number, je.description,
                       jl.account_id, a.code AS account_code, a.name AS account_name,
                       jl.debit, jl.credit, je.created_by_subject,
                       SUM(
                           CASE WHEN a.normal_side='debit' THEN jl.debit - jl.credit
                                ELSE jl.credit - jl.debit END
                         ) OVER (
                         PARTITION BY jl.account_id
                         ORDER BY je.entry_date, je.created_at, je.id, jl.id
                         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                       ) AS running_balance
                FROM finance.journal_lines jl
                JOIN finance.journal_entries je
                  ON je.id=jl.journal_entry_id
                 AND je.division_id=jl.division_id
                 AND je.status IN ('posted','reversed')
                 AND je.entry_date<=%s
                JOIN finance.accounts a
                  ON a.id=jl.account_id
                 AND a.division_id=jl.division_id
                WHERE jl.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  {account_filter}
                ORDER BY je.entry_date, je.created_at
                """,
                tuple(params),
            ).fetchall()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="General ledger query failed") from exc
    items = []
    for row in rows:
        debit = row["debit"] or Decimal("0")
        credit = row["credit"] or Decimal("0")
        items.append(
            {
                "entry_date": row["entry_date"].isoformat() if row["entry_date"] else None,
                "journal_number": row["journal_number"],
                "description": row["description"],
                "account_id": str(row["account_id"]),
                "account_code": row["account_code"],
                "account_name": row["account_name"],
                "debit": str(debit),
                "credit": str(credit),
                "running_balance": str(row["running_balance"] or Decimal("0")),
                "created_by_subject": row["created_by_subject"],
            }
        )
    return {
        "division": division,
        "as_of": end_date.isoformat(),
        "items": items,
    }


# ---------------------------------------------------------------------------
# Indonesia tax calculation (read-only). Rate is read from tax.tax_categories
# (owner-provided, never invented). Computes tax_amount = dpp * rate.
# ---------------------------------------------------------------------------


class TaxCalculateResponse(StrictModel):
    tax_category_code: str
    rule_code: str
    version_no: int
    effective_from: str
    effective_thru: str | None
    rate: str
    dpp: str
    tax_amount: str


@router.get("/tax/calculate", response_model=TaxCalculateResponse)
def tax_calculate(
    division: str,
    tax_category_code: str,
    rule_code: str,
    dpp: Decimal = 0,
    as_of: date | None = None,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    """Calculate only from one approved, effective-dated, source-backed rule version."""
    current_user(division, claims)
    if dpp < 0:
        raise HTTPException(status_code=422, detail="dpp must be non-negative")
    applicable_date = as_of or datetime.now(ZoneInfo("Asia/Jakarta")).date()
    dsn, role, _ = _division_connection(division)
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            row = conn.execute(
                """
                SELECT tc.code, tr.rule_code, tr.version_no, tr.effective_from,
                       tr.effective_thru, tr.rate
                FROM tax.tax_rule_versions tr
                JOIN tax.tax_categories tc
                  ON tc.division_id=tr.division_id
                 AND tc.legal_entity_id=tr.legal_entity_id
                 AND tc.id=tr.tax_category_id
                WHERE tr.division_id=(SELECT id FROM core.divisions WHERE code=%s)
                  AND tc.code=%s
                  AND tr.rule_code=%s
                  AND tr.status='approved'
                  AND tc.is_active
                  AND tr.effective_from <= %s
                  AND (tr.effective_thru IS NULL OR tr.effective_thru >= %s)
                ORDER BY tr.version_no DESC
                LIMIT 1
                """,
                (division, tax_category_code, rule_code, applicable_date, applicable_date),
            ).fetchone()
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Approved tax rule lookup failed") from exc
    if row is None:
        raise HTTPException(
            status_code=422,
            detail="No approved source-backed tax rule version applies to the requested date",
        )
    if row["rate"] is None:
        raise HTTPException(
            status_code=422,
            detail="The approved rule has no deterministic rate; calculation is unavailable",
        )
    rate = row["rate"]
    tax_amount = (dpp * rate) / Decimal("100")
    return {
        "tax_category_code": row["code"],
        "rule_code": row["rule_code"],
        "version_no": row["version_no"],
        "effective_from": row["effective_from"].isoformat(),
        "effective_thru": row["effective_thru"].isoformat() if row["effective_thru"] else None,
        "rate": str(rate),
        "dpp": str(dpp),
        "tax_amount": str(tax_amount),
    }


# ---------------------------------------------------------------------------
# Knowledge ingestion (write). Creates a document, its first version, and
# full-text search chunks. Read-only retrieval remains via /knowledge/search.
# AI is read-only: ingestion is an administrative, human-authorized operation.
# ---------------------------------------------------------------------------


class KnowledgeIngestRequest(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    source: str = Field(
        min_length=1,
        max_length=64,
        pattern="^(SOP|kontrak|regulasi|dokumen_perusahaan|dokumen_operasional)$",
    )
    content: str = Field(min_length=1)
    chunk_no: int = Field(default=1, ge=1)


class KnowledgeIngestResponse(StrictModel):
    document_id: str
    version_no: int
    chunk_no: int
    status: str


@router.post("/knowledge/ingest", response_model=KnowledgeIngestResponse)
def knowledge_ingest(
    division: str,
    request: KnowledgeIngestRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    claims: dict[str, Any] = VERIFIED_CLAIMS,
) -> dict[str, Any]:
    user, dsn, role = _write_context(division, claims, division)
    content_hash = hashlib.sha256(request.content.encode("utf-8")).hexdigest()
    request_body = {
        "title": request.title,
        "source": request.source,
        "content": request.content,
        "chunk_no": request.chunk_no,
    }
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            cached = _idempotency(conn, division, idempotency_key, "knowledge_ingest", request_body)
            if isinstance(cached, dict):
                return cached
            row = conn.execute(
                """
                INSERT INTO knowledge.documents(division_id, legal_entity_id, title, source,
                    content_hash, created_by_subject)
                SELECT d.id, le.id, %s, %s, %s, %s
                FROM core.divisions d
                JOIN core.legal_entities le ON le.division_id=d.id
                WHERE d.code=%s AND le.is_active
                RETURNING id, division_id
                """,
                (
                    request.title,
                    request.source,
                    content_hash,
                    user["subject"],
                    division,
                ),
            ).fetchone()
            if row is None:
                raise HTTPException(
                    status_code=404,
                    detail="No active legal entity mapped to this division",
                )
            document_id = row["id"]
            conn.execute(
                """
                INSERT INTO knowledge.document_versions(division_id, document_id, version_no,
                    content_text, content_hash, created_at)
                VALUES (%s, %s, 1, %s, %s, now())
                """,
                (row["division_id"], document_id, request.content, content_hash),
            )
            conn.execute(
                """
                INSERT INTO knowledge.document_chunks(division_id, document_id, version_no,
                    chunk_no, content)
                VALUES (%s, %s, 1, %s, %s)
                """,
                (row["division_id"], document_id, request.chunk_no, request.content),
            )
            response = {
                "document_id": str(document_id),
                "version_no": 1,
                "chunk_no": request.chunk_no,
                "status": "draft",
            }
            # Store the request digest, not the content hash: a replay of the same
            # request must return the cached response instead of a 409.
            _save_idempotency(conn, division, idempotency_key, "knowledge_ingest", cached, response)
            return response
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge ingestion failed") from exc


class KnowledgePublishRequest(StrictModel):
    status: str = Field(pattern="^(active|superseded|retired|draft)$")


@router.patch("/knowledge/{document_id}/status")
def knowledge_publish(
    division: str,
    document_id: UUID,
    request: KnowledgePublishRequest,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_lumivara_mfa: str | None = Header(default=None, alias="X-Lumivara-MFA"),
) -> dict[str, Any]:
    user = current_user(division, claims)
    if user["role"] not in {"owner", "division_admin"}:
        raise HTTPException(status_code=403, detail="Owner or division administrator required")
    dsn, role, _ = _division_connection(division)
    operation = "knowledge:status:update"
    body = {"document_id": str(document_id), "status": request.status}
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
            conn.execute(f"SET ROLE {role}")
            digest = _idempotency(conn, division, idempotency_key, operation, body)
            if isinstance(digest, dict):
                return digest
            row = conn.execute(
                """
                SELECT id,title,status,current_version_no
                FROM knowledge.documents
                WHERE id=%s AND division_id=(SELECT id FROM core.divisions WHERE code=%s)
                FOR UPDATE
                """,
                (document_id, division),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Knowledge document not found")
            allowed = {
                "draft": {"active", "retired"},
                "active": {"superseded", "retired"},
                "superseded": {"retired"},
                "retired": set(),
            }
            if request.status != row["status"] and request.status not in allowed[row["status"]]:
                raise HTTPException(
                    status_code=409,
                    detail=f"Invalid knowledge lifecycle transition: {row['status']} -> {request.status}",
                )
            if request.status == "active":
                chunks = conn.execute(
                    """SELECT count(*) FROM knowledge.document_chunks
                       WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
                         AND document_id=%s AND version_no=%s""",
                    (division, document_id, row["current_version_no"]),
                ).fetchone()[0]
                if chunks < 1:
                    raise HTTPException(
                        status_code=409, detail="Cannot publish a document without indexed chunks"
                    )
            updated = conn.execute(
                """
                UPDATE knowledge.documents SET status=%s,updated_at=now()
                WHERE id=%s AND division_id=(SELECT id FROM core.divisions WHERE code=%s)
                RETURNING id,title,status,current_version_no
                """,
                (request.status, document_id, division),
            ).fetchone()
            response = {
                "division": division,
                "document": {**updated, "id": str(updated["id"])},
                "updated_by": user["subject"],
            }
            _audit(
                conn,
                division,
                user["user_id"],
                "knowledge.status.updated",
                "knowledge.documents",
                str(document_id),
                idempotency_key,
            )
            _save_idempotency(conn, division, idempotency_key, operation, digest, response)
            return response
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge publication failed") from exc
