# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.inventory_control.reconciliation_quality_guard import (
    validate_reconciliation_batch_quality,
)


class TestReconciliationQualityGuard(unittest.TestCase):
    def make_doc(self, new_bundle="BUNDLE-NEW", current_bundle=None, batch_no=None):
        return frappe._dict(
            doctype="Stock Reconciliation",
            items=[
                frappe._dict(
                    serial_and_batch_bundle=new_bundle,
                    current_serial_and_batch_bundle=current_bundle,
                    batch_no=batch_no,
                )
            ],
        )

    def test_guard_is_opt_in_until_legacy_stock_is_reviewed(self):
        bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-HOLD")])
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": False}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all") as get_all,
        ):
            self.assertIsNone(validate_reconciliation_batch_quality(self.make_doc()))
            get_all.assert_not_called()

    def test_released_batches_pass(self):
        bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-OK")])
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": True}),
            patch("frappe.get_doc", return_value=bundle) as get_doc,
            patch("frappe.get_all", return_value=[frappe._dict(status="Released")]) as get_qc,
        ):
            self.assertIsNone(validate_reconciliation_batch_quality(self.make_doc()))
        get_doc.assert_called_once_with("Serial and Batch Bundle", "BUNDLE-NEW")
        get_qc.assert_called_once()

    def test_new_bundle_holding_batch_is_blocked(self):
        bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-HOLD")])
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all", return_value=[frappe._dict(status="Quarantined")]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_reconciliation_batch_quality(self.make_doc())

    def test_missing_qc_record_fails_closed_when_guard_enabled(self):
        bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-UNREVIEWED")])
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all", return_value=[]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_reconciliation_batch_quality(self.make_doc())

    def test_precount_bundle_holding_batch_is_blocked(self):
        new_bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-OK")])
        current_bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-HOLD")])
        doc = self.make_doc(new_bundle="BUNDLE-NEW", current_bundle="BUNDLE-CURRENT")
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": True}),
            patch("frappe.get_doc", side_effect=[new_bundle, current_bundle]) as get_doc,
            patch(
                "frappe.get_all",
                side_effect=[[frappe._dict(status="Released")], [frappe._dict(status="Recalled")]],
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_reconciliation_batch_quality(doc)
        self.assertEqual(
            get_doc.call_args_list[0], patch.call("Serial and Batch Bundle", "BUNDLE-NEW")
        )
        self.assertEqual(
            get_doc.call_args_list[1], patch.call("Serial and Batch Bundle", "BUNDLE-CURRENT")
        )

    def test_recall_blocks_reconciliation(self):
        bundle = frappe._dict(entries=[frappe._dict(batch_no="BATCH-RECALLED")])
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all", return_value=[frappe._dict(status="Recalled")]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_reconciliation_batch_quality(self.make_doc())

    def test_legacy_direct_batch_field_is_checked(self):
        doc = self.make_doc(new_bundle=None, batch_no="BATCH-OLD")
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": True}),
            patch("frappe.get_all", return_value=[frappe._dict(status="Pending Review")]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_reconciliation_batch_quality(doc)

    def test_rows_without_batch_identity_pass(self):
        doc = self.make_doc(new_bundle=None, batch_no=None)
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_reconciliation": True}),
            patch("frappe.get_doc") as get_doc,
            patch("frappe.get_all") as get_all,
        ):
            self.assertIsNone(validate_reconciliation_batch_quality(doc))
            get_doc.assert_not_called()
            get_all.assert_not_called()


if __name__ == "__main__":
    unittest.main()
