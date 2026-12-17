import unittest
from unittest.mock import patch

import frappe

from lumivara.api.health import get_app_status


class TestHealth(unittest.TestCase):
    def test_guest_is_rejected(self):
        with patch.object(frappe.session, "user", "Guest"):
            with self.assertRaises(frappe.PermissionError):
                get_app_status()

    def test_authenticated_status_is_non_sensitive(self):
        with patch.object(frappe.session, "user", "Administrator"):
            with patch.object(frappe.local, "site", "test.local"):
                result = get_app_status()
        self.assertEqual(result["app"], "lumivara")
        self.assertEqual(result["site"], "test.local")
        self.assertNotIn("db_password", result)
