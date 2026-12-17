# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraEquipmentRegistry(Document):
    def validate(self):
        if not frappe.db.exists("Serial No", self.serial_no):
            frappe.throw(
                frappe._(
                    "Select an existing ERPNext Serial No. This registry does not create serial masters."
                )
            )
        serial = frappe.get_doc("Serial No", self.serial_no)
        self.item_code = serial.item_code
        if self.warranty_until and self.commissioned_on:
            if self.warranty_until < self.commissioned_on:
                frappe.throw(frappe._("Warranty end date cannot precede commissioning date."))
        if self.equipment_status in ("Installed", "In Service") and not self.commissioned_on:
            frappe.throw(frappe._("Commissioning date is required for installed equipment."))
