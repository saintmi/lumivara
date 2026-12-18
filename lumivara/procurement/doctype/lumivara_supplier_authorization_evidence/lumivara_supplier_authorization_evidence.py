# ruff: noqa: I001

import frappe
from frappe.model.document import Document

REVIEW_ROLES = {"Purchase Manager", "System Manager"}


class LumivaraSupplierAuthorizationEvidence(Document):
    def validate(self):
        previous = self.get_doc_before_save()
        previous_status = previous.review_status if previous else None

        if previous and previous_status == "Verified":
            source_fields = (
                "supplier",
                "authorization_type",
                "product_reference",
                "reference_no",
                "attachment",
                "issued_on",
                "expires_on",
            )
            if any(getattr(self, field) != getattr(previous, field) for field in source_fields):
                self.review_status = "Pending Review"
                self.reviewed_by = None
                self.reviewed_on = None
                previous_status = "Pending Review"

        if self.review_status in ("Verified", "Rejected") and self.review_status != previous_status:
            if not REVIEW_ROLES.intersection(frappe.get_roles()):
                frappe.throw(
                    frappe._(
                        "Only Purchase Manager or System Manager may verify or reject "
                        "authorization evidence."
                    )
                )

        if self.issued_on and self.expires_on and self.expires_on < self.issued_on:
            frappe.throw(frappe._("Authorization expiry date cannot precede its issue date."))

        if self.review_status == "Verified":
            if previous_status == "Verified" and previous:
                # Preserve server-recorded provenance; never accept client edits.
                self.reviewed_by = previous.reviewed_by
                self.reviewed_on = previous.reviewed_on
            else:
                self.reviewed_by = frappe.session.user
                self.reviewed_on = frappe.utils.now_datetime()
        else:
            self.reviewed_by = None
            self.reviewed_on = None

        if self.review_status == "Rejected" and not (self.review_notes or "").strip():
            frappe.throw(
                frappe._("A review note is required when authorization evidence is rejected.")
            )

    def on_submit(self):
        # Evidence register only: no supplier qualification policy is inferred or enforced.
        pass
