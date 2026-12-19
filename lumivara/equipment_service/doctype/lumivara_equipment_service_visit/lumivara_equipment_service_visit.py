# ruff: noqa: I001

import frappe
from frappe.utils import flt
from frappe.model.document import Document


def _child_rows(doc, fieldname):
    getter = getattr(doc, "get", None)
    value = getter(fieldname) if callable(getter) else getattr(doc, fieldname, None)
    return value or []


class LumivaraEquipmentServiceVisit(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Equipment Registry", self.equipment):
            frappe.throw(frappe._("Select an existing equipment registry record."))
        equipment = frappe.get_doc("Lumivara Equipment Registry", self.equipment)
        if equipment.equipment_status == "Retired":
            frappe.throw(frappe._("Service visits cannot be added to retired equipment."))
        if self.next_due_date and self.service_date and self.next_due_date < self.service_date:
            frappe.throw(frappe._("Next due date cannot precede the service date."))
        if self.service_contract:
            contract = frappe.get_doc("Lumivara Service Contract", self.service_contract)
            if contract.equipment != self.equipment or contract.contract_status != "Active":
                frappe.throw(
                    frappe._("The service contract must be active and belong to this equipment.")
                )
            if not (
                frappe.utils.getdate(contract.start_date)
                <= frappe.utils.getdate(self.service_date)
                <= frappe.utils.getdate(contract.end_date)
            ):
                frappe.throw(frappe._("Service date is outside the active contract period."))
        LumivaraEquipmentServiceVisit._validate_service_parts(self)
        if self.service_type == "Preventive Maintenance":
            if not self.pm_schedule:
                frappe.throw(frappe._("Link the PM schedule for a preventive maintenance visit."))
            schedule = frappe.get_doc("Lumivara PM Schedule", self.pm_schedule)
            if schedule.equipment != self.equipment or not schedule.is_active:
                frappe.throw(
                    frappe._("The PM schedule must be active and belong to this equipment.")
                )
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

    @staticmethod
    def _validate_service_parts(doc):
        parts_cost = 0
        for line in _child_rows(doc, "service_parts"):
            if flt(line.qty) <= 0:
                frappe.throw(frappe._("Consumed spare-part quantity must be greater than zero."))
            stock_entry = frappe.get_doc("Stock Entry", line.stock_entry)
            if stock_entry.docstatus != 1 or stock_entry.purpose != "Material Issue":
                frappe.throw(frappe._("Spare parts must be backed by a submitted Material Issue."))
            detail = next(
                (
                    row
                    for row in _child_rows(stock_entry, "items")
                    if row.name == line.stock_entry_detail
                ),
                None,
            )
            if not detail:
                frappe.throw(frappe._("Select a valid Stock Entry Detail row."))
            if (
                detail.item_code != line.item_code
                or detail.s_warehouse != line.warehouse
                or flt(line.qty) > flt(detail.qty)
            ):
                frappe.throw(
                    frappe._(
                        "Spare-part item, warehouse or quantity does not match the Material Issue."
                    )
                )
            if doc.name and frappe.db.exists(
                "Lumivara Service Part Consumption",
                {"stock_entry_detail": detail.name, "parent": ["!=", doc.name]},
            ):
                frappe.throw(
                    frappe._("A Material Issue row cannot be consumed by multiple service visits.")
                )
            line.basic_rate = flt(detail.basic_rate)
            line.line_cost = flt(line.qty) * flt(line.basic_rate)
            parts_cost += flt(line.line_cost)

        if flt(doc.labor_hours) < 0 or flt(doc.labor_rate) < 0 or flt(doc.travel_cost) < 0:
            frappe.throw(frappe._("Labor hours, labor rate and travel cost cannot be negative."))
        doc.parts_cost_total = parts_cost
        doc.labor_cost_total = flt(doc.labor_hours) * flt(doc.labor_rate)
        doc.service_cost_total = (
            flt(doc.parts_cost_total) + flt(doc.labor_cost_total) + flt(doc.travel_cost)
        )
