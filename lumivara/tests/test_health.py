import unittest

import frappe

from lumivara.api.health import get_app_status


class TestHealth(unittest.TestCase):
    def test_guest_is_rejected(self):
        previous_user = frappe.session.user
        try:
            frappe.set_user("Guest")
            with self.assertRaises(frappe.PermissionError):
                get_app_status()
        finally:
            frappe.set_user(previous_user)

    def test_authenticated_status_is_non_sensitive(self):
        previous_user = frappe.session.user
        try:
            frappe.set_user("Administrator")
            result = get_app_status()
        finally:
            frappe.set_user(previous_user)

        self.assertEqual(result["app"], "lumivara")
        self.assertEqual(result["site"], frappe.local.site)
        self.assertNotIn("db_password", result)
