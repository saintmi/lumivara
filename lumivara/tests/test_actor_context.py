import unittest
from unittest.mock import patch

import frappe

from lumivara.api.access import get_actor_context


class TestActorContext(unittest.TestCase):
    def test_guest_cannot_obtain_actor_context(self):
        with patch("frappe.session", frappe._dict(user="Guest")):
            with self.assertRaises(frappe.PermissionError):
                get_actor_context()

    def test_actor_is_derived_from_session_and_company_list_is_permission_filtered(self):
        with (
            patch("frappe.session", frappe._dict(user="supplier.ops@example.test")),
            patch("frappe.get_list", return_value=["Supplier Alkes"]) as get_list,
        ):
            context = get_actor_context()

        self.assertEqual(context["actor"], "supplier.ops@example.test")
        self.assertEqual(context["companies"], ["Supplier Alkes"])
        self.assertIsNone(context["selected_company"])
        get_list.assert_called_once_with("Company", pluck="name")

    def test_selected_company_must_be_in_permission_filtered_company_list(self):
        with (
            patch("frappe.session", frappe._dict(user="cadas.finance@example.test")),
            patch("frappe.get_list", return_value=["CADAS"]),
        ):
            context = get_actor_context(company="CADAS")

        self.assertEqual(context["selected_company"], "CADAS")
        self.assertEqual(context["companies"], ["CADAS"])

    def test_client_cannot_select_another_divisions_company(self):
        with (
            patch("frappe.session", frappe._dict(user="cadas.finance@example.test")),
            patch("frappe.get_list", return_value=["CADAS"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                get_actor_context(company="Supplier Alkes")

    def test_actor_identity_cannot_be_overridden_by_request_argument(self):
        with (
            patch("frappe.session", frappe._dict(user="owner@example.test")),
            patch("frappe.get_list", return_value=["Supplier Alkes", "CADAS"]),
        ):
            context = get_actor_context(company="CADAS")

        self.assertEqual(context["actor"], "owner@example.test")
        self.assertNotIn("actor_user", context)


if __name__ == "__main__":
    unittest.main()
