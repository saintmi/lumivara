# ruff: noqa: I001

import frappe
from frappe.model.document import Document


def sync_equipment_next_pm_date(equipment):
    schedules = frappe.get_all(
        "Lumivara PM Schedule",
        filters={"equipment": equipment, "is_active": 1},
        fields=["next_due_date"],
        order_by="next_due_date asc",
        limit=1,
    )
    next_due_date = schedules[0].next_due_date if schedules else None
    frappe.db.set_value(
        "Lumivara Equipment Registry",
        equipment,
        "next_pm_date",
        next_due_date,
    )
    return next_due_date


class LumivaraPMSchedule(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Equipment Registry", self.equipment):
            frappe.throw(frappe._("Select an existing equipment registry record."))
        equipment = frappe.get_doc("Lumivara Equipment Registry", self.equipment)
        if equipment.equipment_status == "Retired" and self.is_active:
            frappe.throw(frappe._("Retired equipment cannot have an active PM schedule."))
        if self.frequency_days <= 0:
            frappe.throw(frappe._("PM interval must be greater than zero."))
        if self.last_service_date and self.next_due_date < self.last_service_date:
            frappe.throw(frappe._("Next PM date cannot precede the last service date."))

    def on_update(self):
        sync_equipment_next_pm_date(self.equipment)
