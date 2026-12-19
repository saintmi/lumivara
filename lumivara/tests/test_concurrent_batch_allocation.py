# ruff: noqa: I001

"""WS-04/WS-05 clean-site concurrent batch allocation regression.

Two Sales Orders and their Delivery Notes race for one QC-released batch on a
real clean site. Native ERPNext v16 Stock Reservation Entries and delivery
guards must block every attempt that would take more than the unreserved
batch quantity, and the Lumivara FEFO selector must see exactly the
unreserved availability. No mocks: pinned ERPNext v16.63.0 is the system of
record for batch quantities and reservation logic.

Every get_batch_qty call passes posting_time explicitly: the pinned
v16.63.0 get_combine_datetime feeds posting_time straight into
datetime.combine, so a posting_date without posting_time raises TypeError.
The un-mocked call path here is what earlier mocked-only tests missed.

Fixtures: importing erpnext.tests.utils runs BootStrapTestData(), which
commits the standard "_Test Company" / "_Test Warehouse - _TC" / "_Test
Customer" / "_Test Item Group" master data (the same fixtures every pinned
ERPNext suite uses). This module therefore does not invent its own company,
warehouse or customer.
"""

import unittest
from datetime import date

import frappe
from frappe.utils import add_days, flt, today

import erpnext.tests.utils  # noqa: F401 - side effect: BootStrapTestData master data

from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
from erpnext.stock.doctype.batch.batch import get_batch_qty

from lumivara.inventory_control.fefo import get_fefo_batches

COMPANY = "_Test Company"
WAREHOUSE = "_Test Warehouse - _TC"
CUSTOMER = "_Test Customer"


