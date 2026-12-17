# ruff: noqa: I001

import frappe
from frappe.model.document import Document

RECALL_AUTHORITY_ROLES = {"Stock Manager", "System Manager"}
ACTIVE_STATUSES = ("Open", "In Progress")


class LumivaraRecallCase(Document):
    def validate(self):
        if not frappe.db.exists("Batch", self.batch):
            frappe.throw(frappe._("Select an existing ERPNext Batch."))
        if not (self.recall_reason or "").strip():
            frappe.throw(frappe._("A recall reason is required."))

        previous = self.get_doc_before_save()
        previous_status = previous.status if previous else None
        status_changed = self.status != previous_status
        if (
            status_changed
            and self.status != "Open"
            and not RECALL_AUTHORITY_ROLES.intersection(frappe.get_roles())
        ):
            frappe.throw(
                frappe._("Only Stock Manager or System Manager may progress a recall case.")
            )

        if self.status == "Completed":
            if not (self.recovery_notes or "").strip():
                frappe.throw(frappe._("Recovery notes are required to complete a recall case."))
            if not self.completed_on:
                frappe.throw(frappe._("A completion date is required to complete a recall case."))

        if status_changed and self.status == "In Progress":
            self._activate_recall()
        if status_changed and self.status == "Cancelled" and previous_status in ACTIVE_STATUSES:
            self._lift_recall_block()

    def _activate_recall(self):
        """Flag the batch via the authoritative QC record and disable it natively.

        The Lumivara Batch Quality Control record is the single source of truth
        for outbound enforcement; Batch.disabled is the native second stop.
        """
        self._raise_recall_quality_status()
        frappe.db.set_value("Batch", self.batch, "disabled", 1)
        self.batch_disabled = 1

    def _raise_recall_quality_status(self):
        qc_name = frappe.db.exists("Lumivara Batch Quality Control", {"batch": self.batch})
        review_note = frappe._("Recalled by recall case {0}").format(self.name)
        if qc_name:
            qc = frappe.get_doc("Lumivara Batch Quality Control", qc_name)
            if qc.status != "Recalled":
                qc.status = "Recalled"
                qc.reason = qc.reason or self.recall_reason
                qc.reviewed_by = frappe.session.user
                qc.reviewed_on = frappe.utils.now_datetime()
                qc.review_notes = review_note
                qc.save(ignore_permissions=True)
        else:
            frappe.get_doc(
                {
                    "doctype": "Lumivara Batch Quality Control",
                    "batch": self.batch,
                    "status": "Recalled",
                    "reason": self.recall_reason,
                    "reviewed_by": frappe.session.user,
                    "reviewed_on": frappe.utils.now_datetime(),
                    "review_notes": review_note,
                }
            ).insert(ignore_permissions=True)

    def _lift_recall_block(self):
        # The QC status stays Recalled; only a QC manager may re-disposition the batch.
        other_active = frappe.db.exists(
            "Lumivara Recall Case",
            {"batch": self.batch, "name": ["!=", self.name], "status": ["in", ACTIVE_STATUSES]},
        )
        if not other_active:
            frappe.db.set_value("Batch", self.batch, "disabled", 0)
            self.batch_disabled = 0

    @frappe.whitelist()
    def collect_affected_deliveries(self):
        """Append submitted Delivery Notes that shipped this batch to affected parties."""
        if not self.batch:
            frappe.throw(frappe._("Save the recall case with a batch first."))

        affected_quantities = {}
        entries = frappe.get_all(
            "Serial and Batch Entry",
            filters={"parenttype": "Serial and Batch Bundle", "batch_no": self.batch},
            fields=["parent", "qty"],
        )
        bundle_names = [row.parent for row in entries]
        if bundle_names:
            bundle_quantities = {}
            for row in entries:
                bundle_quantities[row.parent] = bundle_quantities.get(row.parent, 0.0) + float(
                    row.qty or 0
                )
            outward = frappe.get_all(
                "Serial and Batch Bundle",
                filters={
                    "name": ["in", bundle_names],
                    "voucher_type": "Delivery Note",
                    "type_of_transaction": "Outward",
                },
                fields=["name", "voucher_no"],
            )
            for row in outward:
                affected_quantities.setdefault(row.voucher_no, 0.0)
                affected_quantities[row.voucher_no] += bundle_quantities.get(row.name, 0.0)

        for row in frappe.get_all(
            "Delivery Note Item",
            filters={"parenttype": "Delivery Note", "batch_no": self.batch},
            fields=["parent", "qty"],
        ):
            affected_quantities.setdefault(row.parent, 0.0)
            affected_quantities[row.parent] += float(row.qty or 0)

        listed = {row.delivery_note for row in (self.affected_parties or [])}
        added = 0
        for delivery_note, quantity in sorted(affected_quantities.items()):
            if delivery_note in listed:
                continue
            delivery = frappe.db.get_value(
                "Delivery Note", delivery_note, ["docstatus", "customer"], as_dict=True
            )
            if not delivery or delivery.docstatus != 1:
                continue
            self.append(
                "affected_parties",
                {
                    "party_type": "Customer",
                    "party": delivery.customer,
                    "delivery_note": delivery_note,
                    "quantity_affected": quantity,
                    "notified_on": self.recall_date,
                    "acknowledged": 0,
                },
            )
            added += 1
        if added:
            self.save()
        return added
