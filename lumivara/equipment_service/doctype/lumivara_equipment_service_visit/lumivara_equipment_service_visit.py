# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraEquipmentServiceVisit(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Equipment Registry", self.equipment):
            frappe.throw(frappe._("Select an existing equipment registry record."))
        equipment = frappe.get_doc("Lumivara Equipment Registry", self.equipment)
        if equipment.equipment_status == "Retired":
            frappe.throw(frappe._("Service visits cannot be added to retired equipment."))
        if self.next_due_date and self.service_date and self.next_due_date < self.service_date:
            frappe.throw(frappe._("Next due date cannot precede the service date."))
        if self.certificate_file:
            file_doc = frappe.get_doc("File", {"file_url": self.certificate_file})
            if not file_doc.is_private:
                file_doc.is_private = 1
                file_doc.save(ignore_permissions=True)

        if (
            self.result == "Completed"
            and self.service_type == "Calibration"
            and not self.certificate_file
        ):
            frappe.throw(
                frappe._("A calibration certificate is required for completed calibration.")
            )
