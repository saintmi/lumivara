from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import time
from decimal import Decimal, InvalidOperation
from typing import Any

import psycopg

MAX_SOURCE_BYTES = 10 * 1024 * 1024
RULES: dict[str, tuple[str, tuple[str, ...], frozenset[str]]] = {
    "customer": (
        "customer_code",
        ("customer_code", "legal_name"),
        frozenset(
            {
                "customer_code",
                "legal_name",
                "customer_type",
                "tax_identifier",
                "email",
                "phone",
                "contact_name",
                "billing_address_json",
                "shipping_address_json",
                "external_reference",
            }
        ),
    ),
    "supplier": (
        "supplier_code",
        ("supplier_code", "legal_name"),
        frozenset(
            {
                "supplier_code",
                "legal_name",
                "tax_identifier",
                "contact_name",
                "email",
                "phone",
                "address_json",
            }
        ),
    ),
    "unit_of_measure": ("code", ("code", "name"), frozenset({"code", "name", "precision"})),
    "product_category": ("code", ("code", "name"), frozenset({"code", "name", "parent_code"})),
    "product": (
        "sku",
        ("sku", "name", "base_uom_code"),
        frozenset(
            {
                "sku",
                "name",
                "description",
                "category_code",
                "base_uom_code",
                "manufacturer",
                "brand",
                "barcode",
                "requires_batch",
                "requires_serial",
            }
        ),
    ),
    "warehouse": (
        "code",
        ("code", "name"),
        frozenset({"code", "name", "location_text", "is_quarantine"}),
    ),
    "student": (
        "student_code",
        ("student_code", "full_name"),
        frozenset(
            {
                "student_code",
                "full_name",
                "guardian_name",
                "guardian_phone",
                "email",
                "school_name",
                "grade_level",
                "notes",
            }
        ),
    ),
    "tutor": (
        "tutor_code",
        ("tutor_code", "full_name"),
        frozenset({"tutor_code", "full_name", "email", "phone", "expertise", "compensation_basis"}),
    ),
    "service": (
        "service_code",
        ("service_code", "name"),
        frozenset(
            {
                "service_code",
                "name",
                "description",
                "subject_name",
                "grade_level",
                "default_price",
                "billing_unit",
            }
        ),
    ),
    "class_group": (
        "group_code",
        ("group_code", "name", "service_code"),
        frozenset(
            {
                "group_code",
                "name",
                "service_code",
                "tutor_code",
                "meeting_days",
                "start_time",
                "end_time",
                "delivery_mode",
                "capacity",
            }
        ),
    ),
}
ALKES_ENTITIES = {
    "supplier",
    "customer",
    "unit_of_measure",
    "product_category",
    "product",
    "warehouse",
}
CADAS_ENTITIES = {"student", "tutor", "service", "class_group"}


