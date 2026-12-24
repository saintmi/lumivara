from __future__ import annotations

import argparse
import hashlib
import json
import os

import psycopg
from psycopg.rows import dict_row

from api.odoo import OdooDeliveryError, canonical_payload, deliver_to_odoo

DIVISIONS = {
    "supplier_alkes": ("DATABASE_URL_ALKES", "lumivara_supplier_alkes_runtime"),
    "cadas": ("DATABASE_URL_CADAS", "lumivara_cadas_runtime"),
}


def dispatch(division: str, limit: int) -> int:
    env_name, role = DIVISIONS[division]
    dsn = os.environ.get(env_name)
    if not dsn:
        raise RuntimeError(f"{env_name} is not configured")
    sent = 0
    with psycopg.connect(dsn, row_factory=dict_row) as conn:
        conn.execute(f"SET ROLE {role}")
        rows = conn.execute(
            """
            SELECT id, idempotency_key, event_type, payload, payload_sha256, attempt_count
            FROM integration.odoo_outbox
            WHERE state IN ('pending','retry','processing') AND next_attempt_at <= now()
            ORDER BY created_at
            FOR UPDATE SKIP LOCKED
            LIMIT %s
            """,
            (limit,),
        ).fetchall()
        for row in rows:
            attempt = row["attempt_count"] + 1
            conn.execute(
                "UPDATE integration.odoo_outbox SET state='processing',attempt_count=%s,next_attempt_at=now()+interval '10 minutes' WHERE id=%s",
                (attempt, row["id"]),
            )
        conn.commit()

        for row in rows:
            attempt = row["attempt_count"] + 1
            payload_bytes = canonical_payload(row["payload"])
            request_hash = hashlib.sha256(payload_bytes).hexdigest()
            try:
                status, response = deliver_to_odoo(
                    row["payload"],
                    row["idempotency_key"],
                    row["payload_sha256"],
                    row["event_type"],
                    division,
                )
                response_hash = hashlib.sha256(canonical_payload(response)).hexdigest()
                conn.execute(
                    """
                    INSERT INTO integration.odoo_sync_attempts
                     (division_id,outbox_id,attempt_number,outcome,request_sha256,response_sha256,http_status)
                    SELECT division_id,%s,%s,'success',%s,%s,%s
                    FROM integration.odoo_outbox WHERE id=%s
                    """,
                    (row["id"], attempt, request_hash, response_hash, status, row["id"]),
                )
                conn.execute(
                    """
                    UPDATE integration.odoo_outbox
                    SET state='sent',sent_at=now(),last_error=NULL,
                        odoo_model=%s,odoo_record_id=%s
                    WHERE id=%s
                    """,
                    (
                        response.get("model"),
                        str(response.get("id")) if response.get("id") else None,
                        row["id"],
                    ),
                )
                sent += 1
            except OdooDeliveryError as exc:
                error = str(exc)[:1000]
                outcome = "failure" if attempt >= 8 else "retry"
                delay_seconds = min(3600, 30 * (2 ** min(attempt, 7)))
                conn.execute(
                    """
                    INSERT INTO integration.odoo_sync_attempts
                     (division_id,outbox_id,attempt_number,outcome,request_sha256,error_code)
                    SELECT division_id,%s,%s,%s,%s,%s
                    FROM integration.odoo_outbox WHERE id=%s
                    """,
                    (row["id"], attempt, outcome, request_hash, error, row["id"]),
                )
                conn.execute(
                    """
                    UPDATE integration.odoo_outbox
                    SET state=%s,next_attempt_at=now()+(%s * interval '1 second'),last_error=%s
                    WHERE id=%s
                    """,
                    ("dead_letter" if attempt >= 8 else "retry", delay_seconds, error, row["id"]),
                )
            conn.commit()
    return sent


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deliver idempotent Lumivara outbox events to Odoo."
    )
    parser.add_argument("--division", choices=DIVISIONS, required=True)
    parser.add_argument("--limit", type=int, default=25)
    args = parser.parse_args()
    if not 1 <= args.limit <= 250:
        parser.error("--limit must be between 1 and 250")
    print(json.dumps({"division": args.division, "sent": dispatch(args.division, args.limit)}))


if __name__ == "__main__":
    main()
