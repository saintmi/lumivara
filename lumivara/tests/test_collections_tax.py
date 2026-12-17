# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe

from lumivara.collections.doctype.lumivara_collection_followup.lumivara_collection_followup import (
    LumivaraCollectionFollowup,
)
from lumivara.tax_operations.doctype.lumivara_tax_artifact_queue.lumivara_tax_artifact_queue import (
    LumivaraTaxArtifactQueue,
)


class TestCollectionAndTaxOperations(unittest.TestCase):
    def test_closed_collection_requires_outcome(self):
        doc = frappe._dict(status="Closed", outcome_notes="")
        with self.assertRaises(frappe.ValidationError):
            LumivaraCollectionFollowup.validate(doc)

    def test_collection_is_operational_only(self):
        doc = frappe._dict(
            status="Open", outcome_notes="", next_followup_on=None, invoice_due_date=None
        )
        LumivaraCollectionFollowup.validate(doc)

    def make_tax_doc(self, **overrides):
        values = {
            "doctype": "Lumivara Tax Artifact Queue",
            "artifact_type": "VAT Output",
            "tax_period": "2026-12",
            "schema_version": "coretax-template-2026-12",
            "payload_json": '{"sample":true}',
            "status": "Draft",
            "approved_by": None,
            "approved_on": None,
            "export_reference": None,
            "exported_on": None,
            "rejection_reason": None,
            "payload_sha256": None,
            "name": None,
            "meta": frappe._dict(fields=[]),
        }
        values.update(overrides)
        doc = frappe._dict(values)
        doc.get_doc_before_save = lambda: doc.previous
        doc.previous = None
        return doc

    def validate_transition(self, status, previous_status, roles, **overrides):
        doc = self.make_tax_doc(status=status, **overrides)
        doc.previous = frappe._dict(
            status=previous_status,
            approved_by="trusted.manager@example.test",
            approved_on="2026-12-17 09:00:00",
        )
        with patch("frappe.get_roles", return_value=roles):
            LumivaraTaxArtifactQueue.validate(doc)
        return doc

    def test_tax_payload_hash_is_computed(self):
        doc = self.make_tax_doc()
        LumivaraTaxArtifactQueue.validate(doc)
        self.assertEqual(len(doc.payload_sha256), 64)

    def test_invalid_tax_period_is_rejected(self):
        doc = self.make_tax_doc(tax_period="2026-13")
        with self.assertRaises(frappe.ValidationError):
            LumivaraTaxArtifactQueue.validate(doc)

    def test_exported_requires_manual_reference_and_date(self):
        doc = self.make_tax_doc(status="Exported")
        doc.previous = frappe._dict(
            status="Approved for Export",
            approved_by="manager@example.test",
            approved_on="2026-12-17 09:00:00",
        )
        with patch("frappe.get_roles", return_value=["Accounts Manager"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraTaxArtifactQueue.validate(doc)

    def test_rejected_tax_artifact_requires_reason(self):
        doc = self.make_tax_doc(status="Rejected")
        doc.previous = frappe._dict(status="Ready for Review")
        with patch("frappe.get_roles", return_value=["Accounts Manager"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraTaxArtifactQueue.validate(doc)

    def test_payload_change_resets_ready_for_review_to_draft(self):
        doc = self.make_tax_doc(status="Ready for Review")
        doc.previous = frappe._dict(
            status="Ready for Review",
            artifact_type="VAT Output",
            tax_period="2026-12",
            schema_version="coretax-template-2026-12",
            payload_json='{"sample":true}',
        )
        doc.payload_json = '{"sample":false}'
        with patch("frappe.get_roles", return_value=["Accounts User"]):
            LumivaraTaxArtifactQueue.validate(doc)
        self.assertEqual(doc.status, "Draft")

    def test_approved_payload_is_immutable(self):
        doc = self.make_tax_doc(status="Approved for Export")
        doc.previous = frappe._dict(
            status="Approved for Export",
            artifact_type="VAT Output",
            tax_period="2026-12",
            schema_version="coretax-template-2026-12",
            payload_json='{"sample":true}',
            approved_by="manager@example.test",
            approved_on="2026-12-17 09:00:00",
        )
        doc.payload_json = '{"sample":false}'
        with self.assertRaises(frappe.ValidationError):
            LumivaraTaxArtifactQueue.validate(doc)

    def test_rejection_requires_manager_role(self):
        doc = self.make_tax_doc(status="Rejected", rejection_reason="Invalid source")
        doc.previous = frappe._dict(status="Ready for Review")
        with patch("frappe.get_roles", return_value=["Accounts User"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraTaxArtifactQueue.validate(doc)

    def test_approval_requires_manager_role(self):
        doc = self.make_tax_doc(status="Approved for Export")
        doc.previous = frappe._dict(status="Ready for Review")
        with patch("frappe.get_roles", return_value=["Accounts User"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraTaxArtifactQueue.validate(doc)

    def test_approval_overwrites_forged_reviewer_metadata(self):
        doc = self.make_tax_doc(
            status="Approved for Export",
            approved_by="attacker@example.test",
            approved_on="2000-01-01 00:00:00",
        )
        doc.previous = frappe._dict(status="Ready for Review")
        frappe.set_user("manager@example.test")
        self.addCleanup(frappe.set_user, "Administrator")
        with (
            patch("frappe.get_roles", return_value=["Accounts Manager"]),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            LumivaraTaxArtifactQueue.validate(doc)
        self.assertEqual(doc.approved_by, "manager@example.test")
        self.assertEqual(str(doc.approved_on), "2026-12-17 10:00:00")

    def test_only_accounts_roles_can_move_draft_to_review(self):
        doc = self.make_tax_doc(status="Ready for Review")
        doc.previous = frappe._dict(status="Draft")
        with patch("frappe.get_roles", return_value=["Sales User"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraTaxArtifactQueue.validate(doc)


if __name__ == "__main__":
    unittest.main()
