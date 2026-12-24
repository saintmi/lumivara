from __future__ import annotations

import hashlib
import hmac
import json
import os
import urllib.error
import urllib.request
from typing import Any


class OdooDeliveryError(RuntimeError):
    pass


def canonical_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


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
        raise OdooDeliveryError("Odoo webhook endpoint or signing secret is not configured")
    body = canonical_payload(payload)
    actual_hash = hashlib.sha256(body).hexdigest()
    if not hmac.compare_digest(actual_hash, payload_sha256):
        raise OdooDeliveryError("Outbox payload checksum mismatch")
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
            result = json.loads(raw) if raw else {}
            if not isinstance(result, dict):
                result = {"response": result}
            return response.status, result
    except urllib.error.HTTPError as exc:
        raise OdooDeliveryError(f"Odoo returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise OdooDeliveryError("Odoo delivery failed") from exc
