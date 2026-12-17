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
        if _value(candidate, "is_quarantined", False):
            continue
        if _value(candidate, "is_recalled", False):
            continue
        if _value(candidate, "is_reserved", False):
            continue
        if float(_value(candidate, "available_qty", 0) or 0) <= 0:
            continue

        expiry = _as_date(_value(candidate, "expiry_date"))
        if expiry and expiry < today:
            continue
        eligible.append((expiry or date.max, str(_value(candidate, "batch_no", "")), candidate))

    eligible.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in eligible]
