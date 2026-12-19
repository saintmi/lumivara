# ruff: noqa: I001

import frappe
from frappe.model.document import Document


class LumivaraServiceContract(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Equipment Registry", self.equipment):
            frappe.throw(frappe._("Select an existing equipment registry record."))
        equipment = frappe.get_doc("Lumivara Equipment Registry", self.equipment)
        if equipment.equipment_status == "Retired":
            frappe.throw(frappe._("A service contract cannot be activated for retired equipment."))
        if self.end_date < self.start_date:
            frappe.throw(frappe._("Contract end date cannot precede its start date."))
        if self.sla_response_hours <= 0:
            frappe.throw(frappe._("SLA response hours must be greater than zero."))
        if self.included_pm_visits < 0:
            frappe.throw(frappe._("Included PM visits cannot be negative."))
        if self.contract_status == "Active":
            if frappe.utils.getdate(self.end_date) < frappe.utils.getdate():
                frappe.throw(frappe._("An expired contract cannot be activated."))
            other_contracts = frappe.get_all(
                "Lumivara Service Contract",
                filters={"equipment": self.equipment, "contract_status": "Active"},
                fields=["name", "start_date", "end_date"],
                limit=0,
            )
            for other in other_contracts:
                if other.name == self.name:
                    continue
                if frappe.utils.getdate(self.start_date) <= frappe.utils.getdate(
                    other.end_date
                ) and frappe.utils.getdate(self.end_date) >= frappe.utils.getdate(other.start_date):
                    frappe.throw(
                        frappe._(
                            "Active service contract dates cannot overlap for the same equipment."
                        )
                    )
