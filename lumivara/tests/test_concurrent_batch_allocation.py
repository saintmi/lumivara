# ruff: noqa: I001

"""WS-04/WS-05 clean-site concurrent batch allocation regression.

Two Sales Orders and their Delivery Notes race for one QC-released batch on a
real clean site. Native ERPNext v16 Stock Reservation Entries and delivery
guards must block every attempt that would take more than the unreserved
batch quantity, and the Lumivara FEFO selector must see exactly the
unreserved availability. No mocks: pinned ERPNext v16.63.0 is the system of
record for batch quantities and reservation logic.
"""

import unittest
from datetime import date

import frappe
from frappe.utils import add_days, flt, today

from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
from erpnext.setup.doctype.company.test_company import get_test_company
from erpnext.stock.doctype.batch.batch import get_batch_qty
from erpnext.stock.doctype.item.test_item import make_item

from lumivara.inventory_control.fefo import get_fefo_batches

CUSTOMER_NAME = "WS04 Concurrent Allocation Customer"


class TestConcurrentBatchAllocation(unittest.TestCase):
    """Execute the two-order race through the native guards, in order.

    ERPNext validates reservations and deliveries inside the submitting
    transaction under FOR UPDATE row locks, so re-running the same guarded
    submission here exercises exactly the validation that the second
    concurrent order would hit in production.
    """

    def setUp(self):
        company = get_test_company()
        self.company = company.name
        self.warehouse = self._pick_warehouse(company)
        self.customer = self._ensure_customer()
        # Three-argument form: the shape the pinned ERPNext v16.63.0 test suite
        # itself uses for single-value settings updates.
        frappe.db.set_single_value("Stock Settings", "enable_stock_reservation", 1)
        frappe.db.set_single_value("Stock Settings", "allow_negative_stock", 0)
        frappe.db.set_single_value("Stock Settings", "allow_partial_reservation", 0)
        frappe.db.set_single_value("Stock Settings", "auto_reserve_serial_and_batch", 0)
        frappe.db.set_single_value("Stock Settings", "use_serial_batch_fields", 1)
        self.item = make_item(
            properties={"is_stock_item": 1, "has_batch_no": 1, "valuation_rate": 100}
        ).name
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
        frappe.set_user("Administrator")
        frappe.db.rollback()

    def test_second_order_cannot_reserve_more_than_the_batch_left(self):
        so_first = self._make_sales_order(6)
        sre = self._reserve_batch(so_first, self.batch.name, 6)
        self.assertEqual(flt(sre.reserved_qty), 6)
        self.assertEqual(self._native_batch_qty(), 4)

        so_second = self._make_sales_order(6)
        with self.assertRaises(frappe.ValidationError):
            self._reserve_batch(so_second, self.batch.name, 6)
        self.assertEqual(self._native_batch_qty(), 4)

        self._reserve_batch(so_second, self.batch.name, 4)
        self.assertEqual(get_fefo_batches(self.item, self.warehouse, date.today()), [])

    def test_fefo_excludes_unreleased_batches_and_sees_reserved_availability(self):
        spare_batch = frappe.get_doc(
            {
                "doctype": "Batch",
                "item": self.item,
                "batch_id": f"{self.item}-WS04-SPARE",
                "expiry_date": add_days(today(), 400),
            }
        ).insert(ignore_permissions=True)
        self._receive(self.item, spare_batch.name, 5)

        so = self._make_sales_order(6)
        self._reserve_batch(so, self.batch.name, 6)

        result = get_fefo_batches(self.item, self.warehouse, date.today())
        self.assertEqual([row["batch_no"] for row in result], [self.batch.name])
        self.assertEqual(flt(result[0]["available_qty"]), 4)

    def test_delivery_cannot_take_stock_reserved_for_another_order(self):
        so_reserved = self._make_sales_order(6)
        self._reserve_batch(so_reserved, self.batch.name, 6)

        so_open = self._make_sales_order(8)
        self._deliver(so_open, self.batch.name, 2)
        # 8 units remain physically; 6 of them are reserved for the first order,
        # so exactly 2 units remain deliverable without touching that reservation.
        self.assertEqual(self._native_batch_qty(), 2)

        dn = self._build_delivery(so_open, self.batch.name, 3)
        with self.assertRaisesRegex(frappe.ValidationError, "is reserved for"):
            dn.submit()

    def _pick_warehouse(self, company):
        preferred = frappe.get_value("Company", company.name, "default_warehouse")
        if preferred:
            return preferred
        fallback = frappe.get_all(
            "Warehouse", filters={"company": company.name, "is_group": 0}, pluck="name", limit=1
        )
        if not fallback:
            self.fail(f"company {company.name} has no warehouse")
        return fallback[0]

    def _ensure_customer(self):
        existing = frappe.db.get_value("Customer", {"customer_name": CUSTOMER_NAME}, "name")
        if existing:
            return existing
        customer = frappe.get_doc(
            {
                "doctype": "Customer",
                "customer_name": CUSTOMER_NAME,
                "customer_group": self._ensure_non_group_parent(
                    "Customer Group", "customer_group_name", "parent_customer_group"
                ),
                "territory": self._ensure_non_group_parent(
                    "Territory", "territory_name", "parent_territory"
                ),
            }
        )
        customer.insert(ignore_permissions=True)
        return customer.name

    def _ensure_non_group_parent(self, doctype, name_field, parent_field):
        existing = frappe.get_all(doctype, filters={"is_group": 0}, pluck=name_field, limit=1)
        if existing:
            return existing[0]
        root_name = {"Customer Group": "All Customer Groups", "Territory": "All Territories"}[
            doctype
        ]
        if not frappe.db.exists(doctype, root_name):
            frappe.get_doc({"doctype": doctype, name_field: root_name, "is_group": 1}).insert(
                ignore_permissions=True
            )
        return (
            frappe.get_doc(
                {
                    "doctype": doctype,
                    name_field: f"WS04 {doctype} Children",
                    parent_field: root_name,
                    "is_group": 0,
                }
            )
            .insert(ignore_permissions=True)
            .name
        )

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
            for_stock_levels=True,
            ignore_reserved_stock=False,
        )
        return sum(flt(row.get("qty")) for row in rows if row.get("batch_no") == self.batch.name)


if __name__ == "__main__":
    unittest.main()
