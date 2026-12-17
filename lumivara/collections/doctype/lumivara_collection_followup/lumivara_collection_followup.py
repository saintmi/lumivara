# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraCollectionFollowup(Document):
    def validate(self):
        if self.status == "Closed" and not (self.outcome_notes or "").strip():
            frappe.throw(frappe._("A closing outcome note is required."))
        if self.next_followup_on and self.invoice_due_date:
            if self.next_followup_on < self.invoice_due_date and self.status == "Open":
                frappe.msgprint(
                    frappe._("The next follow-up is scheduled before the invoice due date."),
                    indicator="orange",
                )

    def on_submit(self):
        # Operational follow-up only; never creates or updates AR/AP/GL entries.
        pass
