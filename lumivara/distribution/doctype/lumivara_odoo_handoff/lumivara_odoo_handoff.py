# ruff: noqa: I001

import hashlib
import json
from datetime import timedelta

import frappe
from frappe.model.document import Document

ALLOWED_SOURCE_DOCTYPES = ("Sales Invoice", "Purchase Invoice", "Payment Entry")
ALLOWED_EVENT_TYPES = ("Created", "Cancelled")
HANDOFF_AUTHORITY_ROLES = {"Accounts Manager", "System Manager"}
MAX_ATTEMPTS_DEFAULT = 5
BACKOFF_BASE_MINUTES = 15
BACKOFF_CAP_MINUTES = 720

STATUS_TRANSITIONS = {
    "Pending": {"Queued", "Cancelled"},
    "Queued": {"Acknowledged", "Failed", "Cancelled"},
    "Failed": {"Queued", "Needs Review"},
    "Needs Review": {"Pending", "Cancelled"},
    "Acknowledged": {"Reconciled"},
    "Reconciled": set(),
    "Cancelled": set(),
}


class LumivaraOdooHandoff(Document):
    """Idempotent operational-event handoff contract toward the Odoo ledger.

    One record exists per (source document, event) pair; retries mutate the same
    record. The P4 transport will consume Queued rows, call record_failure on
    delivery errors and move rows through Acknowledged/Reconciled with a recorded
    Odoo document reference. No accounting ledger is created or mirrored here.
    """

    def validate(self):
        if self.source_doctype not in ALLOWED_SOURCE_DOCTYPES:
            frappe.throw(frappe._("Unsupported ERPNext source document type."))
        if self.event_type not in ALLOWED_EVENT_TYPES:
            frappe.throw(frappe._("Unsupported handoff event type."))
        if not frappe.db.exists(self.source_doctype, self.source_name):
            frappe.throw(frappe._("The source document does not exist."))

        payload_text = (self.payload_json or "").strip()
        if not payload_text:
            frappe.throw(frappe._("An operational snapshot payload is required."))
        try:
            json.loads(payload_text)
        except ValueError:
            frappe.throw(frappe._("The payload must be valid JSON."))

        self.handoff_key = hashlib.sha256(
            json.dumps(
                [self.source_doctype, self.source_name, self.event_type],
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        self.payload_sha256 = hashlib.sha256(payload_text.encode("utf-8")).hexdigest()

        duplicate = frappe.db.exists(
            "Lumivara Odoo Handoff",
            {"handoff_key": self.handoff_key, "name": ["!=", self.name or ""]},
        )
        if duplicate:
            frappe.throw(frappe._("This operational event is already queued for Odoo handoff."))

        previous = self.get_doc_before_save()
        if not previous:
            if self.status != "Pending":
                frappe.throw(frappe._("A new handoff must start in the Pending state."))
            return

        previous_status = previous.status
        if previous_status == "Reconciled":
            if self.payload_sha256 != previous.payload_sha256 or self.status != "Reconciled":
                frappe.throw(frappe._("Reconciled handoff records are immutable."))
            return

        status_changed = self.status != previous_status
        if status_changed and self.status not in STATUS_TRANSITIONS.get(previous_status, set()):
            frappe.throw(
                frappe._("Handoff status cannot move from {0} to {1}.").format(
                    previous_status, self.status
                )
            )
        if (
            status_changed
            and self.status in ("Queued", "Acknowledged", "Reconciled")
            and not HANDOFF_AUTHORITY_ROLES.intersection(frappe.get_roles())
        ):
            frappe.throw(
                frappe._("Only Accounts Manager or System Manager may advance a handoff.")
            )
        if self.status in ("Acknowledged", "Reconciled") and not (
            self.odoo_reference or ""
        ).strip():
            frappe.throw(
                frappe._(
                    "A recorded Odoo document reference is required once Odoo acknowledges "
                    "the handoff."
                )
            )

        if status_changed and self.status == "Queued":
            self.queued_by = frappe.session.user
            self.queued_on = frappe.utils.now_datetime()
        if status_changed and self.status == "Acknowledged":
            self.acknowledged_on = frappe.utils.now_datetime()
        if status_changed and self.status == "Reconciled":
            self.reconciled_on = frappe.utils.now_datetime()

    @frappe.whitelist()
    def record_failure(self, error_message=None):
        """Record a delivery failure: back off exponentially, dead-letter at the cap."""
        self._require_handoff_authority()
        if self.status != "Queued":
            frappe.throw(frappe._("Only queued handoffs can record delivery failures."))
        self.attempts = int(self.attempts or 0) + 1
        self.last_error = (error_message or "Unhandled delivery failure").strip()
        max_attempts = int(
            frappe.conf.get("lumivara_odoo_handoff_max_attempts") or MAX_ATTEMPTS_DEFAULT
        )
        if self.attempts >= max_attempts:
            self.status = "Needs Review"
            self.next_retry_on = None
        else:
            self.status = "Failed"
            backoff_minutes = min(
                BACKOFF_BASE_MINUTES * (2 ** (self.attempts - 1)), BACKOFF_CAP_MINUTES
            )
            self.next_retry_on = frappe.utils.now_datetime() + timedelta(minutes=backoff_minutes)
        self.save(ignore_permissions=True)
        return self.status

    @frappe.whitelist()
    def reset_for_retry(self):
        """Return a dead-lettered handoff to Pending after manual correction."""
        self._require_handoff_authority()
        if self.status != "Needs Review":
            frappe.throw(frappe._("Only dead-lettered handoffs can be reset for retry."))
        self.status = "Pending"
        self.next_retry_on = None
        self.save(ignore_permissions=True)
        return self.status

    def _require_handoff_authority(self):
        if not HANDOFF_AUTHORITY_ROLES.intersection(frappe.get_roles()):
            frappe.throw(
                frappe._(
                    "Only Accounts Manager or System Manager may operate the handoff queue."
                )
            )
