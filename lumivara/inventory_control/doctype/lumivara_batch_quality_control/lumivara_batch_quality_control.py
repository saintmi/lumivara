# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraBatchQualityControl(Document):
    def validate(self):
        if not frappe.db.exists("Batch", self.batch):
            frappe.throw(frappe._("Select an existing ERPNext Batch."))

        previous = self.get_doc_before_save()
        previous_status = previous.status if previous else None
        status_changed = self.status != previous_status
        if (
            status_changed
            and self.status != "Pending Review"
            and not {"Stock Manager", "System Manager"}.intersection(frappe.get_roles())
        ):
            frappe.throw(
                frappe._("Only Stock Manager or System Manager may release or hold a batch.")
            )

        if self.status in ("Quarantined", "Recalled") and not (self.reason or "").strip():
            frappe.throw(frappe._("A reason is required for quarantine or recall."))

        if status_changed and self.status != "Pending Review":
            self.reviewed_by = frappe.session.user
            self.reviewed_on = frappe.utils.now_datetime()

        if status_changed and self.status == "Released" and not (self.review_notes or "").strip():
            frappe.throw(frappe._("A review note is required to release a batch."))
