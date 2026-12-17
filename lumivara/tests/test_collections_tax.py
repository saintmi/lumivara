# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe

from lumivara.collections.doctype.lumivara_collection_followup.lumivara_collection_followup import (
    LumivaraCollectionFollowup,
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
        }
        values.update(overrides)
        return frappe.get_doc(values)

    def test_tax_payload_hash_is_computed(self):
        doc = self.make_tax_doc()
        doc.validate()
        self.assertEqual(len(doc.payload_sha256), 64)

    def test_invalid_tax_period_is_rejected(self):
        doc = self.make_tax_doc(tax_period="2026-13")
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_exported_requires_manual_reference_and_date(self):
        doc = self.make_tax_doc(status="Exported")
        doc.get_doc_before_save = lambda: frappe._dict(status="Approved for Export")
        with patch("frappe.get_roles", return_value=["Stock Manager", "Sales Manager", "Accounts Manager"]):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_rejected_tax_artifact_requires_reason(self):
        doc = self.make_tax_doc(status="Rejected")
        doc.get_doc_before_save = lambda: frappe._dict(status="Ready for Review")
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_payload_change_resets_ready_for_review_to_draft(self):
        doc = self.make_tax_doc(status="Ready for Review")
        doc.get_doc_before_save = lambda: frappe._dict(
            status="Ready for Review",
            artifact_type="VAT Output",
            tax_period="2026-12",
            schema_version="coretax-template-2026-12",
            payload_json='{"sample":true}',
        )
        doc.payload_json = '{"sample":false}'
        doc.validate()
        self.assertEqual(doc.status, "Draft")

    def test_approved_payload_is_immutable(self):
        doc = self.make_tax_doc(status="Approved for Export")
        doc.get_doc_before_save = lambda: frappe._dict(
            status="Approved for Export",
            artifact_type="VAT Output",
            tax_period="2026-12",
            schema_version="coretax-template-2026-12",
            payload_json='{"sample":true}',
        )
        doc.payload_json = '{"sample":false}'
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_rejection_requires_manager_role(self):
        doc = self.make_tax_doc(status="Rejected", rejection_reason="Invalid source")
        doc.get_doc_before_save = lambda: frappe._dict(status="Ready for Review")
        with patch("frappe.get_roles", return_value=[]):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_approval_requires_manager_role(self):
        doc = self.make_tax_doc(status="Approved for Export")
        doc.get_doc_before_save = lambda: frappe._dict(status="Ready for Review")
        with patch("frappe.get_roles", return_value=[]):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()


if __name__ == "__main__":
    unittest.main()
