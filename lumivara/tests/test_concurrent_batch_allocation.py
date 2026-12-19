# ruff: noqa: I001

"""TEMPORARY diagnostic module (WS-04 iteration 7).

Isolates whether the six consecutive clean-site-install failures come from
this module's import side effects and standard fixtures, or from the test
bodies themselves. The full regression is restored after diagnosis; this
commit must not be merged.
"""

import unittest

import frappe

import erpnext.tests.utils  # noqa: F401 - side effect: BootStrapTestData master data

COMPANY = "_Test Company"
WAREHOUSE = "_Test Warehouse - _TC"
CUSTOMER = "_Test Customer"


class TestConcurrentBatchAllocationBootstrap(unittest.TestCase):
    def test_standard_bootstrap_fixtures_exist(self):
        self.assertTrue(frappe.db.exists("Company", COMPANY))
        self.assertTrue(frappe.db.exists("Warehouse", WAREHOUSE))
        self.assertTrue(frappe.db.exists("Customer", CUSTOMER))
        self.assertTrue(frappe.db.exists("Item Group", "_Test Item Group"))
        self.assertTrue(frappe.db.exists("UOM", "_Test UOM"))


if __name__ == "__main__":
    unittest.main()
