# ruff: noqa: I001

import frappe

PARTY_DOCTYPES = {"Customer", "Supplier"}


def _get_columns():
    return [
        {
            "label": frappe._("Recall Case"),
            "fieldname": "recall_case",
            "fieldtype": "Link",
            "options": "Lumivara Recall Case",
            "width": 150,
        },
        {
            "label": frappe._("Party Type"),
            "fieldname": "party_type",
            "fieldtype": "Data",
            "width": 110,
        },
        {
            "label": frappe._("Party"),
            "fieldname": "party",
            "fieldtype": "Dynamic Link",
            "options": "party_doctype",
            "width": 170,
        },
        {
            "label": frappe._("Delivery Note"),
            "fieldname": "delivery_note",
            "fieldtype": "Link",
            "options": "Delivery Note",
            "width": 160,
        },
        {
            "label": frappe._("Qty Affected"),
            "fieldname": "quantity_affected",
            "fieldtype": "Float",
            "width": 110,
        },
        {
            "label": frappe._("Qty Recovered"),
            "fieldname": "quantity_recovered",
            "fieldtype": "Float",
            "width": 110,
        },
        {
            "label": frappe._("Acknowledged"),
            "fieldname": "acknowledged",
            "fieldtype": "Check",
            "width": 110,
        },
        {
            "label": frappe._("Notified On"),
            "fieldname": "notified_on",
            "fieldtype": "Date",
            "width": 110,
        },
    ]


def execute(filters=None):
    """Summarize recall impact: affected parties, acknowledgements, remaining stock."""
    filters = frappe._dict(filters or {})
    columns = _get_columns()
    batch_no = (filters.get("batch_no") or "").strip()
    recall_case = (filters.get("recall_case") or "").strip()
    if not batch_no and not recall_case:
        return columns, [], None
    if recall_case and not batch_no:
        batch_no = frappe.db.get_value("Lumivara Recall Case", recall_case, "batch")
        if not batch_no:
            frappe.throw(frappe._("The selected recall case has no batch."))

    case_filters = {"batch": batch_no}
    if recall_case:
        case_filters["name"] = recall_case
    case_names = frappe.get_all("Lumivara Recall Case", filters=case_filters, pluck="name")

    data = []
    acknowledged = 0
    if case_names:
        rows = frappe.get_all(
            "Lumivara Recall Affected Party",
            filters={"parenttype": "Lumivara Recall Case", "parent": ["in", case_names]},
            fields=[
                "parent",
                "party_type",
                "party",
                "delivery_note",
                "quantity_affected",
                "quantity_recovered",
                "acknowledged",
                "notified_on",
            ],
            order_by="parent asc, idx asc",
        )
        for row in rows:
            acknowledged += 1 if row.acknowledged else 0
            data.append(
                {
                    "recall_case": row.parent,
                    "party_type": row.party_type,
                    "party_doctype": row.party_type if row.party_type in PARTY_DOCTYPES else "",
                    "party": row.party,
                    "delivery_note": row.delivery_note,
                    "quantity_affected": row.quantity_affected,
                    "quantity_recovered": row.quantity_recovered,
                    "acknowledged": row.acknowledged,
                    "notified_on": row.notified_on,
                }
            )

    qc_rows = frappe.get_all(
        "Lumivara Batch Quality Control", filters={"batch": batch_no}, fields=["status"], limit=1
    )
    qc_status = qc_rows[0].status if qc_rows else "Pending Review"
    batch_qty = frappe.db.get_value("Batch", batch_no, "batch_qty")
    message = frappe._(
        "Batch {0}: QC status {1}; {2} affected party rows, {3} acknowledged; remaining batch stock {4}."
    ).format(batch_no, qc_status, len(data), acknowledged, batch_qty)
    return columns, data, message
