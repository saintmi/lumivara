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
        if previous:
            source_fields = ("artifact_type", "tax_period", "schema_version", "payload_json")
            source_changed = any(
                getattr(self, field) != getattr(previous, field) for field in source_fields
            )
            if source_changed and previous_status in ("Approved for Export", "Exported"):
                frappe.throw(
                    frappe._(
                        "Approved or exported tax artifacts are immutable; create a new artifact."
                    )
                )
            if source_changed and previous_status in ("Ready for Review", "Rejected"):
                self.status = "Draft"
                previous_status = "Draft"
        allowed_transitions = {
            "Draft": {"Ready for Review"},
            "Ready for Review": {"Approved for Export", "Rejected"},
            "Approved for Export": {"Exported", "Rejected"},
            "Exported": set(),
            "Rejected": set(),
        }
        if previous_status is None and self.status != "Draft":
            frappe.throw(frappe._("New tax artifacts must start in Draft."))
        if previous_status and self.status != previous_status:
            if self.status not in allowed_transitions.get(previous_status, set()):
                frappe.throw(frappe._("This tax artifact status transition is not allowed."))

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

        if (
            self.status in ("Approved for Export", "Exported", "Rejected")
            and self.status != previous_status
            and not {"Accounts Manager", "System Manager"}.intersection(frappe.get_roles())
        ):
            frappe.throw(
                frappe._("Only Accounts Manager or System Manager may approve or record export.")
            )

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
