# ruff: noqa: I001

import hashlib
import unittest
from unittest.mock import patch

import frappe
from lumivara.distribution.doctype.lumivara_odoo_handoff.lumivara_odoo_handoff import (
    LumivaraOdooHandoff,
)

VALID_PAYLOAD = '{"invoice": "ACC-001", "total": 1000}'
PREV_HASH = hashlib.sha256(VALID_PAYLOAD.encode("utf-8")).hexdigest()


def _handoff(status="Pending", previous_status=None, **kwargs):
    doc = frappe._dict(
        name=kwargs.get("name", "LOH-0001"),
        company="Lumivara Ltd",
        source_doctype="Sales Invoice",
        source_name="SINV-2026-0001",
        event_type="Created",
        payload_json=kwargs.get("payload_json", VALID_PAYLOAD),
        payload_sha256=None,
        handoff_key=None,
        status=status,
        attempts=kwargs.get("attempts", 0),
        last_error="",
        next_retry_on=None,
        odoo_reference=kwargs.get("odoo_reference", ""),
        acknowledged_on=None,
        reconciled_on=None,
        queued_by=None,
        queued_on=None,
    )
    if previous_status:
        doc.get_doc_before_save = lambda: frappe._dict(
            status=previous_status, payload_sha256=PREV_HASH
        )
    else:
        doc.get_doc_before_save = lambda: None
    return doc


class TestOdooHandoffValidation(unittest.TestCase):
    def test_handoff_key_is_stable_and_payload_hash_is_server_computed(self):
        doc = _handoff(source_name="  SINV-2026-0001 ")
        with patch("frappe.db.exists", side_effect=[True, False]):
            LumivaraOdooHandoff.validate(doc)
        self.assertEqual(len(doc.handoff_key), 64)
        self.assertEqual(doc.source_name, "SINV-2026-0001")
        self.assertEqual(doc.payload_sha256, PREV_HASH)

    def test_duplicate_handoff_is_rejected(self):
        doc = _handoff()
        with patch("frappe.db.exists", side_effect=[True, True]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.validate(doc)

    def test_payload_must_be_valid_json(self):
        doc = _handoff(payload_json="not-json{")
        with patch("frappe.db.exists", return_value=True):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.validate(doc)

    def test_unsupported_source_doctype_is_rejected(self):
        doc = _handoff()
        doc.source_doctype = "Delivery Note"
        with self.assertRaises(frappe.ValidationError):
            LumivaraOdooHandoff.validate(doc)

    def test_new_handoff_must_start_pending(self):
        doc = _handoff(status="Queued")
        with patch("frappe.db.exists", side_effect=[True, False]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.validate(doc)

    def test_direct_jump_from_queued_to_reconciled_is_rejected(self):
        doc = _handoff(status="Reconciled", previous_status="Queued", odoo_reference="ACC-1")
        with patch("frappe.db.exists", side_effect=[True, False]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.validate(doc)

    def test_advancing_requires_authorized_role(self):
        doc = _handoff(status="Queued", previous_status="Pending")
        with (
            patch("frappe.db.exists", side_effect=[True, False]),
            patch("frappe.get_roles", return_value=[]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.validate(doc)

    def test_queued_provenance_is_recorded_server_side(self):
        doc = _handoff(status="Queued", previous_status="Pending")
        with (
            patch("frappe.db.exists", side_effect=[True, False]),
            patch("frappe.get_roles", return_value=["Accounts Manager"]),
            patch("frappe.session", frappe._dict(user="acc-manager")),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            LumivaraOdooHandoff.validate(doc)
        self.assertEqual(doc.queued_by, "acc-manager")
        self.assertEqual(doc.queued_on, "2026-12-17 10:00:00")

    def test_reconciled_records_are_immutable(self):
        doc = _handoff(status="Reconciled", previous_status="Reconciled", odoo_reference="ACC-1")
        with patch("frappe.db.exists", side_effect=[True, False]):
            LumivaraOdooHandoff.validate(doc)

        changed = _handoff(
            status="Reconciled",
            previous_status="Reconciled",
            odoo_reference="ACC-1",
            payload_json='{"invoice": "ACC-001", "total": 2000}',
        )
        with patch("frappe.db.exists", side_effect=[True, False]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.validate(changed)


class TestOdooHandoffOperations(unittest.TestCase):
    def test_record_failure_backs_off_and_counts_attempts(self):
        doc = _handoff(status="Queued")
        doc.save = lambda **kwargs: None
        with (
            patch("frappe.conf", frappe._dict()),
            patch("frappe.get_roles", return_value=["Accounts Manager"]),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            status = LumivaraOdooHandoff.record_failure(doc, error_message="connection refused")
        self.assertEqual(status, "Failed")
        self.assertEqual(doc.attempts, 1)
        self.assertEqual(doc.last_error, "connection refused")
        self.assertIsNotNone(doc.next_retry_on)

    def test_record_failure_dead_letters_at_max_attempts(self):
        doc = _handoff(status="Queued", attempts=4)
        doc.save = lambda **kwargs: None
        with (
            patch("frappe.conf", frappe._dict()),
            patch("frappe.get_roles", return_value=["System Manager"]),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            status = LumivaraOdooHandoff.record_failure(doc, error_message="dead")
        self.assertEqual(status, "Needs Review")
        self.assertIsNone(doc.next_retry_on)

    def test_record_failure_is_role_gated(self):
        doc = _handoff(status="Queued")
        with patch("frappe.get_roles", return_value=[]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.record_failure(doc)

    def test_record_failure_requires_queued_status(self):
        doc = _handoff(status="Pending")
        with patch("frappe.get_roles", return_value=["Accounts Manager"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.record_failure(doc)

    def test_reset_for_retry_returns_dead_letter_to_pending(self):
        doc = _handoff(status="Needs Review")
        doc.next_retry_on = "2026-12-18 10:00:00"
        doc.save = lambda **kwargs: None
        with patch("frappe.get_roles", return_value=["Accounts Manager"]):
            status = LumivaraOdooHandoff.reset_for_retry(doc)
        self.assertEqual(status, "Pending")
        self.assertIsNone(doc.next_retry_on)

    def test_reset_for_retry_rejects_other_statuses(self):
        doc = _handoff(status="Queued")
        with patch("frappe.get_roles", return_value=["Accounts Manager"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraOdooHandoff.reset_for_retry(doc)

    def test_handoff_permissions_are_limited(self):
        permissions = frappe.get_meta("Lumivara Odoo Handoff").permissions
        roles = {row.role for row in permissions}
        self.assertEqual(roles, {"System Manager", "Accounts Manager", "Accounts User"})
        accounts = {
            row.role: row
            for row in permissions
            if row.role in ("Accounts User", "Accounts Manager")
        }
        self.assertTrue(all(row.read for row in accounts.values()))
        self.assertTrue(all(not row.write and not row.create for row in accounts.values()))


if __name__ == "__main__":
    unittest.main()
