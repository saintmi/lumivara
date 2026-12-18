# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.procurement.doctype.lumivara_supplier_authorization_evidence.lumivara_supplier_authorization_evidence import (
    LumivaraSupplierAuthorizationEvidence,
)


def _evidence(previous=None, **kwargs):
    doc = frappe._dict(
        name="LSAE-0001",
        supplier="SUP-1",
        authorization_type="Product Authorization",
        product_reference="P-1",
        reference_no="R-1",
        attachment="/files/authorization.pdf",
        issued_on="2026-01-01",
        expires_on="2027-01-01",
        review_status=kwargs.get("review_status", "Pending Review"),
        reviewed_by=kwargs.get("reviewed_by"),
        reviewed_on=kwargs.get("reviewed_on"),
        review_notes=kwargs.get("review_notes", ""),
    )
    doc.get_doc_before_save = lambda: previous
    return doc


class TestSupplierAuthorizationEvidence(unittest.TestCase):
    def test_verify_requires_authorized_role(self):
        doc = _evidence(review_status="Verified")
        with patch("frappe.get_roles", return_value=[]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraSupplierAuthorizationEvidence.validate(doc)

    def test_verified_provenance_is_recorded_server_side(self):
        doc = _evidence(review_status="Verified")
        with (
            patch("frappe.get_roles", return_value=["Purchase Manager"]),
            patch("frappe.session", frappe._dict(user="purchase-manager")),
            patch("frappe.utils.now_datetime", return_value="2026-12-17 10:00:00"),
        ):
            LumivaraSupplierAuthorizationEvidence.validate(doc)
        self.assertEqual(doc.reviewed_by, "purchase-manager")
        self.assertEqual(doc.reviewed_on, "2026-12-17 10:00:00")

    def test_forged_provenance_is_replaced_by_server_record(self):
        previous = frappe._dict(
            review_status="Verified",
            supplier="SUP-1",
            authorization_type="Product Authorization",
            product_reference="P-1",
            reference_no="R-1",
            attachment="/files/authorization.pdf",
            issued_on="2026-01-01",
            expires_on="2027-01-01",
            reviewed_by="original-reviewer",
            reviewed_on="2026-06-01 09:00:00",
        )
        doc = _evidence(previous=previous, review_status="Verified", reviewed_by="forger")
        with patch("frappe.get_roles", return_value=["Purchase Manager"]):
            LumivaraSupplierAuthorizationEvidence.validate(doc)
        self.assertEqual(doc.reviewed_by, "original-reviewer")
        self.assertEqual(doc.reviewed_on, "2026-06-01 09:00:00")

    def test_source_change_resets_verification(self):
        previous = frappe._dict(
            review_status="Verified",
            supplier="SUP-1",
            authorization_type="Product Authorization",
            product_reference="P-1",
            reference_no="R-1",
            attachment="/files/authorization.pdf",
            issued_on="2026-01-01",
            expires_on="2027-01-01",
            reviewed_by="original-reviewer",
            reviewed_on="2026-06-01 09:00:00",
        )
        doc = _evidence(
            previous=previous,
            review_status="Verified",
            attachment="/files/replaced.pdf",
        )
        with patch("frappe.get_roles", return_value=["Purchase Manager"]):
            LumivaraSupplierAuthorizationEvidence.validate(doc)
        self.assertEqual(doc.review_status, "Pending Review")
        self.assertIsNone(doc.reviewed_by)
        self.assertIsNone(doc.reviewed_on)

    def test_expiry_cannot_precede_issue_date(self):
        doc = _evidence(expires_on="2025-01-01")
        with self.assertRaises(frappe.ValidationError):
            LumivaraSupplierAuthorizationEvidence.validate(doc)

    def test_rejection_requires_review_note(self):
        doc = _evidence(review_status="Rejected")
        with patch("frappe.get_roles", return_value=["Purchase Manager"]):
            with self.assertRaises(frappe.ValidationError):
                LumivaraSupplierAuthorizationEvidence.validate(doc)

    def test_supplier_authorization_permissions_are_limited(self):
        roles = {
            row.role
            for row in frappe.get_meta("Lumivara Supplier Authorization Evidence").permissions
        }
        self.assertEqual(roles, {"System Manager", "Purchase Manager", "Purchase User"})


if __name__ == "__main__":
    unittest.main()
