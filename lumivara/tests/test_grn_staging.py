# ruff: noqa: I001

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import frappe


class TestLumivaraGRNStaging(unittest.TestCase):
    def make_doc(self, **row_overrides):
        row = {
            "purchase_order_item": "po-item-1",
            "received_qty": 2.0,
            "batch_no": "",
            "expiry_date": None,
            "serial_numbers": "",
            "quality_status": "Pending Inspection",
            "discrepancy_type": "None",
            "discrepancy_notes": "",
        }
        row.update(row_overrides)
        doc = frappe.get_doc(
            {
                "doctype": "Lumivara GRN Staging",
                "purchase_order": "PO-TEST-001",
                "received_on": "2026-12-17",
                "items": [row],
            }
        )
        return doc

    def run_validation(
        self,
        doc,
        item=None,
        po_docstatus=1,
        po_item_name="po-item-1",
        ordered_qty=10,
        already_received_qty=0,
        staged_docs=None,
        staged_rows=None,
    ):
        po = SimpleNamespace(
            docstatus=po_docstatus,
            supplier="SUP-TEST",
            items=[
                SimpleNamespace(
                    name=po_item_name,
                    item_code="ITEM-TEST",
                    uom="Nos",
                    qty=ordered_qty,
                    received_qty=already_received_qty,
                )
            ],
        )
        item = item or frappe._dict(has_batch_no=0, has_expiry_date=0, has_serial_no=0)
        with (
            patch("frappe.get_doc", return_value=po),
            patch("frappe.get_cached_doc", return_value=item),
            patch(
                "frappe.get_all",
                side_effect=[staged_docs or [], staged_rows or []],
            ),
        ):
            doc.validate()

    def test_valid_staging_is_non_posting(self):
        doc = self.make_doc()
        self.run_validation(doc)
        self.assertEqual(doc.supplier, "SUP-TEST")
        self.assertEqual(doc.items[0].item_code, "ITEM-TEST")

    def test_receipt_cannot_exceed_remaining_po_quantity_without_excess_discrepancy(self):
        doc = self.make_doc(received_qty=11)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc)

    def test_previous_submitted_staging_qty_is_reserved_against_po_balance(self):
        doc = self.make_doc(received_qty=3)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(
                doc,
                ordered_qty=10,
                already_received_qty=2,
                staged_docs=["GRN-001"],
                staged_rows=[frappe._dict(received_qty=6)],
            )

    def test_already_posted_po_receipt_qty_is_deducted(self):
        doc = self.make_doc(received_qty=3)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc, ordered_qty=10, already_received_qty=8)

    def test_duplicate_po_lines_are_aggregated_before_quantity_check(self):
        doc = frappe.get_doc(
            {
                "doctype": "Lumivara GRN Staging",
                "purchase_order": "PO-TEST-001",
                "received_on": "2026-12-17",
                "items": [
                    {
                        "purchase_order_item": "po-item-1",
                        "received_qty": 6,
                        "discrepancy_type": "None",
                    },
                    {
                        "purchase_order_item": "po-item-1",
                        "received_qty": 6,
                        "discrepancy_type": "None",
                    },
                ],
            }
        )
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc)

    def test_documented_excess_can_be_staged_for_review(self):
        doc = self.make_doc(
            received_qty=11,
            discrepancy_type="Excess",
            discrepancy_notes="Supplier delivered one extra unit; pending buyer decision.",
        )
        self.run_validation(doc)

    def test_draft_purchase_order_is_rejected(self):
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(), po_docstatus=0)

    def test_item_from_another_purchase_order_is_rejected(self):
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(), po_item_name="different-item")

    def test_batch_is_required_when_item_is_batch_tracked(self):
        item = frappe._dict(has_batch_no=1, has_expiry_date=0, has_serial_no=0)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(), item=item)

    def test_expiry_is_required_when_item_requires_expiry(self):
        item = frappe._dict(has_batch_no=0, has_expiry_date=1, has_serial_no=0)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(), item=item)

    def test_expired_batch_is_rejected(self):
        item = frappe._dict(has_batch_no=0, has_expiry_date=0, has_serial_no=0)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(expiry_date="2026-12-16"), item=item)

    def test_serial_count_must_match_quantity(self):
        item = frappe._dict(has_batch_no=0, has_expiry_date=0, has_serial_no=1)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(serial_numbers="SN-001"), item=item)

    def test_duplicate_serials_are_rejected(self):
        item = frappe._dict(has_batch_no=0, has_expiry_date=0, has_serial_no=1)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(serial_numbers="SN-001\nSN-001"), item=item)

    def test_duplicate_serials_across_rows_are_rejected(self):
        doc = frappe.get_doc(
            {
                "doctype": "Lumivara GRN Staging",
                "purchase_order": "PO-TEST-001",
                "received_on": "2026-12-17",
                "items": [
                    {
                        "purchase_order_item": "po-item-1",
                        "received_qty": 1,
                        "serial_numbers": "SN-001",
                        "discrepancy_type": "None",
                    },
                    {
                        "purchase_order_item": "po-item-1",
                        "received_qty": 1,
                        "serial_numbers": "SN-001",
                        "discrepancy_type": "None",
                    },
                ],
            }
        )
        item = frappe._dict(has_batch_no=0, has_expiry_date=0, has_serial_no=1)
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc, item=item)

    def test_submit_hook_does_not_post_stock_or_finance(self):
        doc = self.make_doc()
        self.assertIsNone(doc.on_submit())

    def test_staging_permissions_are_limited_to_approved_roles(self):
        roles = {row.role for row in frappe.get_meta("Lumivara GRN Staging").permissions}
        self.assertEqual(roles, {"System Manager", "Stock User"})

    def test_discrepancy_requires_explanation(self):
        with self.assertRaises(frappe.ValidationError):
            self.run_validation(self.make_doc(discrepancy_type="Damaged"))


if __name__ == "__main__":
    unittest.main()
