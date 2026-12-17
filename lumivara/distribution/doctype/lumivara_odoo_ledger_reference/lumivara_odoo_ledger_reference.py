# ruff: noqa: I001

import hashlib
import json

import frappe
from frappe.model.document import Document


class LumivaraOdooLedgerReference(Document):
    def validate(self):
        self.odoo_document_id = (self.odoo_document_id or "").strip()
        if not self.odoo_document_id:
            frappe.throw(frappe._("Odoo Document ID is required."))
        if self.source_doctype not in ("Account Move", "Account Payment"):
            frappe.throw(frappe._("Unsupported Odoo source type."))
        identity = json.dumps(
            [self.source_doctype, self.odoo_document_id],
            separators=(",", ":"),
        )
        self.reference_key = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        duplicate = frappe.db.exists(
            "Lumivara Odoo Ledger Reference",
            {"reference_key": self.reference_key, "name": ["!=", self.name or ""]},
        )
        if duplicate:
            frappe.throw(frappe._("This Odoo document reference is already recorded."))

        if self.payload_sha256 and len(self.payload_sha256) != 64:
            frappe.throw(frappe._("Source snapshot hash must be a SHA-256 hex digest."))
        if self.payload_sha256 and any(
            char not in "0123456789abcdef" for char in self.payload_sha256.lower()
        ):
            frappe.throw(frappe._("Source snapshot hash must be hexadecimal."))

    def on_submit(self):
        # This is an identifier/status mirror only: no ERPNext AR/AP/GL is created.
        pass
