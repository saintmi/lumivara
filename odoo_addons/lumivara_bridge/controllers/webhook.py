import hashlib
import hmac
import json
import os

from odoo import http
from odoo.http import request


class LumivaraWebhookController(http.Controller):
    @http.route(
        "/api/lumivara/events",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def receive_event(self, **kwargs):
        raw = request.httprequest.get_data(cache=False)
        secret = os.environ.get("ODOO_LUMIVARA_WEBHOOK_SECRET")
        signature = request.httprequest.headers.get("X-Lumivara-Signature", "")
        expected_hash = request.httprequest.headers.get("X-Lumivara-Payload-SHA256", "")
        idempotency_key = request.httprequest.headers.get("Idempotency-Key", "")
        event_type = request.httprequest.headers.get("X-Lumivara-Event-Type", "")
        division = request.httprequest.headers.get("X-Lumivara-Division", "")
        actual_hash = hashlib.sha256(raw).hexdigest()
        signing_message = (
            division + "|" + event_type + "|" + idempotency_key + "|" + actual_hash
        ).encode()
        expected_signature = (
            "sha256=" + hmac.new(secret.encode(), signing_message, hashlib.sha256).hexdigest()
            if secret
            else ""
        )
        if (
            not secret
            or not idempotency_key
            or len(idempotency_key) > 200
            or not hmac.compare_digest(actual_hash, expected_hash)
            or not hmac.compare_digest(expected_signature, signature)
        ):
            return self._response({"error": "invalid_signature_or_envelope"}, 401)
        if division != "supplier_alkes":
            return self._response({"error": "unsupported_division"}, 400)
        try:
            payload = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self._response({"error": "invalid_json"}, 400)
        if not isinstance(payload, dict):
            return self._response({"error": "object_payload_required"}, 400)

        Event = request.env["lumivara.integration.event"].sudo()
        existing = Event.search([("idempotency_key", "=", idempotency_key)], limit=1)
        if existing:
            if (
                existing.payload_sha256 != actual_hash
                or existing.event_type != event_type
                or existing.division != division
            ):
                return self._response({"error": "idempotency_key_payload_conflict"}, 409)
            if existing.state == "done":
                result = dict(existing.response_json or {})
                model = existing.odoo_model or result.get("model")
                record_id = existing.odoo_record_id or result.get("id")
                if not model or not record_id:
                    return self._response(
                        {"error": "existing_event_missing_odoo_reference"}, 422
                    )
                result.update(
                    {
                        "model": model,
                        "id": record_id,
                        "odoo_model": model,
                        "odoo_record_id": record_id,
                        "external_id": f"{model},{record_id}",
                        "payload_sha256": actual_hash,
                    }
                )
                return self._response(result, 200)
            if existing.state == "processing":
                return self._response({"error": "event_already_processing"}, 409)
            event = existing
            event.write({"state": "processing", "response_json": False})
        else:
            event = Event.create(
                {
                    "idempotency_key": idempotency_key,
                    "division": division,
                    "event_type": event_type,
                    "payload_sha256": actual_hash,
                    "state": "processing",
                }
            )
        try:
            result = self._apply_master_data(event_type, payload)
            result.update(
                {
                    "odoo_model": result["model"],
                    "odoo_record_id": result["id"],
                    "external_id": f"{result['model']},{result['id']}",
                    "payload_sha256": actual_hash,
                }
            )
            event.write(
                {
                    "state": "done",
                    "odoo_model": result["model"],
                    "odoo_record_id": result["id"],
                    "response_json": result,
                }
            )
            return self._response(result, 200)
        except ValueError as exc:
            event.write({"state": "failed", "response_json": {"error": str(exc)}})
            return self._response({"error": str(exc)}, 422)

    @staticmethod
    def _apply_master_data(event_type, payload):
        handlers = {
            "supplier.partner.upsert": "supplier",
            "customer.partner.upsert": "customer",
        }
        partner_type = handlers.get(event_type)
        if not partner_type:
            raise ValueError("unsupported_event_type")
        code = str(payload.get("code") or "").strip()
        name = str(payload.get("name") or "").strip()
        if not code or not name:
            raise ValueError("partner_code_and_name_required")
        partner_prefix = "SUP" if partner_type == "supplier" else "CUS"
        partner_ref = f"LUMIVARA-{partner_prefix}-{code}"
        values = {
            "name": name,
            "ref": partner_ref,
            "vat": payload.get("tax_identifier") or False,
            "email": payload.get("email") or False,
            "phone": payload.get("phone") or False,
            "street": payload.get("street") or False,
            "city": payload.get("city") or False,
            "supplier_rank": 1 if partner_type == "supplier" else 0,
            "customer_rank": 1 if partner_type == "customer" else 0,
            "company_type": "company",
        }
        Partner = request.env["res.partner"].sudo()
        partner = Partner.search([("ref", "=", partner_ref)], limit=1)
        if partner:
            partner.write(values)
        else:
            partner = Partner.create(values)
        return {"model": "res.partner", "id": partner.id, "ref": partner_ref}

    @staticmethod
    def _response(payload, status):
        return request.make_response(
            json.dumps(payload, ensure_ascii=False),
            headers=[("Content-Type", "application/json")],
            status=status,
        )
