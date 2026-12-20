# ruff: noqa: I001

import frappe
from frappe.utils import flt
from frappe.model.document import Document

from lumivara.equipment_service.doctype.lumivara_pm_schedule.lumivara_pm_schedule import (
    sync_equipment_next_pm_date,
)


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
        contract = None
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
        elif self.pm_included:
            frappe.throw(
                frappe._("Only preventive maintenance visits can consume included PM visits.")
            )

        if self.pm_included:
            if not contract:
                frappe.throw(
                    frappe._("An included PM visit must be linked to an active service contract.")
                )
            # Serialize consumption of the contract's included PM allowance.
            locked_contract = frappe.db.sql(
                "SELECT included_pm_visits FROM `tabLumivara Service Contract` "
                "WHERE name = %s FOR UPDATE",
                (self.service_contract,),
                as_dict=True,
            )
            allowance = int(locked_contract[0].included_pm_visits or 0)
            if allowance <= 0:
                frappe.throw(frappe._("This service contract includes no PM visits."))
            # Use a locking/current read after acquiring the contract lock.
            # A normal COUNT uses the transaction snapshot under REPEATABLE READ
            # and can miss a visit committed while this transaction waited.
            allocation_query = (
                "SELECT name FROM `tabLumivara Equipment Service Visit` "
                "WHERE service_contract = %s "
                "AND service_type = %s AND pm_included = 1 AND result = %s"
            )
            allocation_values = [
                self.service_contract,
                "Preventive Maintenance",
                "Completed",
            ]
            if self.name:
                allocation_query += " AND name != %s"
                allocation_values.append(self.name)
            used_rows = frappe.db.sql(
                allocation_query + " FOR UPDATE",
                tuple(allocation_values),
                as_dict=True,
            )
            if len(used_rows) >= allowance:
                frappe.throw(
                    frappe._("The included PM visit allowance for this contract has been used.")
                )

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
            sync_equipment_next_pm_date(self.equipment)

    @staticmethod
    def _validate_service_parts(doc):
        parts_cost = 0
        existing_allocations = {}
        current_allocations = {}
        service_parts = _child_rows(doc, "service_parts")
        # Acquire parent locks in a stable order to prevent deadlocks when a
        # service visit consumes parts from multiple Material Issues.
        for stock_entry_name in sorted({line.stock_entry for line in service_parts}):
            frappe.db.sql(
                "SELECT name FROM `tabStock Entry` WHERE name = %s FOR UPDATE",
                (stock_entry_name,),
            )

        for line in service_parts:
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
            if detail.item_code != line.item_code or detail.s_warehouse != line.warehouse:
                frappe.throw(
                    frappe._("Spare-part item or warehouse does not match the Material Issue.")
                )

            if detail.name not in existing_allocations:
                allocation_query = (
                    "SELECT qty FROM `tabLumivara Service Part Consumption` "
                    "WHERE stock_entry_detail = %s"
                )
                allocation_values = [detail.name]
                if doc.name:
                    allocation_query += " AND parent != %s"
                    allocation_values.append(doc.name)
                # Locking reads use the latest committed state under MariaDB
                # REPEATABLE READ, unlike a normal snapshot-based get_all().
                allocated_rows = frappe.db.sql(
                    allocation_query + " FOR UPDATE",
                    tuple(allocation_values),
                    as_dict=True,
                )
                existing_allocations[detail.name] = sum(flt(row.qty) for row in allocated_rows)
                current_allocations[detail.name] = 0

            requested_total = (
                existing_allocations[detail.name] + current_allocations[detail.name] + flt(line.qty)
            )
            if requested_total > flt(detail.qty):
                frappe.throw(
                    frappe._(
                        "Total service-part consumption cannot exceed the submitted Material Issue quantity."
                    )
                )
            current_allocations[detail.name] += flt(line.qty)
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
