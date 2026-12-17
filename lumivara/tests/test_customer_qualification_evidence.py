# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe


class TestCustomerQualificationEvidence(unittest.TestCase):
    def make_doc(self, **overrides):
        values = {
            "doctype": "Lumivara Customer Qualification Evidence",
            "customer": "CUST-TEST",
            "evidence_type": "Business License",
            "attachment": "/private/files/test.pdf",
            "review_status": "Pending Review",
        }
        values.update(overrides)
        return frappe.get_doc(values)

    def test_expiry_cannot_precede_issue_date(self):
        doc = self.make_doc(issued_on="2026-12-18", expires_on="2026-12-17")
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_verified_evidence_records_reviewer(self):
        doc = self.make_doc(review_status="Verified")
        with (
            patch("frappe.session.user", "sales.manager@example.test"),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            doc.validate()
        self.assertEqual(doc.reviewed_by, "sales.manager@example.test")
        self.assertEqual(str(doc.reviewed_on), "2026-12-17 10:00:00")

    def test_evidence_permissions_are_limited_to_sales_managers(self):
        roles = {
            row.role
            for row in frappe.get_meta("Lumivara Customer Qualification Evidence").permissions
        }
        self.assertEqual(roles, {"System Manager", "Sales Manager"})

    def test_source_change_resets_verified_evidence(self):
        doc = self.make_doc(
            review_status="Verified",
            reviewed_by="sales.manager@example.test",
            reviewed_on="2026-12-17 10:00:00",
        )
        doc.get_doc_before_save = lambda: frappe._dict(
            review_status="Verified",
            customer="CUST-TEST",
            evidence_type="Business License",
            reference_no=None,
            attachment="/private/files/old.pdf",
            issued_on=None,
            expires_on=None,
        )
        doc.attachment = "/private/files/new.pdf"
        doc.validate()
        self.assertEqual(doc.review_status, "Pending Review")
        self.assertIsNone(doc.reviewed_by)

    def test_rejection_requires_review_note(self):
        doc = self.make_doc(review_status="Rejected")
        with self.assertRaises(frappe.ValidationError):
            doc.validate()


if __name__ == "__main__":
    unittest.main()
