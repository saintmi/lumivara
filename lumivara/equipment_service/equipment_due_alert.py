# ruff: noqa: I001

from datetime import timedelta

import frappe


def generate_equipment_due_alerts(as_of_date=None, alert_days=None):
    """Create idempotent PM/calibration due alerts from equipment registry dates."""
    today = frappe.utils.getdate(as_of_date or frappe.utils.nowdate())
    if alert_days is None:
        alert_days = int(frappe.conf.get("lumivara_equipment_alert_days") or 30)
    horizon = today + timedelta(days=alert_days)
    equipment_rows = frappe.get_all(
        "Lumivara Equipment Registry",
        filters={"equipment_status": ["!=", "Retired"]},
        fields=["name", "next_pm_date", "calibration_due_date"],
        limit=0,
    )
    created = []
    for equipment in equipment_rows:
        for due_type, due_date in (
            ("Preventive Maintenance", equipment.next_pm_date),
            ("Calibration", equipment.calibration_due_date),
        ):
            if not due_date or frappe.utils.getdate(due_date) > horizon:
                continue
            if frappe.db.exists(
                "Lumivara Equipment Due Alert",
                {
                    "equipment": equipment.name,
                    "due_type": due_type,
                    "due_date": due_date,
                    "status": "Open",
                },
            ):
                continue
            alert = frappe.get_doc(
                {
                    "doctype": "Lumivara Equipment Due Alert",
                    "equipment": equipment.name,
                    "due_type": due_type,
                    "due_date": due_date,
                    "status": "Open",
                    "description": f"{due_type} due on {due_date}",
                }
            ).insert(ignore_permissions=True)
            created.append(alert.name)
    return created
