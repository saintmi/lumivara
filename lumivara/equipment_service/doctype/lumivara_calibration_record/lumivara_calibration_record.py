# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraCalibrationRecord(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Equipment Registry", self.equipment):
            frappe.throw(frappe._("Select an existing equipment registry record."))
        equipment = frappe.get_doc("Lumivara Equipment Registry", self.equipment)
        if equipment.equipment_status == "Retired":
            frappe.throw(frappe._("Retired equipment cannot be calibrated."))
        if self.next_due_date < self.calibration_date:
            frappe.throw(frappe._("Next calibration due date cannot precede the calibration date."))
        if self.result == "Pass" and not self.certificate_file:
            frappe.throw(frappe._("A passing calibration requires its certificate file."))
        if self.certificate_file:
            file_doc = frappe.get_doc("File", {"file_url": self.certificate_file})
            if not file_doc.is_private:
                file_doc.is_private = 1
                file_doc.save(ignore_permissions=True)

    def on_update(self):
        if self.result == "Pass":
            frappe.db.set_value(
                "Lumivara Equipment Registry",
                self.equipment,
                "calibration_due_date",
                self.next_due_date,
            )
