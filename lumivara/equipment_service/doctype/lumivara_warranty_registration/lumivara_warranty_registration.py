# ruff: noqa: I001

import frappe
from frappe.model.document import Document


def _child_rows(doc, fieldname):
    getter = getattr(doc, "get", None)
    value = getter(fieldname) if callable(getter) else getattr(doc, fieldname, None)
    return value or []


class LumivaraWarrantyRegistration(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Equipment Registry", self.equipment):
            frappe.throw(frappe._("Select an existing equipment registry record."))
        equipment = frappe.get_doc("Lumivara Equipment Registry", self.equipment)
        self.serial_no = equipment.serial_no
        self.item_code = equipment.item_code
        self.customer = equipment.customer

        if not frappe.db.exists("Delivery Note", self.source_delivery_note):
            frappe.throw(frappe._("A submitted source Delivery Note is required."))
        delivery_note = frappe.get_doc("Delivery Note", self.source_delivery_note)
        if delivery_note.docstatus != 1:
            frappe.throw(frappe._("Warranty registration requires a submitted Delivery Note."))
        if delivery_note.customer != self.customer:
            frappe.throw(frappe._("Delivery Note customer must match the registered equipment."))
        if self.item_code and not any(
            row.item_code == self.item_code for row in _child_rows(delivery_note, "items")
        ):
            frappe.throw(frappe._("Delivery Note must contain the registered equipment item."))

        if self.warranty_end < self.warranty_start:
            frappe.throw(frappe._("Warranty end date cannot precede its start date."))
        if self.warranty_status == "Active" and self.warranty_end < frappe.utils.getdate():
            self.warranty_status = "Expired"
