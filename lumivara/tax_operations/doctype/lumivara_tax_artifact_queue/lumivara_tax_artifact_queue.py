# ruff: noqa: I001

import hashlib
import re

import frappe
from frappe.model.document import Document


class LumivaraTaxArtifactQueue(Document):
    def validate(self):
        period = (self.tax_period or "").strip()
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", period):
            frappe.throw(frappe._("Tax Period must use YYYY-MM format."))

        payload = (self.payload_json or "").strip()
        if not payload:
            frappe.throw(frappe._("Source Payload is required."))
        self.payload_sha256 = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        if self.status == "Approved for Export":
            if not self.approved_by:
                self.approved_by = frappe.session.user
            if not self.approved_on:
                self.approved_on = frappe.utils.now_datetime()
        if self.status == "Exported":
            if not self.export_reference or not self.exported_on:
                frappe.throw(
                    frappe._("Record the manual Coretax upload reference and date before marking Exported.")
                )
        if self.status == "Rejected" and not (self.rejection_reason or "").strip():
            frappe.throw(frappe._("A rejection reason is required."))

    def on_submit(self):
        # The queue records a manually prepared/approved artifact. No Coretax API,
        # portal automation, tax filing or accounting posting is invoked.
        pass
