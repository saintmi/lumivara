# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraBatchDisposal(Document):
    def validate(self):
        if not frappe.db.exists("Batch", self.batch):
            frappe.throw(frappe._("Select an existing ERPNext Batch."))
        if not self.item_code:
            self.item_code = frappe.db.get_value("Batch", self.batch, "item")
        if not self.quantity or self.quantity <= 0:
            frappe.throw(frappe._("Disposal quantity must be greater than zero."))
        self._validate_stock_entry_evidence()
        if self.disposal_reason == "Other" and not (self.notes or "").strip():
            frappe.throw(frappe._("Explain the disposal reason when selecting Other."))
        self.authorized_by = frappe.session.user
        if self.disposal_certificate:
            file_doc = frappe.get_doc("File", {"file_url": self.disposal_certificate})
            if not file_doc.is_private:
                file_doc.is_private = 1
                file_doc.save(ignore_permissions=True)

    def _validate_stock_entry_evidence(self):
        """Disposal requires a submitted Material Issue Stock Entry covering the batch.

        Lumivara itself never posts stock; the linked Stock Entry is the auditable
        evidence that the physical removal actually happened.
        """
        if not self.stock_entry:
            frappe.throw(frappe._("A Stock Entry evidence is required for batch disposal."))
        entry = frappe.get_doc("Stock Entry", self.stock_entry)
        if entry.docstatus != 1:
            frappe.throw(frappe._("The Stock Entry evidence must be submitted."))
        if entry.purpose != "Material Issue":
            frappe.throw(frappe._("The Stock Entry evidence must be a Material Issue."))
        for row in entry.items or []:
            if row.get("batch_no") == self.batch:
                return
            bundle_name = row.get("serial_and_batch_bundle")
            if bundle_name:
                bundle = frappe.get_doc("Serial and Batch Bundle", bundle_name)
                if any(entry_row.batch_no == self.batch for entry_row in bundle.entries or []):
                    return
        frappe.throw(frappe._("The Stock Entry evidence does not contain the disposed batch."))

    def on_submit(self):
        # Evidence record only: the stock movement itself is the linked Stock Entry.
        pass

    def on_cancel(self):
        # Cancelling the evidence does not alter stock or the quality-control state.
        pass
