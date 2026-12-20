# ruff: noqa: I001

from datetime import timedelta

import frappe


def _columns():
    return [
        {
            "label": frappe._("Equipment"),
            "fieldname": "equipment",
            "fieldtype": "Link",
            "options": "Lumivara Equipment Registry",
            "width": 140,
        },
        {
            "label": frappe._("Serial No"),
            "fieldname": "serial_no",
            "fieldtype": "Data",
            "width": 130,
        },
        {
            "label": frappe._("Item"),
            "fieldname": "item_code",
            "fieldtype": "Link",
            "options": "Item",
            "width": 130,
        },
        {
            "label": frappe._("Customer"),
            "fieldname": "customer",
            "fieldtype": "Link",
            "options": "Customer",
            "width": 150,
        },
        {
            "label": frappe._("Site"),
            "fieldname": "installation_site",
            "fieldtype": "Data",
            "width": 160,
        },
        {
            "label": frappe._("Status"),
            "fieldname": "equipment_status",
            "fieldtype": "Data",
            "width": 110,
        },
        {
            "label": frappe._("Commissioned"),
            "fieldname": "commissioned_on",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Warranty End"),
            "fieldname": "warranty_end",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Warranty Status"),
            "fieldname": "warranty_status",
            "fieldtype": "Data",
            "width": 110,
        },
        {
            "label": frappe._("Open Claims"),
            "fieldname": "open_claims",
            "fieldtype": "Int",
            "width": 90,
        },
        {
            "label": frappe._("Active Contract"),
            "fieldname": "active_contract",
            "fieldtype": "Data",
            "width": 130,
        },
        {
            "label": frappe._("SLA Hours"),
            "fieldname": "sla_response_hours",
            "fieldtype": "Float",
            "width": 85,
        },
        {
            "label": frappe._("Last Service"),
            "fieldname": "last_service_date",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Next PM"),
            "fieldname": "next_pm_date",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Calibration Due"),
            "fieldname": "calibration_due_date",
            "fieldtype": "Date",
            "width": 110,
        },
        {
            "label": frappe._("Lifetime Service Cost"),
            "fieldname": "lifetime_service_cost",
            "fieldtype": "Currency",
            "width": 135,
        },
    ]


def execute(filters=None):
    """Read-only installed-base summary across equipment, warranty, claims and service."""
    filters = frappe._dict(filters or {})
    equipment_filters = {}
    for field in ("customer", "equipment_status", "installation_site"):
        if filters.get(field):
            equipment_filters[field] = filters[field]

    equipment_rows = frappe.get_all(
        "Lumivara Equipment Registry",
        filters=equipment_filters,
        fields=[
            "name",
            "serial_no",
            "item_code",
            "customer",
            "installation_site",
            "equipment_status",
            "commissioned_on",
            "warranty_until",
            "next_pm_date",
            "calibration_due_date",
        ],
        order_by="customer asc, installation_site asc, serial_no asc",
        limit=0,
    )
    if not equipment_rows:
        return _columns(), []

    equipment_names = [row.name for row in equipment_rows]
    visits = frappe.get_all(
        "Lumivara Equipment Service Visit",
        filters={"equipment": ["in", equipment_names]},
        fields=["equipment", "service_date", "service_cost_total"],
        order_by="service_date desc",
        limit=0,
    )
    warranties = frappe.get_all(
        "Lumivara Warranty Registration",
        filters={"equipment": ["in", equipment_names]},
        fields=["equipment", "warranty_start", "warranty_end", "warranty_status"],
        order_by="warranty_end desc",
        limit=0,
    )
    claims = frappe.get_all(
        "Lumivara Warranty Claim",
        filters={
            "equipment": ["in", equipment_names],
            "claim_status": ["not in", ["Rejected", "Completed"]],
        },
        fields=["equipment", "name"],
        limit=0,
    )
    contracts = frappe.get_all(
        "Lumivara Service Contract",
        filters={"equipment": ["in", equipment_names], "contract_status": "Active"},
        fields=["equipment", "contract_reference", "sla_response_hours"],
        limit=0,
    )

    visit_by_equipment = {}
    for visit in visits:
        aggregate = visit_by_equipment.setdefault(
            visit.equipment,
            {"last_service_date": visit.service_date, "lifetime_service_cost": 0},
        )
        aggregate["lifetime_service_cost"] += float(visit.service_cost_total or 0)

    warranty_by_equipment = {}
    today = frappe.utils.getdate()
    for warranty in warranties:
        if (
            warranty.warranty_status == "Active"
            and frappe.utils.getdate(warranty.warranty_start) <= today
            and frappe.utils.getdate(warranty.warranty_end) >= today
            and warranty.equipment not in warranty_by_equipment
        ):
            warranty_by_equipment[warranty.equipment] = warranty

    claims_by_equipment = {}
    for claim in claims:
        claims_by_equipment[claim.equipment] = claims_by_equipment.get(claim.equipment, 0) + 1
    contract_by_equipment = {row.equipment: row for row in contracts}

    data = []
    for equipment in equipment_rows:
        warranty = warranty_by_equipment.get(equipment.name)
        contract = contract_by_equipment.get(equipment.name)
        visit = visit_by_equipment.get(equipment.name, {})
        row = {
            "equipment": equipment.name,
            "serial_no": equipment.serial_no,
            "item_code": equipment.item_code,
            "customer": equipment.customer,
            "installation_site": equipment.installation_site,
            "equipment_status": equipment.equipment_status,
            "commissioned_on": equipment.commissioned_on,
            "warranty_end": warranty.warranty_end if warranty else equipment.warranty_until,
            "warranty_status": warranty.warranty_status if warranty else "Not Registered",
            "open_claims": claims_by_equipment.get(equipment.name, 0),
            "active_contract": contract.contract_reference if contract else "",
            "sla_response_hours": contract.sla_response_hours if contract else None,
            "last_service_date": visit.get("last_service_date"),
            "next_pm_date": equipment.next_pm_date,
            "calibration_due_date": equipment.calibration_due_date,
            "lifetime_service_cost": visit.get("lifetime_service_cost", 0),
        }
        if filters.get("due_only"):
            horizon = today + timedelta(
                days=int(frappe.conf.get("lumivara_equipment_alert_days") or 30)
            )
            due_dates = [
                frappe.utils.getdate(value)
                for value in (equipment.next_pm_date, equipment.calibration_due_date)
                if value
            ]
            if not due_dates or min(due_dates) > horizon:
                continue
        data.append(row)

    return _columns(), data
