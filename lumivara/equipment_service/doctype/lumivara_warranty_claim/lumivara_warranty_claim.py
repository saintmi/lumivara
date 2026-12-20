# ruff: noqa: I001

import frappe
from frappe.model.document import Document

CLAIM_TRANSITIONS = {
    "Draft": {"Submitted"},
    "Submitted": {"Under Review"},
    "Under Review": {"Approved", "Rejected"},
    "Approved": {"Completed"},
    "Rejected": set(),
    "Completed": set(),
}
CLAIM_APPROVER_ROLES = {"Maintenance Manager", "System Manager"}


def _previous_doc(doc):
    getter = getattr(doc, "get_doc_before_save", None)
    return getter() if callable(getter) else None


def _active_contract_for_claim(equipment, claim_date):
    rows = frappe.get_all(
        "Lumivara Service Contract",
        filters={
            "equipment": equipment,
            "contract_status": "Active",
            "start_date": ["<=", claim_date],
            "end_date": [">=", claim_date],
        },
        fields=["name", "sla_response_hours"],
        order_by="start_date desc",
        limit=1,
    )
    return rows[0] if rows else None


class LumivaraWarrantyClaim(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Warranty Registration", self.warranty_registration):
            frappe.throw(frappe._("Select an existing warranty registration."))
        warranty = frappe.get_doc("Lumivara Warranty Registration", self.warranty_registration)
        today = frappe.utils.getdate(self.claim_date)
        if (
            warranty.warranty_status != "Active"
            or today < frappe.utils.getdate(warranty.warranty_start)
            or today > frappe.utils.getdate(warranty.warranty_end)
        ):
            frappe.throw(frappe._("The claim date is outside the active warranty period."))

        previous = _previous_doc(self)
        if not previous:
            if self.claim_status != "Draft":
                frappe.throw(frappe._("A new warranty claim must start in Draft."))
            if not self.sla_started_on:
                self.sla_started_on = frappe.utils.now_datetime()
            contract = _active_contract_for_claim(warranty.equipment, self.claim_date)
            if contract:
                self.sla_due_on = frappe.utils.add_to_date(
                    self.sla_started_on,
                    hours=float(contract.sla_response_hours),
                    as_datetime=True,
                )
                self.sla_response_status = "Pending"
            else:
                self.sla_due_on = None
                self.sla_response_status = "Not Applicable"
        else:
            if previous.claim_status in ("Rejected", "Completed"):
                frappe.throw(frappe._("Rejected or completed warranty claims are immutable."))
            if self.claim_status != previous.claim_status:
                allowed = CLAIM_TRANSITIONS.get(previous.claim_status, set())
                if self.claim_status not in allowed:
                    frappe.throw(frappe._("Invalid warranty claim status transition."))
            if self.claim_status == "Under Review" and not self.first_response_on:
                self.first_response_on = frappe.utils.now_datetime()
                self.first_response_by = frappe.session.user
                if self.sla_due_on:
                    self.sla_response_status = (
                        "Within SLA"
                        if frappe.utils.get_datetime(self.first_response_on)
                        <= frappe.utils.get_datetime(self.sla_due_on)
                        else "Breached"
                    )
                else:
                    self.sla_response_status = "Not Applicable"

        if self.evidence_file:
            file_doc = frappe.get_doc("File", {"file_url": self.evidence_file})
            if not file_doc.is_private:
                file_doc.is_private = 1
                file_doc.save(ignore_permissions=True)

        if self.claim_status in ("Approved", "Rejected"):
            if not CLAIM_APPROVER_ROLES.intersection(frappe.get_roles()):
                frappe.throw(
                    frappe._("Only Maintenance Manager or System Manager may decide a claim.")
                )
            self.reviewed_by = frappe.session.user
            self.reviewed_on = frappe.utils.now_datetime()
        if self.claim_status == "Completed":
            if not self.service_visit or not self.resolution_notes:
                frappe.throw(
                    frappe._("A completed claim requires a service visit and resolution notes.")
                )
            visit_equipment = frappe.db.get_value(
                "Lumivara Equipment Service Visit", self.service_visit, "equipment"
            )
            warranty_equipment = frappe.db.get_value(
                "Lumivara Warranty Registration", self.warranty_registration, "equipment"
            )
            if visit_equipment != warranty_equipment:
                frappe.throw(
                    frappe._("The linked service visit must belong to the claimed equipment.")
                )
