# ruff: noqa: I001

import unittest
from unittest.mock import MagicMock, patch

import frappe
from lumivara.inventory_control.doctype.lumivara_batch_disposal.lumivara_batch_disposal import (
    LumivaraBatchDisposal,
)


def _disposal(**kwargs):
    data = frappe._dict(
        doctype="Lumivara Batch Disposal",
        name="LBD-0001",
        batch="BATCH-1",
        item_code=None,
        quantity=5.0,
        stock_uom=None,
        warehouse="Stores - W",
        disposal_reason="Expired",
        disposal_method="Incineration",
        disposal_date="2026-12-17",
        stock_entry="STE-0001",
        disposal_certificate="",
        certificate_reference="",
        authorized_by=None,
        notes="",
    )
    data.update(kwargs)
    doc = LumivaraBatchDisposal(data)
    doc.get_doc_before_save = lambda: None
    return doc


def _submitted_material_issue(items):
    # A real Document (not frappe._dict) so controller access to `entry.items`
    # resolves to the child rows instead of the dict built-in method.
    return frappe.get_doc(
        {"doctype": "Stock Entry", "docstatus": 1, "purpose": "Material Issue", "items": items}
    )


class TestBatchDisposal(unittest.TestCase):
    def test_quantity_must_be_positive(self):
        doc = _disposal(quantity=0)
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_item_code_is_set_from_batch_server_side(self):
        doc = _disposal()
        entry = _submitted_material_issue([frappe._dict(batch_no="BATCH-1")])
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1") as get_value,
            patch("frappe.get_doc", return_value=entry),
        ):
            doc.validate()
        self.assertEqual(doc.item_code, "ITEM-1")
        get_value.assert_called_once_with("Batch", "BATCH-1", "item")

    def test_stock_entry_evidence_is_required(self):
        doc = _disposal(stock_entry="")
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_stock_entry_evidence_must_be_submitted(self):
        doc = _disposal()
        entry = frappe.get_doc(
            {"doctype": "Stock Entry", "docstatus": 0, "purpose": "Material Issue", "items": []}
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
            patch("frappe.get_doc", return_value=entry),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_stock_entry_purpose_must_be_material_issue(self):
        doc = _disposal()
        entry = frappe._dict(docstatus=1, purpose="Manufacture", items=[])
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
            patch("frappe.get_doc", return_value=entry),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_stock_entry_must_contain_the_batch(self):
        doc = _disposal()
        entry = _submitted_material_issue(
            [frappe._dict(batch_no="OTHER", serial_and_batch_bundle="")]
        )
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
            patch("frappe.get_doc", return_value=entry),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_bundle_entries_can_provide_batch_evidence(self):
        doc = _disposal()
        entry = _submitted_material_issue(
            [frappe._dict(batch_no="", serial_and_batch_bundle="SBB-1")]
        )
        bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-1")])

        def fake_get_doc(doctype, name=None):
            if doctype == "Stock Entry":
                return entry
            if doctype == "Serial and Batch Bundle":
                return bundle
            raise AssertionError(doctype)

        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
            patch("frappe.get_doc", side_effect=fake_get_doc),
        ):
            doc.validate()

    def test_other_reason_requires_notes(self):
        doc = _disposal(disposal_reason="Other", notes="")
        entry = _submitted_material_issue([frappe._dict(batch_no="BATCH-1")])
        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
            patch("frappe.get_doc", return_value=entry),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_certificate_is_forced_private(self):
        doc = _disposal(disposal_certificate="/files/disposal.pdf")
        entry = _submitted_material_issue([frappe._dict(batch_no="BATCH-1")])
        file_doc = frappe._dict(is_private=0, save=MagicMock())

        def fake_get_doc(doctype, name=None):
            if doctype == "Stock Entry":
                return entry
            if doctype == "File":
                return file_doc
            raise AssertionError(doctype)

        with (
            patch("frappe.db.exists", return_value=True),
            patch("frappe.db.get_value", return_value="ITEM-1"),
            patch("frappe.get_doc", side_effect=fake_get_doc),
            patch("frappe.session", frappe._dict(user="stock-manager")),
        ):
            doc.validate()
        self.assertEqual(file_doc.is_private, 1)
        file_doc.save.assert_called_once_with(ignore_permissions=True)
        self.assertEqual(doc.authorized_by, "stock-manager")

    def test_disposal_permissions_are_limited(self):
        roles = {row.role for row in frappe.get_meta("Lumivara Batch Disposal").permissions}
        self.assertEqual(roles, {"System Manager", "Stock Manager"})


if __name__ == "__main__":
    unittest.main()
