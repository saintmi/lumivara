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
        if self.service_type == "Preventive Maintenance":
            if not self.pm_schedule:
                frappe.throw(frappe._("Link the PM schedule for a preventive maintenance visit."))
            schedule = frappe.get_doc("Lumivara PM Schedule", self.pm_schedule)
            if schedule.equipment != self.equipment or not schedule.is_active:
                frappe.throw(frappe._("The PM schedule must be active and belong to this equipment."))
            if self.result == "Completed" and not self.next_due_date:
                frappe.throw(frappe._("A completed PM visit requires the next due date."))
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

    def on_update(self):
        if self.service_type == "Preventive Maintenance" and self.result == "Completed":
            frappe.db.set_value(
                "Lumivara PM Schedule",
                self.pm_schedule,
                {
                    "last_service_date": self.service_date,
                    "next_due_date": self.next_due_date,
                },
            )
            frappe.db.set_value(
                "Lumivara Equipment Registry",
                self.equipment,
                "next_pm_date",
                self.next_due_date,
            )
