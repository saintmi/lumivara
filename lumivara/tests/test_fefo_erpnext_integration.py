# ruff: noqa: I001

import unittest
from datetime import date
from unittest.mock import patch

import frappe

from lumivara.inventory_control.fefo import get_fefo_batches


class TestErpnextFefoIntegration(unittest.TestCase):
    def test_uses_erpnext_reserved_batch_quantity_and_released_quality(self):
        available = [
            frappe._dict(batch_no="B-02", warehouse="WH-A", qty=3),
            frappe._dict(batch_no="B-01", warehouse="WH-A", qty=5),
        ]
        batch_rows = [
            frappe._dict(name="B-01", expiry_date="2027-01-01", disabled=0),
            frappe._dict(name="B-02", expiry_date="2027-02-01", disabled=0),
        ]
        quality_rows = [frappe._dict(batch="B-01", status="Released")]
        with (
            patch("frappe.has_permission"),
            patch("erpnext.require_user_permission"),
            patch(
                "erpnext.stock.doctype.batch.batch.get_batch_qty",
                return_value=available,
            ) as get_batch_qty,
            patch("frappe.get_all", side_effect=[batch_rows, quality_rows]),
        ):
            result = get_fefo_batches("ITEM-1", "WH-A", date(2026, 12, 17))

        get_batch_qty.assert_called_once_with(
            item_code="ITEM-1",
            warehouse="WH-A",
            posting_date=date(2026, 12, 17),
            posting_time="23:59:59",
            for_stock_levels=True,
            ignore_reserved_stock=False,
        )
        self.assertEqual([row["batch_no"] for row in result], ["B-01"])
        self.assertEqual(result[0]["available_qty"], 5)

    def test_requires_item_and_warehouse_read_permissions(self):
        with (
            patch("frappe.has_permission"),
            patch("erpnext.require_user_permission", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                get_fefo_batches("ITEM-1", "WH-A", date(2026, 12, 17))

    def test_disabled_and_expired_batches_are_excluded(self):
        available = [
            frappe._dict(batch_no="DISABLED", warehouse="WH-A", qty=5),
            frappe._dict(batch_no="EXPIRED", warehouse="WH-A", qty=5),
        ]
        batch_rows = [
            frappe._dict(name="DISABLED", expiry_date="2027-01-01", disabled=1),
            frappe._dict(name="EXPIRED", expiry_date="2026-12-16", disabled=0),
        ]
        quality_rows = [
            frappe._dict(batch="DISABLED", status="Released"),
            frappe._dict(batch="EXPIRED", status="Released"),
        ]
        with (
            patch("frappe.has_permission"),
            patch("erpnext.require_user_permission"),
            patch("erpnext.stock.doctype.batch.batch.get_batch_qty", return_value=available),
            patch("frappe.get_all", side_effect=[batch_rows, quality_rows]),
        ):
            result = get_fefo_batches("ITEM-1", "WH-A", date(2026, 12, 17))
        self.assertEqual(result, [])

    def test_batches_without_quality_release_are_excluded(self):
        available = [frappe._dict(batch_no="B-01", warehouse="WH-A", qty=5)]
        batch_rows = [frappe._dict(name="B-01", expiry_date="2027-01-01", disabled=0)]
        with (
            patch("frappe.has_permission"),
            patch("erpnext.require_user_permission"),
            patch("erpnext.stock.doctype.batch.batch.get_batch_qty", return_value=available),
            patch("frappe.get_all", side_effect=[batch_rows, []]),
        ):
            result = get_fefo_batches("ITEM-1", "WH-A", date(2026, 12, 17))
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
