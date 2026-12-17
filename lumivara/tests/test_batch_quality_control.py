# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.inventory_control.doctype.lumivara_batch_quality_control.lumivara_batch_quality_control import (
    LumivaraBatchQualityControl,
)


class TestBatchQualityControl(unittest.TestCase):
    def test_quarantine_requires_reason(self):
        doc = frappe._dict(batch="BATCH-1", status="Quarantined", reason="")
        doc.get_doc_before_save = lambda: None
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_roles", return_value=["Stock Manager", "Sales Manager", "Accounts Manager"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraBatchQualityControl.validate(doc)

    def test_release_requires_authorized_role(self):
        doc = frappe._dict(batch="BATCH-1", status="Released", reason="")
        doc.get_doc_before_save = lambda: None
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_roles", return_value=[]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraBatchQualityControl.validate(doc)

    def test_release_from_hold_requires_review_note(self):
        doc = frappe._dict(batch="BATCH-1", status="Released", reason="", review_notes="")
        doc.get_doc_before_save = lambda: frappe._dict(status="Quarantined")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_roles", return_value=["Stock Manager", "Sales Manager", "Accounts Manager"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraBatchQualityControl.validate(doc)

    def test_new_batch_release_requires_review_note(self):
        doc = frappe._dict(batch="BATCH-1", status="Released", reason="", review_notes="")
        doc.get_doc_before_save = lambda: frappe._dict(status="Pending Review")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.get_roles", return_value=["Stock Manager", "Sales Manager", "Accounts Manager"]),
        ):
            with self.assertRaises(frappe.ValidationError):
                LumivaraBatchQualityControl.validate(doc)

    def test_quality_control_permissions_are_limited(self):
        roles = {row.role for row in frappe.get_meta("Lumivara Batch Quality Control").permissions}
        self.assertEqual(roles, {"System Manager", "Stock Manager"})


if __name__ == "__main__":
    unittest.main()
