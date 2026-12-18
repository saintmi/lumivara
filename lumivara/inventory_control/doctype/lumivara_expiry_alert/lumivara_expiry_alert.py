# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraExpiryAlert(Document):
    def validate(self):
        if not frappe.db.exists("Batch", self.batch):
            frappe.throw(frappe._("Select an existing ERPNext Batch."))
        previous = self.get_doc_before_save()
        previous_status = previous.status if previous else None
        if self.status != previous_status and self.status == "Acknowledged":
            self.acknowledged_by = frappe.session.user
            self.acknowledged_on = frappe.utils.now_datetime()
