# ruff: noqa: I001

from datetime import timedelta

import frappe

DEFAULT_ALERT_DAYS = 90


def _severity_for(days_to_expiry):
    if days_to_expiry < 0:
        return "Expired"
    if days_to_expiry <= 7:
        return "Critical"
    if days_to_expiry <= 30:
        return "Warning"
    return "Notice"


def generate_expiry_alerts(as_of_date=None, alert_days=None):
    """Create one Open expiry alert per batch inside the configured horizon.

    Idempotent per batch: an existing Open alert suppresses duplicates, so the
    daily scheduler can safely run repeatedly. Configure the horizon with the
    site config key lumivara_expiry_alert_days (default 90 days).
    """
    today = frappe.utils.getdate(as_of_date or frappe.utils.nowdate())
    configured_days = alert_days
    if configured_days is None:
        configured_days = int(
            frappe.conf.get("lumivara_expiry_alert_days") or DEFAULT_ALERT_DAYS
        )
    horizon = (today + timedelta(days=configured_days)).isoformat()
    batches = frappe.get_all(
        "Batch",
        filters=[["expiry_date", "is", "set"], ["expiry_date", "<=", horizon]],
        fields=["name", "item", "expiry_date"],
        limit=0,
    )
    created = []
    for batch in batches:
        if frappe.db.exists("Lumivara Expiry Alert", {"batch": batch.name, "status": "Open"}):
            continue
        days_to_expiry = (frappe.utils.getdate(batch.expiry_date) - today).days
        doc = frappe.get_doc(
            {
                "doctype": "Lumivara Expiry Alert",
                "batch": batch.name,
                "item_code": batch.item,
                "expiry_date": batch.expiry_date,
                "days_to_expiry": days_to_expiry,
                "severity": _severity_for(days_to_expiry),
                "status": "Open",
            }
        ).insert(ignore_permissions=True)
        created.append(doc.name)
    return created
