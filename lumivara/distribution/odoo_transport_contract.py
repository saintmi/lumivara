"""Version-neutral, fail-closed Odoo transport contract.

No Odoo RPC client is selected here because the supported Odoo edition/version
and disposable integration endpoint have not yet been approved. Implementations
must satisfy this contract and prove read-back reconciliation before activation.
"""

import hashlib
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class OdooEventIdentity:
    company: str
    source_doctype: str
    source_name: str
    event_type: str
    correction_reference: str = ""

    def idempotency_key(self):
        parts = [
            self.company.strip(),
            self.source_doctype.strip(),
            self.source_name.strip(),
            self.event_type.strip(),
            self.correction_reference.strip(),
        ]
        if not all(parts[:4]):
            raise ValueError("Company, source doctype, source name and event type are required.")
        canonical = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def canonical_payload_hash(payload):
    """Hash a JSON-compatible payload using deterministic key ordering."""
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def is_transient_http_status(status_code):
    """Only statuses that may be retried without changing the source event."""
    return status_code in (408, 425, 429) or 500 <= status_code <= 599


def validate_acknowledgement(response):
    """Reject transport acknowledgements that cannot be reconciled to an Odoo record."""
    if not isinstance(response, dict):
        raise ValueError("Odoo response must be a structured object.")
    external_id = str(response.get("external_id") or "").strip()
    payload_hash = str(response.get("payload_sha256") or "").lower()
    if not external_id:
        raise ValueError("Odoo acknowledgement must include an external document identifier.")
    if len(payload_hash) != 64 or any(
        character not in "0123456789abcdef" for character in payload_hash
    ):
        raise ValueError("Odoo acknowledgement must include a valid source payload SHA-256.")
    return {"external_id": external_id, "payload_sha256": payload_hash}


class OdooTransportNotConfigured(RuntimeError):
    """Raised until a version-specific, approved Odoo transport is configured."""


def require_transport_configuration(config):
    """Fail closed instead of silently selecting an unverified Odoo API."""
    required = ("odoo_edition", "odoo_version", "odoo_url", "odoo_database", "odoo_user")
    missing = [key for key in required if not str((config or {}).get(key) or "").strip()]
    if missing:
        raise OdooTransportNotConfigured(
            "Odoo transport is disabled; missing approved configuration: " + ", ".join(missing)
        )
    if not str(config["odoo_url"]).startswith("https://"):
        raise OdooTransportNotConfigured("Odoo transport requires an HTTPS endpoint.")
    if not (config or {}).get("odoo_api_secret"):
        raise OdooTransportNotConfigured(
            "Odoo API credentials must be provided through secret configuration."
        )
    return True