class TestConcurrentBatchAllocation(unittest.TestCase):
    """Execute the two-order race through the native guards, in order.

    ERPNext validates reservations and deliveries inside the submitting
    transaction under FOR UPDATE row locks, so re-running the same guarded
    submission here exercises exactly the validation that the second
    concurrent order would hit in production.
    """

    def setUp(self):
        self.company = COMPANY
        self.warehouse = WAREHOUSE
        self.customer = CUSTOMER
        frappe.db.set_single_value("Stock Settings", "enable_stock_reservation", 1)
        frappe.db.set_single_value("Stock Settings", "allow_negative_stock", 0)
        frappe.db.set_single_value("Stock Settings", "allow_partial_reservation", 0)
        frappe.db.set_single_value("Stock Settings", "auto_reserve_serial_and_batch", 0)
        frappe.db.set_single_value("Stock Settings", "use_serial_batch_fields", 1)
        self.item = (
            frappe.get_doc(
                {
                    "doctype": "Item",
                    "item_code": frappe.generate_hash(length=8),
                    "item_group": "_Test Item Group",
                    "stock_uom": "_Test UOM",
                    "is_stock_item": 1,
                    "has_batch_no": 1,
                    "valuation_rate": 100,
                }
            )
            .insert(ignore_permissions=True)
            .name
        )
        self.batch = frappe.get_doc(
            {
                "doctype": "Batch",
                "item": self.item,
                "batch_id": f"{self.item}-WS04",
                "expiry_date": add_days(today(), 365),
            }
        ).insert(ignore_permissions=True)
        self._receive(self.item, self.batch.name, 10)
        self._release_batch(self.batch.name)

    def tearDown(self):
        frappe.db.rollback()
        frappe.local.request_cache.clear()
        frappe.local.cache.clear()
        if hasattr(frappe.local, "future_sle"):
            frappe.local.future_sle.clear()

    def test_stage_0_fixture_creation_only(self):
        self.assertTrue(frappe.db.exists("Item", self.item))
        self.assertTrue(frappe.db.exists("Batch", self.batch.name))
        self.assertTrue(
            frappe.db.exists("Lumivara Batch Quality Control", {"batch": self.batch.name})
        )

    def test_stage_1a_batch_qty_physical(self):
        rows = get_batch_qty(
            item_code=self.item,
            warehouse=self.warehouse,
            posting_date=today(),
            posting_time="23:59:59",
            for_stock_levels=True,
            ignore_reserved_stock=True,
        )
        self.assertEqual(
            sum(flt(r.get("qty")) for r in rows if r.get("batch_no") == self.batch.name), 10
        )

    def test_stage_1b_fefo_sees_released_batch(self):
        result = get_fefo_batches(self.item, self.warehouse, date.today())
        if not result:
            available = get_batch_qty(
                item_code=self.item,
                warehouse=self.warehouse,
                posting_date=today(),
                posting_time="23:59:59",
                for_stock_levels=True,
                ignore_reserved_stock=False,
            )
            batch_numbers = [row.batch_no for row in available if row.batch_no]
            batch_rows = frappe.get_all(
                "Batch",
                filters={"name": ["in", batch_numbers]},
                fields=["name", "expiry_date", "disabled"],
                limit=0,
            )
            quality_rows = frappe.get_all(
                "Lumivara Batch Quality Control",
                filters={"batch": ["in", batch_numbers]},
                fields=["batch", "status"],
                limit=0,
            )
            self.fail(
                "FEFO diagnostic: "
                f"available={[(row.batch_no, row.warehouse, row.qty) for row in available]!r}; "
                f"batches={batch_rows!r}; quality={quality_rows!r}"
            )
        self.assertEqual([row["batch_no"] for row in result], [self.batch.name])
        self.assertEqual(flt(result[0]["available_qty"]), 10)

    def test_stage_2_reserve_six_leaves_four(self):
        so_first = self._make_sales_order(6)
        sre = self._reserve_batch(so_first, self.batch.name, 6)
        self.assertEqual(flt(sre.reserved_qty), 6)
        self.assertEqual(self._native_batch_qty(), 4)

    def test_stage_3_second_reserve_rejected_exactly_four_allowed(self):
        so_first = self._make_sales_order(6)
        self._reserve_batch(so_first, self.batch.name, 6)
        self.assertEqual(self._native_batch_qty(), 4)

        so_second = self._make_sales_order(6)
        with self.assertRaises(frappe.ValidationError):
            self._reserve_batch(so_second, self.batch.name, 6)
        self.assertEqual(self._native_batch_qty(), 4)

        self._reserve_batch(so_second, self.batch.name, 4)
        self.assertEqual(get_fefo_batches(self.item, self.warehouse, date.today()), [])

    def test_stage_4_delivery_guard_blocks_other_order(self):
        # Same shape as the pinned ERPNext regression: the batch is fully
        # reserved for the first order, so any outward movement of it that is
        # not backed by this order's own reservation must be rejected.
        so_reserved = self._make_sales_order(10)
        self._reserve_batch(so_reserved, self.batch.name, 10)
        self.assertEqual(self._native_batch_qty(), 0)

        so_open = self._make_sales_order(4)
        dn = self._build_delivery(so_open, self.batch.name, 2)
        with self.assertRaisesRegex(frappe.ValidationError, "is reserved for"):
            dn.submit()

    def _receive(self, item, batch_no, qty):
        se = frappe.new_doc("Stock Entry")
        se.purpose = "Material Receipt"
        se.company = self.company
        se.append(
            "items",
            {
                "item_code": item,
                "t_warehouse": self.warehouse,
                "qty": qty,
                "basic_rate": 100,
                "conversion_factor": 1.0,
                "transfer_qty": qty,
                "use_serial_batch_fields": 1,
                "batch_no": batch_no,
                "cost_center": frappe.get_value("Company", self.company, "cost_center"),
                "expense_account": frappe.get_value(
                    "Company", self.company, "stock_adjustment_account"
                ),
            },
        )
        se.set_stock_entry_type()
        se.insert(ignore_permissions=True)
        se.submit()

    def _release_batch(self, batch_no):
        frappe.get_doc(
            {
                "doctype": "Lumivara Batch Quality Control",
                "batch": batch_no,
                "status": "Released",
                "review_notes": "CI fixture release",
            }
        ).insert(ignore_permissions=True)

    def _make_sales_order(self, qty):
        due = add_days(today(), 10)
        so = frappe.get_doc(
            {
                "doctype": "Sales Order",
                "company": self.company,
                "customer": self.customer,
                "transaction_date": today(),
                "delivery_date": due,
                "items": [
                    {
                        "item_code": self.item,
                        "qty": qty,
                        "rate": 50,
                        "warehouse": self.warehouse,
                        "delivery_date": due,
                    }
                ],
            }
        )
        so.insert(ignore_permissions=True)
        so.submit()
        return so

    def _reserve_batch(self, so, batch_no, qty):
        sre = frappe.new_doc("Stock Reservation Entry")
        sre.item_code = self.item
        sre.warehouse = self.warehouse
        sre.has_batch_no = 1
        sre.voucher_type = "Sales Order"
        sre.voucher_no = so.name
        sre.voucher_detail_no = so.items[0].name
        sre.available_qty = qty
        sre.voucher_qty = so.items[0].stock_qty
        sre.reserved_qty = qty
        sre.company = self.company
        sre.stock_uom = frappe.get_value("Item", self.item, "stock_uom")
        sre.reservation_based_on = "Serial and Batch"
        sre.append(
            "sb_entries",
            {"batch_no": batch_no, "qty": qty, "warehouse": self.warehouse},
        )
        sre.insert(ignore_permissions=True)
        sre.submit()
        return sre

    def _build_delivery(self, so, batch_no, qty):
        dn = make_delivery_note(so.name)
        dn.items[0].update(
            {
                "qty": qty,
                "batch_no": batch_no,
                "use_serial_batch_fields": 1,
                "serial_and_batch_bundle": None,
            }
        )
        dn.save()
        return dn

    def _deliver(self, so, batch_no, qty):
        dn = self._build_delivery(so, batch_no, qty)
        dn.submit()
        return dn

    def _native_batch_qty(self):
        rows = get_batch_qty(
            item_code=self.item,
            warehouse=self.warehouse,
            posting_date=today(),
            posting_time="23:59:59",
            for_stock_levels=True,
            ignore_reserved_stock=False,
        )
        return sum(flt(row.get("qty")) for row in rows if row.get("batch_no") == self.batch.name)


if __name__ == "__main__":
    unittest.main()
