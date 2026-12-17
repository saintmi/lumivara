# ruff: noqa: I001

import hashlib
import json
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
        try:
            json.loads(payload)
        except ValueError:
            frappe.throw(frappe._("Source Payload must be valid JSON."))
        previous = self.get_doc_before_save()
        previous_status = previous.status if previous else None
        if self.status == "Approved for Export" and previous_status not in (
            "Ready for Review",
            "Approved for Export",
        ):
            frappe.throw(
                frappe._("Only an artifact marked Ready for Review can be approved for export.")
            )
        if self.status == "Exported" and previous_status != "Approved for Export":
            frappe.throw(frappe._("Only an approved artifact can be marked Exported."))
        self.payload_sha256 = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        if self.status == "Approved for Export":
            if not self.approved_by:
                self.approved_by = frappe.session.user
            if not self.approved_on:
                self.approved_on = frappe.utils.now_datetime()
        if self.status == "Exported":
            if not self.export_reference or not self.exported_on:
                frappe.throw(
                    frappe._(
                        "Record the manual Coretax upload reference and date before marking Exported."
                    )
                )
        if self.status == "Rejected" and not (self.rejection_reason or "").strip():
            frappe.throw(frappe._("A rejection reason is required."))

    def on_submit(self):
        # The queue records a manually prepared/approved artifact. No Coretax API,
        # portal automation, tax filing or accounting posting is invoked.
        pass
