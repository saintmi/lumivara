# ruff: noqa: I001

import frappe


def generate_equipment_due_alerts(as_of=None):
    """Create idempotent alerts for equipment PM/calibration due today or overdue."""
    today = frappe.utils.getdate(as_of) if as_of else frappe.utils.getdate()
    equipment_rows = frappe.get_all(
        "Lumivara Equipment Registry",
        filters={"equipment_status": ["!=", "Retired"]},
        fields=["name", "next_pm_date", "calibration_due_date"],
        limit=0,
    )
    created = 0
    due_fields = (
        ("Preventive Maintenance", "next_pm_date"),
        ("Calibration", "calibration_due_date"),
    )
    for equipment in equipment_rows:
        for due_type, fieldname in due_fields:
            due_date = equipment.get(fieldname)
            if not due_date or frappe.utils.getdate(due_date) > today:
                continue
            filters = {
                "equipment": equipment.name,
                "due_type": due_type,
                "due_date": due_date,
                "status": "Open",
            }
            if frappe.db.exists("Lumivara Equipment Due Alert", filters):
                continue
            frappe.get_doc(
                {
                    "doctype": "Lumivara Equipment Due Alert",
                    "equipment": equipment.name,
                    "due_type": due_type,
                    "due_date": due_date,
                    "status": "Open",
                    "description": frappe._("Equipment {0} has a due {1} item.").format(
                        equipment.name, due_type
                    ),
                }
            ).insert(ignore_permissions=True)
            created += 1
    return created
