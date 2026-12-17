# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe


class TestSalesDocumentIntake(unittest.TestCase):
    def make_doc(self, **overrides):
        values = {
            "doctype": "Lumivara Sales Document Intake",
            "customer": "CUST-TEST",
            "document_type": "Purchase Order",
            "source_file": "/private/files/source.pdf",
            "received_on": "2026-12-17",
            "review_status": "Pending Review",
        }
        values.update(overrides)
        return frappe.get_doc(values)

    def test_intake_permissions_include_sales_roles(self):
        roles = {row.role for row in frappe.get_meta("Lumivara Sales Document Intake").permissions}
        self.assertEqual(roles, {"System Manager", "Sales User", "Sales Manager"})

    def test_extracted_payload_must_be_valid_json(self):
        doc = self.make_doc(extracted_payload="not-json")
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_verified_intake_records_authenticated_reviewer(self):
        doc = self.make_doc(review_status="Verified")
        frappe.set_user("sales.manager@example.test")
        self.addCleanup(frappe.set_user, "Administrator")
        with (
            patch("frappe.get_roles", return_value=["Sales Manager"]),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            doc.validate()
        self.assertEqual(doc.reviewed_by, "sales.manager@example.test")

    def test_forged_reviewer_metadata_is_not_accepted(self):
        doc = self.make_doc(
            review_status="Verified",
            reviewed_by="attacker@example.test",
            reviewed_on="2000-01-01 00:00:00",
        )
        frappe.set_user("sales.manager@example.test")
        self.addCleanup(frappe.set_user, "Administrator")
        with (
            patch("frappe.get_roles", return_value=["Sales Manager"]),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            doc.validate()
        self.assertEqual(doc.reviewed_by, "sales.manager@example.test")
        self.assertEqual(str(doc.reviewed_on), "2026-12-17 10:00:00")

    def test_sales_user_cannot_verify_source_document(self):
        doc = self.make_doc(review_status="Verified")
        with patch("frappe.get_roles", return_value=["Sales User"]):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_rejected_intake_requires_note(self):
        doc = self.make_doc(review_status="Rejected")
        with patch("frappe.get_roles", return_value=["Sales Manager"]):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_source_change_resets_verified_intake(self):
        doc = self.make_doc(
            review_status="Verified",
            reviewed_by="sales.manager@example.test",
            reviewed_on="2026-12-17 10:00:00",
        )
        doc.get_doc_before_save = lambda: frappe._dict(
            review_status="Verified",
            customer="CUST-TEST",
            document_type="Purchase Order",
            source_reference=None,
            source_file="/private/files/old.pdf",
            extracted_payload=None,
            reviewed_by="sales.manager@example.test",
            reviewed_on="2026-12-17 10:00:00",
        )
        doc.source_file = "/private/files/new.pdf"
        doc.validate()
        self.assertEqual(doc.review_status, "Pending Review")
        self.assertIsNone(doc.reviewed_by)

    def test_unverified_source_document_cannot_be_submitted(self):
        doc = self.make_doc(review_status="Pending Review")
        with self.assertRaises(frappe.ValidationError):
            doc.before_submit()

    def test_verified_source_document_passes_submission_gate(self):
        doc = self.make_doc(
            review_status="Verified",
            reviewed_by="sales.manager@example.test",
            reviewed_on="2026-12-17 10:00:00",
        )
        doc.before_submit()

    def test_submit_hook_does_not_create_sales_documents(self):
        doc = self.make_doc()
        self.assertIsNone(doc.on_submit())


if __name__ == "__main__":
    unittest.main()
