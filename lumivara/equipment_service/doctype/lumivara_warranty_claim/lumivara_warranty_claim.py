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

        previous = self.get_doc_before_save()
        if not previous:
            if self.claim_status != "Draft":
                frappe.throw(frappe._("A new warranty claim must start in Draft."))
            return
        if previous.claim_status in ("Rejected", "Completed"):
            frappe.throw(frappe._("Rejected or completed warranty claims are immutable."))
        if self.claim_status != previous.claim_status:
            allowed = CLAIM_TRANSITIONS.get(previous.claim_status, set())
            if self.claim_status not in allowed:
                frappe.throw(frappe._("Invalid warranty claim status transition."))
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
        if self.evidence_file:
            file_doc = frappe.get_doc("File", {"file_url": self.evidence_file})
            if not file_doc.is_private:
                file_doc.is_private = 1
                file_doc.save(ignore_permissions=True)
