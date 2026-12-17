import unittest
from datetime import date
from unittest.mock import patch

import frappe

from lumivara.inventory_control.fefo import select_fefo_batches
from lumivara.inventory_control.outbound_quality_guard import (
    validate_outbound_batch_quality,
)


class TestP3DistributionControlChain(unittest.TestCase):
    """Exercise the FEFO eligibility -> native outbound QC boundary together."""

    def setUp(self):
        self.candidates = [
            {
                "batch_no": "B-EXP",
                "warehouse": "WH-A",
                "expiry_date": "2026-12-16",
                "available_qty": 12,
                "quality_status": "Released",
            },
            {
                "batch_no": "B-HOLD",
                "warehouse": "WH-A",
                "expiry_date": "2026-12-20",
                "available_qty": 8,
                "quality_status": "Quarantined",
            },
            {
                "batch_no": "B-RELEASED",
                "warehouse": "WH-A",
                "expiry_date": "2027-01-05",
                "available_qty": 5,
                "quality_status": "Released",
            },
            {
                "batch_no": "B-OTHER-WH",
                "warehouse": "WH-B",
                "expiry_date": "2026-12-18",
                "available_qty": 20,
                "quality_status": "Released",
            },
        ]

    def make_outbound_doc(self):
        return frappe._dict(
            doctype="Delivery Note",
            items=[
                frappe._dict(
                    serial_and_batch_bundle="BUNDLE-OUT",
                    batch_no=None,
                )
            ],
        )

    def test_only_fefo_eligible_released_batch_passes_native_outbound_gate(self):
        eligible = select_fefo_batches(
            self.candidates,
            warehouse="WH-A",
            as_of_date=date(2026, 12, 17),
        )
        self.assertEqual([row["batch_no"] for row in eligible], ["B-RELEASED"])

        bundle = frappe._dict(
            type_of_transaction="Outward",
            entries=[frappe._dict(batch_no=eligible[0]["batch_no"])],
        )
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch(
                "frappe.get_all",
                return_value=[frappe._dict(status="Released")],
            ) as get_qc,
        ):
            self.assertIsNone(validate_outbound_batch_quality(self.make_outbound_doc()))
        get_qc.assert_called_once()

    def test_quarantined_batch_is_excluded_by_fefo_and_rejected_if_manually_selected(self):
        eligible = select_fefo_batches(
            self.candidates,
            warehouse="WH-A",
            as_of_date=date(2026, 12, 17),
        )
        self.assertNotIn("B-HOLD", [row["batch_no"] for row in eligible])

        bundle = frappe._dict(
            type_of_transaction="Outward",
            entries=[frappe._dict(batch_no="B-HOLD")],
        )
        with (
            patch.dict(frappe.conf, {"lumivara_enforce_batch_quality_on_outbound": True}),
            patch("frappe.get_doc", return_value=bundle),
            patch(
                "frappe.get_all",
                return_value=[frappe._dict(status="Quarantined")],
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                validate_outbound_batch_quality(self.make_outbound_doc())

    def test_fefo_does_not_select_other_warehouse_or_expired_batches(self):
        eligible = select_fefo_batches(
            self.candidates,
            warehouse="WH-A",
            as_of_date=date(2026, 12, 17),
        )
        names = [row["batch_no"] for row in eligible]
        self.assertNotIn("B-EXP", names)
        self.assertNotIn("B-OTHER-WH", names)


if __name__ == "__main__":
    unittest.main()
