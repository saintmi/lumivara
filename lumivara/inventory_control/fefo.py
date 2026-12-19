from datetime import date, datetime


def _value(candidate, key, default=None):
    if isinstance(candidate, dict):
        return candidate.get(key, default)
    return getattr(candidate, key, default)


def _as_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def select_fefo_batches(candidates, warehouse, as_of_date):
    """Return eligible batches ordered by FEFO, without mutating stock.

    available_qty must come from a trusted ERPNext stock query and already be
    net of reservations. This helper does not calculate stock balance.
    """
    if not warehouse:
        raise ValueError("warehouse is required")
    today = _as_date(as_of_date)
    if today is None:
        raise ValueError("as_of_date is required")

    eligible = []
    for candidate in candidates:
        if _value(candidate, "warehouse") != warehouse:
            continue
        if _value(candidate, "disabled", False):
            continue
        if _value(candidate, "quality_status", "Pending Review") != "Released":
            continue
        if _value(candidate, "is_quarantined", False):
            continue
        if _value(candidate, "is_recalled", False):
            continue
        if float(_value(candidate, "available_qty", 0) or 0) <= 0:
            continue

        expiry = _as_date(_value(candidate, "expiry_date"))
        if expiry and expiry < today:
            continue
        eligible.append((expiry or date.max, str(_value(candidate, "batch_no", "")), candidate))

    eligible.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in eligible]


def get_fefo_batches(item_code, warehouse, as_of_date):
    """Read eligible batches using ERPNext v16 batch availability and quality controls.

    ERPNext get_batch_qty applies its native serial/batch reservation logic,
    including Stock Reservation Entries. No stock quantity is changed here.
    Batches without an explicit Released quality-control record are excluded.
    """
    import frappe
    from erpnext.stock.doctype.batch.batch import get_batch_qty

    if not item_code:
        raise ValueError("item_code is required")
    if not warehouse:
        raise ValueError("warehouse is required")
    today = _as_date(as_of_date)
    if today is None:
        raise ValueError("as_of_date is required")

    frappe.has_permission("Item", "read", doc=item_code, throw=True)
    # Match ERPNext v16.63.0's own warehouse user-permission gate used by get_batch_qty.
    import erpnext

    erpnext.require_user_permission("Warehouse", warehouse)
    # ERPNext v16.63.0's get_combine_datetime passes posting_time straight into
    # datetime.combine without defaulting a missing value, so get_batch_qty raises
    # TypeError when only posting_date is supplied. "23:59:59" makes as_of_date an
    # end-of-day availability snapshot that still includes every movement posted
    # during that date. The un-mocked WS-04 clean-site regression caught this.
    available = get_batch_qty(
        item_code=item_code,
        warehouse=warehouse,
        posting_date=today,
        posting_time="23:59:59",
        for_stock_levels=True,
        ignore_reserved_stock=False,
    )
    batch_numbers = list({row.batch_no for row in available if row.batch_no})
    if not batch_numbers:
        return []

    batch_rows = frappe.get_all(
        "Batch",
        filters={"name": ["in", batch_numbers]},
        fields=["name", "expiry_date", "disabled"],
        limit=0,
    )
    quality_rows = frappe.get_all(
        "Lumivara Batch Quality Control",
        filters={"batch": ["in", batch_numbers]},
        fields=["batch", "status"],
        limit=0,
    )
    batch_map = {row.name: row for row in batch_rows}
    quality_map = {row.batch: row.status for row in quality_rows}

    candidates = []
    for row in available:
        batch = batch_map.get(row.batch_no)
        if not batch:
            continue
        candidates.append(
            {
                "batch_no": row.batch_no,
                "warehouse": row.warehouse,
                "expiry_date": batch.expiry_date,
                "disabled": batch.disabled,
                "quality_status": quality_map.get(row.batch_no, "Pending Review"),
                "available_qty": row.qty,
            }
        )

    return select_fefo_batches(candidates, warehouse, today)
