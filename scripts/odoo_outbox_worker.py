from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sys
from typing import Any

import psycopg
from psycopg.rows import dict_row

from api.odoo import OdooDeliveryError, canonical_payload, deliver_to_odoo

# Only Supplier Alkes currently emits partner master-data events accepted by the Odoo bridge.
# CADAS Odoo/accounting synchronization remains deferred until its event contract is approved.
DIVISIONS = {
    "supplier_alkes": ("DATABASE_URL_ALKES", "lumivara_supplier_alkes_runtime"),
}
LEASE_SECONDS = 300
MAX_ATTEMPTS = 8
logger = logging.getLogger("lumivara.odoo_outbox")


def retry_delay_seconds(attempt_number: int) -> int:
    """Exponential retry delay, capped at one hour."""
    return min(30 * (2 ** max(0, attempt_number - 1)), 3600)


def failure_state(attempt_number: int, max_attempts: int = MAX_ATTEMPTS) -> str:
    return "dead_letter" if attempt_number >= max_attempts else "retry"


def payload_sha256(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_payload(payload)).hexdigest()


def claim_one(dsn: str, role: str) -> dict[str, Any] | None:
    """Claim one due outbox item; SKIP LOCKED makes parallel workers safe."""
    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
        conn.execute(f"SET ROLE {role}")
        row = conn.execute(
            """
            WITH candidate AS (
                SELECT id
                FROM integration.odoo_outbox
                WHERE (
                    state IN ('pending', 'retry')
                    AND next_attempt_at <= now()
                ) OR (
                    state = 'processing'
                    AND next_attempt_at <= now()
                )
                ORDER BY next_attempt_at, created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE integration.odoo_outbox AS o
            SET state = 'processing',
                attempt_count = o.attempt_count + 1,
                next_attempt_at = now() + (%s * interval '1 second')
            FROM candidate
            WHERE o.id = candidate.id
            RETURNING o.id, o.division_id, o.idempotency_key, o.event_type,
                      o.source_schema, o.source_table, o.source_id,
                      o.payload, o.payload_sha256, o.attempt_count
            """,
            (LEASE_SECONDS,),
        ).fetchone()
    return row


def record_success(
    dsn: str,
    role: str,
    row: dict[str, Any],
    http_status: int,
    response: dict[str, Any],
) -> None:
    response_hash = payload_sha256(response)
    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
        conn.execute(f"SET ROLE {role}")
        conn.execute(
            """
            UPDATE integration.odoo_outbox
            SET state='sent', sent_at=now(), last_error=NULL,
                odoo_model=%s, odoo_record_id=%s
            WHERE id=%s
            """,
            (
                response.get("odoo_model") or response.get("model"),
                str(response.get("odoo_record_id") or response.get("id"))
                if response.get("odoo_record_id") or response.get("id") is not None
                else None,
                row["id"],
            ),
        )
        conn.execute(
            """
            INSERT INTO integration.odoo_sync_attempts
              (division_id,outbox_id,attempt_number,outcome,request_sha256,
               response_sha256,http_status,error_code)
            VALUES (%s,%s,%s,'success',%s,%s,%s,NULL)
            """,
            (
                row["division_id"],
                row["id"],
                row["attempt_count"],
                row["payload_sha256"],
                response_hash,
                http_status,
            ),
        )


def record_failure(
    dsn: str,
    role: str,
    row: dict[str, Any],
    error: str,
    max_attempts: int,
) -> str:
    state = failure_state(int(row["attempt_count"]), max_attempts)
    delay = retry_delay_seconds(int(row["attempt_count"]))
    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
        conn.execute(f"SET ROLE {role}")
        conn.execute(
            """
            UPDATE integration.odoo_outbox
            SET state=%s, last_error=%s,
                next_attempt_at=now() + (%s * interval '1 second')
            WHERE id=%s
            """,
            (state, error[:1000], delay, row["id"]),
        )
        conn.execute(
            """
            INSERT INTO integration.odoo_sync_attempts
              (division_id,outbox_id,attempt_number,outcome,request_sha256,
               error_code)
            VALUES (%s,%s,%s,%s,%s,%s)
            """,
            (
                row["division_id"],
                row["id"],
                row["attempt_count"],
                "failure" if state == "dead_letter" else "retry",
                row["payload_sha256"],
                "odoo_delivery_error",
            ),
        )
    return state


def process_one(
    division: str,
    dsn: str,
    role: str,
    max_attempts: int = MAX_ATTEMPTS,
) -> str:
    row = claim_one(dsn, role)
    if row is None:
        return "empty"
    payload = row["payload"]
    if not isinstance(payload, dict):
        return record_failure(
            dsn, role, row, "Outbox payload must be a JSON object", 1
        )
    try:
        status, response = deliver_to_odoo(
            payload=payload,
            idempotency_key=row["idempotency_key"],
            payload_sha256=row["payload_sha256"].strip(),
            event_type=row["event_type"],
            division=division,
        )
        record_success(dsn, role, row, status, response)
        return "sent"
    except OdooDeliveryError as exc:
        # The receiver must honor Idempotency-Key: retries can follow a lost response.
        retry_limit = max_attempts if exc.retryable else 1
        state = record_failure(
            dsn, role, row, str(exc) or "Odoo delivery failed", retry_limit
        )
        logger.warning("Odoo outbox item %s ended in %s", row["id"], state)
        return state
    except psycopg.Error as exc:
        state = record_failure(
            dsn, role, row, str(exc) or "Odoo database operation failed", max_attempts
        )
        logger.warning("Odoo outbox item %s ended in %s", row["id"], state)
        return state
    except ValueError as exc:
        state = record_failure(
            dsn, role, row, str(exc) or "Invalid Odoo outbox payload", 1
        )
        logger.warning("Odoo outbox item %s ended in %s", row["id"], state)
        return state


def main() -> int:
    parser = argparse.ArgumentParser(description="Process Lumivara's signed Odoo outbox.")
    parser.add_argument("--division", choices=DIVISIONS)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-attempts", type=int, default=MAX_ATTEMPTS)
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 500:
        parser.error("--limit must be between 1 and 500")
    if args.max_attempts < 1 or args.max_attempts > 20:
        parser.error("--max-attempts must be between 1 and 20")
    if not os.environ.get("ODOO_WEBHOOK_URL") or not os.environ.get("ODOO_WEBHOOK_SECRET"):
        logger.error("ODOO_WEBHOOK_URL and ODOO_WEBHOOK_SECRET must be configured; no rows claimed")
        return 2

    totals = {"sent": 0, "retry": 0, "dead_letter": 0, "empty": 0}
    selected_divisions = [args.division] if args.division else list(DIVISIONS)
    for division in selected_divisions:
        env_name, role = DIVISIONS[division]
        dsn = os.environ.get(env_name)
        if not dsn:
            logger.error("%s is not configured; skipping %s", env_name, division)
            continue
        for _ in range(args.limit):
            result = process_one(division, dsn, role, args.max_attempts)
            totals[result] = totals.get(result, 0) + 1
            if result == "empty":
                break
    logger.info("Odoo outbox batch complete: %s", json.dumps(totals, sort_keys=True))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    sys.exit(main())
