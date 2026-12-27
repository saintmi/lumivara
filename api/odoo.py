from __future__ import annotations

import hashlib
import hmac
import json
import os
import urllib.error
import urllib.request
from typing import Any


class OdooDeliveryError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


def canonical_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()


def deliver_to_odoo(
    payload: dict[str, Any],
    idempotency_key: str,
    payload_sha256: str,
    event_type: str,
    division: str,
) -> tuple[int, dict[str, Any]]:
    endpoint = os.environ.get("ODOO_WEBHOOK_URL")
    secret = os.environ.get("ODOO_WEBHOOK_SECRET")
    if not endpoint or not secret:
        raise OdooDeliveryError(
            "Odoo webhook endpoint or signing secret is not configured",
            retryable=False,
        )
    body = canonical_payload(payload)
    actual_hash = hashlib.sha256(body).hexdigest()
    if not hmac.compare_digest(actual_hash, payload_sha256):
        raise OdooDeliveryError("Outbox payload checksum mismatch", retryable=False)
    signing_message = (
        division + "|" + event_type + "|" + idempotency_key + "|" + actual_hash
    ).encode()
    signature = hmac.new(secret.encode(), signing_message, hashlib.sha256).hexdigest()
    request = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Idempotency-Key": idempotency_key,
            "X-Lumivara-Signature": f"sha256={signature}",
            "X-Lumivara-Payload-SHA256": actual_hash,
            "X-Lumivara-Event-Type": event_type,
            "X-Lumivara-Division": division,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read(1_000_000)
            try:
                result = json.loads(raw) if raw else {}
            except json.JSONDecodeError as exc:
                raise OdooDeliveryError(
                    "Odoo returned invalid JSON acknowledgement",
                    retryable=False,
                ) from exc
            if not isinstance(result, dict):
                raise OdooDeliveryError(
                    "Odoo acknowledgement must be a JSON object",
                    retryable=False,
                )
            model = str(result.get("odoo_model") or result.get("model") or "").strip()
            record_id = result.get("odoo_record_id")
            if record_id is None:
                record_id = result.get("id")
            acknowledged_hash = str(result.get("payload_sha256") or "").lower()
            if (
                not model
                or record_id is None
                or not str(record_id).strip()
                or not hmac.compare_digest(acknowledged_hash, actual_hash)
            ):
                raise OdooDeliveryError(
                    "Odoo acknowledgement is missing a matching record reference or payload hash",
                    retryable=False,
                )
            result["odoo_model"] = model
            result["odoo_record_id"] = str(record_id)
            result["payload_sha256"] = actual_hash
            return response.status, result
    except urllib.error.HTTPError as exc:
        try:
            error_body = json.loads(exc.read(64_000) or b"{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            error_body = {}
        error_code = error_body.get("error") if isinstance(error_body, dict) else None
        retryable = (
            exc.code in (408, 425, 429)
            or 500 <= exc.code <= 599
            or (exc.code == 409 and error_code == "event_already_processing")
        )
        raise OdooDeliveryError(
            f"Odoo returned HTTP {exc.code}",
            retryable=retryable,
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise OdooDeliveryError("Odoo delivery failed", retryable=True) from exc
