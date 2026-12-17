# ruff: noqa: I001

import frappe

BUNDLE_VOUCHER_TYPES = (
    "Delivery Note",
    "Sales Invoice",
    "Purchase Receipt",
    "Purchase Invoice",
    "Stock Entry",
)

BUNDLE_CHILD_TABLES = {
    "Delivery Note": "Delivery Note Item",
    "Sales Invoice": "Sales Invoice Item",
    "Purchase Receipt": "Purchase Receipt Item",
    "Purchase Invoice": "Purchase Invoice Item",
    "Stock Entry": "Stock Entry Detail",
}

LEGACY_CHILD_TABLES = (
    ("Delivery Note Item", "Delivery Note"),
    ("Sales Invoice Item", "Sales Invoice"),
    ("Purchase Receipt Item", "Purchase Receipt"),
    ("Purchase Invoice Item", "Purchase Invoice"),
)

OUTBOUND_VOUCHERS = {"Delivery Note", "Sales Invoice"}


def _get_columns():
    return [
        {
            "label": frappe._("Posting Date"),
            "fieldname": "posting_date",
            "fieldtype": "Date",
            "width": 110,
        },
        {
            "label": frappe._("Voucher Type"),
            "fieldname": "voucher_type",
            "fieldtype": "Data",
            "width": 150,
        },
        {
            "label": frappe._("Voucher"),
            "fieldname": "voucher_no",
            "fieldtype": "Dynamic Link",
            "options": "voucher_type",
            "width": 180,
        },
        {
            "label": frappe._("Direction"),
            "fieldname": "direction",
            "fieldtype": "Data",
            "width": 80,
        },
        {
            "label": frappe._("Item"),
            "fieldname": "item_code",
            "fieldtype": "Link",
            "options": "Item",
            "width": 150,
        },
        {
            "label": frappe._("Warehouse"),
            "fieldname": "warehouse",
            "fieldtype": "Link",
            "options": "Warehouse",
            "width": 150,
        },
        {
            "label": frappe._("Batch"),
            "fieldname": "batch_no",
            "fieldtype": "Link",
            "options": "Batch",
            "width": 140,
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
            "options": "party_type",
            "width": 170,
        },
        {"label": frappe._("Quantity"), "fieldname": "qty", "fieldtype": "Float", "width": 100},
        {
            "label": frappe._("QC Status"),
            "fieldname": "qc_status",
            "fieldtype": "Data",
            "width": 120,
        },
        {"label": frappe._("Source"), "fieldname": "source", "fieldtype": "Data", "width": 110},
    ]


