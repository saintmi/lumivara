import frappe


def _bundle_batch_numbers(bundle_name):
    bundle = frappe.get_doc("Serial and Batch Bundle", bundle_name)
    return {entry.batch_no for entry in bundle.entries or [] if entry.batch_no}


def validate_reconciliation_batch_quality(doc, method=None):
    """Optionally block Stock Reconciliation submissions that touch batches
    whose latest quality-control record is not Released.

    Unlike the outbound guard, both the counted (new) and pre-count (current)
    states are checked: a reconciliation can add stock to a held batch just as
    it can write held stock off outside the approved disposal flow, so every
    batch the row touches must be Released. Rows without any batch identity
    (non-batch items) are not blocked. Serial-only rows are not quality-gated:
    P3 quality control is batch-scoped (recorded residual risk).

    Enable only after the site owner has audited and dispositioned legacy
    stock:
    site_config.json -> lumivara_enforce_batch_quality_on_reconciliation = true.
    """
    if not frappe.conf.get("lumivara_enforce_batch_quality_on_reconciliation", False):
        return

    for row in doc.get("items", []):
        batch_numbers = set()

        for field in ("serial_and_batch_bundle", "current_serial_and_batch_bundle"):
            bundle_name = row.get(field)
            if bundle_name:
                batch_numbers.update(_bundle_batch_numbers(bundle_name))

        if row.get("batch_no"):
            batch_numbers.add(row.batch_no)

        for batch_no in sorted(batch_numbers):
            latest = frappe.get_all(
                "Lumivara Batch Quality Control",
                filters={"batch": batch_no},
                fields=["status"],
                order_by="modified desc, creation desc",
                limit=1,
            )
            if not latest or latest[0].status != "Released":
                frappe.throw(
                    frappe._(
                        "Batch {0} is not released by Quality Control. Stock Reconciliation "
                        "cannot add, reduce or confirm the quantity of a held, recalled or "
                        "unreviewed batch; complete the batch review or use the approved "
                        "disposal flow instead."
                    ).format(batch_no),
                    title=frappe._("Batch Quality Hold"),
                )
