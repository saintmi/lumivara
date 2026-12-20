# ruff: noqa: I001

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
            "width": 105,
        },
        {
            "label": frappe._("Commissioned"),
            "fieldname": "commissioned_on",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Handover"),
            "fieldname": "handover_status",
            "fieldtype": "Data",
            "width": 125,
        },
        {
            "label": frappe._("Required Checks"),
            "fieldname": "required_checklist_items",
            "fieldtype": "Int",
            "width": 95,
        },
        {
            "label": frappe._("Passed Checks"),
            "fieldname": "passed_checklist_items",
            "fieldtype": "Int",
            "width": 95,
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
            "width": 85,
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
            "width": 80,
        },
        {
            "label": frappe._("Last Service"),
            "fieldname": "last_service_date",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Service Visits"),
            "fieldname": "service_visit_count",
            "fieldtype": "Int",
            "width": 85,
        },
        {
            "label": frappe._("Next PM"),
            "fieldname": "next_pm_date",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Active PM Schedules"),
            "fieldname": "active_pm_schedules",
            "fieldtype": "Int",
            "width": 100,
        },
        {
            "label": frappe._("Calibration Date"),
            "fieldname": "last_calibration_date",
            "fieldtype": "Date",
            "width": 110,
        },
        {
            "label": frappe._("Calibration Result"),
            "fieldname": "calibration_result",
            "fieldtype": "Data",
            "width": 105,
        },
        {
            "label": frappe._("Calibration Due"),
            "fieldname": "calibration_due_date",
            "fieldtype": "Date",
            "width": 110,
        },
        {
            "label": frappe._("Open Due Alerts"),
            "fieldname": "open_due_alerts",
            "fieldtype": "Int",
            "width": 95,
        },
        {
            "label": frappe._("Next Alert Due"),
            "fieldname": "next_alert_due",
            "fieldtype": "Date",
            "width": 105,
        },
        {
            "label": frappe._("Parts Cost"),
            "fieldname": "lifetime_parts_cost",
            "fieldtype": "Currency",
            "width": 110,
        },
        {
            "label": frappe._("Lifetime Service Cost"),
            "fieldname": "lifetime_service_cost",
            "fieldtype": "Currency",
            "width": 135,
        },
    ]


def _group(rows, fieldname):
    grouped = {}
    for row in rows:
        grouped.setdefault(row.get(fieldname), []).append(row)
    return grouped


