from __future__ import annotations

import hashlib
import json
import os
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from api.odoo import (
    OdooDeliveryError,
    canonical_payload,
    deliver_to_odoo,
)
from scripts.odoo_outbox_worker import (
    DIVISIONS,
    failure_state,
    payload_sha256,
    retry_delay_seconds,
)


class FakeResponse:
    def __init__(self, status, payload):
        self.status = status
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self, limit):
        return self.payload[:limit]


class OdooOutboxWorkerTests(unittest.TestCase):
    def setUp(self):
        self.payload = {"code": "SUP-001", "name": "Supplier One"}
        self.digest = payload_sha256(self.payload)

    def _deliver(self, response):
        with (
            patch.dict(
                os.environ,
                {
                    "ODOO_WEBHOOK_URL": "https://odoo.example.test/api/lumivara/events",
                    "ODOO_WEBHOOK_SECRET": "unit-test-secret",
                },
            ),
            patch("urllib.request.urlopen", return_value=response),
        ):
            return deliver_to_odoo(
                payload=self.payload,
                idempotency_key="outbox-test-001",
                payload_sha256=self.digest,
                event_type="supplier.partner.upsert",
                division="supplier_alkes",
            )

    def test_retry_backoff_is_bounded_and_exponential(self):
        self.assertEqual(retry_delay_seconds(1), 30)
        self.assertEqual(retry_delay_seconds(2), 60)
        self.assertEqual(retry_delay_seconds(3), 120)
        self.assertEqual(retry_delay_seconds(20), 3600)

    def test_dead_letter_after_max_attempts(self):
        self.assertEqual(failure_state(1), "retry")
        self.assertEqual(failure_state(7), "retry")
        self.assertEqual(failure_state(8), "dead_letter")
        self.assertEqual(failure_state(3, max_attempts=3), "dead_letter")

    def test_payload_hash_uses_same_canonical_json_as_signed_adapter(self):
        payload = {"b": 2, "a": {"z": True, "x": "value"}}
        self.assertEqual(
            payload_sha256(payload),
            hashlib.sha256(canonical_payload(payload)).hexdigest(),
        )

    def test_worker_only_claims_division_supported_by_odoo_bridge(self):
        self.assertEqual(set(DIVISIONS), {"supplier_alkes"})

    def test_delivery_requires_reconciled_model_record_and_payload_hash(self):
        response = FakeResponse(
            200,
            {
                "model": "res.partner",
                "id": 42,
                "payload_sha256": self.digest,
            },
        )
        status, result = self._deliver(response)
        self.assertEqual(status, 200)
        self.assertEqual(result["odoo_model"], "res.partner")
        self.assertEqual(result["odoo_record_id"], "42")
        self.assertEqual(result["payload_sha256"], self.digest)

    def test_delivery_rejects_unreconciled_acknowledgement(self):
        response = FakeResponse(
            200,
            {"model": "res.partner", "id": 42, "payload_sha256": "0" * 64},
        )
        with self.assertRaises(OdooDeliveryError) as raised:
            self._deliver(response)
        self.assertFalse(raised.exception.retryable)

    def test_http_status_retry_classification(self):
        cases = [
            (503, {"error": "server_error"}, True),
            (429, {"error": "rate_limited"}, True),
            (401, {"error": "unauthorized"}, False),
            (422, {"error": "partner_code_and_name_required"}, False),
            (409, {"error": "event_already_processing"}, True),
            (409, {"error": "idempotency_key_payload_conflict"}, False),
        ]
        for status, body, retryable in cases:
            error = HTTPError(
                "https://odoo.example.test/api/lumivara/events",
                status,
                "test",
                {},
                BytesIO(json.dumps(body).encode()),
            )
            with (
                patch.dict(
                    os.environ,
                    {
                        "ODOO_WEBHOOK_URL": "https://odoo.example.test/api/lumivara/events",
                        "ODOO_WEBHOOK_SECRET": "unit-test-secret",
                    },
                ),
                patch("urllib.request.urlopen", side_effect=error),
            ):
                with self.assertRaises(OdooDeliveryError) as raised:
                    deliver_to_odoo(
                        payload=self.payload,
                        idempotency_key="outbox-test-001",
                        payload_sha256=self.digest,
                        event_type="supplier.partner.upsert",
                        division="supplier_alkes",
                    )
            self.assertEqual(raised.exception.retryable, retryable, status)


if __name__ == "__main__":
    unittest.main()
