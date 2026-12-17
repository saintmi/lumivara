# Ruff's import sorter misorders Frappe's root and model submodule imports.
# Keep the conventional Frappe import style used by app controllers.
# ruff: noqa: I001

import hashlib
import json

import frappe
from frappe.model.document import Document


ALLOWED_REFERENCE_DOCTYPES = frozenset(
    {"Company", "Customer", "Item", "Supplier", "UOM", "Warehouse"}
)


class LumivaraExternalIdentifier(Document):
    def validate(self):
        self.source_system = (self.source_system or "").strip()
        self.external_id = (self.external_id or "").strip()
        self.reference_name = (self.reference_name or "").strip()

        if not self.source_system:
            frappe.throw(frappe._("Source System is required."))

        if not self.external_id:
            frappe.throw(frappe._("External ID is required."))

        if self.reference_doctype not in ALLOWED_REFERENCE_DOCTYPES:
            frappe.throw(frappe._("Reference DocType is not an allowed master-data type."))

        if not frappe.db.exists(self.reference_doctype, self.reference_name):
            frappe.throw(frappe._("The referenced internal record does not exist."))

        identity = json.dumps(
            [self.source_system, self.external_id],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        self.external_key = hashlib.sha256(identity.encode("utf-8")).hexdigest()

        duplicate = frappe.db.exists(
            "Lumivara External Identifier",
            {
                "external_key": self.external_key,
                "name": ["!=", self.name or ""],
            },
        )
        if duplicate:
            frappe.throw(
                frappe._("External ID {0} already exists for source system {1}.").format(
                    self.external_id, self.source_system
                )
            )