class ImportValidationError(ValueError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _division_entities(division: str) -> set[str]:
    return ALKES_ENTITIES if division == "supplier_alkes" else CADAS_ENTITIES


def stage_csv_import(
    conn: psycopg.Connection,
    division: str,
    subject: str,
    target_entity: str,
    filename: str,
    content: bytes,
) -> dict[str, Any]:
    if target_entity not in _division_entities(division):
        raise ImportValidationError("Target entity is not allowed in this division")
    if not filename or len(filename) > 255 or len(content) == 0 or len(content) > MAX_SOURCE_BYTES:
        raise ImportValidationError("Source file is empty, oversized or has an invalid filename")
    source_hash = hashlib.sha256(content).hexdigest()
    existing = conn.execute(
        """
        SELECT id,status,row_count FROM integration.master_import_batches
        WHERE division_id=(SELECT id FROM core.divisions WHERE code=%s)
          AND target_entity=%s AND source_sha256=%s
        """,
        (division, target_entity, source_hash),
    ).fetchone()
    if existing:
        return {
            "batch_id": str(existing["id"]),
            "status": existing["status"],
            "row_count": existing["row_count"],
            "idempotent_replay": True,
        }
    try:
        decoded = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(decoded, newline=""))
    except UnicodeDecodeError as exc:
        raise ImportValidationError("CSV must be UTF-8 encoded") from exc
    key_field, required, allowed = RULES[target_entity]
    headers = reader.fieldnames or []
    if not headers or len(headers) != len(set(headers)) or any(not h.strip() for h in headers):
        raise ImportValidationError("CSV header is missing, duplicated or blank")
    unknown = sorted(set(headers) - allowed)
    if unknown:
        raise ImportValidationError(f"Unknown CSV columns: {', '.join(unknown)}")
    rows = list(reader)
    if not rows:
        raise ImportValidationError("CSV contains no data rows")
    division_id = conn.execute(
        "SELECT id FROM core.divisions WHERE code=%s", (division,)
    ).fetchone()["id"]
    batch = conn.execute(
        """
        INSERT INTO integration.master_import_batches
         (division_id,target_entity,source_filename,source_sha256,source_size_bytes,row_count,created_by_subject)
        VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id
        """,
        (division_id, target_entity, filename, source_hash, len(content), len(rows), subject),
    ).fetchone()
    batch_id = batch["id"]
    first_keys: dict[str, Any] = {}
    accepted = rejected = duplicates = 0
    rejection_items: list[dict[str, Any]] = []
    for row_number, raw in enumerate(rows, start=2):
        payload = {str(k).strip(): (v or "").strip() for k, v in raw.items() if k is not None}
        natural_key = payload.get(key_field, "").strip()
        issues: list[tuple[str, str, str]] = []
        if not natural_key:
            issues.append(("MISSING_NATURAL_KEY", key_field, f"{key_field} is required"))
            natural_key = f"__missing_row_{row_number}"
        for field in required:
            if not payload.get(field):
                issues.append(("REQUIRED_FIELD", field, f"{field} is required"))
        if target_entity == "product":
            for field in ("requires_batch", "requires_serial"):
                if payload.get(field, "").lower() not in ("", "true", "false"):
                    issues.append(("INVALID_BOOLEAN", field, f"{field} must be true or false"))
            if (
                payload.get("requires_batch", "false").lower() == "true"
                and payload.get("requires_serial", "false").lower() == "true"
            ):
                issues.append(
                    (
                        "TRACKING_CONFLICT",
                        "requires_batch",
                        "Product cannot require both batch and serial tracking",
                    )
                )
        if target_entity == "warehouse" and payload.get("is_quarantine", "").lower() not in (
            "",
            "true",
            "false",
        ):
            issues.append(
                ("INVALID_BOOLEAN", "is_quarantine", "is_quarantine must be true or false")
            )
        if target_entity == "product":
            if (
                payload.get("base_uom_code")
                and not conn.execute(
                    "SELECT 1 FROM alkes.units_of_measure WHERE division_id=%s AND code=%s AND is_active",
                    (division_id, payload["base_uom_code"]),
                ).fetchone()
            ):
                issues.append(
                    (
                        "UNKNOWN_BASE_UOM",
                        "base_uom_code",
                        "Base UOM must exist before product import",
                    )
                )
            if (
                payload.get("category_code")
                and not conn.execute(
                    "SELECT 1 FROM alkes.product_categories WHERE division_id=%s AND code=%s AND is_active",
                    (division_id, payload["category_code"]),
                ).fetchone()
            ):
                issues.append(
                    (
                        "UNKNOWN_CATEGORY",
                        "category_code",
                        "Product category must exist before product import",
                    )
                )
        if (
            target_entity == "product_category"
            and payload.get("parent_code")
            and not conn.execute(
                "SELECT 1 FROM alkes.product_categories WHERE division_id=%s AND code=%s AND is_active",
                (division_id, payload["parent_code"]),
            ).fetchone()
        ):
            issues.append(
                (
                    "UNKNOWN_PARENT_CATEGORY",
                    "parent_code",
                    "Parent category must exist before import",
                )
            )
        if target_entity == "unit_of_measure":
            try:
                precision = int(payload.get("precision") or 0)
                if not 0 <= precision <= 6:
                    raise ValueError
            except ValueError:
                issues.append(
                    ("INVALID_PRECISION", "precision", "precision must be an integer from 0 to 6")
                )
        if target_entity == "tutor" and payload.get("compensation_basis", "per_session") not in (
            "per_session",
            "monthly",
            "per_hour",
        ):
            issues.append(
                (
                    "INVALID_COMPENSATION_BASIS",
                    "compensation_basis",
                    "Unsupported compensation basis",
                )
            )
        if target_entity == "customer" and payload.get("customer_type", "institution") not in (
            "hospital",
            "clinic",
            "laboratory",
            "pharmacy",
            "distributor",
            "government",
            "institution",
            "other",
        ):
            issues.append(("INVALID_CUSTOMER_TYPE", "customer_type", "Unsupported customer type"))
        if target_entity == "class_group":
            if (
                payload.get("service_code")
                and not conn.execute(
                    "SELECT 1 FROM cadas.services WHERE division_id=%s AND service_code=%s AND is_active",
                    (division_id, payload["service_code"]),
                ).fetchone()
            ):
                issues.append(
                    (
                        "UNKNOWN_SERVICE",
                        "service_code",
                        "Service must exist before class group import",
                    )
                )
            if (
                payload.get("tutor_code")
                and not conn.execute(
                    "SELECT 1 FROM cadas.tutors WHERE division_id=%s AND tutor_code=%s AND is_active",
                    (division_id, payload["tutor_code"]),
                ).fetchone()
            ):
                issues.append(
                    ("UNKNOWN_TUTOR", "tutor_code", "Tutor must exist before class group import")
                )
            days = [x.strip() for x in payload.get("meeting_days", "").split(",") if x.strip()]
            try:
                parsed_days = [int(x) for x in days]
                if len(parsed_days) != len(set(parsed_days)) or any(
                    x < 1 or x > 7 for x in parsed_days
                ):
                    raise ValueError
            except ValueError:
                issues.append(
                    (
                        "INVALID_MEETING_DAYS",
                        "meeting_days",
                        "Use unique weekday numbers from 1 to 7",
                    )
                )
            if payload.get("delivery_mode", "in_person") not in ("in_person", "online", "hybrid"):
                issues.append(
                    ("INVALID_DELIVERY_MODE", "delivery_mode", "Unsupported delivery mode")
                )
            try:
                if int(payload.get("capacity") or 1) < 1:
                    raise ValueError
            except ValueError:
                issues.append(
                    ("INVALID_CAPACITY", "capacity", "Capacity must be a positive integer")
                )
            if bool(payload.get("start_time")) != bool(payload.get("end_time")):
                issues.append(
                    ("INVALID_TIME_RANGE", "start_time", "Provide both start_time and end_time")
                )
            elif payload.get("start_time"):
                try:
                    start_value = time.fromisoformat(payload["start_time"])
                    end_value = time.fromisoformat(payload["end_time"])
                    if end_value <= start_value:
                        raise ValueError
                except ValueError:
                    issues.append(
                        (
                            "INVALID_TIME_RANGE",
                            "end_time",
                            "Use valid ISO times and ensure end_time is later",
                        )
                    )
        if target_entity == "service":
            try:
                price = Decimal(payload.get("default_price") or "0")
                if not price.is_finite() or price < 0:
                    raise InvalidOperation
            except InvalidOperation:
                issues.append(
                    (
                        "INVALID_PRICE",
                        "default_price",
                        "default_price must be a non-negative decimal",
                    )
                )
            if payload.get("billing_unit", "month") not in ("month", "session", "package"):
                issues.append(("INVALID_BILLING_UNIT", "billing_unit", "Unsupported billing unit"))
        address_fields = (
            ("address_json",)
            if target_entity == "supplier"
            else ("billing_address_json", "shipping_address_json")
        )
        if target_entity in ("supplier", "customer"):
            for address_field in address_fields:
                if not payload.get(address_field):
                    continue
                try:
                    address_value = json.loads(payload[address_field])
                    if not isinstance(address_value, dict):
                        raise ValueError
                except (json.JSONDecodeError, ValueError):
                    issues.append(
                        (
                            "INVALID_JSON",
                            address_field,
                            f"{address_field} must be a JSON object",
                        )
                    )
        duplicate_of = first_keys.get(natural_key)
        if duplicate_of is not None:
            issues.append(
                ("DUPLICATE_NATURAL_KEY", key_field, "Duplicate natural key within source file")
            )
        row_hash = hashlib.sha256(_canonical(payload)).hexdigest()
        row_status = (
            "duplicate" if duplicate_of is not None else "rejected" if issues else "validated"
        )
        if duplicate_of is not None:
            stored_key = f"{natural_key}#duplicate-row-{row_number}"
        else:
            stored_key = natural_key
        if row_status == "rejected":
            rejected += 1
        elif row_status == "duplicate":
            duplicates += 1
        else:
            accepted += 1
            first_keys[natural_key] = conn.execute(
                """
                INSERT INTO integration.master_import_rows
                 (division_id,batch_id,row_number,natural_key,payload,row_sha256,status)
                VALUES(%s,%s,%s,%s,%s::jsonb,%s,'validated') RETURNING id
                """,
                (division_id, batch_id, row_number, stored_key, json.dumps(payload), row_hash),
            ).fetchone()["id"]
            continue
        inserted = conn.execute(
            """
            INSERT INTO integration.master_import_rows
             (division_id,batch_id,row_number,natural_key,payload,row_sha256,status,duplicate_of)
            VALUES(%s,%s,%s,%s,%s::jsonb,%s,%s,%s) RETURNING id
            """,
            (
                division_id,
                batch_id,
                row_number,
                stored_key,
                json.dumps(payload),
                row_hash,
                row_status,
                duplicate_of if row_status == "duplicate" else None,
            ),
        ).fetchone()
        if duplicate_of is None:
            first_keys[natural_key] = inserted["id"]
        for code, field, message in issues:
            conn.execute(
                """
                INSERT INTO integration.master_import_rejections
                 (division_id,import_row_id,rejection_code,field_name,message)
                VALUES(%s,%s,%s,%s,%s)
                """,
                (division_id, inserted["id"], code, field, message),
            )
            rejection_items.append(
                {"row": row_number, "code": code, "field": field, "message": message}
            )
    summary = {
        "target_entity": target_entity,
        "source_sha256": source_hash,
        "total_rows": len(rows),
        "accepted_rows": accepted,
        "rejected_rows": rejected,
        "duplicate_rows": duplicates,
        "applied_rows": 0,
        "rejections": rejection_items,
    }
    report_hash = hashlib.sha256(_canonical(summary)).hexdigest()
    conn.execute(
        """
        INSERT INTO integration.master_import_reports
         (division_id,batch_id,report_type,total_rows,accepted_rows,rejected_rows,duplicate_rows,
          applied_rows,report_payload,report_sha256,generated_by_subject)
        VALUES(%s,%s,'validation',%s,%s,%s,%s,0,%s::jsonb,%s,%s)
        """,
        (
            division_id,
            batch_id,
            len(rows),
            accepted,
            rejected,
            duplicates,
            json.dumps(summary),
            report_hash,
            subject,
        ),
    )
    conn.execute(
        "UPDATE integration.master_import_batches SET status='validated',validated_at=now() WHERE id=%s",
        (batch_id,),
    )
    return {
        "batch_id": str(batch_id),
        "status": "validated",
        "row_count": len(rows),
        "accepted_rows": accepted,
        "rejected_rows": rejected,
        "duplicate_rows": duplicates,
        "source_sha256": source_hash,
        "idempotent_replay": False,
    }