def execute(filters=None):
    """Trace one batch across native Serial and Batch Bundles and legacy fields.

    The Lumivara QC record is the recall authority; this report is read-only
    evidence over native ERPNext movement data and never aggregates quantities
    twice for the same voucher, direction, warehouse and item.
    """
    filters = frappe._dict(filters or {})
    columns = _get_columns()
    batch_no = (filters.get("batch_no") or "").strip()
    if not batch_no:
        frappe.throw(frappe._("Select a batch to trace."))
    if not frappe.db.exists("Batch", batch_no):
        frappe.throw(frappe._("Batch {0} does not exist.").format(batch_no))

    movements = {}
    seen = set()
    docstatus_cache = {}

    def voucher_submitted(voucher_type, voucher_no):
        key = (voucher_type, voucher_no)
        if key not in docstatus_cache:
            docstatus_cache[key] = frappe.db.get_value(voucher_type, voucher_no, "docstatus")
        return docstatus_cache[key] == 1

    def party_for(voucher_type, voucher_no):
        field = "customer" if voucher_type in OUTBOUND_VOUCHERS else "supplier"
        return frappe.db.get_value(voucher_type, voucher_no, field) or ""

    def party_type_for(voucher_type):
        return "Customer" if voucher_type in OUTBOUND_VOUCHERS else "Supplier"

    entries = frappe.get_all(
        "Serial and Batch Entry",
        filters={"parenttype": "Serial and Batch Bundle", "batch_no": batch_no},
        fields=["parent", "qty", "warehouse"],
    )
    qty_by_bundle = {}
    warehouse_by_bundle = {}
    for row in entries:
        qty_by_bundle.setdefault(row.parent, 0.0)
        qty_by_bundle[row.parent] += abs(float(row.qty or 0))
        if row.warehouse:
            warehouse_by_bundle[row.parent] = row.warehouse

    if qty_by_bundle:
        parents = frappe.get_all(
            "Serial and Batch Bundle",
            filters={"name": ["in", list(qty_by_bundle)]},
            fields=[
                "name",
                "voucher_type",
                "voucher_no",
                "type_of_transaction",
                "posting_date",
                "voucher_detail_no",
            ],
        )
        for parent in parents:
            if parent.voucher_type not in BUNDLE_VOUCHER_TYPES:
                continue
            if not voucher_submitted(parent.voucher_type, parent.voucher_no):
                continue
            item_code = ""
            if parent.voucher_detail_no and parent.voucher_type in BUNDLE_CHILD_TABLES:
                item_code = (
                    frappe.db.get_value(
                        BUNDLE_CHILD_TABLES[parent.voucher_type],
                        parent.voucher_detail_no,
                        "item_code",
                    )
                    or ""
                )
            direction = "Out" if parent.type_of_transaction == "Outward" else "In"
            warehouse = warehouse_by_bundle.get(parent.name, "")
            identity = (parent.voucher_type, parent.voucher_no, direction, warehouse, item_code)
            if identity in seen:
                continue
            seen.add(identity)
            movements[identity] = {
                "posting_date": parent.posting_date,
                "voucher_type": parent.voucher_type,
                "voucher_no": parent.voucher_no,
                "direction": direction,
                "item_code": item_code,
                "warehouse": warehouse,
                "party_type": party_type_for(parent.voucher_type),
                "party": party_for(parent.voucher_type, parent.voucher_no),
                "qty": qty_by_bundle.get(parent.name, 0.0),
                "source": "Bundle",
            }

    for child_table, parent_type in LEGACY_CHILD_TABLES:
        for row in frappe.get_all(
            child_table,
            filters={"parenttype": parent_type, "batch_no": batch_no},
            fields=["parent", "qty", "warehouse", "item_code"],
        ):
            direction = "Out" if parent_type in OUTBOUND_VOUCHERS else "In"
            warehouse = row.warehouse or ""
            identity = (parent_type, row.parent, direction, warehouse, row.item_code or "")
            if identity in seen:
                continue
            if not voucher_submitted(parent_type, row.parent):
                continue
            seen.add(identity)
            movements[identity] = {
                "posting_date": frappe.db.get_value(parent_type, row.parent, "posting_date"),
                "voucher_type": parent_type,
                "voucher_no": row.parent,
                "direction": direction,
                "item_code": row.item_code or "",
                "warehouse": warehouse,
                "party_type": party_type_for(parent_type),
                "party": party_for(parent_type, row.parent),
                "qty": abs(float(row.qty or 0)),
                "source": "Legacy Field",
            }

    data = []
    for identity in sorted(
        movements,
        key=lambda key: (str(movements[key]["posting_date"]), key[0], key[1], key[2], key[4]),
    ):
        movement = dict(movements[identity])
        movement["batch_no"] = batch_no
        data.append(movement)

    qc_status = (
        frappe.db.get_value("Lumivara Batch Quality Control", {"batch": batch_no}, "status")
        or "Pending Review"
    )
    for row in data:
        row["qc_status"] = qc_status

    message = frappe._(
        "Batch {0}: QC status {1}. 'Bundle' rows come from native Serial and Batch Bundles; "
        "'Legacy Field' rows come from direct batch fields. Duplicates for the same voucher, "
        "direction, warehouse and item are suppressed to avoid double counting."
    ).format(batch_no, qc_status)
    return columns, data, message
