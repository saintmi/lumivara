from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

from api.main import _division_connection, current_user, verified_claims

router = APIRouter(prefix="/v1/{division}", tags=["operational-workflows"])
VERIFIED_CLAIMS = Depends(verified_claims)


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


def _context(division: str, claims: dict[str, Any], required_division: str):
    if division != required_division:
        raise HTTPException(status_code=404, detail="Unknown operational resource")
    user = current_user(division, claims)
    if user["role"] not in {"division_admin", "operator"}:
        raise HTTPException(status_code=403, detail="Operational role required")
    dsn, role, _ = _division_connection(division)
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


@router.post("/purchase-orders", status_code=201)
def create_purchase_order(
    division: str,
    request: POCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _context(division, claims, "supplier_alkes")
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
    user, dsn, role = _context(division, claims, "supplier_alkes")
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


@router.post("/grn-staging", status_code=201)
def create_grn(
    division: str,
    request: GRNCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _context(division, claims, "supplier_alkes")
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
    user, dsn, role = _context(division, claims, "supplier_alkes")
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


@router.post("/inventory/batches", status_code=201)
def create_batch(
    division: str,
    request: BatchCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _context(division, claims, "supplier_alkes")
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
    user, dsn, role = _context(division, claims, "supplier_alkes")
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
    user, dsn, role = _context(division, claims, "supplier_alkes")
    operation = "inventory:qc:create"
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
    user, dsn, role = _context(division, claims, "supplier_alkes")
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
    user, dsn, role = _context(division, claims, "supplier_alkes")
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


@router.post("/enrollments", status_code=201)
def create_enrollment(
    division: str,
    request: EnrollmentCreate,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _context(division, claims, "cadas")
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
    user, dsn, role = _context(division, claims, "cadas")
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
    user, dsn, role = _context(division, claims, "cadas")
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
    user, dsn, role = _context(division, claims, "cadas")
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


@router.post("/inventory/receipts", status_code=201)
def record_qc_released_receipt(
    division: str,
    request: StockReceipt,
    claims: dict[str, Any] = VERIFIED_CLAIMS,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    user, dsn, role = _context(division, claims, "supplier_alkes")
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
