# ruff: noqa: I001

import hashlib
import json
import re

import frappe
from frappe.model.document import Document


PREPARER_ROLES = {"Accounts User", "Accounts Manager", "System Manager"}
APPROVER_ROLES = {"Accounts Manager", "System Manager"}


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
            if previous_status == "Exported":
                mutable_system_fields = {"modified", "modified_by", "owner", "docstatus"}
                for field in self.meta.fields:
                    fieldname = field.fieldname
                    if not fieldname or fieldname in mutable_system_fields:
                        continue
                    if self.get(fieldname) != previous.get(fieldname):
                        frappe.throw(
                            frappe._("Exported tax artifacts are immutable; create a new artifact.")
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

            if self.status == "Ready for Review":
                if not PREPARER_ROLES.intersection(frappe.get_roles()):
                    frappe.throw(
                        frappe._(
                            "Only Accounts User, Accounts Manager or System Manager may submit an artifact for review."
                        )
                    )
            elif self.status in ("Approved for Export", "Rejected", "Exported"):
                if not APPROVER_ROLES.intersection(frappe.get_roles()):
                    frappe.throw(
                        frappe._(
                            "Only Accounts Manager or System Manager may approve, reject or record export."
                        )
                    )

        self.payload_sha256 = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        if self.status == "Approved for Export":
            if previous_status == "Approved for Export" and previous:
                self.approved_by = previous.approved_by
                self.approved_on = previous.approved_on
            else:
                self.approved_by = frappe.session.user
                self.approved_on = frappe.utils.now_datetime()
        elif self.status == "Exported":
            if not self.export_reference or not self.exported_on:
                frappe.throw(
                    frappe._(
                        "Record the manual Coretax upload reference and date before marking Exported."
                    )
                )
            if previous and previous_status == "Approved for Export":
                self.approved_by = previous.approved_by
                self.approved_on = previous.approved_on
        else:
            self.approved_by = None
            self.approved_on = None

        if self.status == "Rejected" and not (self.rejection_reason or "").strip():
            frappe.throw(frappe._("A rejection reason is required."))

    def on_submit(self):
        # The queue records a manually prepared/approved artifact. No Coretax API,
        # portal automation, tax filing or accounting posting is invoked.
        pass
