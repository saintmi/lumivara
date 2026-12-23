import unittest
from unittest.mock import patch

import frappe

from lumivara.inventory_control.outbound_quality_guard import (
    validate_outbound_batch_quality,
)


class TestOutboundQualityGuard(unittest.TestCase):
    def make_doc(self, bundle="BUNDLE-1", batch_no=None):
        return frappe._dict(
            doctype="Delivery Note",
            items=[frappe._dict(serial_and_batch_bundle=bundle, batch_no=batch_no)],
        )

    def test_guard_is_opt_in_until_legacy_stock_is_reviewed(self):
        with patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": False}):
            self.assertIsNone(validate_outbound_batch_quality(self.make_doc()))

    def test_outward_bundle_requires_latest_qc_release(self):
        bundle = frappe._dict(
            type_of_transaction="Outward",
            entries=[frappe._dict(batch_no="BATCH-HOLD")],
        )
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all", return_value=[frappe._dict(status="Quarantined")]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_outbound_batch_quality(self.make_doc())

    def test_missing_qc_record_fails_closed_when_guard_enabled(self):
        bundle = frappe._dict(
            type_of_transaction="Outward",
            entries=[frappe._dict(batch_no="BATCH-UNREVIEWED")],
        )
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all", return_value=[]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_outbound_batch_quality(self.make_doc())

    def test_released_batch_can_be_posted(self):
        bundle = frappe._dict(
            type_of_transaction="Outward",
            entries=[frappe._dict(batch_no="BATCH-OK")],
        )
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all", return_value=[frappe._dict(status="Released")]),
        ):
            self.assertIsNone(validate_outbound_batch_quality(self.make_doc()))

    def test_inward_bundle_is_not_blocked_by_outbound_guard(self):
        bundle = frappe._dict(
            type_of_transaction="Inward",
            entries=[frappe._dict(batch_no="BATCH-NEW")],
        )
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all") as get_all,
        ):
            self.assertIsNone(validate_outbound_batch_quality(self.make_doc()))
            get_all.assert_not_called()

    def test_legacy_direct_batch_field_is_checked(self):
        doc = self.make_doc(bundle=None, batch_no="BATCH-OLD")
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_all", return_value=[]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_outbound_batch_quality(doc)



    def test_recalled_batch_is_blocked_from_outbound_posting(self):
        bundle = frappe._dict(
            type_of_transaction="Outward",
            entries=[frappe._dict(batch_no="BATCH-RECALLED")],
        )
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch("frappe.get_all", return_value=[frappe._dict(status="Recalled")]),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_outbound_batch_quality(self.make_doc())


if __name__ == "__main__":
    unittest.main()
