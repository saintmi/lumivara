import frappe


def validate_outbound_batch_quality(doc, method=None):
    """Optionally block native outbound stock posting for batches not QC-released.

    Enable only after the site owner has audited and dispositioned legacy stock:
    site_config.json -> lumivara_enforce_batch_quality_on_outbound = true.
    """
    if not frappe.conf.get("lumivara_enforce_batch_quality_on_outbound", False):
        return
    if doc.doctype == "Sales Invoice" and not doc.get("update_stock"):
        return

    for row in doc.get("items", []):
        bundle_name = row.get("serial_and_batch_bundle")
        batch_numbers = set()

        if bundle_name:
            bundle = frappe.get_doc("Serial and Batch Bundle", bundle_name)
            if bundle.type_of_transaction != "Outward":
                continue
            batch_numbers.update(
                entry.batch_no for entry in bundle.entries if entry.batch_no
            )
        elif row.get("batch_no") and (
            doc.doctype != "Stock Entry" or row.get("s_warehouse")
        ):
            # Compatibility with legacy direct batch fields on older outbound transactions.
            batch_numbers.add(row.batch_no)

        for batch_no in batch_numbers:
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
                        "Batch {0} is not released by Quality Control. Complete and record "
                        "the batch review before posting this outbound stock transaction."
                    ).format(batch_no),
                    title=frappe._("Batch Quality Hold"),
                )
