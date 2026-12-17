# ruff: noqa: I001

import json

import frappe
from frappe.model.document import Document


class LumivaraSalesDocumentIntake(Document):
    def validate(self):
        payload = (self.extracted_payload or "").strip()
        if payload:
            try:
                json.loads(payload)
            except ValueError:
                frappe.throw(frappe._("Extracted Data must be valid JSON."))

        previous = self.get_doc_before_save()
        previous_status = previous.review_status if previous else None
        if previous and previous_status in ("Verified", "Rejected", "Parsed"):
            source_fields = (
                "customer",
                "document_type",
                "source_reference",
                "source_file",
                "extracted_payload",
            )
            if any(getattr(self, field) != getattr(previous, field) for field in source_fields):
                self.review_status = "Pending Review"
                self.reviewed_by = None
                self.reviewed_on = None
                self.review_notes = None
                previous_status = "Pending Review"
        if (
            self.review_status in ("Verified", "Rejected")
            and self.review_status != previous_status
            and not {"Sales Manager", "System Manager"}.intersection(frappe.get_roles())
        ):
            frappe.throw(
                frappe._(
                    "Only Sales Manager or System Manager may verify or reject source documents."
                )
            )

        if self.review_status == "Verified":
            if not self.reviewed_by:
                self.reviewed_by = frappe.session.user
            if not self.reviewed_on:
                self.reviewed_on = frappe.utils.now_datetime()

        if self.review_status == "Rejected" and not (self.review_notes or "").strip():
            frappe.throw(
                frappe._("A review note is required when the source document is rejected.")
            )

    def before_submit(self):
        if self.review_status != "Verified" or not self.reviewed_by or not self.reviewed_on:
            frappe.throw(
                frappe._("Only verified source documents with reviewer evidence may be submitted.")
            )

    def on_submit(self):
        # Intake and extraction review never create a Sales Order, Delivery Note,
        # Sales Invoice, or accounting entry automatically.
        pass
