from odoo import fields, models


class LumivaraIntegrationEvent(models.Model):
    _name = "lumivara.integration.event"
    _description = "Lumivara Integration Event"
    _order = "received_at desc"

    idempotency_key = fields.Char(required=True, index=True, copy=False)
    division = fields.Selection(
        [("supplier_alkes", "Supplier Alkes"), ("cadas", "CADAS")],
        required=True,
        index=True,
    )
    event_type = fields.Char(required=True, index=True)
    payload_sha256 = fields.Char(required=True, size=64, copy=False)
    state = fields.Selection(
        [("processing", "Processing"), ("done", "Done"), ("failed", "Failed")],
        required=True,
        default="processing",
        index=True,
    )
    odoo_model = fields.Char()
    odoo_record_id = fields.Integer()
    response_json = fields.Json()
    received_at = fields.Datetime(required=True, default=fields.Datetime.now)

    _sql_constraints = [
        (
            "lumivara_event_idempotency_unique",
            "unique(idempotency_key)",
            "An idempotency key can only be accepted once.",
        ),
    ]