def _as_bool(value: str | None) -> bool:
    return (value or "false").lower() == "true"


def _upsert_master(
    conn: psycopg.Connection, division_id: Any, entity: str, p: dict[str, str]
) -> Any:
    if entity == "customer":
        billing = json.loads(p.get("billing_address_json") or "{}")
        shipping = json.loads(p.get("shipping_address_json") or "{}")
        return conn.execute(
            """
            INSERT INTO alkes.customers(division_id,customer_code,legal_name,customer_type,tax_identifier,
             email,phone,contact_name,billing_address,shipping_address,external_reference)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s)
            ON CONFLICT(division_id,customer_code) DO UPDATE SET legal_name=EXCLUDED.legal_name,
             customer_type=EXCLUDED.customer_type,tax_identifier=EXCLUDED.tax_identifier,email=EXCLUDED.email,
             phone=EXCLUDED.phone,contact_name=EXCLUDED.contact_name,billing_address=EXCLUDED.billing_address,
             shipping_address=EXCLUDED.shipping_address,external_reference=EXCLUDED.external_reference,updated_at=now()
            RETURNING id
            """,
            (
                division_id,
                p["customer_code"],
                p["legal_name"],
                p.get("customer_type") or "institution",
                p.get("tax_identifier") or None,
                p.get("email") or None,
                p.get("phone") or None,
                p.get("contact_name") or None,
                json.dumps(billing),
                json.dumps(shipping),
                p.get("external_reference") or None,
            ),
        ).fetchone()["id"]
    if entity == "supplier":
        address = json.loads(p.get("address_json") or "{}")
        return conn.execute(
            """
            INSERT INTO alkes.suppliers(division_id,supplier_code,legal_name,tax_identifier,contact_name,email,phone,address)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
            ON CONFLICT(division_id,supplier_code) DO UPDATE SET legal_name=EXCLUDED.legal_name,
             tax_identifier=EXCLUDED.tax_identifier,contact_name=EXCLUDED.contact_name,
             email=EXCLUDED.email,phone=EXCLUDED.phone,address=EXCLUDED.address,updated_at=now()
            RETURNING id
            """,
            (
                division_id,
                p["supplier_code"],
                p["legal_name"],
                p.get("tax_identifier") or None,
                p.get("contact_name") or None,
                p.get("email") or None,
                p.get("phone") or None,
                json.dumps(address),
            ),
        ).fetchone()["id"]
    if entity == "unit_of_measure":
        return conn.execute(
            """
            INSERT INTO alkes.units_of_measure(division_id,code,name,precision)
            VALUES(%s,%s,%s,%s) ON CONFLICT(division_id,code) DO UPDATE
             SET name=EXCLUDED.name,precision=EXCLUDED.precision
            RETURNING id
            """,
            (division_id, p["code"], p["name"], int(p.get("precision") or 0)),
        ).fetchone()["id"]
    if entity == "product_category":
        parent_id = None
        if p.get("parent_code"):
            parent = conn.execute(
                "SELECT id FROM alkes.product_categories WHERE division_id=%s AND code=%s",
                (division_id, p["parent_code"]),
            ).fetchone()
            if not parent:
                raise ImportValidationError(f"Unknown parent category: {p['parent_code']}")
            parent_id = parent["id"]
        return conn.execute(
            """
            INSERT INTO alkes.product_categories(division_id,code,name,parent_id)
            VALUES(%s,%s,%s,%s) ON CONFLICT(division_id,code) DO UPDATE
             SET name=EXCLUDED.name,parent_id=EXCLUDED.parent_id
            RETURNING id
            """,
            (division_id, p["code"], p["name"], parent_id),
        ).fetchone()["id"]
    if entity == "product":
        uom = conn.execute(
            "SELECT id FROM alkes.units_of_measure WHERE division_id=%s AND code=%s AND is_active",
            (division_id, p["base_uom_code"]),
        ).fetchone()
        if not uom:
            raise ImportValidationError(f"Unknown base UOM: {p['base_uom_code']}")
        category_id = None
        if p.get("category_code"):
            category = conn.execute(
                "SELECT id FROM alkes.product_categories WHERE division_id=%s AND code=%s",
                (division_id, p["category_code"]),
            ).fetchone()
            if not category:
                raise ImportValidationError(f"Unknown category: {p['category_code']}")
            category_id = category["id"]
        batch, serial = _as_bool(p.get("requires_batch")), _as_bool(p.get("requires_serial"))
        return conn.execute(
            """
            INSERT INTO alkes.products(division_id,sku,name,description,category_id,base_uom_id,
             manufacturer,brand,barcode,requires_batch,requires_serial)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(division_id,sku) DO UPDATE SET name=EXCLUDED.name,description=EXCLUDED.description,
             category_id=EXCLUDED.category_id,base_uom_id=EXCLUDED.base_uom_id,manufacturer=EXCLUDED.manufacturer,
             brand=EXCLUDED.brand,barcode=EXCLUDED.barcode,requires_batch=EXCLUDED.requires_batch,
             requires_serial=EXCLUDED.requires_serial,updated_at=now()
            RETURNING id
            """,
            (
                division_id,
                p["sku"],
                p["name"],
                p.get("description") or None,
                category_id,
                uom["id"],
                p.get("manufacturer") or None,
                p.get("brand") or None,
                p.get("barcode") or None,
                batch,
                serial,
            ),
        ).fetchone()["id"]
    if entity == "warehouse":
        return conn.execute(
            """
            INSERT INTO alkes.warehouses(division_id,code,name,location_text,is_quarantine)
            VALUES(%s,%s,%s,%s,%s) ON CONFLICT(division_id,code) DO UPDATE
             SET name=EXCLUDED.name,location_text=EXCLUDED.location_text,is_quarantine=EXCLUDED.is_quarantine
            RETURNING id
            """,
            (
                division_id,
                p["code"],
                p["name"],
                p.get("location_text") or None,
                _as_bool(p.get("is_quarantine")),
            ),
        ).fetchone()["id"]
    if entity == "student":
        return conn.execute(
            """
            INSERT INTO cadas.students(division_id,student_code,full_name,guardian_name,guardian_phone,email,
             school_name,grade_level,notes)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(division_id,student_code) DO UPDATE SET full_name=EXCLUDED.full_name,
             guardian_name=EXCLUDED.guardian_name,guardian_phone=EXCLUDED.guardian_phone,email=EXCLUDED.email,
             school_name=EXCLUDED.school_name,grade_level=EXCLUDED.grade_level,notes=EXCLUDED.notes,updated_at=now()
            RETURNING id
            """,
            (
                division_id,
                p["student_code"],
                p["full_name"],
                p.get("guardian_name") or None,
                p.get("guardian_phone") or None,
                p.get("email") or None,
                p.get("school_name") or None,
                p.get("grade_level") or None,
                p.get("notes") or None,
            ),
        ).fetchone()["id"]
    if entity == "tutor":
        expertise = [x.strip() for x in p.get("expertise", "").split(";") if x.strip()]
        return conn.execute(
            """
            INSERT INTO cadas.tutors(division_id,tutor_code,full_name,email,phone,expertise,compensation_basis)
            VALUES(%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(division_id,tutor_code) DO UPDATE SET full_name=EXCLUDED.full_name,email=EXCLUDED.email,
             phone=EXCLUDED.phone,expertise=EXCLUDED.expertise,compensation_basis=EXCLUDED.compensation_basis,updated_at=now()
            RETURNING id
            """,
            (
                division_id,
                p["tutor_code"],
                p["full_name"],
                p.get("email") or None,
                p.get("phone") or None,
                expertise,
                p.get("compensation_basis") or "per_session",
            ),
        ).fetchone()["id"]
    if entity == "class_group":
        service = conn.execute(
            "SELECT id FROM cadas.services WHERE division_id=%s AND service_code=%s AND is_active",
            (division_id, p["service_code"]),
        ).fetchone()
        if not service:
            raise ImportValidationError(f"Unknown service: {p['service_code']}")
        tutor_id = None
        if p.get("tutor_code"):
            tutor = conn.execute(
                "SELECT id FROM cadas.tutors WHERE division_id=%s AND tutor_code=%s AND is_active",
                (division_id, p["tutor_code"]),
            ).fetchone()
            if not tutor:
                raise ImportValidationError(f"Unknown tutor: {p['tutor_code']}")
            tutor_id = tutor["id"]
        meeting_days = [int(x.strip()) for x in p.get("meeting_days", "").split(",") if x.strip()]
        return conn.execute(
            """
            INSERT INTO cadas.class_groups(division_id,group_code,name,service_id,tutor_id,meeting_days,
             start_time,end_time,delivery_mode,capacity)
            VALUES(%s,%s,%s,%s,%s,%s::smallint[],%s::time,%s::time,%s,%s)
            ON CONFLICT(division_id,group_code) DO UPDATE SET name=EXCLUDED.name,
             service_id=EXCLUDED.service_id,tutor_id=EXCLUDED.tutor_id,meeting_days=EXCLUDED.meeting_days,
             start_time=EXCLUDED.start_time,end_time=EXCLUDED.end_time,
             delivery_mode=EXCLUDED.delivery_mode,capacity=EXCLUDED.capacity,updated_at=now()
            RETURNING id
            """,
            (
                division_id,
                p["group_code"],
                p["name"],
                service["id"],
                tutor_id,
                meeting_days,
                p.get("start_time") or None,
                p.get("end_time") or None,
                p.get("delivery_mode") or "in_person",
                int(p.get("capacity") or 1),
            ),
        ).fetchone()["id"]
    if entity == "service":
        return conn.execute(
            """
            INSERT INTO cadas.services(division_id,service_code,name,description,subject_name,grade_level,
             default_price,billing_unit)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(division_id,service_code) DO UPDATE SET name=EXCLUDED.name,description=EXCLUDED.description,
             subject_name=EXCLUDED.subject_name,grade_level=EXCLUDED.grade_level,default_price=EXCLUDED.default_price,
             billing_unit=EXCLUDED.billing_unit,updated_at=now()
            RETURNING id
            """,
            (
                division_id,
                p["service_code"],
                p["name"],
                p.get("description") or None,
                p.get("subject_name") or None,
                p.get("grade_level") or None,
                Decimal(p.get("default_price") or "0"),
                p.get("billing_unit") or "month",
            ),
        ).fetchone()["id"]
    raise ImportValidationError(f"Unsupported import entity: {entity}")


