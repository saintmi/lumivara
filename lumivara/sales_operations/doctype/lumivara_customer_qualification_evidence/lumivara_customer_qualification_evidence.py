# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraCustomerQualificationEvidence(Document):
    def validate(self):
        previous = self.get_doc_before_save()
        if previous and previous.review_status == "Verified":
            source_fields = (
                "customer",
                "evidence_type",
                "reference_no",
                "attachment",
                "issued_on",
                "expires_on",
            )
            if any(getattr(self, field) != getattr(previous, field) for field in source_fields):
                self.review_status = "Pending Review"
                self.reviewed_by = None
                self.reviewed_on = None

        if self.issued_on and self.expires_on and self.expires_on < self.issued_on:
            frappe.throw(frappe._("Evidence expiry date cannot precede its issue date."))

        if self.review_status == "Verified":
            if not self.reviewed_by:
                self.reviewed_by = frappe.session.user
            if not self.reviewed_on:
                self.reviewed_on = frappe.utils.now_datetime()

        if self.review_status == "Rejected" and not (self.review_notes or "").strip():
            frappe.throw(frappe._("A review note is required when evidence is rejected."))

    def on_submit(self):
        # Evidence is retained for review; no customer qualification or order blocking
        # policy is inferred or enforced by this record.
        pass
