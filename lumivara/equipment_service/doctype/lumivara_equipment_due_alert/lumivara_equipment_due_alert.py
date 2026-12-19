# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraEquipmentDueAlert(Document):
    def validate(self):
        if self.status == "Resolved":
            if not self.resolved_on:
                self.resolved_on = frappe.utils.now_datetime()
            if not self.resolved_by:
                self.resolved_by = frappe.session.user
        elif self.status == "Open":
            self.resolved_on = None
            self.resolved_by = None
