# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.sales_operations.doctype.lumivara_customer_qualification_evidence.lumivara_customer_qualification_evidence import (
    LumivaraCustomerQualificationEvidence,
)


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
        with patch("frappe.session.user", "sales.manager@example.test"), patch(
            "frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"
        ):
            doc.validate()
        self.assertEqual(doc.reviewed_by, "sales.manager@example.test")
        self.assertEqual(str(doc.reviewed_on), "2026-12-17 10:00:00")

    def test_rejection_requires_review_note(self):
        doc = self.make_doc(review_status="Rejected")
        with self.assertRaises(frappe.ValidationError):
            doc.validate()


if __name__ == "__main__":
    unittest.main()
