# ruff: noqa: I001

import frappe

from lumivara.inventory_control.fefo import get_fefo_batches


def _get_columns():
    return [
        {
            "label": frappe._("Batch"),
            "fieldname": "batch_no",
            "fieldtype": "Link",
            "options": "Batch",
            "width": 170,
        },
        {
            "label": frappe._("Expiry Date"),
            "fieldname": "expiry_date",
            "fieldtype": "Date",
            "width": 110,
        },
        {
            "label": frappe._("Available Qty"),
            "fieldname": "available_qty",
            "fieldtype": "Float",
            "width": 110,
        },
        {
            "label": frappe._("Cumulative Qty"),
            "fieldname": "cumulative_qty",
            "fieldtype": "Float",
            "width": 110,
        },
        {
            "label": frappe._("Needed For Requirement"),
            "fieldname": "covers_required",
            "fieldtype": "Check",
            "width": 150,
        },
        {
            "label": frappe._("Quality Status"),
            "fieldname": "quality_status",
            "fieldtype": "Data",
            "width": 120,
        },
    ]


def execute(filters=None):
    """Read-only FEFO pick list: expiry-first order over QC-released eligible batches."""
    filters = frappe._dict(filters or {})
    columns = _get_columns()
    item_code = (filters.get("item_code") or "").strip()
    warehouse = (filters.get("warehouse") or "").strip()
    if not item_code or not warehouse:
        return columns, [], None
    required_qty = float(filters.get("required_qty") or 0)
    batches = get_fefo_batches(item_code, warehouse, frappe.utils.nowdate())

    data = []
    cumulative = 0.0
    for batch in batches:
        available = float(batch.get("available_qty") or 0)
        cumulative += available
        # Flag the single row whose cumulative total completes the requirement.
        needed = required_qty > 0 and (cumulative - available) < required_qty <= cumulative
        data.append(
            {
                "batch_no": batch.get("batch_no"),
                "expiry_date": batch.get("expiry_date"),
                "available_qty": available,
                "cumulative_qty": cumulative,
                "covers_required": 1 if needed else 0,
                "quality_status": batch.get("quality_status"),
            }
        )
    message = frappe._(
        "FEFO order is expiry-first; ERPNext batch availability already deducts reservations."
    )
    return columns, data, message
