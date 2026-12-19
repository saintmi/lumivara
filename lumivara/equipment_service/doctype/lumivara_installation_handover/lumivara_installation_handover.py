# ruff: noqa: I001

import frappe
from frappe.model.document import Document

HANDOVER_AUTHORITY_ROLES = {"Maintenance Manager", "System Manager"}
STATUS_TRANSITIONS = {
    "Draft": {"In Progress"},
    "In Progress": {"Ready for Handover"},
    "Ready for Handover": {"Handed Over"},
    "Handed Over": set(),
}


def _previous_doc(doc):
    getter = getattr(doc, "get_doc_before_save", None)
    return getter() if callable(getter) else None


def _child_rows(doc, fieldname):
    getter = getattr(doc, "get", None)
    value = getter(fieldname) if callable(getter) else getattr(doc, fieldname, None)
    return value or []


class LumivaraInstallationHandover(Document):
    def validate(self):
        if not frappe.db.exists("Lumivara Equipment Registry", self.equipment):
            frappe.throw(frappe._("Select an existing equipment registry record."))

        equipment = frappe.get_doc("Lumivara Equipment Registry", self.equipment)
        if equipment.equipment_status == "Retired":
            frappe.throw(frappe._("Retired equipment cannot be installed or handed over."))
        self.serial_no = equipment.serial_no
        self.item_code = equipment.item_code
        self.customer = equipment.customer
        self.installation_site = equipment.installation_site

        if not frappe.db.exists("User", self.technician):
            frappe.throw(frappe._("Select an existing commissioning technician."))
        if self.installed_on and self.commissioned_on and self.commissioned_on < self.installed_on:
            frappe.throw(frappe._("Commissioning date cannot precede the installation date."))

        LumivaraInstallationHandover._validate_source_documents(self)
        previous = _previous_doc(self)
        if not previous:
            if self.handover_status != "Draft":
                frappe.throw(frappe._("A new installation record must start in Draft."))
            return

        if previous.handover_status == "Handed Over":
            frappe.throw(frappe._("A completed customer handover is immutable."))
        if self.handover_status != previous.handover_status:
            allowed = STATUS_TRANSITIONS.get(previous.handover_status, set())
            if self.handover_status not in allowed:
                frappe.throw(
                    frappe._("Handover status cannot move from {0} to {1}.").format(
                        previous.handover_status, self.handover_status
                    )
                )

        if self.handover_status == "Handed Over":
            LumivaraInstallationHandover._validate_handover_acceptance(self)
            if not HANDOVER_AUTHORITY_ROLES.intersection(frappe.get_roles()):
                frappe.throw(
                    frappe._("Only Maintenance Manager or System Manager may approve handover.")
                )
            self.handover_date = frappe.utils.nowdate()
            self.handover_approved_by = frappe.session.user
            self.handover_approved_on = frappe.utils.now_datetime()

    def on_update(self):
        previous = _previous_doc(self)
        if (
            self.handover_status == "Handed Over"
            and previous
            and previous.handover_status != "Handed Over"
        ):
            frappe.db.set_value(
                "Lumivara Equipment Registry",
                self.equipment,
                {
                    "commissioned_on": self.commissioned_on,
                    "equipment_status": "Installed",
                },
            )

    def _validate_source_documents(self):
        if self.source_purchase_order:
            if not frappe.db.exists("Purchase Order", self.source_purchase_order):
                frappe.throw(frappe._("The source Purchase Order does not exist."))
            purchase_order = frappe.get_doc("Purchase Order", self.source_purchase_order)
            if purchase_order.docstatus != 1:
                frappe.throw(frappe._("The source Purchase Order must be submitted."))
            if self.item_code and not any(
                row.item_code == self.item_code for row in _child_rows(purchase_order, "items")
            ):
                frappe.throw(frappe._("The source Purchase Order must contain the equipment item."))

        if self.source_delivery_note:
            if not frappe.db.exists("Delivery Note", self.source_delivery_note):
                frappe.throw(frappe._("The source Delivery Note does not exist."))
            delivery_note = frappe.get_doc("Delivery Note", self.source_delivery_note)
            if delivery_note.docstatus != 1:
                frappe.throw(frappe._("The source Delivery Note must be submitted."))
            if delivery_note.customer != self.customer:
                frappe.throw(
                    frappe._("The source Delivery Note customer must match the equipment customer.")
                )
            if self.item_code and not any(
                row.item_code == self.item_code for row in _child_rows(delivery_note, "items")
            ):
                frappe.throw(frappe._("The source Delivery Note must contain the equipment item."))

    def _validate_handover_acceptance(self):
        if not self.installed_on or not self.commissioned_on or not self.technician:
            frappe.throw(
                frappe._("Installation date, commissioning date and technician are required.")
            )
        if not (self.source_purchase_order or self.source_delivery_note):
            frappe.throw(
                frappe._("Link at least one submitted source Purchase Order or Delivery Note.")
            )
        checklist = _child_rows(self, "commissioning_checklist")
        if not checklist:
            frappe.throw(frappe._("Complete the commissioning checklist before handover."))

        for row in checklist:
            if not (row.checklist_item or "").strip():
                frappe.throw(
                    frappe._("Every commissioning checklist row needs an item description.")
                )
            if row.is_required and row.result not in ("Pass", "Not Applicable"):
                frappe.throw(
                    frappe._(
                        "Required commissioning checklist items must pass or be marked not applicable."
                    )
                )
            if row.is_required and row.result == "Not Applicable" and not (row.notes or "").strip():
                frappe.throw(
                    frappe._(
                        "Explain why a required commissioning checklist item is not applicable."
                    )
                )

        if not (self.handover_to_name or "").strip():
            frappe.throw(frappe._("Record the customer representative accepting the equipment."))
        if not self.handover_signature:
            frappe.throw(frappe._("A customer handover signature is required."))

        file_doc = frappe.get_doc("File", {"file_url": self.handover_signature})
        if not file_doc.is_private:
            file_doc.is_private = 1
            file_doc.save(ignore_permissions=True)