def execute(filters=None):
    """Read-only Equipment 360 summary; only completed service visits affect cost totals."""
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
        filters={"equipment": ["in", equipment_names], "result": "Completed"},
        fields=["equipment", "service_date", "service_cost_total", "parts_cost_total"],
        order_by="service_date desc",
        limit=0,
    )
    handovers = frappe.get_all(
        "Lumivara Installation Handover",
        filters={"equipment": ["in", equipment_names]},
        fields=[
            "name",
            "equipment",
            "installed_on",
            "commissioned_on",
            "handover_status",
        ],
        order_by="modified desc",
        limit=0,
    )
    handover_names = [row.name for row in handovers]
    checklist_items = (
        frappe.get_all(
            "Lumivara Commissioning Checklist Item",
            filters={"parent": ["in", handover_names]},
            fields=["parent", "is_required", "result"],
            limit=0,
        )
        if handover_names
        else []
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
            "claim_status": ["in", ["Submitted", "Under Review", "Approved"]],
        },
        fields=["equipment", "name", "claim_status"],
        limit=0,
    )
    contracts = frappe.get_all(
        "Lumivara Service Contract",
        filters={"equipment": ["in", equipment_names], "contract_status": "Active"},
        fields=[
            "equipment",
            "contract_reference",
            "sla_response_hours",
            "start_date",
            "end_date",
        ],
        order_by="end_date desc",
        limit=0,
    )
    schedules = frappe.get_all(
        "Lumivara PM Schedule",
        filters={"equipment": ["in", equipment_names], "is_active": 1},
        fields=["equipment", "next_due_date"],
        order_by="next_due_date asc",
        limit=0,
    )
    calibrations = frappe.get_all(
        "Lumivara Calibration Record",
        filters={"equipment": ["in", equipment_names]},
        fields=[
            "equipment",
            "calibration_date",
            "next_due_date",
            "result",
            "certificate_number",
        ],
        order_by="calibration_date desc",
        limit=0,
    )
    alerts = frappe.get_all(
        "Lumivara Equipment Due Alert",
        filters={"equipment": ["in", equipment_names], "status": "Open"},
        fields=["equipment", "due_type", "due_date"],
        order_by="due_date asc",
        limit=0,
    )

    visits_by = _group(visits, "equipment")
    handovers_by = _group(handovers, "equipment")
    checklist_by_handover = _group(checklist_items, "parent")
    warranties_by = _group(warranties, "equipment")
    claims_by = _group(claims, "equipment")
    contracts_by = _group(contracts, "equipment")
    schedules_by = _group(schedules, "equipment")
    calibrations_by = _group(calibrations, "equipment")
    alerts_by = _group(alerts, "equipment")
    today = frappe.utils.getdate()
    data = []

    for equipment in equipment_rows:
        name = equipment.name
        equipment_visits = visits_by.get(name, [])
        equipment_handovers = handovers_by.get(name, [])
        equipment_warranties = warranties_by.get(name, [])
        equipment_contracts = contracts_by.get(name, [])
        equipment_schedules = schedules_by.get(name, [])
        equipment_calibrations = calibrations_by.get(name, [])
        equipment_alerts = alerts_by.get(name, [])

        active_warranty = next(
            (
                row
                for row in equipment_warranties
                if row.warranty_status == "Active"
                and row.warranty_start
                and row.warranty_end
                and frappe.utils.getdate(row.warranty_start) <= today
                and frappe.utils.getdate(row.warranty_end) >= today
            ),
            None,
        )
        latest_warranty = equipment_warranties[0] if equipment_warranties else None
        active_contract = next(
            (
                row
                for row in equipment_contracts
                if row.start_date
                and row.end_date
                and frappe.utils.getdate(row.start_date) <= today
                and frappe.utils.getdate(row.end_date) >= today
            ),
            None,
        )
        latest_handover = equipment_handovers[0] if equipment_handovers else None
        handover_checklist = (
            checklist_by_handover.get(latest_handover.name, []) if latest_handover else []
        )
        required_checks = [item for item in handover_checklist if item.is_required]
        latest_calibration = equipment_calibrations[0] if equipment_calibrations else None
        latest_service = equipment_visits[0] if equipment_visits else None
        next_pm = min(
            (row.next_due_date for row in equipment_schedules if row.next_due_date),
            default=equipment.next_pm_date,
        )
        next_alert = min(
            (row.due_date for row in equipment_alerts if row.due_date),
            default=None,
        )
        parts_cost = sum(float(row.parts_cost_total or 0) for row in equipment_visits)
        service_cost = sum(float(row.service_cost_total or 0) for row in equipment_visits)

        row = {
            "equipment": name,
            "serial_no": equipment.serial_no,
            "item_code": equipment.item_code,
            "customer": equipment.customer,
            "installation_site": equipment.installation_site,
            "equipment_status": equipment.equipment_status,
            "commissioned_on": (
                latest_handover.commissioned_on if latest_handover else equipment.commissioned_on
            ),
            "handover_status": latest_handover.handover_status
            if latest_handover
            else "Not Recorded",
            "required_checklist_items": len(required_checks),
            "passed_checklist_items": sum(1 for item in required_checks if item.result == "Pass"),
            "warranty_end": active_warranty.warranty_end
            if active_warranty
            else latest_warranty.warranty_end
            if latest_warranty
            else equipment.warranty_until,
            "warranty_status": active_warranty.warranty_status
            if active_warranty
            else latest_warranty.warranty_status
            if latest_warranty
            else "Not Registered",
            "open_claims": len(claims_by.get(name, [])),
            "active_contract": active_contract.contract_reference if active_contract else "",
            "sla_response_hours": active_contract.sla_response_hours if active_contract else None,
            "last_service_date": latest_service.service_date if latest_service else None,
            "service_visit_count": len(equipment_visits),
            "next_pm_date": next_pm,
            "active_pm_schedules": len(equipment_schedules),
            "last_calibration_date": latest_calibration.calibration_date
            if latest_calibration
            else None,
            "calibration_result": latest_calibration.result if latest_calibration else "",
            "calibration_due_date": (
                latest_calibration.next_due_date
                if latest_calibration
                else equipment.calibration_due_date
            ),
            "open_due_alerts": len(equipment_alerts),
            "next_alert_due": next_alert,
            "lifetime_parts_cost": parts_cost,
            "lifetime_service_cost": service_cost,
        }

        if filters.get("due_only"):
            due_values = [
                value for value in (next_pm, row["calibration_due_date"], next_alert) if value
            ]
            if not any(frappe.utils.getdate(value) <= today for value in due_values):
                continue
        data.append(row)

    return _columns(), data
