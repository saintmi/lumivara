import frappe
from frappe.model.document import Document


class LumivaraGRNStaging(Document):
    def validate(self):
        if not self.purchase_order:
            frappe.throw(frappe._("A submitted Purchase Order is required."))

        purchase_order = frappe.get_doc("Purchase Order", self.purchase_order)
        if purchase_order.docstatus != 1:
            frappe.throw(frappe._("Goods receipt staging requires a submitted Purchase Order."))

        self.supplier = purchase_order.supplier
        purchase_order_items = {row.name: row for row in purchase_order.items}

        if not self.items:
            frappe.throw(frappe._("At least one received item is required."))

        seen_serials = set()
        current_po_item_quantities = {}
        for row in self.items:
            po_item = purchase_order_items.get(row.purchase_order_item)
            if not po_item:
                frappe.throw(
                    frappe._(
                        "Row {0}: Purchase Order Item does not belong to the selected Purchase Order."
                    ).format(row.idx)
                )

            row.item_code = po_item.item_code
            row.uom = po_item.uom

            if not row.received_qty or row.received_qty <= 0:
                frappe.throw(
                    frappe._("Row {0}: received quantity must be greater than zero.").format(
                        row.idx
                    )
                )

            current_po_item_quantities[row.purchase_order_item] = (
                current_po_item_quantities.get(row.purchase_order_item, 0.0)
                + float(row.received_qty)
            )
            self._validate_po_quantity(
                row, po_item, current_po_item_quantities[row.purchase_order_item]
            )

            item = frappe.get_cached_doc("Item", row.item_code)
            row.batch_no = (row.batch_no or "").strip()
            if item.has_batch_no and not row.batch_no:
                frappe.throw(
                    frappe._("Row {0}: batch/lot number is required for this item.").format(row.idx)
                )
            if item.has_expiry_date and not row.expiry_date:
                frappe.throw(
                    frappe._("Row {0}: expiry date is required for this item.").format(row.idx)
                )
            if (
                row.expiry_date
                and self.received_on
                and str(row.expiry_date) < str(self.received_on)
            ):
                frappe.throw(
                    frappe._(
                        "Row {0}: expired stock cannot be recorded as a normal receipt."
                    ).format(row.idx)
                )

            if item.has_serial_no:
                serials = [
                    value.strip()
                    for value in (row.serial_numbers or "").splitlines()
                    if value.strip()
                ]
                if not float(row.received_qty).is_integer() or len(serials) != int(
                    row.received_qty
                ):
                    frappe.throw(
                        frappe._(
                            "Row {0}: provide one unique serial number per received unit."
                        ).format(row.idx)
                    )
                if len(serials) != len(set(serials)) or seen_serials.intersection(serials):
                    frappe.throw(
                        frappe._("Row {0}: duplicate serial numbers are not allowed.").format(
                            row.idx
                        )
                    )
                seen_serials.update(serials)

            if row.discrepancy_type != "None" and not (row.discrepancy_notes or "").strip():
                frappe.throw(
                    frappe._("Row {0}: explain the receiving discrepancy.").format(row.idx)
                )

    def _validate_po_quantity(self, row, po_item, current_document_qty):
        ordered_qty = float(po_item.qty or 0)
        already_received_qty = float(po_item.received_qty or 0)
        staged_qty = 0.0

        submitted_staging_docs = frappe.get_all(
            "Lumivara GRN Staging",
            filters={"purchase_order": self.purchase_order, "docstatus": 1},
            pluck="name",
        )
        if submitted_staging_docs:
            staged_rows = frappe.get_all(
                "Lumivara GRN Staging Item",
                filters={
                    "parent": ["in", submitted_staging_docs],
                    "parenttype": "Lumivara GRN Staging",
                    "purchase_order_item": row.purchase_order_item,
                },
                fields=["received_qty"],
            )
            staged_qty = sum(float(item.received_qty or 0) for item in staged_rows)

        remaining_qty = ordered_qty - already_received_qty - staged_qty
        if current_document_qty > remaining_qty and row.discrepancy_type != "Excess":
            frappe.throw(
                frappe._(
                    "Row {0}: received quantity exceeds the remaining Purchase Order quantity. "
                    "Record the excess as a documented discrepancy to proceed."
                ).format(row.idx)
            )

    def on_submit(self):
        # Deliberately no Purchase Receipt, Stock Ledger Entry, Batch, Serial No,
        # Purchase Invoice, GL Entry, or Odoo document is created here.
        pass