def apply_validated_import(
    conn: psycopg.Connection, division: str, subject: str, batch_id: str
) -> dict[str, Any]:
    division_row = conn.execute(
        "SELECT id FROM core.divisions WHERE code=%s", (division,)
    ).fetchone()
    if not division_row:
        raise ImportValidationError("Unknown division")
    division_id = division_row["id"]
    batch = conn.execute(
        """
        SELECT id,target_entity,status,row_count FROM integration.master_import_batches
        WHERE division_id=%s AND id=%s FOR UPDATE
        """,
        (division_id, batch_id),
    ).fetchone()
    if not batch:
        raise ImportValidationError("Import batch not found")
    if batch["status"] != "validated":
        raise ImportValidationError("Only validated import batches can be applied")
    conn.execute(
        "UPDATE integration.master_import_batches SET status='applying' WHERE division_id=%s AND id=%s",
        (division_id, batch_id),
    )
    applied = 0
    rows = conn.execute(
        """
        SELECT id,payload FROM integration.master_import_rows
        WHERE division_id=%s AND batch_id=%s AND status='validated'
        ORDER BY row_number FOR UPDATE
        """,
        (division_id, batch_id),
    ).fetchall()
    for row in rows:
        record_id = _upsert_master(conn, division_id, batch["target_entity"], row["payload"])
        if batch["target_entity"] in ("supplier", "customer"):
            payload = row["payload"]
            address = json.loads(
                payload.get("address_json") or payload.get("billing_address_json") or "{}"
            )
            partner_payload = {
                "code": payload["supplier_code"]
                if batch["target_entity"] == "supplier"
                else payload["customer_code"],
                "name": payload["legal_name"],
                "tax_identifier": payload.get("tax_identifier") or None,
                "email": payload.get("email") or None,
                "phone": payload.get("phone") or None,
                "street": address.get("street") or address.get("address_line") or None,
                "city": address.get("city") or None,
            }
            partner_bytes = _canonical(partner_payload)
            event_type = (
                "supplier.partner.upsert"
                if batch["target_entity"] == "supplier"
                else "customer.partner.upsert"
            )
            source_table = "suppliers" if batch["target_entity"] == "supplier" else "customers"
            conn.execute(
                """
                INSERT INTO integration.odoo_outbox
                 (division_id,idempotency_key,event_type,source_schema,source_table,source_id,payload,payload_sha256)
                VALUES(%s,%s,%s,'alkes',%s,%s,%s::jsonb,%s)
                ON CONFLICT(division_id,idempotency_key) DO NOTHING
                """,
                (
                    division_id,
                    f"master:{batch['target_entity']}:{partner_payload['code']}:{row['id']}",
                    event_type,
                    source_table,
                    str(record_id),
                    json.dumps(partner_payload),
                    hashlib.sha256(partner_bytes).hexdigest(),
                ),
            )
        conn.execute(
            """
            UPDATE integration.master_import_rows
            SET status='applied',target_record_id=%s,applied_at=now()
            WHERE division_id=%s AND id=%s
            """,
            (record_id, division_id, row["id"]),
        )
        applied += 1
    counts = conn.execute(
        """
        SELECT count(*) FILTER(WHERE status='rejected') AS rejected,
               count(*) FILTER(WHERE status='duplicate') AS duplicates
        FROM integration.master_import_rows WHERE division_id=%s AND batch_id=%s
        """,
        (division_id, batch_id),
    ).fetchone()
    summary = {
        "batch_id": str(batch_id),
        "target_entity": batch["target_entity"],
        "total_rows": batch["row_count"],
        "applied_rows": applied,
        "rejected_rows": counts["rejected"],
        "duplicate_rows": counts["duplicates"],
    }
    report_hash = hashlib.sha256(_canonical(summary)).hexdigest()
    conn.execute(
        """
        INSERT INTO integration.master_import_reports
         (division_id,batch_id,report_type,total_rows,accepted_rows,rejected_rows,duplicate_rows,
          applied_rows,report_payload,report_sha256,generated_by_subject)
        VALUES(%s,%s,'application',%s,%s,%s,%s,%s,%s::jsonb,%s,%s)
        """,
        (
            division_id,
            batch_id,
            batch["row_count"],
            applied,
            counts["rejected"],
            counts["duplicates"],
            applied,
            json.dumps(summary),
            report_hash,
            subject,
        ),
    )
    final_status = (
        "completed_with_rejections" if counts["rejected"] or counts["duplicates"] else "completed"
    )
    conn.execute(
        """
        UPDATE integration.master_import_batches
        SET status=%s,completed_at=now() WHERE division_id=%s AND id=%s
        """,
        (final_status, division_id, batch_id),
    )
    return {**summary, "status": final_status}
