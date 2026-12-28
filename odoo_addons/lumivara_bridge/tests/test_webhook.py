from __future__ import annotations

import hashlib
import hmac
import json
import os
from unittest.mock import patch
from uuid import uuid4

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestLumivaraWebhook(HttpCase):
    secret = "odoo-bridge-ci-only-secret"

    def _post_event(self, payload, *, event_type="supplier.partner.upsert", key=None, signature=True):
        key = key or f"ci-{uuid4()}"
        raw = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
        digest = hashlib.sha256(raw).hexdigest()
        signing_message = f"supplier_alkes|{event_type}|{key}|{digest}".encode()
        signed = hmac.new(self.secret.encode(), signing_message, hashlib.sha256).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "Idempotency-Key": key,
            "X-Lumivara-Event-Type": event_type,
            "X-Lumivara-Division": "supplier_alkes",
            "X-Lumivara-Payload-SHA256": digest,
            "X-Lumivara-Signature": f"sha256={signed if signature else '0' * 64}",
        }
        with patch.dict(os.environ, {"ODOO_LUMIVARA_WEBHOOK_SECRET": self.secret}):
            response = self.url_open("/api/lumivara/events", data=raw, headers=headers)
        return response, key, digest

    def test_signed_supplier_upsert_and_exact_idempotent_replay(self):
        code = f"CI-{uuid4().hex[:12]}"
        payload = {"code": code, "name": "Lumivara CI Supplier"}
        response, key, digest = self._post_event(payload)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["odoo_model"], "res.partner")
        self.assertTrue(body["odoo_record_id"])
        self.assertEqual(body["payload_sha256"], digest)

        replay, _, _ = self._post_event(payload, key=key)
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual(replay.json()["odoo_record_id"], body["odoo_record_id"])
        self.assertEqual(
            self.env["lumivara.integration.event"].sudo().search_count(
                [("idempotency_key", "=", key)]
            ),
            1,
        )

    def test_same_key_with_changed_payload_is_rejected(self):
        key = f"ci-conflict-{uuid4()}"
        first, _, _ = self._post_event({"code": "CI-CONFLICT", "name": "First"}, key=key)
        self.assertEqual(first.status_code, 200, first.text)
        conflict, _, _ = self._post_event(
            {"code": "CI-CONFLICT", "name": "Changed"}, key=key
        )
        self.assertEqual(conflict.status_code, 409, conflict.text)
        self.assertEqual(conflict.json()["error"], "idempotency_key_payload_conflict")

    def test_invalid_signature_is_rejected(self):
        response, _, _ = self._post_event(
            {"code": "CI-INVALID", "name": "Invalid Signature"},
            signature=False,
        )
        self.assertEqual(response.status_code, 401, response.text)

    def test_unsupported_event_is_rejected_without_partner_mutation(self):
        response, _, _ = self._post_event(
            {"code": "CI-UNSUPPORTED", "name": "Unsupported"},
            event_type="supplier.partner.delete",
        )
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(
            self.env["res.partner"].sudo().search_count([("ref", "=", "LUMIVARA-SUP-CI-UNSUPPORTED")]),
            0,
        )
