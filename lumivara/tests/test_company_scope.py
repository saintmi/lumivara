# ruff: noqa: I001

import unittest
from unittest.mock import patch

import frappe
from lumivara.patches import ensure_company_scope_is_complete


class TestCompanyScope(unittest.TestCase):
    user = "company.scope.accounts@example.test"
    own_company = None
    other_company = None

    def setUp(self):
        from erpnext.setup.doctype.company.test_company import get_test_company

        self.own_company = get_test_company().name
        self.other_company = get_test_company().name
        if not frappe.db.exists("User", self.user):
            frappe.get_doc(
                {
                    "doctype": "User",
                    "email": self.user,
                    "first_name": "Company Scope Test",
                    "roles": [{"role": "Accounts User"}],
                }
            ).insert(ignore_permissions=True)

        permission = frappe.db.exists(
            "User Permission",
            {"user": self.user, "allow": "Company", "for_value": self.own_company},
        )
        if not permission:
            frappe.get_doc(
                {
                    "doctype": "User Permission",
                    "user": self.user,
                    "allow": "Company",
                    "for_value": self.own_company,
                    "apply_to_all_doctypes": 1,
                }
            ).insert(ignore_permissions=True)
        frappe.clear_cache(user=self.user)

        self.own_records = {}
        self.other_records = {}
        self._create_company_records(self.own_company, self.own_records, "OWN")
        self._create_company_records(self.other_company, self.other_records, "OTHER")

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback()
        frappe.clear_cache(user=self.user)

    def _create_company_records(self, company, target, suffix):
        target["Lumivara Odoo Ledger Reference"] = (
            frappe.get_doc(
                {
                    "doctype": "Lumivara Odoo Ledger Reference",
                    "company": company,
                    "source_doctype": "account.move",
                    "odoo_document_id": f"company-scope-{suffix}",
                }
            )
            .insert(ignore_permissions=True)
            .name
        )
        target["Lumivara Collection Followup"] = (
            frappe.get_doc(
                {
                    "doctype": "Lumivara Collection Followup",
                    "company": company,
                    "customer": "_Test Customer",
                    "external_invoice_reference": f"INV-{suffix}",
                    "status": "Open",
                }
            )
            .insert(ignore_permissions=True)
            .name
        )
        target["Lumivara Tax Artifact Queue"] = (
            frappe.get_doc(
                {
                    "doctype": "Lumivara Tax Artifact Queue",
                    "company": company,
                    "artifact_type": "VAT Output",
                    "tax_period": "2026-12",
                    "schema_version": "company-scope-test-v1",
                    "payload_json": '{"scope":"test"}',
                    "status": "Draft",
                }
            )
            .insert(ignore_permissions=True)
            .name
        )

    def test_company_user_permission_filters_all_accounting_queues(self):
        frappe.set_user(self.user)
        for doctype, own_name in self.own_records.items():
            other_name = self.other_records[doctype]
            visible = set(frappe.get_list(doctype, pluck="name"))
            self.assertIn(own_name, visible, f"{doctype} hid the permitted company record")
            self.assertNotIn(other_name, visible, f"{doctype} exposed another company's record")
            self.assertTrue(frappe.has_permission(doctype, "read", doc=own_name))
            self.assertFalse(frappe.has_permission(doctype, "read", doc=other_name))

    def test_migration_fails_closed_when_legacy_records_have_no_company(self):
        with (
            patch("frappe.db.table_exists", return_value=True),
            patch(
                "frappe.get_all",
                side_effect=[["LEGACY-001"], [], []],
            ),
        ):
            with self.assertRaises(frappe.ValidationError):
                ensure_company_scope_is_complete()

    def test_migration_allows_scoped_records(self):
        with (
            patch("frappe.db.table_exists", return_value=True),
            patch("frappe.get_all", return_value=[]),
        ):
            ensure_company_scope_is_complete()

    def test_company_scope_cannot_be_changed_to_an_unpermitted_company(self):
        frappe.set_user(self.user)
        doc = frappe.get_doc(
            "Lumivara Tax Artifact Queue", self.own_records["Lumivara Tax Artifact Queue"]
        )
        doc.company = self.other_company
        with self.assertRaises(frappe.PermissionError):
            doc.save()


if __name__ == "__main__":
    unittest.main()
